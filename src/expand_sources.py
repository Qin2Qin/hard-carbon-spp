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

# Title must contain "hard carbon" plus a sodium-specific term (keeps K-/Li-ion out).
NA_TERMS = ("sodium", "na-ion", "na ion", "na storage", "sodium-ion", "na-storage")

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


def search(queries: list[str], want: int, require_oa: bool, per_page: int = 100) -> list[dict]:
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
            if "hard carbon" not in tl or not any(k in tl for k in NA_TERMS):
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
    ap.add_argument("--max", type=int, default=600)
    ap.add_argument("--require-oa", action="store_true",
                    help="keep only papers with an open-access PDF")
    ap.add_argument("--sources", type=Path, default=Path("data/sources.csv"))
    args = ap.parse_args()
    cands = search(QUERIES, args.max, args.require_oa)
    n = merge_into_sources(cands, args.sources)
    oa = sum(1 for r in cands if r["open_access"] == "pdf")
    print(f"Added {n} new papers to {args.sources} ({oa} of the harvest have an OA PDF).")


if __name__ == "__main__":
    main()
