"""Second-tier validation: expected-range flags, confounder checks, dedup.

The pydantic schema already rejected impossible values. This module asks the
softer question a human reviewer would ask: "is this number plausible, and do we
have enough context to trust it?" Suspect rows are routed to `to_review.csv`
rather than dropped, because the one thing the pipeline cannot judge is whether a
number is real. That stays a human's 10-minute job.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .schema import HardCarbonRecord

# Narrower than the hard bounds in schema.py. Outside these a value is unusual
# but not impossible, so we flag for review instead of rejecting.
EXPECTED_RANGES = {
    "pyrolysis_temp_C": (600.0, 2000.0),
    "htc_temp_C": (150.0, 300.0),
    "d002_nm": (0.34, 0.42),
    "id_ig": (0.6, 1.6),
    "bet_ssa_m2g": (0.0, 600.0),
    "current_density_mAg": (5.0, 1000.0),
    "reversible_capacity_mAhg": (50.0, 450.0),
    "ice_pct": (30.0, 95.0),
    "plateau_capacity_mAhg": (0.0, 350.0),
}

CONFIDENCE_REVIEW_THRESHOLD = 0.70

# A capacity number is only meaningful if we know the cell and the rate.
REQUIRED_TESTING_FIELDS = ["cell_type", "current_density_mAg"]


@dataclass
class Flag:
    field: str
    severity: str   # "high" routes to review on its own; "medium" is informational
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.field}: {self.message}"


def check_record(rec: dict) -> list[Flag]:
    """Return all flags for one record dict. Assumes it already passed the schema."""
    flags: list[Flag] = []

    # Expected-range checks
    for field, (lo, hi) in EXPECTED_RANGES.items():
        v = rec.get(field)
        if v is None:
            continue
        if not (lo <= v <= hi):
            flags.append(Flag(field, "medium",
                              f"{v} outside expected range [{lo}, {hi}]"))

    # Confounder check: a reported capacity needs its testing context.
    if rec.get("reversible_capacity_mAhg") is not None:
        missing = [f for f in REQUIRED_TESTING_FIELDS if rec.get(f) is None]
        if missing:
            flags.append(Flag(",".join(missing), "high",
                              "capacity reported without testing conditions "
                              f"({', '.join(missing)} missing)"))

    # Internal consistency: the plateau is part of the reversible capacity.
    rev = rec.get("reversible_capacity_mAhg")
    plat = rec.get("plateau_capacity_mAhg")
    if rev is not None and plat is not None and plat > rev + 1e-6:
        flags.append(Flag("plateau_capacity_mAhg", "high",
                          f"plateau ({plat}) exceeds reversible ({rev})"))

    # Confidence
    conf = rec.get("extraction_confidence")
    if conf is not None and conf < CONFIDENCE_REVIEW_THRESHOLD:
        flags.append(Flag("extraction_confidence", "medium",
                          f"{conf} below review threshold {CONFIDENCE_REVIEW_THRESHOLD}"))

    # HTC consistency
    if rec.get("htc") is False and (rec.get("htc_temp_C") or rec.get("htc_time_h")):
        flags.append(Flag("htc", "medium",
                          "htc is False but htc_temp_C/htc_time_h is set"))

    return flags


def needs_review(rec: dict, flags: Optional[list[Flag]] = None) -> bool:
    """A row needs human eyes if it is unverified, low-confidence, or high-severity."""
    if flags is None:
        flags = check_record(rec)
    if not rec.get("verified", False):
        return True
    if any(f.severity == "high" for f in flags):
        return True
    conf = rec.get("extraction_confidence")
    if conf is not None and conf < CONFIDENCE_REVIEW_THRESHOLD:
        return True
    return False


def validate_records(records: list[dict]) -> tuple[list[dict], pd.DataFrame]:
    """Validate a list of record dicts against the schema and the soft checks.

    Returns (valid_records, report_df). `report_df` has one row per input record
    with its schema status, flag summary, and review decision.
    """
    valid: list[dict] = []
    report_rows = []
    seen_ids: dict[str, int] = {}

    for i, rec in enumerate(records):
        # Drop internal bookkeeping keys the schema does not know about
        # (record_id and flag annotations added downstream).
        rec = {k: v for k, v in rec.items() if k not in {"record_id", "_flags"}}
        row = {"index": i, "doi": rec.get("doi"), "schema_ok": True,
               "schema_error": "", "n_flags": 0, "flags": "",
               "duplicate_of": "", "needs_review": False}
        try:
            model = HardCarbonRecord(**rec)
        except Exception as e:  # pydantic ValidationError or our ValueErrors
            row["schema_ok"] = False
            row["schema_error"] = str(e).splitlines()[0][:200]
            report_rows.append(row)
            continue

        rid = model.record_id()
        if rid in seen_ids:
            row["duplicate_of"] = str(seen_ids[rid])
        else:
            seen_ids[rid] = i

        flags = check_record(rec)
        row["n_flags"] = len(flags)
        row["flags"] = " | ".join(str(f) for f in flags)
        row["needs_review"] = needs_review(rec, flags)
        report_rows.append(row)

        if row["schema_ok"] and not row["duplicate_of"]:
            d = model.model_dump()
            d["record_id"] = rid
            valid.append(d)

    return valid, pd.DataFrame(report_rows)


def split_for_review(report_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the validation report into (clean, to_review)."""
    bad = report_df[(~report_df["schema_ok"]) | (report_df["needs_review"])
                    | (report_df["duplicate_of"] != "")]
    clean = report_df.drop(bad.index)
    return clean, bad
