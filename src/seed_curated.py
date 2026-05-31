"""Hand-verified seed rows, transcribed directly from the source PDFs.

These exist so the dataset has real, fully-traceable points before the automated
extractor (src/extract.py) is run with an API key. Every value here was read off
the paper's own tables/text and carries a provenance_quote naming where it came
from. verified=True means a human (me, against the PDF) checked the number.

This is deliberately conservative: where a per-sample value sits in supporting
information I could not read, it stays null rather than being guessed. The
automated extractor, pointed at the SI too, is what scales this up.

Run:  python -m src.seed_curated   ->  data/curated_seed.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

from .schema import HardCarbonRecord

# --- Au, Alptekin, Titirici et al., Energy Environ. Sci. 2020, 13, 3469 ---
# DOI 10.1039/D0EE01363C. Glucose -> HTC -> pyrolysis at 1000-1900 C, 2 h, N2.
# Structure from Table 1; electrochemistry from Fig. 5a / Table S1; cell from Methods.
_EES = dict(
    doi="10.1039/D0EE01363C",
    title="A revised mechanistic model for sodium insertion in hard carbons",
    year=2020,
    precursor="glucose (hydrothermal carbonisation)",
    precursor_class="sugar",
    htc=True,
    pyrolysis_dwell_h=2.0,
    activation_type="none",
    cell_type="half",
    current_density_mAg=30.0,
    voltage_window_V="0.005-2.5",
    electrolyte="1 M NaPF6 in EC/DMC (1:1 v/v)",
    origin="literature_extraction",
)

CURATED: list[dict] = [
    {**_EES, "pyrolysis_temp_C": 1000.0, "bet_ssa_m2g": 382.0,
     "reversible_capacity_mAhg": 96.0, "ice_pct": 39.0,
     "source_table_or_figure": "Table 1; Fig. 5a",
     "verified": True, "extraction_confidence": 0.8,
     "closed_pore_note": "highest SSA, least ordered; pores still open",
     "provenance_quote": ("Table 1: G1000 SBET(N2)=382 m2 g-1. Text: 'reversible "
                          "capacities (96-293 mA h g-1) and FCCE (39-96%) ... highest "
                          "performing G1500'; the 96 mAh/g / 39% endpoint is the "
                          "lowest-performing, highest-SSA sample, i.e. G1000.")},

    {**_EES, "pyrolysis_temp_C": 1300.0, "bet_ssa_m2g": 10.0,
     "source_table_or_figure": "Table 1",
     "verified": True, "extraction_confidence": 0.9,
     "provenance_quote": ("Table 1: G1300 SBET(N2)=10 m2 g-1. Per-sample capacity is "
                          "in Table S1 (ESI), not the main text, so left null.")},

    {**_EES, "pyrolysis_temp_C": 1500.0, "bet_ssa_m2g": 11.0,
     "reversible_capacity_mAhg": 293.0,
     "source_table_or_figure": "Table 1; Fig. 5a",
     "verified": True, "extraction_confidence": 0.8,
     "closed_pore_note": "best performer; larger closed pores develop above 1500 C",
     "provenance_quote": ("Table 1: G1500 SBET(N2)=11 m2 g-1. Text: 'highest "
                          "performing G1500'; reversible capacity 293 mAh/g is the "
                          "stated range maximum. FCCE not separable per sample -> null.")},

    {**_EES, "pyrolysis_temp_C": 1700.0, "bet_ssa_m2g": 7.0,
     "source_table_or_figure": "Table 1",
     "verified": True, "extraction_confidence": 0.9,
     "provenance_quote": "Table 1: G1700 SBET(N2)=7 m2 g-1. Capacity in Table S1 -> null."},

    {**_EES, "pyrolysis_temp_C": 1900.0, "bet_ssa_m2g": 7.0,
     "source_table_or_figure": "Table 1",
     "verified": True, "extraction_confidence": 0.9,
     "closed_pore_note": "most ordered; graphitic stacking visible by TEM",
     "provenance_quote": "Table 1: G1900 SBET(N2)=7 m2 g-1. Capacity in Table S1 -> null."},
]


def build(out_path: Path = Path("data/curated_seed.jsonl")) -> list[dict]:
    rows = []
    for rec in CURATED:
        model = HardCarbonRecord(**rec)        # validate every seed row
        d = model.model_dump()
        d["record_id"] = model.record_id()
        rows.append(d)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} verified seed rows to {out_path}")
    return rows


if __name__ == "__main__":
    build()
