"""Stress tests: hammer every component at its edges and across its full domain.

These exist to catch the things a critical reviewer would probe:
  - the model going unphysical outside the sampled temperature band,
  - hard carbon d002 wrongly approaching graphite (it is non-graphitising),
  - the schema letting an impossible value through at a boundary,
  - the generator hiding a blow-up behind a clamp,
  - the analysis crashing on empty or degenerate real data.
"""

import math

import numpy as np
import pandas as pd
import pytest

from src import theory as th
from src.analyze import sanity_checks
from src.make_synthetic import generate, PRECURSORS
from src.schema import HardCarbonRecord
from src.validate import check_record, needs_review, validate_records

CLASSES = list(PRECURSORS)
# A wide sweep, deliberately past the realistic synthesis band (950-2000 C) on both
# ends, so the model is forced to behave at 600 C and 2500 C too.
TEMPS = list(range(600, 2501, 25))


# --------------------------------------------------------------------------- #
# 1. theory.py: physical invariants across the whole domain
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("cls", CLASSES)
def test_model_outputs_are_finite_and_bounded(cls):
    p = th.params_for(cls)
    for T in TEMPS:
        vals = {
            "d002": th.d002_nm(T, p), "ssa": th.bet_ssa(T, p),
            "oxygen": th.oxygen_atpc(T, p), "sloping": th.sloping_capacity(T, p),
            "plateau": th.plateau_capacity(T, p), "rev": th.reversible_capacity(T, p),
            "ice": th.ice_pct(T, p),
        }
        for name, v in vals.items():
            assert math.isfinite(v), f"{name} not finite at {T} C ({cls})"
        # hard carbon is NON-graphitising: d002 must stay above graphite, always.
        assert th.D_GRAPHITE < vals["d002"] <= 0.46, f"d002={vals['d002']:.4f} at {T} C"
        assert p.ssa_floor - 1e-9 <= vals["ssa"] <= p.ssa_cap + 1e-9
        assert 0.0 <= vals["oxygen"] <= p.o0 * 1.6
        assert vals["sloping"] > 0
        assert 0.0 <= vals["plateau"] <= p.plateau_max + 1e-9
        assert vals["rev"] > 0
        assert 0.0 < vals["ice"] < 100.0, f"ICE={vals['ice']:.1f} at {T} C ({cls})"


@pytest.mark.parametrize("cls", CLASSES)
def test_d002_strictly_contracts_and_never_graphitises(cls):
    p = th.params_for(cls)
    ds = [th.d002_nm(T, p) for T in TEMPS]
    for a, b in zip(ds, ds[1:]):
        assert b < a, "d002 must fall monotonically with temperature"
    # even at the very top of the sweep it stays a hard carbon, not graphite
    assert ds[-1] > th.D_GRAPHITE + 0.02


@pytest.mark.parametrize("cls", CLASSES)
def test_surface_area_non_increasing_and_capped(cls):
    p = th.params_for(cls)
    ssa = [th.bet_ssa(T, p) for T in TEMPS]
    for a, b in zip(ssa, ssa[1:]):
        assert b <= a + 1e-9, "surface area must not rise with temperature"
    # the steep low-T exponential must be held to a physical ceiling, not blow up
    assert th.bet_ssa(600, p) <= p.ssa_cap + 1e-9
    assert th.bet_ssa(1500, p) < 25  # collapsed by 1500 C


@pytest.mark.parametrize("cls", CLASSES)
def test_sloping_and_oxygen_fall_with_temperature(cls):
    p = th.params_for(cls)
    slo = [th.sloping_capacity(T, p) for T in TEMPS]
    oxy = [th.oxygen_atpc(T, p) for T in TEMPS]
    for a, b in zip(slo, slo[1:]):
        assert b < a
    for a, b in zip(oxy, oxy[1:]):
        assert b < a


@pytest.mark.parametrize("cls", CLASSES)
def test_plateau_is_unimodal_with_a_mid_temperature_peak(cls):
    p = th.params_for(cls)
    grid = list(range(900, 2100, 20))
    vals = [th.plateau_capacity(T, p) for T in grid]
    peak = int(np.argmax(vals))
    assert 0 < peak < len(vals) - 1, "peak must be interior, not at an edge"
    assert 1200 <= grid[peak] <= 1700, f"plateau peaks at {grid[peak]} C"
    # rises up to the peak, falls after it (allow tiny float wobble)
    for a, b in zip(vals[:peak], vals[1:peak + 1]):
        assert b >= a - 1e-9
    for a, b in zip(vals[peak:], vals[peak + 1:]):
        assert b <= a + 1e-9


def test_model_reproduces_literature_benchmarks():
    """Default params should land in the ranges quoted in the docstring."""
    p = th.HCParams()
    assert 0.39 <= th.d002_nm(1000, p) <= 0.42
    assert 0.36 <= th.d002_nm(1500, p) <= 0.40
    assert 0.355 <= th.d002_nm(2000, p) <= 0.385
    assert th.ice_pct(1000, p) < th.ice_pct(1500, p)
    assert 82 <= th.ice_pct(1500, p) <= 93
    # reversible capacity peaks in the mid-temperature band
    grid = list(range(900, 2050, 25))
    peakT = grid[int(np.argmax([th.reversible_capacity(T, p) for T in grid]))]
    assert 1300 <= peakT <= 1600, f"capacity peaks at {peakT} C"


