"""EDA, physics sanity checks, and an interpretable model with SHAP.

What this produces (in figures/):
  01_missingness.png          reported-value coverage, real vs synthetic
  02_correlation_heatmap.png  descriptor/target correlations
  03_capacity_vs_temperature  the headline: capacity volcano vs pyrolysis temp,
                              real EES points overlaid
  04_plateau_vs_structure     plateau capacity vs d002 and vs BET SSA
  05_ice_vs_ssa               ICE vs BET surface area, real point overlaid
  06_shap_capacity.png        what drives reversible capacity (SHAP ranking)
  07_shap_ice.png             what drives ICE (SHAP ranking)
  sanity_checks.csv           each known relationship, expected vs observed sign

The model and most figures run on the synthetic demo set, because the real
extracted set is still small. That is stated on every figure. The sanity-check
harness is the important part: if the pipeline could not reproduce the known
temperature/capacity and structure/plateau trends, the extraction or the schema
would be broken. Recovering them on synthetic validates the analysis code;
recovering them on real data (as n grows) is the actual science.

Run:  python -m src.analyze
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REAL_COLOR = "#d9a400"   # gold, for the real literature points
SYN_COLOR = "#3b6ea5"    # blue, for synthetic demo

# Minimal house style: no top/right spines, no legend frame, restrained sizes.
plt.rcParams.update({
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 11, "axes.labelsize": 9.5, "font.size": 9,
    "legend.frameon": False, "figure.dpi": 120, "savefig.dpi": 120,
})

DESCRIPTORS = ["pyrolysis_temp_C", "pyrolysis_dwell_h", "d002_nm", "id_ig",
               "bet_ssa_m2g", "current_density_mAg"]

# Two kinds of known relationship. MONOTONIC ones have a fixed sign across the whole
# temperature range; we check the sign of the correlation. PEAK ones rise then fall
# (capacity and plateau both volcano), so a linear sign is meaningless; we check that
# the binned-mean maximum lands in the expected temperature band.
MONOTONIC = [
    ("d002_nm", "pyrolysis_temp_C", -1, "d002 falls with temperature"),
    ("bet_ssa_m2g", "pyrolysis_temp_C", -1, "surface area falls with temperature"),
    ("ice_pct", "bet_ssa_m2g", -1, "ICE falls with surface area"),
]
PEAKS = [
    ("reversible_capacity_mAhg", (1150, 1650), "reversible capacity peaks mid-T"),
    ("plateau_capacity_mAhg", (1250, 1800), "plateau capacity peaks mid/high-T"),
]


def load_data(data_dir: Path):
    real = pd.read_csv(data_dir / "dataset.csv") if (data_dir / "dataset.csv").exists() else pd.DataFrame()
    syn = pd.read_csv(data_dir / "synthetic_dataset.csv")
    return real, syn


# --------------------------------------------------------------------------- #
# Sanity checks
# --------------------------------------------------------------------------- #
def _peak_band(df: pd.DataFrame, target: str, width: int = 150) -> float | None:
    """Centre of the temperature band with the highest mean target, or None."""
    if df.empty or target not in df.columns or "pyrolysis_temp_C" not in df.columns:
        return None
    sub = df[[target, "pyrolysis_temp_C"]].dropna()
    if len(sub) < 8:
        return None
    bins = np.arange(700, 2100, width)
    g = sub.groupby(pd.cut(sub.pyrolysis_temp_C, bins), observed=True)[target].mean()
    if g.empty or g.isna().all():
        return None
    top = g.idxmax()
    return (top.left + top.right) / 2


def sanity_checks(syn: pd.DataFrame, real: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for target, feature, sign, label in MONOTONIC:
        sub = syn[[target, feature]].dropna()
        r = sub[target].corr(sub[feature]) if len(sub) > 2 else np.nan
        rsub = real[[target, feature]].dropna() if len(real) else pd.DataFrame()
        r_real = rsub[target].corr(rsub[feature]) if len(rsub) > 2 else np.nan
        rows.append({
            "check": label, "kind": "sign", "expected": "+" if sign > 0 else "-",
            "synthetic": f"r={r:.2f}" if pd.notna(r) else "n/a",
            "pass": bool(pd.notna(r) and int(np.sign(r)) == sign),
            "real": f"r={r_real:.2f} (n={len(rsub)})" if pd.notna(r_real) else f"n={len(rsub)}",
        })
    for target, (lo, hi), label in PEAKS:
        band = _peak_band(syn, target)
        band_real = _peak_band(real, target)
        rows.append({
            "check": label, "kind": "peak", "expected": f"{lo}-{hi} C",
            "synthetic": f"peak ~{band:.0f} C" if band else "n/a",
            "pass": bool(band is not None and lo <= band <= hi),
            "real": f"peak ~{band_real:.0f} C" if band_real else "too few rows",
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #
def fig_missingness(real, syn, out):
    fields = ["pyrolysis_temp_C", "pyrolysis_dwell_h", "d002_nm", "id_ig",
              "bet_ssa_m2g", "current_density_mAg", "reversible_capacity_mAhg",
              "ice_pct", "plateau_capacity_mAhg"]
    frames = {"synthetic (n=%d)" % len(syn): syn}
    if len(real):
        frames["real (n=%d)" % len(real)] = real
    fig, ax = plt.subplots(figsize=(9, 4.5))
    width = 0.8 / len(frames)
    x = np.arange(len(fields))
    for i, (name, df) in enumerate(frames.items()):
        cov = [df[f].notna().mean() if f in df else 0 for f in fields]
        ax.bar(x + i * width, cov, width, label=name,
               color=SYN_COLOR if "syn" in name else REAL_COLOR)
    ax.set_xticks(x + width * (len(frames) - 1) / 2)
    ax.set_xticklabels(fields, rotation=40, ha="right", fontsize=8)
    ax.set_ylabel("fraction reported")
    ax.set_title("Reported-value coverage by field")
    ax.legend()
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def fig_corr_heatmap(syn, out):
    cols = DESCRIPTORS + ["reversible_capacity_mAhg", "ice_pct", "plateau_capacity_mAhg"]
    corr = syn[cols].corr()
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols))); ax.set_yticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(cols, fontsize=8)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center",
                    fontsize=7, color="black" if abs(corr.iloc[i, j]) < 0.6 else "white")
    ax.set_title("Descriptor correlations (synthetic)")
    fig.colorbar(im, fraction=0.046, pad=0.04)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def fig_capacity_vs_temperature(syn, real, out):
    fig, ax = plt.subplots(figsize=(7, 4.4))
    ax.scatter(syn.pyrolysis_temp_C, syn.reversible_capacity_mAhg, s=16,
               alpha=0.3, color=SYN_COLOR, label="synthetic")
    bins = np.arange(900, 2000, 150)
    syn["_b"] = pd.cut(syn.pyrolysis_temp_C, bins)
    m = syn.groupby("_b", observed=True).agg(
        t=("pyrolysis_temp_C", "mean"), c=("reversible_capacity_mAhg", "mean"))
    ax.plot(m.t, m.c, color="#16324f", lw=2, label="synthetic mean")
    if len(real):
        rr = real.dropna(subset=["reversible_capacity_mAhg"])
        ax.scatter(rr.pyrolysis_temp_C, rr.reversible_capacity_mAhg, s=110,
                   marker="*", color=REAL_COLOR, edgecolor="black", zorder=5,
                   label=f"real (n={len(rr)})")
    ax.set_xlabel("pyrolysis temperature (C)")
    ax.set_ylabel("reversible capacity (mAh/g)")
    ax.set_title("Reversible capacity vs pyrolysis temperature")
    ax.legend()
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def fig_plateau_vs_structure(syn, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    axes[0].scatter(syn.d002_nm, syn.plateau_capacity_mAhg, s=22, alpha=0.5, color=SYN_COLOR)
    axes[0].set_xlabel("d002 (nm)"); axes[0].set_ylabel("plateau capacity (mAh/g)")
    axes[0].set_title("Plateau vs interlayer spacing")
    axes[1].scatter(syn.bet_ssa_m2g, syn.plateau_capacity_mAhg, s=22, alpha=0.5, color=SYN_COLOR)
    axes[1].set_xlabel("BET SSA (m2/g)"); axes[1].set_ylabel("plateau capacity (mAh/g)")
    axes[1].set_xscale("symlog"); axes[1].set_title("Plateau vs surface area")
    fig.suptitle("Plateau capacity vs structure (synthetic)")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def fig_ice_vs_ssa(syn, real, out):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(syn.bet_ssa_m2g, syn.ice_pct, s=24, alpha=0.5, color=SYN_COLOR, label="synthetic")
    if len(real):
        rr = real.dropna(subset=["ice_pct", "bet_ssa_m2g"])
        ax.scatter(rr.bet_ssa_m2g, rr.ice_pct, s=150, marker="*", color=REAL_COLOR,
                   edgecolor="black", zorder=5, label=f"real literature (n={len(rr)})")
    ax.set_xscale("symlog")
    ax.set_xlabel("BET SSA (m2/g)"); ax.set_ylabel("initial coulombic efficiency (%)")
    ax.set_title("ICE vs BET surface area")
    ax.legend()
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


# --------------------------------------------------------------------------- #
# Model + SHAP
# --------------------------------------------------------------------------- #
def model_and_shap(syn: pd.DataFrame, target: str, out: Path) -> pd.DataFrame:
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.model_selection import cross_val_score

    df = syn.dropna(subset=[target]).copy()
    X = df[DESCRIPTORS].copy()
    oh = pd.get_dummies(df["precursor_class"], prefix="prec")
    X = pd.concat([X, oh], axis=1)
    y = df[target].values

    model = GradientBoostingRegressor(random_state=0, n_estimators=300, max_depth=3,
                                      learning_rate=0.05)
    r2 = cross_val_score(model, X, y, cv=5, scoring="r2").mean()
    model.fit(X, y)

    # SHAP for the ranking; fall back to impurity importance if shap is unavailable.
    try:
        import shap
        expl = shap.TreeExplainer(model)
        sv = expl.shap_values(X)
        imp = np.abs(sv).mean(axis=0)
        method = "mean |SHAP|"
    except Exception as e:
        imp = model.feature_importances_
        method = "impurity importance"
        print(f"  (shap unavailable, using {method}: {e})")

    rank = pd.DataFrame({"feature": X.columns, "importance": imp}) \
        .sort_values("importance", ascending=False).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(8, 5))
    top = rank.head(10)[::-1]
    ax.barh(top.feature, top.importance, color=SYN_COLOR)
    ax.set_xlabel(method)
    ax.set_title(f"Drivers of {target}  (synthetic; 5-fold CV R2 = {r2:.2f})")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)
    rank["cv_r2"] = round(r2, 3)
    return rank


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--figures", type=Path, default=Path("figures"))
    args = ap.parse_args()
    args.figures.mkdir(parents=True, exist_ok=True)

    real, syn = load_data(args.data)
    print(f"Loaded real n={len(real)}, synthetic n={len(syn)}\n")

    checks = sanity_checks(syn, real)
    checks.to_csv(args.figures / "sanity_checks.csv", index=False)
    print("Physics sanity checks (the mechanistic model should reproduce these):")
    print(checks.to_string(index=False))
    n_pass = int(checks["pass"].sum())
    print(f"\n  {n_pass}/{len(checks)} relationships reproduced on synthetic.\n")

    fig_missingness(real, syn, args.figures / "01_missingness.png")
    fig_corr_heatmap(syn, args.figures / "02_correlation_heatmap.png")
    fig_capacity_vs_temperature(syn, real, args.figures / "03_capacity_vs_temperature.png")
    fig_plateau_vs_structure(syn, args.figures / "04_plateau_vs_structure.png")
    fig_ice_vs_ssa(syn, real, args.figures / "05_ice_vs_ssa.png")

    print("Driver ranking, reversible capacity:")
    rk_cap = model_and_shap(syn, "reversible_capacity_mAhg", args.figures / "06_shap_capacity.png")
    print(rk_cap.head(6).to_string(index=False))
    print("\nDriver ranking, ICE:")
    rk_ice = model_and_shap(syn, "ice_pct", args.figures / "07_shap_ice.png")
    print(rk_ice.head(6).to_string(index=False))

    print(f"\nFigures written to {args.figures}/")


if __name__ == "__main__":
    main()
