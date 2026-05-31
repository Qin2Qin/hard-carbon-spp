# hard-carbon-spp

Structure-process-property informatics for biomass-derived sodium-ion hard carbon anodes.

A reproducible pipeline that extracts **synthesis -> structure -> electrochemistry**
from the hard-carbon literature with provenance and validation, assembles a clean
dataset, and ranks which variables drive reversible capacity, plateau capacity,
and initial coulombic efficiency (ICE).

Built around the work of the [Titirici group](https://www.titiricigroup.com) at
Imperial. Their applied problem: turn highly variable biomass into a consistent,
high-performance anode. That is a structure-process-property mapping problem, so
this repo treats it as a data problem.

---

## The science in one paragraph

Sodium stores in hard carbon in two regimes. A sloping region at higher voltage
(adsorption at defects, edges and surfaces, plus some intercalation) and a
low-voltage plateau (sodium filling closed nanopores). The plateau is what raises
energy density, and it tracks closed nanoporosity and low interlayer spacing.
Pyrolysis temperature is the main process knob: raising it anneals out defects,
collapses surface area, contracts the interlayer spacing, and grows closed pores.
Reversible capacity rises then falls, peaking near 1400-1600 C, because the same
ordering that builds plateau sites eventually closes them off. Lower surface area
also means less first-cycle loss to the SEI, so ICE rises as BET area falls. These
relationships are the hypotheses the dataset is built to test.

---

## Data, honestly

Two sources, kept in separate files and never mixed in the analysis:

**`data/dataset.csv` — real, verified.** Rows transcribed from papers, every value
traced to a table or figure with a quote. Currently 5 rows from the Titirici EES
2020 mechanism paper (the glucose pyrolysis series, [10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C)).
This grows as `src/extract.py` runs over more PDFs.

**`data/synthetic_dataset.csv` — synthetic, labelled.** 120 rows generated from
documented literature priors. Every row carries `origin=synthetic_demo`,
`verified=false`, and the sentinel DOI `10.0000/synthetic`. No real paper's numbers
are invented. It exists so the analysis and the sanity-check harness can run at
scale while the real set is small. Recovering an injected relationship from the
synthetic set validates the analysis code. It is not a result about real carbons.
The real evidence is `dataset.csv`.

The bibliography (`data/sources.csv`) holds 48 real papers, harvested and
DOI-validated from OpenAlex. 14 are downloaded locally (open access, no login).

---

## Pipeline

```
sources.csv ──▶ fetch_pdfs ──▶ extract ──▶ validate ──▶ build_dataset ──▶ analyze
   (DOIs)        (PDFs)       (LLM+schema)  (flags)      (dataset.csv)    (figures)
```

| Stage | Module | What it does |
|-------|--------|--------------|
| Seed | `data/sources.csv` | Curated + OpenAlex-harvested DOIs, titles, precursors |
| Grow | `src/expand_sources.py` | Title-search OpenAlex for OA papers, append new DOIs |
| Fetch | `src/fetch_pdfs.py` | OA via OpenAlex/Unpaywall; Elsevier/Wiley TDM tokens; manual worklist |
| Extract | `src/extract.py` | PDF text -> Claude forced-tool call -> schema JSON, provenance attached |
| Validate | `src/validate.py` | Range/confounder/consistency flags, dedup, human-review split |
| Build | `src/build_dataset.py` | JSONL -> validated `dataset.csv` + `to_review.csv` |
| Analyze | `src/analyze.py` | EDA, physics sanity checks, SHAP model, figures |

Two extra pieces: `src/seed_curated.py` (hand-verified seed rows) and
`src/make_synthetic.py` (the synthetic demo set).

---

## The schema is the contract

`src/schema.py` defines `HardCarbonRecord`, one row per reported sample/cell.
Validation is two-tier:

1. **pydantic rejects the impossible.** ICE outside 0-100, d002 outside 0.30-0.50 nm,
   a capacity above 1000 mAh/g, an activation agent with no activation method. These
   are typos or unit slips, so the row is refused.
2. **`validate.py` flags the suspect.** Values outside the expected range (d002
   0.34-0.42 nm, pyrolysis 600-2000 C, capacity 50-450 mAh/g), a capacity reported
   without its cell type and current density, a plateau capacity above the reversible
   capacity, low extraction confidence. These route to `to_review.csv` for a human.

One rule runs through all of it: if a value was not reported, it is `null`. Nothing
is inferred or back-filled.

---

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m src.expand_sources --max 40      # grow the bibliography from OpenAlex
python -m src.fetch_pdfs --oa-only         # download open-access PDFs
python -m src.seed_curated                 # write the 5 verified EES rows
python -m src.make_synthetic --n 120       # write the synthetic demo set
python -m src.build_dataset                # -> data/dataset.csv + to_review.csv
python -m src.analyze                      # -> figures/ + sanity_checks.csv
pytest                                     # 29 tests
```

Live extraction needs a key. Copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`,
put PDFs in `data/raw/`, then:

```bash
python -m src.extract --dry-run            # show which PDFs map to which sources
python -m src.extract                      # PDF -> schema-valid rows in extracted.jsonl
```

For paywalled PDFs, set `WILEY_TDM_TOKEN` / `ELSEVIER_API_KEY` (Imperial library
issues these) in `.env` and drop `--oa-only`.

Browse the dataset interactively:

```bash
streamlit run app.py    # filter by precursor/temperature, target-capacity lookup
```

---

## Findings

Run on the synthetic set at scale, with the verified EES points overlaid. On the
real data these are directional with n=5; on the synthetic data they hold by
construction, which is what tells us the analysis code is correct.

**Capacity vs pyrolysis temperature.** A rise-then-decline, peaking near 1450 C.
Plateau capacity climbs with temperature. The two verified EES points land on the
trend, with G1500 (293 mAh/g) on the binned-mean line.

![capacity vs temperature](figures/03_capacity_vs_temperature.png)

**ICE vs surface area.** ICE rises as BET area falls. The real EES G1000 point
(382 m²/g, 39%) sits *below* the synthetic trend, which is a genuine signal: at
very high surface area with 5.9 at% oxygen, first-cycle loss is worse than a
surface-area-only prior predicts. Oxygen and defects matter beyond BET area.

![ICE vs SSA](figures/05_ice_vs_ssa.png)

**Driver ranking (SHAP).** For reversible capacity, pyrolysis temperature
dominates. For ICE, BET surface area dominates (importance 8.2 vs 0.7 for the next
feature). GradientBoosting, 5-fold CV R² 0.61 (capacity) and 0.82 (ICE), synthetic
data.

![capacity drivers](figures/06_shap_capacity.png)

---

## Sanity checks double as QA

If the pipeline could not reproduce the known relationships, the extraction or the
schema would be broken. `src/analyze.py` checks the sign of each known relationship
and writes `figures/sanity_checks.csv`. All six reproduce on the synthetic set:

| relationship | expected | synthetic r |
|---|---|---|
| reversible capacity vs BET SSA | − | −0.45 |
| plateau vs pyrolysis temp | + | +0.82 |
| plateau vs d002 | − | −0.80 |
| plateau vs BET SSA | − | −0.55 |
| ICE vs BET SSA | − | −0.73 |
| d002 vs pyrolysis temp | − | −0.97 |

---

## Limitations

- **n is small.** 5 verified real rows so far. Headline numbers come from the
  synthetic demo set and are illustrative. The pipeline is the deliverable; the
  dataset scales as the extractor runs over the 14 downloaded PDFs and beyond.
- **Cross-study confounders are real.** Capacities are only comparable within
  similar testing conditions. The schema records cell type, current density,
  voltage window and electrolyte for exactly this reason, and `validate.py` flags
  any capacity reported without them. Headline comparisons should be restricted to
  half-cells in a common current-density band.
- **Synthetic data is not evidence.** It encodes priors to test the analysis code.
  Treat the SHAP rankings on synthetic data as a check that the method recovers what
  was put in, not as a discovery.
- **Review-table provenance is coarser.** Rows extracted from a review's summary
  table carry the review's DOI plus the original citation in the quote, at lower
  confidence, and are flagged for review.

---

## Repo structure

```
hard-carbon-spp/
├── data/
│   ├── sources.csv            48 papers (DOI, title, year, precursor)
│   ├── curated_seed.jsonl     5 hand-verified rows (provenance in src/seed_curated.py)
│   ├── synthetic_dataset.csv  120 labelled synthetic rows
│   ├── dataset.csv            validated real dataset
│   ├── to_review.csv          rows needing human eyes
│   ├── pdf_fetch_log.csv      what downloaded, what needs manual access
│   └── raw/                   PDFs (gitignored)
├── src/
│   ├── schema.py              pydantic model + two-tier validation rules
│   ├── fetch_pdfs.py          OA + institutional PDF retrieval
│   ├── expand_sources.py      grow the bibliography from OpenAlex
│   ├── extract.py             PDF -> LLM -> schema JSON with provenance
│   ├── validate.py            range/confounder flags, dedup, review split
│   ├── seed_curated.py        verified seed rows
│   ├── make_synthetic.py      literature-prior demo generator
│   ├── build_dataset.py       JSONL -> dataset.csv
│   └── analyze.py             EDA + sanity checks + SHAP + figures
├── figures/
├── tests/                     29 tests (schema, validation, generator, build)
└── README.md
```

---

## Key sources

- Au, Alptekin, Titirici et al. *A revised mechanistic model for sodium insertion in
  hard carbons.* Energy Environ. Sci. 2020. [10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C)
- Alptekin, Au, Titirici et al. *Sodium storage mechanism investigations through
  structural changes in hard carbons.* ACS Appl. Energy Mater. 2020. [10.1021/acsaem.0c01614](https://doi.org/10.1021/acsaem.0c01614)
- *Hard carbon for sodium-ion batteries: progress, strategies and future perspective.*
  Chem. Sci. 2024. [10.1039/D4SC00734D](https://doi.org/10.1039/D4SC00734D)
- *Revealing the closed pore formation of waste wood-derived hard carbon.* Nat.
  Commun. 2023. [10.1038/s41467-023-39637-5](https://doi.org/10.1038/s41467-023-39637-5)

Full list with DOIs in `data/sources.csv`.

---

*Built as a portfolio project for the Titirici group sustainable-battery UROP. The
value is the reproducible pipeline plus honest, provenance-tracked relationships,
not predictive accuracy on a small sample.*