# --------------------------------------------------------------------------- #
# 2. make_synthetic: holds up at scale, no clamp hiding a blow-up
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("seed", range(8))
def test_generator_is_schema_valid_at_scale(seed):
    rows = generate(n=300, seed=seed)
    for r in rows:
        HardCarbonRecord(**{k: v for k, v in r.items() if k != "record_id"})


def test_clamps_do_not_mask_a_blowup():
    """If a clamp were doing real work, a large fraction of rows would sit on the
    bound. Each bound should bind only a minority of rows."""
    df = pd.DataFrame(generate(n=1500, seed=11))
    n = len(df)
    assert (df.d002_nm >= 0.4149).mean() < 0.10      # upper d002 clamp 0.415
    assert (df.d002_nm <= 0.3501).mean() < 0.10      # lower d002 clamp 0.350
    assert (df.ice_pct >= 94.9).mean() < 0.15        # ICE clamp 95
    assert (df.reversible_capacity_mAhg >= 419.5).mean() < 0.05  # capacity clamp 420


def test_generator_is_deterministic():
    a = generate(n=40, seed=42)
    b = generate(n=40, seed=42)
    assert a[0] == b[0] and a[-1] == b[-1]


# --------------------------------------------------------------------------- #
# 3. schema: boundaries and contradictions
# --------------------------------------------------------------------------- #
def _row(**over):
    base = dict(doi="10.1/x", title="t", year=2022, source_table_or_figure="Table 1",
                extraction_confidence=0.9, precursor="glucose", precursor_class="sugar")
    base.update(over)
    return base


@pytest.mark.parametrize("field,ok,bad", [
    ("ice_pct", 100.0, 100.01),
    ("ice_pct", 0.0, -0.1),
    ("d002_nm", 0.30, 0.299),
    ("d002_nm", 0.50, 0.5001),
    ("reversible_capacity_mAhg", 1000.0, 1000.1),
    ("reversible_capacity_mAhg", 0.0, -1.0),
    ("pyrolysis_temp_C", 200.0, 199.0),
    ("pyrolysis_temp_C", 3500.0, 3501.0),
])
def test_hard_bounds_accept_edge_reject_just_outside(field, ok, bad):
    HardCarbonRecord(**_row(**{field: ok}))            # on the boundary: allowed
    with pytest.raises(Exception):
        HardCarbonRecord(**_row(**{field: bad}))       # just outside: rejected


def test_schema_rejects_contradictions_and_junk():
    with pytest.raises(Exception):
        HardCarbonRecord(**_row(activation_type="none", activation_agent="KOH"))
    with pytest.raises(Exception):
        HardCarbonRecord(**_row(doi="not-a-doi"))
    with pytest.raises(Exception):
        HardCarbonRecord(**_row(precursor="   "))
    with pytest.raises(Exception):
        HardCarbonRecord(**_row(made_up_field=1))      # extra=forbid


def test_blank_strings_normalise_to_none():
    r = HardCarbonRecord(**_row(provenance_quote="N/A", electrolyte=""))
    assert r.provenance_quote is None and r.electrolyte is None


# --------------------------------------------------------------------------- #
# 4. validate.py: flags fire where they should
# --------------------------------------------------------------------------- #
def test_capacity_without_conditions_is_high_flagged():
    flags = check_record(_row(reversible_capacity_mAhg=300.0))
    assert any(f.severity == "high" for f in flags)
    assert needs_review(_row(reversible_capacity_mAhg=300.0, verified=True))


def test_plateau_exceeding_reversible_is_flagged():
    flags = check_record(_row(reversible_capacity_mAhg=200.0, plateau_capacity_mAhg=260.0,
                              cell_type="half", current_density_mAg=30.0))
    assert any("plateau" in f.field and f.severity == "high" for f in flags)


def test_clean_verified_row_passes_review():
    rec = _row(verified=True, reversible_capacity_mAhg=300.0, ice_pct=85.0,
               d002_nm=0.38, bet_ssa_m2g=12.0, cell_type="half",
               current_density_mAg=30.0, pyrolysis_temp_C=1400.0)
    assert not needs_review(rec)


def test_validate_records_dedupes_identical_ids():
    rec = _row(pyrolysis_temp_C=1300.0, cell_type="half", current_density_mAg=30.0,
               verified=True, reversible_capacity_mAhg=280.0)
    valid, report = validate_records([rec, dict(rec)])
    assert len(valid) == 1
    assert (report["duplicate_of"] != "").sum() == 1


# --------------------------------------------------------------------------- #
# 5. analyze.sanity_checks: degenerate real data must not crash
# --------------------------------------------------------------------------- #
def test_sanity_checks_handle_empty_and_tiny_real():
    syn = pd.DataFrame(generate(n=200, seed=5))
    empty = sanity_checks(syn, pd.DataFrame())
    assert len(empty) == 5 and empty["pass"].all()      # synthetic still passes
    tiny = sanity_checks(syn, syn.head(3))               # n=3 real: no crash
    assert len(tiny) == 5


def test_sanity_checks_handle_all_nan_target():
    syn = pd.DataFrame(generate(n=200, seed=6))
    real = syn.head(20).copy()
    real["reversible_capacity_mAhg"] = np.nan
    out = sanity_checks(syn, real)                       # must not raise
    assert len(out) == 5
