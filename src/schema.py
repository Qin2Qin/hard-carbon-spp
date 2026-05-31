"""Data schema for one reported hard-carbon sample/cell.

This is the contract the whole pipeline is built around. Two tiers of checking:

1. This pydantic model rejects *impossible* values (typos, unit slips, a number
   that cannot be physical). Every row that enters the dataset must validate here.
2. `validate.py` applies softer "is this in the expected range" flags and
   confounder/missingness checks, and routes suspect rows to human review.

Rule from the brief, enforced everywhere: if a value was not reported in the
paper, it is `None`. Nothing is inferred or back-filled.
"""

from __future__ import annotations

import hashlib
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class PrecursorClass(str, Enum):
    sugar = "sugar"                  # glucose, sucrose, starch-derived model carbons
    cellulose = "cellulose"
    lignin = "lignin"
    biomass_other = "biomass-other"  # whole biomass: shells, husks, wood, fibres
    non_biomass = "non-biomass"      # phenolic resin, PAN, etc. (reference points)


class ActivationType(str, Enum):
    none = "none"
    physical = "physical"            # CO2, steam
    chemical = "chemical"            # KOH, ZnCl2, H3PO4


class CellType(str, Enum):
    half = "half"                    # vs Na metal
    full = "full"                    # vs a cathode


class Origin(str, Enum):
    """How a row was produced. Keeps real extractions and demo data separable."""
    literature_extraction = "literature_extraction"
    synthetic_demo = "synthetic_demo"


# Hard bounds: outside these a value is almost certainly a typo or unit error,
# so the row is rejected rather than flagged. The *expected* (narrower) ranges
# used for human review live in validate.py.
HARD_BOUNDS = {
    "year": (1990, 2026),
    "htc_temp_C": (80.0, 400.0),
    "htc_time_h": (0.0, 200.0),
    "pyrolysis_temp_C": (200.0, 3500.0),
    "pyrolysis_dwell_h": (0.0, 100.0),
    "heating_rate_C_min": (0.0, 100.0),
    "d002_nm": (0.30, 0.50),
    "id_ig": (0.0, 5.0),
    "bet_ssa_m2g": (0.0, 3000.0),
    "current_density_mAg": (0.0, 20000.0),
    "reversible_capacity_mAhg": (0.0, 1000.0),
    "ice_pct": (0.0, 100.0),
    "plateau_capacity_mAhg": (0.0, 600.0),
    "extraction_confidence": (0.0, 1.0),
}


