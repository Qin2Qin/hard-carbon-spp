"""PDF -> text -> LLM -> schema-validated JSON, with provenance attached.

The extractor reads a paper, sends its text to Claude with the data schema as a
forced tool call, and gets back one JSON object per reported sample. Three rules
are baked into the prompt and enforced afterwards:

- Every value must be stated in the paper. Anything not reported comes back null.
  Nothing is inferred. (The schema's "never infer" rule, pushed to extraction.)
- Provenance travels with each row: the source table/figure, a short verbatim
  quote, and the DOI (which we overwrite from sources.csv so a model
  transcription slip can never corrupt the identifier).
- Output is validated against HardCarbonRecord before it is written. Invalid
  objects are reported, not silently dropped.

Runs with ANTHROPIC_API_KEY set (or in .env). Without a key, --dry-run still
shows exactly which PDFs would be processed, so the pipeline is inspectable for
free.

Usage:
    python -m src.extract --pdf-dir data/raw --sources data/sources.csv \
        --out data/extracted.jsonl
    python -m src.extract --dry-run
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

import fitz  # pymupdf

from .config import load_dotenv
from .schema import HardCarbonRecord
from .validate import check_record

DEFAULT_PROVIDER = os.environ.get("EXTRACT_PROVIDER", "anthropic")
_MODEL_DEFAULTS = {"anthropic": "claude-sonnet-4-6",
                   "openrouter": "deepseek/deepseek-v4-pro"}
DEFAULT_MODEL = os.environ.get("EXTRACT_MODEL") or _MODEL_DEFAULTS.get(
    DEFAULT_PROVIDER, "claude-sonnet-4-6")
PROVIDER_KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "openrouter": "OPENROUTER_API_KEY"}
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
MAX_CHARS = 300_000  # bounded prompt; fits full reviews within v4-pro's 1M context

EXTRACTION_SYSTEM = """\
You extract structured data from sodium-ion hard-carbon battery papers for a \
research dataset. You are precise and conservative.

Hard rules:
- Only record a value if it is explicitly stated in the text. If a value is not \
reported, use null. Never infer, estimate, average, or fill from background \
knowledge. A null is correct and expected; a guessed number is a serious error.
- Output one object per distinct sample/cell. A paper that pyrolyses one \
precursor at five temperatures and tests each gives five objects. A sample \
tested in both a half cell and a full cell gives two objects.
- pyrolysis_temp_C is the key variable. Always capture it when stated, along \
with the testing conditions (cell_type, current_density_mAg, voltage_window_V, \
electrolyte), because capacities are meaningless without them.
- For each object, set source_table_or_figure to where the numbers came from \
(e.g. "Table 1", "Fig. 5a", "text"), and provenance_quote to a short verbatim \
snippet from the paper that supports the key numbers.
- extraction_confidence is your own 0-1 estimate that you read the row correctly.
- precursor_class is one of: sugar, cellulose, lignin, biomass-other, \
non-biomass. Whole biomass (shells, husks, wood, fibres) is biomass-other. \
Phenolic resin, PAN, pitch and other synthetic precursors are non-biomass.

