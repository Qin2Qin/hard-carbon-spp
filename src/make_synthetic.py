"""Generate a SYNTHETIC demonstration dataset from documented literature priors.

This data is not real. Every row is labelled origin="synthetic_demo",
verified=False, and carries the sentinel DOI 10.0000/synthetic. No real paper's
numbers are invented here. The file lives in synthetic_dataset.csv, separate from
the real extracted dataset.csv, and the analysis always reports the two apart.

Why it exists: the real extracted dataset is small while the bibliography is
being built, so it cannot exercise an EDA + model + SHAP pipeline or a
sanity-check harness. This generator injects the known structure-process-property
relationships, with realistic noise and cross-study confounders, so the analysis
can be developed and so we can confirm it RECOVERS the relationships that were
put in. Recovering an injected prior validates the analysis code; it is not
evidence about real hard carbons. The real evidence is dataset.csv, and it grows
as the extractor runs over more papers.

Encoded relationships (with the sources that motivate them):
- d002 falls with pyrolysis temperature (ordering increases).            [Au 2020; reviews]
- BET SSA collapses above ~1000 C as surface defects anneal out.         [Au 2020, Table 1]
- Reversible capacity rises then declines, peaking ~1400-1600 C, as
  closed Na-storage sites first form then over-order shut.               [D4SC00734D Fig 5c]
- Plateau fraction grows with temperature as closed pores develop.       [revised model; reviews]
- ICE rises as BET SSA falls (less SEI loss).                            [ICE reviews]
- Higher current density measures lower capacity (a real confounder).    [rate behaviour]

Run:  python -m src.make_synthetic --n 120 --out data/synthetic_dataset.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .schema import HardCarbonRecord

SENTINEL_DOI = "10.0000/synthetic"

# precursor classes weighted toward biomass, matching the project's focus
PRECURSORS = {
    "biomass-other": (0.38, ["coconut shell", "peanut shell", "rice husk", "sawdust",
                             "apple pomace", "banana peel", "sugarcane bagasse"]),
    "cellulose": (0.20, ["microcrystalline cellulose", "cotton cellulose"]),
    "sugar": (0.16, ["glucose", "sucrose", "starch"]),
    "lignin": (0.16, ["kraft lignin", "alkali lignin"]),
    "non-biomass": (0.10, ["phenolic resin", "PAN", "pitch"]),
}
# small capacity offsets per class (model sugars/cellulose tend a little higher)
CLASS_CMAX = {"sugar": 335, "cellulose": 330, "lignin": 300,
              "biomass-other": 315, "non-biomass": 305}


def _clamp(x, lo, hi):
    return float(min(hi, max(lo, x)))


def generate(n: int = 120, seed: int = 7) -> list[dict]:
    rng = np.random.default_rng(seed)
    classes = list(PRECURSORS)
    weights = np.array([PRECURSORS[c][0] for c in classes])
    weights = weights / weights.sum()

    rows = []
    for i in range(n):
        pclass = rng.choice(classes, p=weights)
        precursor = rng.choice(PRECURSORS[pclass][1])

        T = float(np.round(rng.uniform(900, 1900) / 50) * 50)  # pyrolysis temp, 50 C grid

        # --- structure ---
        d002 = _clamp(0.400 - (T - 1000) * (0.045 / 900) + rng.normal(0, 0.004), 0.352, 0.412)
        ssa0 = rng.uniform(150, 450)            # SSA at 1000 C before annealing
        decay = rng.uniform(80, 160)
        activated = rng.random() < 0.12
        ssa = ssa0 * np.exp(-(T - 1000) / decay)
        if activated:
            ssa *= rng.uniform(3, 8)            # KOH/steam keep SSA high
        ssa = _clamp(ssa + rng.normal(0, 3), 3, 1800)

        id_ig = _clamp(1.15 - (T - 1000) * (0.25 / 900) + rng.normal(0, 0.05), 0.6, 1.4)

        # --- testing conditions (confounders) ---
        current = float(rng.choice([20, 25, 30, 50, 100, 200], p=[.18, .14, .32, .20, .10, .06]))
        cell = "half" if rng.random() < 0.85 else "full"

        # --- performance ---
        tpeak = rng.normal(1450, 70)
        cmax = CLASS_CMAX[pclass] + rng.normal(0, 12)
        crev = cmax - 7.4e-4 * (T - tpeak) ** 2 + rng.normal(0, 14)
        crev *= (1 - 0.06 * np.log2(max(current, 30) / 30))   # rate penalty
        crev = _clamp(crev, 110, 380)

        pfrac = 0.15 + 0.50 / (1 + np.exp(-(T - 1400) / 120))
        plateau = _clamp(crev * pfrac + rng.normal(0, 8), 0, crev)

        ice = _clamp(92 - 12 * np.log10(ssa + 1) + rng.normal(0, 3), 32, 93)

        rec = dict(
            doi=SENTINEL_DOI,
            title="SYNTHETIC sample (literature-prior demo, not a real paper)",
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
        d["record_id"] = model.record_id() + f"-{i}"  # keep all demo rows distinct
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
    print(f"Wrote {len(df)} synthetic rows to {args.out}")
    print(f"  pyrolysis_temp_C: {df.pyrolysis_temp_C.min():.0f}-{df.pyrolysis_temp_C.max():.0f} C")
    print(f"  reversible_capacity_mAhg: {df.reversible_capacity_mAhg.min():.0f}-"
          f"{df.reversible_capacity_mAhg.max():.0f} mAh/g")
    print(f"  ice_pct: {df.ice_pct.min():.0f}-{df.ice_pct.max():.0f} %")


if __name__ == "__main__":
    main()
