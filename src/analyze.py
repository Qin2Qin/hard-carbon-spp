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

REAL_COLOR = "#d9a400"   # gold, for the verified literature points
SYN_COLOR = "#3b6ea5"    # blue, for synthetic demo

DESCRIPTORS = ["pyrolysis_temp_C", "pyrolysis_dwell_h", "d002_nm", "id_ig",
               "bet_ssa_m2g", "current_density_mAg"]

# Known relationships (sign of the correlation we expect from the literature).
# The harness checks the synthetic set reproduces them; this is pipeline QA.
EXPECTED = [
    ("reversible_capacity_mAhg", "bet_ssa_m2g", -1, "rev capacity vs BET SSA"),
    ("plateau_capacity_mAhg", "pyrolysis_temp_C", +1, "plateau vs pyrolysis temp"),
    ("plateau_capacity_mAhg", "d002_nm", -1, "plateau vs d002"),
    ("plateau_capacity_mAhg", "bet_ssa_m2g", -1, "plateau vs BET SSA"),
    ("ice_pct", "bet_ssa_m2g", -1, "ICE vs BET SSA"),
    ("d002_nm", "pyrolysis_temp_C", -1, "d002 vs pyrolysis temp"),
]


def load_data(data_dir: Path):
    real = pd.read_csv(data_dir / "dataset.csv") if (data_dir / "dataset.csv").exists() else pd.DataFrame()
    syn = pd.read_csv(data_dir / "synthetic_dataset.csv")
    return real, syn


# --------------------------------------------------------------------------- #
# Sanity checks
# --------------------------------------------------------------------------- #
def sanity_checks(syn: pd.DataFrame, real: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for target, feature, exp_sign, label in EXPECTED:
        sub = syn[[target, feature]].dropna()
        r = sub[target].corr(sub[feature]) if len(sub) > 2 else np.nan
        obs_sign = int(np.sign(r)) if pd.notna(r) else 0
        rsub = real[[target, feature]].dropna() if len(real) else pd.DataFrame()
        r_real = rsub[target].corr(rsub[feature]) if len(rsub) > 2 else np.nan
        rows.append({
            "relationship": label, "expected_sign": "+" if exp_sign > 0 else "-",
            "synthetic_r": round(r, 2) if pd.notna(r) else None,
            "synthetic_pass": bool(obs_sign == exp_sign),
            "real_r": round(r_real, 2) if pd.notna(r_real) else None,
            "real_n": int(len(rsub)),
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
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)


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
    ax.set_title("Correlations (synthetic demo)")
    fig.colorbar(im, fraction=0.046, pad=0.04)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)


def fig_capacity_vs_temperature(syn, real, out):
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.scatter(syn.pyrolysis_temp_C, syn.reversible_capacity_mAhg, s=22,
               alpha=0.45, color=SYN_COLOR, label="synthetic: reversible")
    ax.scatter(syn.pyrolysis_temp_C, syn.plateau_capacity_mAhg, s=18, alpha=0.35,
               color="#7aa6c2", marker="^", label="synthetic: plateau")
    # binned mean of reversible capacity
    bins = np.arange(900, 2000, 150)
    syn["_b"] = pd.cut(syn.pyrolysis_temp_C, bins)
    m = syn.groupby("_b", observed=True).agg(
        t=("pyrolysis_temp_C", "mean"), c=("reversible_capacity_mAhg", "mean"))
    ax.plot(m.t, m.c, color="#16324f", lw=2.2, label="binned mean (reversible)")
    if len(real):
        rr = real.dropna(subset=["reversible_capacity_mAhg"])
        ax.scatter(rr.pyrolysis_temp_C, rr.reversible_capacity_mAhg, s=150,
                   marker="*", color=REAL_COLOR, edgecolor="black", zorder=5,
                   label=f"real literature (n={len(rr)})")
    ax.set_xlabel("pyrolysis temperature (C)")
    ax.set_ylabel("capacity (mAh/g)")
    ax.set_title("Capacity vs pyrolysis temperature\nrise then decline; plateau grows with T")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)


def fig_plateau_vs_structure(syn, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    axes[0].scatter(syn.d002_nm, syn.plateau_capacity_mAhg, s=22, alpha=0.5, color=SYN_COLOR)
    axes[0].set_xlabel("d002 (nm)"); axes[0].set_ylabel("plateau capacity (mAh/g)")
    axes[0].set_title("Plateau vs interlayer spacing")
    axes[1].scatter(syn.bet_ssa_m2g, syn.plateau_capacity_mAhg, s=22, alpha=0.5, color=SYN_COLOR)
    axes[1].set_xlabel("BET SSA (m2/g)"); axes[1].set_ylabel("plateau capacity (mAh/g)")
    axes[1].set_xscale("symlog"); axes[1].set_title("Plateau vs surface area")
    fig.suptitle("Plateau capacity vs structure (synthetic demo)")
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)


def fig_ice_vs_ssa(syn, real, out):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(syn.bet_ssa_m2g, syn.ice_pct, s=24, alpha=0.5, color=SYN_COLOR, label="synthetic")
    if len(real):
        rr = real.dropna(subset=["ice_pct", "bet_ssa_m2g"])
        ax.scatter(rr.bet_ssa_m2g, rr.ice_pct, s=150, marker="*", color=REAL_COLOR,
                   edgecolor="black", zorder=5, label=f"real literature (n={len(rr)})")
    ax.set_xscale("symlog")
    ax.set_xlabel("BET SSA (m2/g)"); ax.set_ylabel("initial coulombic efficiency (%)")
    ax.set_title("ICE rises as surface area falls (less SEI loss)")
    ax.legend(fontsize=9)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)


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
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)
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
    print("Physics sanity checks (synthetic reproduces known signs = pipeline OK):")
    print(checks.to_string(index=False))
    n_pass = int(checks["synthetic_pass"].sum())
    print(f"\n  {n_pass}/{len(checks)} expected relationships reproduced on synthetic.\n")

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
