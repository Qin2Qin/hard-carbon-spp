"""Generate a SYNTHETIC dataset from the mechanistic model in src/theory.py.

This data is not real. Every row is labelled origin="synthetic_demo",
verified=False, and carries the sentinel DOI 10.0000/synthetic. No real paper's
numbers are invented. The file lives in synthetic_dataset.csv, separate from the
real dataset.csv, and the analysis always reports the two apart.

Why it exists: the real extracted dataset is small, so it cannot exercise an EDA +
model + SHAP pipeline or a sanity-check harness on its own. This generator draws a
precursor and a pyrolysis temperature, evaluates the two-reservoir model in
src/theory.py (sloping capacity from defects, plateau from closed pores, ICE from
SEI loss), then adds sample-to-sample parameter spread, measurement noise, and a
rate confounder. The known structure-process-property relationships therefore
emerge from the physics rather than being drawn by hand.

Recovering those relationships in the analysis confirms the analysis code works.
It is not evidence about real carbons; that lives in dataset.csv.

Run:  python -m src.make_synthetic --n 120 --out data/synthetic_dataset.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from . import theory as th
from .schema import HardCarbonRecord

SENTINEL_DOI = "10.0000/synthetic"

# Precursor classes weighted toward biomass, matching the project's focus.
PRECURSORS = {
    "biomass-other": (0.38, ["coconut shell", "peanut shell", "rice husk", "sawdust",
                             "apple pomace", "banana peel", "sugarcane bagasse"]),
    "cellulose": (0.20, ["microcrystalline cellulose", "cotton cellulose"]),
    "sugar": (0.16, ["glucose", "sucrose", "starch"]),
    "lignin": (0.16, ["kraft lignin", "alkali lignin"]),
    "non-biomass": (0.10, ["phenolic resin", "PAN", "pitch"]),
}


def _clamp(x, lo, hi):
    return float(min(hi, max(lo, x)))


def _sample_params(rng, pclass: str) -> th.HCParams:
    """A model parameter set for one sample: the precursor baseline plus spread."""
    return th.params_for(
        pclass,
        ssa0=th.PRECURSOR_ADJUST.get(pclass, {}).get("ssa0", 600.0) * rng.uniform(0.7, 1.4),
        plateau_max=th.PRECURSOR_ADJUST.get(pclass, {}).get("plateau_max", 255.0) * rng.uniform(0.85, 1.15),
        slope0=200.0 * rng.uniform(0.85, 1.15),
        d0=th.PRECURSOR_ADJUST.get(pclass, {}).get("d0", 0.430) + rng.normal(0, 0.004),
        t_pore_rise=1150.0 + rng.normal(0, 45),
        t_pore_fall=1750.0 + rng.normal(0, 45),
    )


def generate(n: int = 120, seed: int = 7) -> list[dict]:
    rng = np.random.default_rng(seed)
    classes = list(PRECURSORS)
    weights = np.array([PRECURSORS[c][0] for c in classes])
    weights = weights / weights.sum()

    rows = []
    for i in range(n):
        pclass = rng.choice(classes, p=weights)
        precursor = rng.choice(PRECURSORS[pclass][1])
        p = _sample_params(rng, pclass)

        T = float(np.round(rng.uniform(950, 1950) / 50) * 50)  # pyrolysis temp, 50 C grid

        # --- evaluate the model, then add measurement noise ---
        d002 = _clamp(th.d002_nm(T, p) + rng.normal(0, 0.003), 0.345, 0.412)
        ssa = _clamp(th.bet_ssa(T, p) * rng.lognormal(0, 0.18), 3, 1800)
        id_ig = _clamp(1.15 - (T - 1000) * (0.22 / 900) + rng.normal(0, 0.05), 0.6, 1.4)

        crev_true = th.reversible_capacity(T, p)
        plateau_true = th.plateau_capacity(T, p)

        # --- a real confounder: higher current density measures lower capacity ---
        current = float(rng.choice([20, 25, 30, 50, 100, 200], p=[.18, .14, .32, .20, .10, .06]))
        rate = 1 - 0.06 * np.log2(max(current, 30) / 30)
        crev = _clamp(crev_true * rate + rng.normal(0, 11), 90, 420)
        plateau = _clamp(plateau_true * rate + rng.normal(0, 8), 0, crev)

        ice = _clamp(th.ice_pct(T, p) + rng.normal(0, 2.2), 30, 95)
        cell = "half" if rng.random() < 0.85 else "full"
        activated = rng.random() < 0.10
        if activated:
            ssa = _clamp(ssa * rng.uniform(3, 7), 3, 1800)   # KOH/steam keep SSA high
            ice = _clamp(92 - 12 * np.log10(ssa + 1) + rng.normal(0, 3), 30, 95)

        rec = dict(
            doi=SENTINEL_DOI,
            title="SYNTHETIC sample (mechanistic model, not a real paper)",
            year=2024,
            source_table_or_figure="synthetic",
            verified=False,
            extraction_confidence=1.0,
            origin="synthetic_demo",
            provenance_quote=None,
            precursor=precursor,
            precursor_class=pclass,
            htc=bool(pclass in ("sugar", "cellulose") and rng.random() < 0.6),
            pyrolysis_temp_C=T,
            pyrolysis_dwell_h=float(rng.choice([1, 2, 3])),
            activation_type=("chemical" if activated else "none"),
            activation_agent=("KOH" if activated else None),
            d002_nm=round(d002, 4),
            id_ig=round(id_ig, 3),
            bet_ssa_m2g=round(ssa, 1),
            cell_type=cell,
            current_density_mAg=current,
            voltage_window_V="0.005-2.5",
            reversible_capacity_mAhg=round(crev, 1),
            ice_pct=round(ice, 1),
            plateau_capacity_mAhg=round(plateau, 1),
        )
        model = HardCarbonRecord(**rec)        # every synthetic row is schema-valid
        d = model.model_dump()
        d["record_id"] = model.record_id() + f"-{i}"
        rows.append(d)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=Path("data/synthetic_dataset.csv"))
    args = ap.parse_args()
    rows = generate(args.n, args.seed)
    df = pd.DataFrame(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df)} synthetic rows (mechanistic model) to {args.out}")
    print(f"  pyrolysis_temp_C: {df.pyrolysis_temp_C.min():.0f}-{df.pyrolysis_temp_C.max():.0f} C")
    print(f"  reversible_capacity_mAhg: {df.reversible_capacity_mAhg.min():.0f}-"
          f"{df.reversible_capacity_mAhg.max():.0f} mAh/g")
    print(f"  ice_pct: {df.ice_pct.min():.0f}-{df.ice_pct.max():.0f} %")


if __name__ == "__main__":
    main()
