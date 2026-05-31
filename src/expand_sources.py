"""Grow the bibliography from OpenAlex.

Runs a broad set of title searches for hard-carbon sodium-ion papers, keeps the
on-topic ones, classifies the precursor from the title, and appends any new DOIs to
data/sources.csv. Existing rows are never touched.

The bibliography is the list of real papers; it does not require a downloadable PDF
(open access is recorded as a column, and fetch_pdfs handles downloads separately).
Pass --require-oa to keep only papers with an open-access PDF.

Run:  python -m src.expand_sources                 # broad harvest, all on-topic papers
      python -m src.expand_sources --require-oa    # only downloadable open-access ones
"""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

EMAIL = "qinglun.qin24@imperial.ac.uk"

# Title searches across the field: core, by precursor, by property/mechanism.
QUERIES = [
    "hard carbon sodium", "hard carbon sodium-ion", "hard carbon anode sodium",
    "hard carbon sodium storage", "hard carbon sodium battery",
    "biomass hard carbon sodium", "biomass derived carbon sodium anode",
    "lignin hard carbon", "cellulose hard carbon sodium", "glucose hard carbon sodium",
    "sucrose hard carbon", "starch hard carbon sodium", "chitin hard carbon sodium",
    "coconut hard carbon", "rice husk hard carbon", "wood hard carbon sodium",
    "bamboo hard carbon sodium", "peanut hard carbon", "corn hard carbon sodium",
    "bagasse hard carbon", "shell hard carbon sodium", "straw hard carbon sodium",
    "pitch hard carbon sodium", "phenolic resin hard carbon sodium",
    "coal hard carbon sodium", "petroleum coke hard carbon sodium",
    "hard carbon closed pore sodium", "hard carbon plateau capacity",
    "hard carbon initial coulombic efficiency", "hard carbon nanopore sodium",
    "hard carbon defect sodium", "hard carbon interlayer sodium",
    "hard carbon pyrolysis temperature sodium", "hard carbon microstructure sodium",
]

# Broader queries for the --source broad pass: precursor + carbon + sodium anode,
# catching papers titled "disordered carbon", "carbon anode", "char", etc.
BROAD_QUERIES = [
    "biomass carbon anode sodium", "rice husk carbon sodium", "coconut carbon sodium anode",
    "lignin carbon sodium anode", "cellulose carbon sodium anode", "wood carbon sodium anode",
    "peanut shell carbon sodium", "corn carbon sodium anode", "bamboo carbon sodium",
    "bagasse carbon sodium", "starch carbon sodium anode", "chitin carbon sodium",
    "disordered carbon sodium anode", "carbonaceous anode sodium biomass",
    "waste carbon sodium battery anode", "char sodium ion battery anode",
    "non-graphitic carbon sodium anode", "porous carbon sodium anode biomass",
    "sugar derived carbon sodium anode", "nut shell carbon sodium anode",
]

# Title must contain "hard carbon" plus a sodium-specific term (keeps K-/Li-ion out).
NA_TERMS = ("sodium", "na-ion", "na ion", "na storage", "sodium-ion", "na-storage")
# Broader carbon terms for the wider pass (catches "disordered carbon", "char", etc.).
CARBON_TERMS = ("hard carbon", "disordered carbon", "carbonaceous", "carbon anode",
                "carbon material", "carbon electrode", "non-graphitic carbon", "char")
ANODE_TERMS = ("anode", "battery", "storage", "electrode", "na-ion", "sodium-ion")


def _relevant(tl: str, broad: bool) -> bool:
    if not any(k in tl for k in NA_TERMS):
        return False
    if "hard carbon" in tl:
        return True
    if not broad:
        return False
    return (any(c in tl for c in CARBON_TERMS) and any(a in tl for a in ANODE_TERMS))

BIOMASS = {"lignin": "lignin", "cellulose": "cellulose", "glucose": "sugar",
           "sucrose": "sugar", "starch": "sugar", "saccharose": "sugar"}
BIOMASS_OTHER = ["shell", "husk", "wood", "pinecone", "bagasse", "peel", "straw",
                 "bamboo", "coconut", "peanut", "biomass", "leaf", "fibre", "fiber",
                 "pomelo", "corn", "rice", "apple", "banana", "sisal", "hemp", "coir",
                 "seaweed", "chitin", "walnut", "peat", "coffee", "tea", "wheat",
                 "cotton", "cork", "reed", "algae", "bran", "stalk", "pod"]
REVIEW_WORDS = ["review", "progress", "perspective", "advances", "roadmap", "overview"]


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": f"hard-carbon-spp (mailto:{EMAIL})"})
    return json.load(urllib.request.urlopen(req, timeout=40))


def classify(title: str) -> tuple[str, str]:
    t = title.lower()
    role = "review" if any(r in t for r in REVIEW_WORDS) else "primary"
    for key, cls in BIOMASS.items():
        if key in t:
            return cls, role
    if any(b in t for b in BIOMASS_OTHER):
        return "biomass-other", role
    return ("review" if role == "review" else "non-biomass"), role