If the paper is a review with a summary table of other works, extract each row, \
keep this paper's DOI, and put the original citation (e.g. "ref 42") in \
provenance_quote with a lower confidence. If you cannot find any per-sample \
electrochemical data, return an empty list.
"""


def pdf_to_text(path: str | Path) -> str:
    """Extract plain text from a PDF. Returns "" on failure rather than raising."""
    try:
        doc = fitz.open(path)
    except Exception:
        return ""
    return "\n".join(page.get_text() for page in doc)


def find_doi_in_text(text: str) -> str | None:
    m = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text)
    return m.group(0).rstrip(".,;)") if m else None


def _resolve_refs(schema: dict, defs: dict | None = None) -> dict:
    """Inline pydantic's $defs/$ref so the result is a self-contained JSON Schema
    that the Anthropic tools API accepts."""
    defs = defs or schema.get("$defs", {})
    if isinstance(schema, dict):
        if "$ref" in schema:
            name = schema["$ref"].split("/")[-1]
            return _resolve_refs(copy.deepcopy(defs[name]), defs)
        return {k: _resolve_refs(v, defs) for k, v in schema.items() if k != "$defs"}
    if isinstance(schema, list):
        return [_resolve_refs(v, defs) for v in schema]
    return schema


def build_tool() -> dict:
    """A forced tool whose input is a list of records matching the schema."""
    record_schema = _resolve_refs(HardCarbonRecord.model_json_schema())
    return {
        "name": "record_samples",
        "description": "Record every hard-carbon sample reported in the paper.",
        "input_schema": {
            "type": "object",
            "properties": {
                "samples": {"type": "array", "items": record_schema},
            },
            "required": ["samples"],
        },
    }


def _openai_tool(tool: dict) -> dict:
    """Convert an Anthropic-style tool to OpenAI/OpenRouter function format."""
    return {"type": "function", "function": {
        "name": tool["name"], "description": tool["description"],
        "parameters": tool["input_schema"]}}


def _call_anthropic(system: str, user: str, tool: dict, model: str, api_key: str) -> list:
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    resp = client.messages.create(
        model=model, max_tokens=8192,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        tools=[{**tool, "cache_control": {"type": "ephemeral"}}],
        tool_choice={"type": "tool", "name": tool["name"]},
        messages=[{"role": "user", "content": user}],
    )
    for block in resp.content:
        if getattr(block, "type", None) == "tool_use" and block.name == tool["name"]:
            return block.input.get("samples", [])
    return []


def _call_openrouter(system: str, user: str, tool: dict, model: str,
                     api_key: str, retries: int = 3) -> list:
    """OpenRouter via the OpenAI SDK. Retries transient errors and truncated/
    malformed tool arguments (both happen intermittently under load)."""
    import openai
    client = openai.OpenAI(api_key=api_key, base_url=OPENROUTER_BASE, timeout=180)
    last = None
    for attempt in range(retries):
        try:
            resp = client.chat.completions.create(
                model=model, max_tokens=16000,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
                tools=[_openai_tool(tool)],
                tool_choice={"type": "function", "function": {"name": tool["name"]}},
            )
        except Exception as e:                       # transient API/parse error
            last = str(e)[:120]
            time.sleep(3 * (attempt + 1))
            continue
        msg = resp.choices[0].message
        if msg.tool_calls:
            try:
                return json.loads(msg.tool_calls[0].function.arguments).get("samples", [])
            except (json.JSONDecodeError, AttributeError):
                last = "truncated/malformed tool args"   # likely hit token cap; retry
                time.sleep(2)
                continue
        if msg.content:                              # answered in prose; salvage JSON
            m = re.search(r"\{.*\}", msg.content, re.S)
            if m:
                try:
                    return json.loads(m.group(0)).get("samples", [])
                except json.JSONDecodeError:
                    pass
        return []                                    # clean empty: model found nothing
    raise RuntimeError(f"openrouter failed after {retries} tries: {last}")


def extract_from_text(text: str, doi: str, title: str, year: int,
                      model: str = DEFAULT_MODEL, provider: str = DEFAULT_PROVIDER,
                      api_key: str | None = None) -> list[dict]:
    """Call the LLM and return a list of raw sample dicts (provenance overwritten)."""
    text = text[:MAX_CHARS]
    tool = build_tool()
    user = (
        f"Paper DOI: {doi}\nTitle: {title}\nYear: {year}\n\n"
        f"Extract every hard-carbon sample reported below.\n\n=== PAPER TEXT ===\n{text}"
    )
    caller = _call_openrouter if provider == "openrouter" else _call_anthropic
    samples = caller(EXTRACTION_SYSTEM, user, tool, model, api_key)
    # Provenance we trust comes from sources.csv, not the model.
    for s in samples:
        s["doi"], s["title"], s["year"] = doi, title, year
        s["verified"] = False
    return samples


def load_sources(path: Path) -> list[dict]:
    import csv
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("doi", "").strip()]


def slug(doi: str) -> str:
    return doi.replace("/", "_").replace(".", "_")


def run(pdf_dir: Path, sources_csv: Path, out_path: Path,
        model: str = DEFAULT_MODEL, provider: str = DEFAULT_PROVIDER,
        limit: int | None = None, dry_run: bool = False, workers: int = 6,
        skip_dois: set | None = None):
    sources = load_sources(sources_csv)
    by_slug = {slug(r["doi"]): r for r in sources}

    # Match PDFs to sources: by filename slug first, then by a DOI found in text.
    jobs = []  # (pdf_path, source_row)
    matched_files = set()
    for r in sources:
        p = pdf_dir / f"{slug(r['doi'])}.pdf"
        if p.exists():
            jobs.append((p, r))
            matched_files.add(p.name)
    for p in sorted(pdf_dir.glob("*.pdf")):
        if p.name in matched_files:
            continue
        doi = find_doi_in_text(pdf_to_text(p))
        if doi and slug(doi) in by_slug:
            jobs.append((p, by_slug[slug(doi)]))
        elif doi:
            jobs.append((p, {"doi": doi, "title": "", "year": 0}))

    if skip_dois:
        before = len(jobs)
        jobs = [(p, r) for p, r in jobs if r.get("doi", "").lower() not in skip_dois]
        print(f"skipping {before - len(jobs)} already-covered papers (curated/native)")
    if limit:
        jobs = jobs[:limit]

    print(f"{len(jobs)} PDF(s) matched to sources:")
    for p, r in jobs:
        print(f"  {p.name:40s} -> {r['doi']}")

    if dry_run:
        print("\n--dry-run: no API calls made.")
        return []
    if not jobs:
        print("No PDFs to process. Put source PDFs in", pdf_dir)
        return []

    key_env = PROVIDER_KEY_ENV.get(provider, "ANTHROPIC_API_KEY")
    api_key = os.environ.get(key_env)
    if not api_key:
        print(f"\n{key_env} not set. Add it to .env or the environment, then rerun. "
              f"(Use --dry-run to inspect matching without a key.)")
        return []
    print(f"Extracting with provider={provider}, model={model}\n")

    # Process papers concurrently (OpenRouter handles parallel calls). Each paper's
    # validated rows are written and flushed as its future completes, under a lock,
    # so progress is visible and an interrupted run still leaves partial results.
    out_path.parent.mkdir(parents=True, exist_ok=True)
    all_rows, n_ok, n_bad = [], 0, 0
    lock = Lock()

    def process(p, r):
        text = pdf_to_text(p)
        if not text.strip():
            return p, [], 0, "no extractable text"
        try:
            samples = extract_from_text(text, r["doi"], r.get("title", ""),
                                        int(r.get("year") or 0), model=model,
                                        provider=provider, api_key=api_key)
        except Exception as e:
            return p, [], 0, f"call failed: {str(e)[:100]}"
        kept, bad = [], 0
        for s in samples:
            try:
                HardCarbonRecord(**s)  # validate; raises on bad data
                s["_flags"] = [str(f) for f in check_record(s)]
                kept.append(s)
            except Exception:
                bad += 1
        return p, kept, bad, f"{len(samples)} extracted, {len(kept)} kept"

    with open(out_path, "w", encoding="utf-8") as fout:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(process, p, r): p for p, r in jobs}
            for i, fut in enumerate(as_completed(futs), 1):
                p, kept, bad, msg = fut.result()
                with lock:
                    for s in kept:
                        fout.write(json.dumps(s, ensure_ascii=False) + "\n")
                    fout.flush()
                    all_rows.extend(kept)
                    n_ok += len(kept)
                    n_bad += bad
                print(f"  [{i}/{len(jobs)}] {p.name}: {msg} (total {n_ok})", flush=True)
    print(f"\nWrote {n_ok} validated rows ({n_bad} rejected) to {out_path}", flush=True)
    return all_rows


def main():
    load_dotenv()  # must run before reading provider/model so .env wins
    provider = os.environ.get("EXTRACT_PROVIDER", "anthropic")
    model = os.environ.get("EXTRACT_MODEL") or _MODEL_DEFAULTS.get(provider, "claude-sonnet-4-6")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf-dir", default="data/raw", type=Path)
    ap.add_argument("--sources", default="data/sources.csv", type=Path)
    ap.add_argument("--out", default="data/extracted.jsonl", type=Path)
    ap.add_argument("--provider", default=provider,
                    choices=["anthropic", "openrouter"])
    ap.add_argument("--model", default=model)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=6,
                    help="concurrent papers (OpenRouter handles parallel calls)")
    ap.add_argument("--dry-run", action="store_true",
                    help="show which PDFs match which sources; make no API calls")
    ap.add_argument("--skip-covered", action="store_true",
                    help="skip papers already in curated_seed.jsonl / native_extracted.jsonl")
    args = ap.parse_args()
    skip = None
    if args.skip_covered:
        skip = set()
        for f in ("data/curated_seed.jsonl", "data/native_extracted.jsonl"):
            p = Path(f)
            if p.exists():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        skip.add(json.loads(line)["doi"].lower())
    run(args.pdf_dir, args.sources, args.out, args.model, args.provider,
        args.limit, args.dry_run, args.workers, skip_dois=skip)


if __name__ == "__main__":
    main()
