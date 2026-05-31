"""A mechanistic model of sodium storage in hard carbon.

DISCLAIMER. This is a parameterised mechanistic model, not a fit to data. The
functional forms come from the accepted two-reservoir picture of Na storage; the
parameters are chosen so the outputs land in the ranges reported in the literature.
The model generates plausible synthetic samples to exercise the analysis pipeline.
Its numbers are not measurements and it is not predictive.

The picture (Stevens & Dahn, J. Electrochem. Soc. 147, 1271, 2000; Au, Alptekin,
Titirici et al., Energy Environ. Sci. 13, 3469, 2020, 10.1039/D0EE01363C):

    reversible capacity = sloping capacity + plateau capacity

- Sloping capacity. Na adsorbs at defects, edges and heteroatom sites and inserts
  into disordered, widely-spaced layers. These sites anneal out as pyrolysis
  temperature T rises, so the sloping capacity falls with T.
- Plateau capacity. Na fills closed nanopores at low voltage. Closed pores form as
  the structure orders (above ~1100 C), the plateau peaks near 1400-1600 C, then it
  falls as graphitisation closes the pores again.

Structure tracks T:

- Interlayer spacing d002 contracts with T toward the NON-GRAPHITISING limit, near
  0.36 nm. Hard carbon is non-graphitising (Franklin, Proc. R. Soc. A 209, 196,
  1951): even at 2000 C its d002 stays well above graphite's 0.3354 nm. The model
  asymptote is `d_inf`, not D_GRAPHITE, for exactly this reason.
- BET surface area collapses as surface defects anneal, from hundreds of m2/g for a
  low-temperature char to single digits above ~1300 C. The decay is steep, so it is
  capped at a physical ceiling to stay sane below the reference temperature.

First-cycle loss. The SEI consumes Na in proportion to accessible surface area, with
an extra penalty from residual oxygen. ICE = C_rev / (C_rev + Q_irr), so ICE rises
as surface area and oxygen fall with temperature.

Every function takes temperature in degrees C and a HCParams object. The parameters
carry the precursor-to-precursor differences (a biomass char starts with more surface
area and oxygen; a lignin carbon holds a wider interlayer spacing).

Literature anchors the defaults are tuned to reproduce (order of magnitude):
    1000 C:  d002 ~0.40 nm, SSA hundreds of m2/g, ICE ~50-65%, C_rev ~150-250 mAh/g
    1300 C:  d002 ~0.39 nm, SSA tens, ICE ~75-85%, capacity climbing
    1500 C:  d002 ~0.38 nm, SSA <15, ICE ~85-92%, capacity near its peak
    2000 C:  d002 ~0.37 nm, SSA single digits, capacity falling (pores closing)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

D_GRAPHITE = 0.3354   # nm, graphite (002) spacing. Reference only: a hard carbon
                      # never reaches it. The model asymptote is HCParams.d_inf.
T_REF = 700.0         # C, low-temperature reference (post-HTC, pre-graphitisation)
SSA_REF = 900.0       # C, reference temperature for the surface-area scale ssa0


@dataclass
class HCParams:
    # structure
    d0: float = 0.430          # nm, interlayer spacing extrapolated to T_REF (0.40-0.44)
    d_inf: float = 0.360       # nm, non-graphitising high-T limit (Franklin 1951; ~0.36)
    tau_d: float = 700.0       # C, decay constant for d002 contraction
    ssa0: float = 600.0        # m2/g, surface-area scale at SSA_REF (900 C)
    ssa_floor: float = 5.0     # m2/g, residual surface area at high T
    ssa_cap: float = 2000.0    # m2/g, physical ceiling (keeps the steep decay sane low-T)
    tau_ssa: float = 110.0     # C, decay constant for surface-area collapse
    # sloping reservoir (defects/edges)
    slope0: float = 200.0      # mAh/g, sloping capacity scale at T_REF
    tau_slope: float = 550.0   # C, defect anneal constant
    # plateau reservoir (closed pores)
    plateau_max: float = 255.0   # mAh/g, maximum plateau capacity (~150-280 in the lit.)
    t_pore_rise: float = 1150.0  # C, where closed pores start forming
    w_pore_rise: float = 120.0   # C, width of the pore-formation onset
    t_pore_fall: float = 1750.0  # C, where graphitisation closes pores
    w_pore_fall: float = 180.0   # C, width of the pore-closing fall
    # first-cycle loss
    q_base: float = 14.0       # mAh/g, baseline irreversible loss (formation, electrolyte)
    k_sei: float = 0.42        # mAh/g per m2/g, SEI loss per unit surface area
    o0: float = 16.0           # at%, oxygen extrapolated to T_REF (10-20)
    tau_o: float = 520.0       # C, oxygen removal constant
    k_o: float = 3.0           # mAh/g per at% oxygen


def d002_nm(T: float, p: HCParams) -> float:
    """Interlayer spacing, contracting toward the non-graphitising limit d_inf.

    Hard carbon does not graphitise, so the asymptote is d_inf (~0.36 nm), not
    graphite's 0.3354 nm. d002(T_REF) = d0 and d002 -> d_inf as T -> infinity.
    """
    return p.d_inf + (p.d0 - p.d_inf) * math.exp(-(T - T_REF) / p.tau_d)


def bet_ssa(T: float, p: HCParams) -> float:
    """BET surface area, collapsing as surface defects anneal out.

    Pure exponential decay from ssa0 at SSA_REF, plus a residual floor. The decay is
    steep (tau ~110 C), so below SSA_REF it is capped at ssa_cap to avoid the
    unphysical blow-up of an unbounded exponential.
    """
    ssa = p.ssa_floor + p.ssa0 * math.exp(-(T - SSA_REF) / p.tau_ssa)
    return min(ssa, p.ssa_cap)


def oxygen_atpc(T: float, p: HCParams) -> float:
    """Residual oxygen content (at%), removed with temperature."""
    return p.o0 * math.exp(-(T - T_REF) / p.tau_o)


def sloping_capacity(T: float, p: HCParams) -> float:
    """Capacity from defect/edge adsorption and disordered intercalation.

    Falls monotonically with T as the defect and heteroatom sites anneal out.
    """
    return p.slope0 * math.exp(-(T - T_REF) / p.tau_slope)


def plateau_capacity(T: float, p: HCParams) -> float:
    """Capacity from closed-pore filling: a rise (pore formation) times a fall
    (graphitisation closing the pores). Zero at low T, a single peak, then falls."""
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