def search(queries: list[str], want: int, require_oa: bool,
           broad: bool = False, per_page: int = 100) -> list[dict]:
    seen, out = set(), []
    for q in queries:
        f = urllib.parse.quote(f"title.search:{q}")
        url = (f"https://api.openalex.org/works?filter={f},type:article,"
               f"from_publication_date:2011-01-01&sort=cited_by_count:desc"
               f"&per_page={per_page}&mailto={EMAIL}")
        try:
            d = _get(url)
        except Exception as e:
            print(f"  query failed ({q}): {e}")
            continue
        time.sleep(0.25)
        for w in d.get("results", []):
            doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
            title = w.get("title") or ""
            tl = title.lower()
            if not doi or doi in seen:
                continue
            if not _relevant(tl, broad):
                continue
            loc = w.get("best_oa_location") or {}
            pdf = loc.get("pdf_url")
            if require_oa and not pdf:
                continue
            seen.add(doi)
            cls, role = classify(title)
            oa = (w.get("open_access") or {}).get("oa_status") or "closed"
            out.append({"doi": doi, "title": title.replace(",", ";"),
                        "year": w.get("publication_year"), "precursor": cls,
                        "precursor_class": cls, "publisher": "", "group": "",
                        "role": role, "open_access": ("pdf" if pdf else oa),
                        "cited_by": w.get("cited_by_count", 0),
                        "notes": f"OpenAlex; {w.get('cited_by_count',0)} cites"})
    out.sort(key=lambda r: -r["cited_by"])
    print(f"  {len(out)} distinct on-topic papers found across {len(queries)} queries")
    return out[:want]


def _get_s2(url: str, retries: int = 4) -> dict:
    """Semantic Scholar GET with 429 backoff (their free tier rate-limits hard)."""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": f"hard-carbon-spp (mailto:{EMAIL})"})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * (attempt + 1))
                continue
            return {}
        except Exception:
            time.sleep(1.5)
    return {}


def search_semanticscholar(queries: list[str], want: int) -> list[dict]:
    """Harvest from Semantic Scholar (200M papers, different coverage from OpenAlex)."""
    seen, out = set(), []
    base = "https://api.semanticscholar.org/graph/v1/paper/search"
    fields = "title,year,externalIds,citationCount,openAccessPdf"
    for q in queries:
        for offset in (0, 100, 200, 300, 400):
            url = f"{base}?query={urllib.parse.quote(q)}&fields={fields}&limit=100&offset={offset}"
            d = _get_s2(url)
            time.sleep(1.1)
            data = d.get("data") or []
            if not data:
                break
            for w in data:
                doi = ((w.get("externalIds") or {}).get("DOI") or "").lower()
                title = w.get("title") or ""
                tl = title.lower()
                if not doi or doi in seen:
                    continue
                if "hard carbon" not in tl or not any(k in tl for k in NA_TERMS):
                    continue
                seen.add(doi)
                cls, role = classify(title)
                pdf = (w.get("openAccessPdf") or {}).get("url")
                out.append({"doi": doi, "title": title.replace(",", ";"),
                            "year": w.get("year"), "precursor": cls,
                            "precursor_class": cls, "publisher": "", "group": "",
                            "role": role, "open_access": ("pdf" if pdf else "unknown"),
                            "cited_by": w.get("citationCount", 0) or 0,
                            "notes": f"SemanticScholar; {w.get('citationCount',0) or 0} cites"})
    out.sort(key=lambda r: -r["cited_by"])
    print(f"  {len(out)} distinct on-topic papers found on Semantic Scholar")
    return out[:want]


S2_QUERIES = [
    "hard carbon sodium ion anode", "biomass hard carbon sodium battery",
    "hard carbon sodium plateau capacity closed pore", "lignin hard carbon sodium anode",
    "cellulose hard carbon sodium ion", "glucose sucrose hard carbon sodium",
    "biomass derived carbon sodium ion battery anode",
    "hard carbon initial coulombic efficiency sodium",
    "pyrolysis hard carbon sodium storage", "waste biomass hard carbon sodium anode",
    "hard carbon microstructure sodium ion battery",
]


def merge_into_sources(new_rows: list[dict], sources_csv: Path) -> int:
    with open(sources_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        existing = list(reader)
    have = {r["doi"].lower() for r in existing}
    added = [r for r in new_rows if r["doi"].lower() not in have]
    with open(sources_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        for r in added:
            w.writerow({k: r.get(k, "") for k in fields})
    return len(added)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max", type=int, default=800)
    ap.add_argument("--source", choices=["openalex", "semanticscholar", "broad", "both"],
                    default="openalex")
    ap.add_argument("--require-oa", action="store_true",
                    help="keep only papers with an open-access PDF (OpenAlex only)")
    ap.add_argument("--sources", type=Path, default=Path("data/sources.csv"))
    args = ap.parse_args()
    cands = []
    if args.source in ("openalex", "both"):
        cands += search(QUERIES, args.max, args.require_oa)
    if args.source == "broad":
        cands += search(QUERIES + BROAD_QUERIES, args.max, args.require_oa, broad=True)
    if args.source in ("semanticscholar", "both"):
        cands += search_semanticscholar(S2_QUERIES, args.max)
    n = merge_into_sources(cands, args.sources)
    print(f"Added {n} new papers to {args.sources}.")


if __name__ == "__main__":
    main()
