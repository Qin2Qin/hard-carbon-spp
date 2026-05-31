# hard-carbon-spp

Structure-process-property data for biomass-derived sodium-ion hard carbon anodes.

This repo extracts **synthesis → structure → electrochemistry** from the hard-carbon
literature, validates every row, and ranks the variables that drive reversible
capacity, plateau capacity, and initial coulombic efficiency (ICE).

The [Titirici group](https://www.titiricigroup.com) at Imperial works on turning
variable biomass into a consistent, high-performance anode. That is a
structure-process-property mapping problem. Here it is treated as a data problem:
build a clean, traceable dataset and see what it says.

Background on the group, the role, and the related literature is in
[docs/context.md](docs/context.md).

**Jump to:** [Background](#background) · [Dataset](#the-dataset) ·
[Model](#the-model-behind-the-synthetic-data) · [Pipeline](#how-the-pipeline-works) ·
[Schema](#schema-and-validation) · [Run it](#running-it) ·
[Findings](#what-the-data-shows) · [Limits](#limits) · [Layout](#repo-layout)

**In short:** 27 real rows from 17 papers, every value quoted from a table or figure
(5 human-verified, 22 flagged for review). A separate, clearly-labelled 120-row
synthetic set is generated from a [mechanistic model](#the-model-behind-the-synthetic-data),
so the analysis has enough rows to run; recovering the model's relationships confirms
the analysis code works. Reproducible: `pytest`, 36 tests.

---

## Background

Sodium stores in hard carbon two ways. A sloping region at higher voltage comes from
adsorption at defects, edges and surfaces, plus some intercalation. A low-voltage
plateau comes from sodium filling closed nanopores. The plateau is the part that
raises energy density, and it tracks closed nanoporosity and a low interlayer
spacing (d002).

Pyrolysis temperature is the main knob. Raising it anneals out defects, collapses
surface area, contracts d002, and grows closed pores. So reversible capacity climbs,
peaks around 1400-1600 °C, then falls as the ordering that built the plateau sites
eventually shuts them. Lower surface area also loses less sodium to the SEI on the
first cycle, so ICE climbs as BET area drops.

Those are the relationships the dataset is built to test.

---

## The dataset

Two files, kept separate and never mixed in any headline claim.

**`data/dataset.csv` (real).** 27 rows from 17 papers. Every value is quoted from a
table or figure in `provenance_quote`. Five are human-verified against the source
(the Titirici EES 2020 glucose series,
[10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C)). The other 22 were read
straight from the downloaded PDFs (`src/seed_literature.py`) and sit in
`to_review.csv` until a human checks them. Precursors run from model sugars
(glucose, sucrose) through cellulose and lignin to whole biomass (pinecone,
rosewood, waste wood) and non-biomass references (semicoke, phenolic resin).

**`data/synthetic_dataset.csv` (synthetic).** 120 rows from the mechanistic model in
`src/theory.py` (see [below](#the-model-behind-the-synthetic-data)). Every row is
tagged `origin=synthetic_demo`, `verified=false`, and carries the sentinel DOI
`10.0000/synthetic`. No real paper's numbers are invented here. The set gives the
analysis and the sanity-check harness enough rows to run while the real set is small.
Recovering the model's relationships proves the analysis code works; it says nothing
about real carbons. The real evidence lives in `dataset.csv`.

The bibliography, `data/sources.csv`, holds 48 DOI-validated papers harvested from
OpenAlex. 23 are downloaded locally (open access, plus a few via a Wiley
text-mining token).

---

## The model behind the synthetic data

The synthetic rows are not random, and not hand-drawn curves. They come from a small
mechanistic model in `src/theory.py`, built on the two-reservoir picture of sodium
storage (Stevens & Dahn 2000; Au, Titirici et al. 2020):

```
reversible capacity = sloping capacity + plateau capacity
```

- **Sloping capacity** falls with temperature as defects, edges and heteroatom sites
  anneal out: `C_slope(T) = slope0 · exp(-(T - 700)/τ)`.
- **Plateau capacity** rises then falls: a sigmoid for pore formation times a sigmoid
  for graphitisation closing those pores back up, peaking near 1500 °C.
- **Structure** tracks temperature. d002 relaxes toward graphite (0.3354 nm) and BET
  surface area collapses, both as exponential decays.
- **ICE** is a balance, `ICE = C_rev / (C_rev + Q_irr)`, where the first-cycle loss
  `Q_irr` grows with surface area (SEI) and residual oxygen.

The generator draws a precursor and a temperature, evaluates the model, then adds
parameter spread, measurement noise, and a rate confounder (higher current density
reads a lower capacity). So the capacity volcano, the d002 contraction, and the
ICE/surface-area link emerge from the equations rather than being asserted.

**This is a toy, not a fit.** The parameters are chosen so the outputs land in
literature ranges; they are not regressed against data. The model exists to exercise
the analysis and to state the physics the real data is checked against. It makes no
prediction.

---

## How the pipeline works

```
sources.csv → fetch_pdfs → extract → validate → build_dataset → analyze
   (DOIs)       (PDFs)     (schema)    (flags)   (dataset.csv)   (figures)
```

| Stage | Module | What it does |
|-------|--------|--------------|
| Seed | `data/sources.csv` | Curated + OpenAlex-harvested DOIs, titles, precursors |
| Grow | `src/expand_sources.py` | Title-search OpenAlex for OA papers, append new DOIs |
| Fetch | `src/fetch_pdfs.py` | OA via OpenAlex/Unpaywall; Elsevier/Wiley tokens; manual list |
| Extract | `src/extract.py` | PDF text → LLM forced-tool call → schema JSON + provenance |
| Validate | `src/validate.py` | Range/confounder/consistency flags, dedup, review split |
| Build | `src/build_dataset.py` | JSONL → validated `dataset.csv` + `to_review.csv` |
| Analyze | `src/analyze.py` | EDA, physics sanity checks, SHAP model, figures |

Three feeder modules sit alongside: `src/seed_curated.py` (verified rows),
`src/seed_literature.py` (rows read from the PDFs), and `src/make_synthetic.py`
(the synthetic set).

---

## Schema and validation

`src/schema.py` defines `HardCarbonRecord`, one row per reported sample/cell.
Checking happens in two tiers.

1. **The pydantic model rejects impossible values.** ICE outside 0-100, d002 outside
   0.30-0.50 nm, a capacity above 1000 mAh/g, an activation agent with no method.
   Those are typos or unit slips, so the row is refused.
2. **`validate.py` flags plausible-but-suspect values.** A d002 outside 0.34-0.42 nm,
   a pyrolysis temperature outside 600-2000 °C, a capacity reported without its cell
   type and current density, a plateau capacity above the reversible capacity, a low
   extraction confidence. Those route to `to_review.csv` for a human.

One rule runs through everything: a value that was not reported is `null`. Nothing is
inferred or back-filled.

---

## Running it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m src.expand_sources --max 40   # grow the bibliography from OpenAlex
python -m src.fetch_pdfs --oa-only       # download open-access PDFs
python -m src.seed_curated               # 5 human-verified EES rows
python -m src.seed_literature            # 22 rows read from the PDFs
python -m src.make_synthetic --n 120     # the synthetic set
python -m src.build_dataset              # → dataset.csv + to_review.csv
python -m src.analyze                    # → figures/ + sanity_checks.csv
pytest                                   # 36 tests
```

The automated extractor scales past the 21 hand-read rows. Set a backend in `.env`:
`EXTRACT_PROVIDER=anthropic` with `ANTHROPIC_API_KEY`, or `EXTRACT_PROVIDER=openrouter`
with `OPENROUTER_API_KEY` (any model, Claude or DeepSeek). Then:

```bash
python -m src.extract --dry-run          # show which PDFs map to which sources
python -m src.extract --workers 5        # PDFs → schema-valid rows in extracted.jsonl
```

For paywalled PDFs, add `WILEY_TDM_TOKEN` / `ELSEVIER_API_KEY` (the Imperial library
issues these for text mining) and drop `--oa-only`.

Browse the data:

```bash
streamlit run app.py    # filter by precursor and temperature, target-capacity lookup
```

---

## What the data shows

Most figures run on the synthetic set, with the real rows overlaid as gold stars. The
synthetic relationships hold by construction; recovering them confirms the analysis
code. Where the real data is dense enough, it now confirms them too (see
[Sanity checks](#sanity-checks)): surface area falls with temperature (r = −0.75,
n=6), ICE falls with surface area (r = −1.0, n=3), and the real capacity peak lands
near 1225 °C.

**Reversible capacity vs pyrolysis temperature.** A rise then a fall, peaking near
1400 °C in the model. The 19 real points span 700-2000 °C and trace the same shape on
their own: a single-study sucrose series anchors 700 °C (193 mAh/g) and 2000 °C (139),
with optimised samples peaking in between (vanadium-glucose 420, waste-wood 430).

![capacity vs temperature](figures/03_capacity_vs_temperature.png)

**ICE vs surface area.** ICE climbs as BET area drops. Three real rows report both,
and they bracket the trend: 382 m²/g at 39% ICE (EES G1000) against 40-48 m²/g at
81-85% (pinecone, ultramicroporous carbon). The high-surface point sits below the
model curve, a hint that oxygen and defects (G1000 carries 5.9 at% O) cost efficiency
on top of surface area. BET-and-ICE co-reporting is rare in the literature, so this
overlay stays sparse.

![ICE vs surface area](figures/05_ice_vs_ssa.png)

**What drives what (SHAP).** On the synthetic set, pyrolysis temperature dominates
reversible capacity and surface area dominates ICE, by a wide margin. Gradient-boosted
trees, 5-fold CV R² about 0.6 (capacity) and 0.8 (ICE). This checks that the method
recovers the model's drivers; it is not a result about real carbons.

![capacity drivers](figures/06_shap_capacity.png)

**A confounder, in the open.** Across the five real rows that report d002, the spacing
correlates the wrong way with temperature (r = +0.83), because one lignin sample at
1300 °C has an unusually wide 0.43 nm spacing. At n=5 that is as much noise as signal,
which is the point: a small cross-study sample flips a sign easily, so headline
comparisons stay inside one precursor or a common test condition.

---

## Sanity checks

If the analysis could not reproduce the model's relationships, the code would be
broken. `src/analyze.py` checks each one and writes `figures/sanity_checks.csv`. Two
kinds: monotonic relationships (check the sign of the correlation) and volcano
relationships (check the binned-mean peak lands in the right temperature band, since a
linear sign is meaningless for a rise-then-fall). All five pass on the synthetic set,
and the real data agrees on three of them.

| check | kind | synthetic | real |
|---|---|---|---|
| d002 falls with temperature | sign | r = −0.95 | r = +0.83 (n=5, confounded) |
| surface area falls with temperature | sign | r = −0.45 | r = −0.75 (n=6) ✓ |
| ICE falls with surface area | sign | r = −0.62 | r = −1.0 (n=3) ✓ |
| reversible capacity peaks mid-T | peak | ~1375 °C | ~1225 °C ✓ |
| plateau capacity peaks mid/high-T | peak | ~1375 °C | too few rows |

---

## Limits

- **Small n.** 27 real rows (5 verified, 22 awaiting a human check). The headline
  model numbers come from the synthetic set and are illustrative. The pipeline is the
  deliverable; the dataset grows by pointing `src/extract.py` at more PDFs.
- **Cross-study confounders.** Capacities only compare within similar test
  conditions. The schema records cell type, current density, voltage window and
  electrolyte for that reason, and `validate.py` flags any capacity missing them.
  Headline comparisons should stay within half-cells in one current-density band.
- **Synthetic data is a test fixture.** It comes from the mechanistic model in
  `src/theory.py`, not from data. The SHAP rankings on it show the method recovers the
  model's drivers; they are not a discovery about real carbons.
- **Structure columns are sparse.** d002 (n=5) and BET (n=7) are reported unevenly,
  and matching a table value to the exact sample from scrambled PDF text is
  error-prone, so only confidently-matched values were added. The mechanistic model,
  not real density, carries the analysis demonstration.
- **Review rows are coarser.** A few rows come from a review stating another group's
  result. They carry the review's DOI, a note that the number is cited rather than
  measured, a low confidence, and a review flag.

---

## Repo layout

```
hard-carbon-spp/
├── data/
│   ├── sources.csv            48 papers (DOI, title, year, precursor)
│   ├── curated_seed.jsonl     5 verified rows (provenance in src/seed_curated.py)
│   ├── native_extracted.jsonl 22 rows read from the PDFs (src/seed_literature.py)
│   ├── synthetic_dataset.csv  120 labelled synthetic rows
│   ├── dataset.csv            validated real dataset (27 rows, 17 papers)
│   ├── to_review.csv          rows awaiting a human check
│   ├── pdf_fetch_log.csv      what downloaded, what needs manual access
│   └── raw/                   PDFs (gitignored)
├── src/
│   ├── schema.py              record model + two-tier validation
│   ├── theory.py              mechanistic model behind the synthetic data
│   ├── fetch_pdfs.py          OA + institutional PDF retrieval
│   ├── expand_sources.py      grow the bibliography from OpenAlex
│   ├── extract.py             PDF → LLM → schema JSON with provenance
│   ├── validate.py            range/confounder flags, dedup, review split
│   ├── seed_curated.py        verified seed rows
│   ├── seed_literature.py     rows read from the PDFs (provenance in code)
│   ├── make_synthetic.py      synthetic generator
│   ├── build_dataset.py       JSONL → dataset.csv
│   └── analyze.py             EDA + sanity checks + SHAP + figures
├── notebooks/analysis.ipynb   the narrative, run end to end
├── figures/
└── tests/                     36 tests (schema, validation, model, generator, build)
```

---

## Sources

- Au, Alptekin, Titirici et al. *A revised mechanistic model for sodium insertion in
  hard carbons.* Energy Environ. Sci. 2020.
  [10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C)
- Alptekin, Au, Titirici et al. *Sodium storage mechanism investigations through
  structural changes in hard carbons.* ACS Appl. Energy Mater. 2020.
  [10.1021/acsaem.0c01614](https://doi.org/10.1021/acsaem.0c01614)
- *Hard carbon for sodium-ion batteries: progress, strategies and future
  perspective.* Chem. Sci. 2024.
  [10.1039/D4SC00734D](https://doi.org/10.1039/D4SC00734D)
- Gotoh et al. *Combination of solid state NMR and DFT to elucidate the state of
  sodium in hard carbon.* J. Mater. Chem. A 2016.
  [10.1039/C6TA04273B](https://doi.org/10.1039/C6TA04273B)

Full list with DOIs in `data/sources.csv`.
