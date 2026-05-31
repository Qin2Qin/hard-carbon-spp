"""A mechanistic toy model of sodium storage in hard carbon.

DISCLAIMER. This is a parameterised mechanistic model, not a fit to data. The
functional forms come from the accepted two-reservoir picture of Na storage; the
parameters are chosen so the outputs land in the ranges reported in the
literature. The model generates plausible synthetic samples to exercise the
analysis pipeline. Its numbers are not measurements and it is not predictive.

The picture (Stevens & Dahn, J. Electrochem. Soc. 2000; Au, Alptekin, Titirici
et al., Energy Environ. Sci. 2020, 10.1039/D0EE01363C):

    reversible capacity = sloping capacity + plateau capacity

- Sloping capacity. Na adsorbs at defects, edges and heteroatom sites and inserts
  into disordered, widely-spaced layers. These sites anneal out as pyrolysis
  temperature T rises, so the sloping capacity falls with T.
- Plateau capacity. Na fills closed nanopores at low voltage. Closed pores form as
  the structure orders (above ~1100 C), peak near 1500-1600 C, then shrink as
  graphitisation closes them, so the plateau capacity rises then falls.

Structure tracks T: interlayer spacing d002 contracts toward graphite (0.3354 nm),
and BET surface area collapses as surface defects anneal.

First-cycle loss. The SEI consumes Na in proportion to accessible surface area,
with an extra penalty from residual oxygen. ICE = C_rev / (C_rev + Q_irr), so ICE
rises as surface area (and oxygen) fall with temperature.

Every function takes temperature in degrees C and a HCParams object. The parameters
carry the precursor-to-precursor differences (a biomass char starts with more
surface area and oxygen; a lignin carbon holds a wider interlayer spacing).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

D_GRAPHITE = 0.3354   # nm, graphite (002) spacing, the high-temperature limit
T_REF = 700.0         # C, low-temperature reference (post-HTC, pre-graphitisation)


@dataclass
class HCParams:
    # structure
    d0: float = 0.430          # nm, interlayer spacing extrapolated to T_REF
    tau_d: float = 700.0       # C, decay constant for d002 contraction
    ssa0: float = 600.0        # m2/g, surface area scale at 900 C
    ssa_floor: float = 5.0     # m2/g, residual surface area at high T
    tau_ssa: float = 110.0     # C, decay constant for surface-area collapse
    # sloping reservoir (defects/edges)
    slope0: float = 200.0      # mAh/g, sloping capacity scale at T_REF
    tau_slope: float = 550.0   # C, defect anneal constant
    # plateau reservoir (closed pores)
    plateau_max: float = 255.0  # mAh/g, maximum plateau capacity
    t_pore_rise: float = 1150.0  # C, where closed pores start forming
    w_pore_rise: float = 120.0
    t_pore_fall: float = 1750.0  # C, where graphitisation closes pores
    w_pore_fall: float = 180.0
    # first-cycle loss
    q_base: float = 14.0       # mAh/g, baseline irreversible loss
    k_sei: float = 0.42        # mAh/g per m2/g, SEI loss per surface area
    o0: float = 16.0           # at%, oxygen extrapolated to T_REF
    tau_o: float = 520.0       # C, oxygen removal constant
    k_o: float = 3.0           # mAh/g per at% oxygen


def _exp_decay(T: float, scale: float, ref: float, tau: float, floor: float = 0.0) -> float:
    return floor + scale * math.exp(-(T - ref) / tau)


def d002_nm(T: float, p: HCParams) -> float:
    """Interlayer spacing, contracting toward graphite with temperature."""
    return D_GRAPHITE + (p.d0 - D_GRAPHITE) * math.exp(-(T - T_REF) / p.tau_d)


def bet_ssa(T: float, p: HCParams) -> float:
    """BET surface area, collapsing as surface defects anneal out."""
    return _exp_decay(T, p.ssa0, 900.0, p.tau_ssa, floor=p.ssa_floor)


def oxygen_atpc(T: float, p: HCParams) -> float:
    """Residual oxygen content (at%), removed with temperature."""
    return _exp_decay(T, p.o0, T_REF, p.tau_o)


def sloping_capacity(T: float, p: HCParams) -> float:
    """Capacity from defect/edge adsorption and disordered intercalation."""
    return p.slope0 * math.exp(-(T - T_REF) / p.tau_slope)


def plateau_capacity(T: float, p: HCParams) -> float:
    """Capacity from closed-pore filling: a rise (pore formation) times a fall
    (graphitisation closing the pores)."""
    rise = 1.0 / (1.0 + math.exp(-(T - p.t_pore_rise) / p.w_pore_rise))
    fall = 1.0 / (1.0 + math.exp((T - p.t_pore_fall) / p.w_pore_fall))
    return p.plateau_max * rise * fall


def reversible_capacity(T: float, p: HCParams) -> float:
    return sloping_capacity(T, p) + plateau_capacity(T, p)


def irreversible_loss(T: float, p: HCParams) -> float:
    """First-cycle loss: baseline + SEI (proportional to surface area) + oxygen."""
    return p.q_base + p.k_sei * bet_ssa(T, p) + p.k_o * oxygen_atpc(T, p)


def ice_pct(T: float, p: HCParams) -> float:
    """Initial coulombic efficiency from the reversible / total balance."""
    c = reversible_capacity(T, p)
    q = irreversible_loss(T, p)
    return 100.0 * c / (c + q)


# Precursor-class adjustments applied on top of the defaults. Biomass chars keep
# more surface area and oxygen; lignin holds a wider spacing and forms pores well;
# model sugars are the cleanest baseline.
PRECURSOR_ADJUST = {
    "sugar":         dict(ssa0=420.0, o0=14.0, plateau_max=260.0),
    "cellulose":     dict(ssa0=520.0, o0=15.0, plateau_max=250.0, d0=0.435),
    "lignin":        dict(ssa0=480.0, o0=15.0, plateau_max=240.0, d0=0.445),
    "biomass-other": dict(ssa0=650.0, o0=17.0, plateau_max=255.0),
    "non-biomass":   dict(ssa0=300.0, o0=10.0, plateau_max=250.0),
}


def params_for(precursor_class: str, **overrides) -> HCParams:
    base = dict(PRECURSOR_ADJUST.get(precursor_class, {}))
    base.update(overrides)
    return HCParams(**base)