class HardCarbonRecord(BaseModel):
    """One reported sample tested in one cell configuration."""

    model_config = {"extra": "forbid", "use_enum_values": True}

    # --- Provenance (required on every row) ---
    doi: str = Field(..., description="DOI of the source paper")
    title: str
    year: int
    source_table_or_figure: str = Field(
        ..., description='Where in the paper the numbers came from, e.g. "Table 2" or "Fig 3a"'
    )
    verified: bool = Field(False, description="True only after a human eyeballed the numbers")
    extraction_confidence: float = Field(
        ..., description="0-1 self-reported confidence from the extractor"
    )
    origin: Origin = Origin.literature_extraction
    provenance_quote: Optional[str] = Field(
        None, description="Short text span from the paper that supports the row"
    )

    # --- Precursor & synthesis ---
    precursor: str = Field(..., description="Free-text precursor name as written in the paper")
    precursor_class: PrecursorClass
    htc: Optional[bool] = Field(None, description="Hydrothermal carbonisation step used?")
    htc_temp_C: Optional[float] = None
    htc_time_h: Optional[float] = None
    pyrolysis_temp_C: Optional[float] = Field(None, description="The master synthesis variable")
    pyrolysis_dwell_h: Optional[float] = None
    heating_rate_C_min: Optional[float] = None
    activation_type: ActivationType = ActivationType.none
    activation_agent: Optional[str] = None
    post_treatment: Optional[str] = None

    # --- Structure ---
    d002_nm: Optional[float] = Field(None, description="Interlayer spacing from XRD (002)")
    id_ig: Optional[float] = Field(None, description="Raman D/G intensity ratio")
    bet_ssa_m2g: Optional[float] = Field(None, description="BET specific surface area")
    closed_pore_note: Optional[str] = None

    # --- Testing conditions (the confounders that make capacities comparable) ---
    cell_type: Optional[CellType] = None
    current_density_mAg: Optional[float] = None
    voltage_window_V: Optional[str] = Field(None, description='e.g. "0.005-2.0"')
    electrolyte: Optional[str] = None

    # --- Performance ---
    reversible_capacity_mAhg: Optional[float] = None
    ice_pct: Optional[float] = None
    plateau_capacity_mAhg: Optional[float] = None
    rate_capability_note: Optional[str] = None
    cycling_note: Optional[str] = None

    # --- Numeric range checks (hard bounds only) ---
    @field_validator(
        "year", "htc_temp_C", "htc_time_h", "pyrolysis_temp_C", "pyrolysis_dwell_h",
        "heating_rate_C_min", "d002_nm", "id_ig", "bet_ssa_m2g", "current_density_mAg",
        "reversible_capacity_mAhg", "ice_pct", "plateau_capacity_mAhg",
        "extraction_confidence",
    )
    @classmethod
    def _within_hard_bounds(cls, v, info):
        if v is None:
            return v
        lo, hi = HARD_BOUNDS[info.field_name]
        if not (lo <= v <= hi):
            raise ValueError(
                f"{info.field_name}={v} is outside the physical bound [{lo}, {hi}] "
                f"-- likely a typo or unit error"
            )
        return v

    @field_validator("doi")
    @classmethod
    def _doi_looks_like_doi(cls, v):
        v = v.strip()
        if not v or "10." not in v:
            raise ValueError(f"doi={v!r} does not contain a DOI prefix like '10.'")
        return v

    @field_validator("provenance_quote", "post_treatment", "activation_agent",
                     "closed_pore_note", "electrolyte", "voltage_window_V",
                     "rate_capability_note", "cycling_note", "precursor", mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        # Extractors sometimes emit "" or "N/A" instead of null. Normalise to None,
        # except for `precursor` which is required (handled by the empty check below).
        if isinstance(v, str) and v.strip().lower() in {"", "n/a", "na", "none", "null", "not reported"}:
            return None
        return v

    @field_validator("precursor")
    @classmethod
    def _precursor_required(cls, v):
        if v is None or not str(v).strip():
            raise ValueError("precursor is required and cannot be blank")
        return v

    @model_validator(mode="after")
    def _structural_consistency(self):
        # An activation agent without a method, or vice versa, is a contradiction.
        if self.activation_type == ActivationType.none.value and self.activation_agent:
            raise ValueError(
                f"activation_type is 'none' but an agent ({self.activation_agent!r}) was given"
            )
        return self

    def record_id(self) -> str:
        """Deterministic id for dedup. Same paper + precursor + key conditions -> same id."""
        key = "|".join(
            str(x) for x in (
                self.doi.lower().strip(),
                (self.precursor or "").lower().strip(),
                self.pyrolysis_temp_C,
                self.current_density_mAg,
                self.cell_type,
            )
        )
        return hashlib.sha1(key.encode()).hexdigest()[:12]


# Field groups used by validation and analysis so the column lists live in one place.
PROVENANCE_FIELDS = [
    "doi", "title", "year", "source_table_or_figure", "verified",
    "extraction_confidence", "origin", "provenance_quote",
]
SYNTHESIS_FIELDS = [
    "precursor", "precursor_class", "htc", "htc_temp_C", "htc_time_h",
    "pyrolysis_temp_C", "pyrolysis_dwell_h", "heating_rate_C_min",
    "activation_type", "activation_agent", "post_treatment",
]
STRUCTURE_FIELDS = ["d002_nm", "id_ig", "bet_ssa_m2g", "closed_pore_note"]
TESTING_FIELDS = ["cell_type", "current_density_mAg", "voltage_window_V", "electrolyte"]
PERFORMANCE_FIELDS = [
    "reversible_capacity_mAhg", "ice_pct", "plateau_capacity_mAhg",
    "rate_capability_note", "cycling_note",
]

ALL_FIELDS = (
    PROVENANCE_FIELDS + SYNTHESIS_FIELDS + STRUCTURE_FIELDS
    + TESTING_FIELDS + PERFORMANCE_FIELDS
)

# Numeric columns the analysis treats as continuous descriptors / targets.
NUMERIC_DESCRIPTORS = [
    "pyrolysis_temp_C", "pyrolysis_dwell_h", "heating_rate_C_min",
    "htc_temp_C", "htc_time_h", "d002_nm", "id_ig", "bet_ssa_m2g",
    "current_density_mAg",
]
NUMERIC_TARGETS = ["reversible_capacity_mAhg", "ice_pct", "plateau_capacity_mAhg"]
