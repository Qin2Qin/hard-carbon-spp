"""Tests for the schema and the soft-validation logic.

These cover the rules that actually protect data quality: impossible values are
rejected, plausible-but-suspect values are flagged, capacities without testing
context are caught, and duplicates collapse.
"""

import copy

import pytest
from pydantic import ValidationError

from src.schema import HardCarbonRecord
from src.validate import (
    check_record,
    needs_review,
    split_for_review,
    validate_records,
)

# A minimal, valid, fully-specified record used as the base for mutations.
GOOD = {
    "doi": "10.1039/D0EE01363C",
    "title": "A revised mechanistic model for sodium insertion in hard carbons",
    "year": 2020,
    "source_table_or_figure": "Table 1",
    "verified": True,
    "extraction_confidence": 0.9,
    "precursor": "cellulose",
    "precursor_class": "cellulose",
    "pyrolysis_temp_C": 1300.0,
    "d002_nm": 0.38,
    "bet_ssa_m2g": 25.0,
    "cell_type": "half",
    "current_density_mAg": 30.0,
    "voltage_window_V": "0.005-2.0",
    "reversible_capacity_mAhg": 300.0,
    "ice_pct": 80.0,
    "plateau_capacity_mAhg": 180.0,
}


def test_good_record_validates():
    rec = HardCarbonRecord(**GOOD)
    assert rec.pyrolysis_temp_C == 1300.0
    assert rec.precursor_class == "cellulose"  # use_enum_values=True -> plain str


def test_missing_required_field_rejected():
    rec = copy.deepcopy(GOOD)
    del rec["doi"]
    with pytest.raises(ValidationError):
        HardCarbonRecord(**rec)


@pytest.mark.parametrize("field,bad_value", [
    ("ice_pct", 120.0),              # > 100%
    ("ice_pct", -5.0),               # negative
    ("d002_nm", 0.55),               # impossible interlayer spacing
    ("d002_nm", 0.10),               # too small to be real
    ("pyrolysis_temp_C", 5000.0),    # above any furnace
    ("reversible_capacity_mAhg", 2000.0),
    ("extraction_confidence", 1.5),
    ("year", 1850),
])
def test_impossible_values_rejected(field, bad_value):
    rec = copy.deepcopy(GOOD)
    rec[field] = bad_value
    with pytest.raises(ValidationError):
        HardCarbonRecord(**rec)


def test_doi_must_look_like_doi():
    rec = copy.deepcopy(GOOD)
    rec["doi"] = "not-a-doi"
    with pytest.raises(ValidationError):
        HardCarbonRecord(**rec)


def test_activation_agent_without_method_is_contradiction():
    rec = copy.deepcopy(GOOD)
    rec["activation_type"] = "none"
    rec["activation_agent"] = "KOH"
    with pytest.raises(ValidationError):
        HardCarbonRecord(**rec)


def test_blank_strings_normalise_to_none():
    rec = copy.deepcopy(GOOD)
    rec["electrolyte"] = "N/A"
    rec["closed_pore_note"] = ""
    model = HardCarbonRecord(**rec)
    assert model.electrolyte is None
    assert model.closed_pore_note is None


def test_unreported_values_stay_none_not_zero():
    # The "never infer" rule: omitting a field leaves it None, not 0.
    rec = copy.deepcopy(GOOD)
    del rec["plateau_capacity_mAhg"]
    model = HardCarbonRecord(**rec)
    assert model.plateau_capacity_mAhg is None


# --- soft validation ---

def test_out_of_expected_range_flags_but_does_not_reject():
    rec = copy.deepcopy(GOOD)
    rec["ice_pct"] = 20.0  # valid (>=0) but below the expected-range floor of 30
    HardCarbonRecord(**rec)  # schema passes
    flags = check_record(rec)
    assert any(f.field == "ice_pct" and f.severity == "medium" for f in flags)


def test_capacity_without_testing_conditions_is_high_severity():
    rec = copy.deepcopy(GOOD)
    rec["cell_type"] = None
    rec["current_density_mAg"] = None
    flags = check_record(rec)
    high = [f for f in flags if f.severity == "high"]
    assert high, "missing testing conditions should be a high-severity flag"
    assert needs_review(rec)


def test_plateau_exceeding_reversible_is_flagged():
    rec = copy.deepcopy(GOOD)
    rec["plateau_capacity_mAhg"] = 350.0
    rec["reversible_capacity_mAhg"] = 300.0
    flags = check_record(rec)
    assert any("exceeds reversible" in f.message for f in flags)


def test_unverified_row_needs_review():
    rec = copy.deepcopy(GOOD)
    rec["verified"] = False
    assert needs_review(rec)


def test_low_confidence_needs_review():
    rec = copy.deepcopy(GOOD)
    rec["extraction_confidence"] = 0.5
    assert needs_review(rec)


def test_validate_records_dedups_identical_samples():
    rec_a = copy.deepcopy(GOOD)
    rec_b = copy.deepcopy(GOOD)  # same doi/precursor/temp/rate/cell -> same record_id
    valid, report = validate_records([rec_a, rec_b])
    assert len(valid) == 1
    assert (report["duplicate_of"] != "").sum() == 1


def test_split_for_review_separates_clean_and_suspect():
    clean_rec = copy.deepcopy(GOOD)
    suspect_rec = copy.deepcopy(GOOD)
    suspect_rec["doi"] = "10.1000/suspect"
    suspect_rec["verified"] = False
    _, report = validate_records([clean_rec, suspect_rec])
    clean, to_review = split_for_review(report)
    assert len(clean) == 1
    assert len(to_review) == 1


def test_bad_record_reported_not_crashed():
    good = copy.deepcopy(GOOD)
    bad = copy.deepcopy(GOOD)
    bad["ice_pct"] = 250.0  # impossible
    valid, report = validate_records([good, bad])
    assert len(valid) == 1
    assert (~report["schema_ok"]).sum() == 1
