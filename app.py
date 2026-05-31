"""Streamlit viewer for the hard-carbon dataset.

Browse and filter the real and synthetic rows, see the structure-process-property
trends interactively, and ask "for a target capacity, which synthesis regimes
reach it" against the data.

Run:  streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path("data")

st.set_page_config(page_title="hard-carbon-spp", layout="wide")


@st.cache_data
def load():
    real = pd.read_csv(DATA / "dataset.csv") if (DATA / "dataset.csv").exists() else pd.DataFrame()
    syn = pd.read_csv(DATA / "synthetic_dataset.csv")
    if len(real):
        real = real.assign(origin="real (verified)")
    syn = syn.assign(origin="synthetic (demo)")
    return real, syn


real, syn = load()
both = pd.concat([real, syn], ignore_index=True)

st.title("Biomass-derived sodium-ion hard carbon")
st.caption("Structure-process-property dataset. Real rows are verified literature "
           "extractions; synthetic rows are labelled literature-prior demo data. "
           "They are never mixed in any headline claim.")

# --- sidebar filters ---
st.sidebar.header("Filters")
sources = st.sidebar.multiselect("Data source", sorted(both.origin.unique()),
                                 default=sorted(both.origin.unique()))
classes = st.sidebar.multiselect("Precursor class", sorted(both.precursor_class.dropna().unique()),
                                 default=sorted(both.precursor_class.dropna().unique()))
tmin, tmax = int(both.pyrolysis_temp_C.min()), int(both.pyrolysis_temp_C.max())
trange = st.sidebar.slider("Pyrolysis temperature (C)", tmin, tmax, (tmin, tmax))
half_only = st.sidebar.checkbox("Half cells only", value=False)

df = both[both.origin.isin(sources) & both.precursor_class.isin(classes)
          & both.pyrolysis_temp_C.between(*trange)]
if half_only:
    df = df[df.cell_type == "half"]

# --- summary ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("rows shown", len(df))
c2.metric("verified real", int((df.origin == "real (verified)").sum()))
c3.metric("median reversible (mAh/g)", f"{df.reversible_capacity_mAhg.median():.0f}"
          if df.reversible_capacity_mAhg.notna().any() else "n/a")
c4.metric("median ICE (%)", f"{df.ice_pct.median():.0f}"
          if df.ice_pct.notna().any() else "n/a")

# --- trends ---
st.subheader("Structure-process-property trends")
p1, p2 = st.columns(2)
with p1:
    st.markdown("**Reversible capacity vs pyrolysis temperature**")
    st.scatter_chart(df, x="pyrolysis_temp_C", y="reversible_capacity_mAhg", color="origin")
with p2:
    st.markdown("**ICE vs BET surface area**")
    st.scatter_chart(df, x="bet_ssa_m2g", y="ice_pct", color="origin")

# --- target-capacity lookup ---
st.subheader("For a target capacity, which synthesis regimes reach it?")
target = st.slider("Target reversible capacity (mAh/g)", 150, 360, 300, step=10)
window = st.slider("Tolerance (+/- mAh/g)", 5, 40, 15)
hit = df[df.reversible_capacity_mAhg.between(target - window, target + window)]
if len(hit):
    st.write(f"{len(hit)} samples within {window} mAh/g of {target}:")
    lc1, lc2, lc3 = st.columns(3)
    lc1.metric("pyrolysis temp (C), median", f"{hit.pyrolysis_temp_C.median():.0f}")
    lc2.metric("d002 (nm), median", f"{hit.d002_nm.median():.3f}"
               if hit.d002_nm.notna().any() else "n/a")
    lc3.metric("BET SSA (m2/g), median", f"{hit.bet_ssa_m2g.median():.0f}"
               if hit.bet_ssa_m2g.notna().any() else "n/a")
    st.bar_chart(hit.precursor_class.value_counts())
else:
    st.info("No samples in that band. Widen the tolerance or the filters.")

# --- table ---
st.subheader("Rows")
show = ["origin", "precursor", "precursor_class", "pyrolysis_temp_C", "d002_nm",
        "bet_ssa_m2g", "cell_type", "current_density_mAg", "reversible_capacity_mAhg",
        "ice_pct", "plateau_capacity_mAhg", "doi"]
st.dataframe(df[[c for c in show if c in df.columns]], use_container_width=True, height=360)
st.caption("Real rows trace to a DOI + table/figure. Synthetic rows carry the "
           "sentinel DOI 10.0000/synthetic.")
