"""Assemble the validated real dataset from the literature-derived JSONL files.

Inputs (real literature only):
  data/curated_seed.jsonl   hand-verified rows transcribed from PDFs
  data/extracted.jsonl      automated extractor output (present once extract.py runs)

Outputs:
  data/dataset.csv          schema-valid, de-duplicated rows  ->  the dataset
  data/to_review.csv        rows a human should eyeball before trusting

The synthetic demo data is deliberately NOT merged here. It lives in
synthetic_dataset.csv and the analysis keeps it separate from real data.

Run:  python -m src.build_dataset
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .schema import ALL_FIELDS
from .validate import validate_records

COLUMNS = ALL_FIELDS + ["record_id"]


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def build(curated: Path, native: Path, extracted: Path, out_dataset: Path, out_review: Path):
    records = load_jsonl(curated) + load_jsonl(native) + load_jsonl(extracted)
    if not records:
        print("No input records. Run src.seed_curated / src.seed_literature / src.extract first.")
        return

    valid, report = validate_records(records)

    df = pd.DataFrame(valid)
    for col in COLUMNS:                       # guarantee a stable column set
        if col not in df.columns:
            df[col] = None
    df = df[COLUMNS]

    out_dataset.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dataset, index=False)

    to_review = report[(~report["schema_ok"]) | (report["needs_review"])
                       | (report["duplicate_of"] != "")]
    to_review.to_csv(out_review, index=False)

    n_verified = int(df["verified"].sum()) if "verified" in df else 0
    print(f"Input records:        {len(records)}")
    print(f"Schema-valid, unique: {len(df)}  ->  {out_dataset}")
    print(f"Human-verified:       {n_verified}")
    print(f"Flagged for review:   {len(to_review)}  ->  {out_review}")
    if len(df):
        print("\nBy precursor class:")
        print(df["precursor_class"].value_counts().to_string())
        miss = df[["pyrolysis_temp_C", "d002_nm", "bet_ssa_m2g",
                   "reversible_capacity_mAhg", "ice_pct", "plateau_capacity_mAhg"]]
        print("\nReported (non-null) counts on key fields:")
        print(miss.notna().sum().to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--curated", type=Path, default=Path("data/curated_seed.jsonl"))
    ap.add_argument("--native", type=Path, default=Path("data/native_extracted.jsonl"))
    ap.add_argument("--extracted", type=Path, default=Path("data/extracted.jsonl"))
    ap.add_argument("--dataset", type=Path, default=Path("data/dataset.csv"))
    ap.add_argument("--review", type=Path, default=Path("data/to_review.csv"))
    args = ap.parse_args()
    build(args.curated, args.native, args.extracted, args.dataset, args.review)


if __name__ == "__main__":
    main()
