"""Grow the seed bibliography from OpenAlex, open-access first.

Queries OpenAlex for on-topic hard-carbon / sodium-ion papers, keeps the ones
with a downloadable open-access PDF, classifies the precursor from the title, and
appends any new DOIs to data/sources.csv (existing rows are never touched).

This is the reliable way to scale the dataset: open-access papers download with
no login and no publisher bot-blocking. Paywalled papers are a separate, smaller
problem handled by fetch_pdfs (TDM tokens / manual).

Run:  python -m src.expand_sources --max 40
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
QUERIES = [
    "hard carbon sodium",
    "biomass hard carbon sodium",
    "hard carbon anode sodium",
    "hard carbon closed pore sodium",
]

BIOMASS = {
    "lignin": "lignin", "cellulose": "cellulose",
    "glucose": "sugar", "sucrose": "sugar", "starch": "sugar", "sugar": "sugar",
}
BIOMASS_OTHER = ["shell", "husk", "wood", "pinecone", "bagasse", "peel", "straw",
                 "bamboo", "coconut", "peanut", "biomass", "leaf", "fibre", "fiber",
                 "pomelo", "corn", "rice", "apple", "banana", "sisal", "hemp", "coir",
                 "seaweed", "chitin", "walnut", "peat", "coffee", "tea", "wheat"]
REVIEW_WORDS = ["review", "progress", "perspective", "strateg", "insight", "advances",
                "roadmap", "overview", "understanding", "elucidat", "mechanis"]


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": f"hard-carbon-spp (mailto:{EMAIL})"})
    return json.load(urllib.request.urlopen(req, timeout=40))


def classify(title: str) -> tuple[str, str]:
    t = title.lower()
    for key, cls in BIOMASS.items():
        if key in t:
            return cls, "primary"
    if any(b in t for b in BIOMASS_OTHER):
        role = "review" if any(r in t for r in REVIEW_WORDS[:6]) else "primary"
        return "biomass-other", role
    if any(r in t for r in REVIEW_WORDS):
        return "review", "review"
    return "non-biomass", "primary"


def search(queries: list[str], want: int) -> list[dict]:
    seen, out = set(), []
    for q in queries:
        f = urllib.parse.quote(f"title.search:{q}")
        url = (f"https://api.openalex.org/works?filter={f},is_oa:true,type:article,"
               f"from_publication_date:2014-01-01&sort=cited_by_count:desc"
               f"&per_page=40&mailto={EMAIL}")
        try:
            d = _get(url)
        except Exception as e:
            print(f"  query failed ({q}): {e}")
            continue
        time.sleep(0.3)
        for w in d.get("results", []):
            doi = (w.get("doi") or "").replace("https://doi.org/", "")
            loc = w.get("best_oa_location") or {}
            title = w.get("title") or ""
            tl = title.lower()
            if not doi or doi in seen or not loc.get("pdf_url"):
                continue
            if "hard carbon" not in tl:
                continue
            if not any(k in tl for k in ("sodium", "na-ion", "na ion", "anode")):
                continue
            seen.add(doi)
            cls, role = classify(title)
            out.append({"doi": doi, "title": title.replace(",", ";"),
                        "year": w.get("publication_year"), "precursor": cls,
                        "precursor_class": cls, "publisher": "",
                        "group": "", "role": role, "open_access": "oa",
                        "cited_by": w.get("cited_by_count", 0),
                        "notes": f"OpenAlex; {w.get('cited_by_count',0)} citations"})
    out.sort(key=lambda r: -r["cited_by"])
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
    ap.add_argument("--max", type=int, default=40)
    ap.add_argument("--sources", type=Path, default=Path("data/sources.csv"))
    args = ap.parse_args()
    cands = search(QUERIES, args.max)
    print(f"Found {len(cands)} on-topic OA papers with downloadable PDFs.")
    n = merge_into_sources(cands, args.sources)
    print(f"Added {n} new papers to {args.sources} (existing rows untouched).")


if __name__ == "__main__":
    main()
