"""Tests for the mechanistic model and the analysis sanity checks.

These pin the physics the model is supposed to encode (so a careless edit to the
parameters cannot silently break the shapes) and check that the sanity checks
run and pass on the model's output.
"""

import pandas as pd

from src import theory as th
from src.analyze import sanity_checks
from src.make_synthetic import generate


def test_d002_contracts_toward_graphite():
    p = th.HCParams()
    assert th.d002_nm(1000, p) > th.d002_nm(1900, p) > th.D_GRAPHITE


def test_surface_area_collapses_with_temperature():
    p = th.HCParams()
    assert th.bet_ssa(1000, p) > th.bet_ssa(1300, p) > th.bet_ssa(1700, p)


def test_reversible_capacity_is_a_volcano():
    p = th.params_for("sugar")
    lo = th.reversible_capacity(1000, p)
    mid = th.reversible_capacity(1400, p)
    hi = th.reversible_capacity(2000, p)
    assert mid > lo and mid > hi


def test_plateau_capacity_peaks_then_falls():
    p = th.params_for("sugar")
    assert th.plateau_capacity(1500, p) > th.plateau_capacity(1050, p)
    assert th.plateau_capacity(1500, p) > th.plateau_capacity(2000, p)


def test_ice_rises_as_temperature_rises_and_stays_bounded():
    p = th.params_for("biomass-other")
    assert th.ice_pct(1500, p) > th.ice_pct(1000, p)
    for T in range(800, 2001, 100):
        assert 0 < th.ice_pct(T, p) < 100


def test_higher_surface_area_precursor_has_lower_ice():
    biomass = th.params_for("biomass-other")   # high SSA
    sugar = th.params_for("sugar")             # lower SSA
    assert th.bet_ssa(1000, biomass) > th.bet_ssa(1000, sugar)
    assert th.ice_pct(1000, biomass) < th.ice_pct(1000, sugar)


def test_sanity_harness_structure_and_pass():
    syn = pd.DataFrame(generate(n=200, seed=11))
    checks = sanity_checks(syn, pd.DataFrame())
    assert set(checks.columns) >= {"check", "kind", "expected", "synthetic", "pass", "real"}
    assert checks["pass"].all()
    assert (checks["kind"] == "peak").sum() == 2     # capacity + plateau peaks
    assert (checks["kind"] == "sign").sum() == 3     # d002, SSA, ICE monotonic
