# hard-carbon-spp

Structure-process-property data for biomass-derived sodium-ion hard carbon anodes.

This repo extracts **synthesis → structure → electrochemistry** from the hard-carbon
literature, validates every row, and ranks the variables that drive reversible
capacity, plateau capacity, and initial coulombic efficiency (ICE).

Groups working on sustainable sodium-ion anodes, like the
[Titirici group](https://www.titiricigroup.com) at Imperial, are trying to turn
variable biomass into a consistent, high-performance hard carbon. That is a
structure-process-property mapping problem. This repo explores it as a data problem:
build a clean, traceable dataset and see what it says.

Background on the field, the groups working on it, and the related literature is in
[docs/context.md](docs/context.md).

**Jump to:** [Background](#background) · [Dataset](#the-dataset) ·
[Model](#the-model-behind-the-synthetic-data) · [Pipeline](#how-the-pipeline-works) ·
[Schema](#schema-and-validation) · [Provenance](#provenance-check) · [Run it](#running-it) ·
[Findings](#what-the-data-shows) · [Limits](#limits) · [Layout](#repo-layout)

**In short:** 183 real rows from 58 papers, every value quoted from a table or figure
(5 human-verified, 178 flagged for review; most extracted by Claude Code subagents). An
automated [provenance check](#provenance-check) finds every row's reported value back in
its source PDF (85% by a verbatim quote, the rest as the table value), with zero rows
left untraceable. A separate, clearly-labelled 120-row synthetic set is generated from a
[mechanistic model](#the-model-behind-the-synthetic-data), so the analysis has enough
rows to run; recovering the model's relationships confirms the analysis code works.
Reproducible: `pytest`, 95 tests.

![reversible capacity vs pyrolysis temperature](figures/03_capacity_vs_temperature.png)

*Reversible capacity rises then falls with pyrolysis temperature. Gold stars are 118
real literature points, each traced to a paper; blue is the synthetic model that lets
the pipeline run at scale. [How to read this](#what-the-data-shows).*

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

**`data/dataset.csv` (real).** 183 rows from 58 papers. Every value is quoted from a
table or figure in `provenance_quote`. Five are human-verified against the source
(the Titirici EES 2020 glucose series,
[10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C)). 22 more were read by hand
from the PDFs (`src/seed_literature.py`). The rest were extracted by ten Claude Code
subagents reading the downloaded corpus, each held to the same null-if-unstated rule.
The 178 unverified rows sit in `to_review.csv` until a human checks them. Precursors
run from model sugars through cellulose and lignin to whole biomass and non-biomass
references.

**`data/synthetic_dataset.csv` (synthetic).** 120 rows from the mechanistic model in
`src/theory.py` (see [below](#the-model-behind-the-synthetic-data)). Every row is
tagged `origin=synthetic_demo`, `verified=false`, and carries the sentinel DOI
`10.0000/synthetic`. No real paper's numbers are invented here. The set gives the
analysis and the sanity checks enough rows to run while the real set is small.
Recovering the model's relationships proves the analysis code works; it says nothing
about real carbons. The real evidence lives in `dataset.csv`.

The bibliography, `data/sources.csv`, holds 858 DOI-validated papers harvested from
OpenAlex and Semantic Scholar. 85 are downloaded locally (open access plus Wiley and
Elsevier text-mining tokens); the rest are reachable with institutional access.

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
  for graphitisation closing those pores back up, peaking near 1425 °C. The reversible
  sum peaks a little lower, near 1370 °C, because the sloping term is still falling.
- **Structure** tracks temperature. d002 contracts toward the non-graphitising limit
  near 0.36 nm (hard carbon never reaches graphite's 0.3354 nm; Franklin 1951), and BET
  surface area collapses toward a residual floor, both as exponential decays.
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
sources.csv → fetch_pdfs → extract → validate → build_dataset → verify_provenance → analyze
   (DOIs)       (PDFs)     (schema)    (flags)   (dataset.csv)    (quote in PDF?)    (figures)
```

| Stage | Module | What it does |
|-------|--------|--------------|
| Seed | `data/sources.csv` | Curated + OpenAlex-harvested DOIs, titles, precursors |
| Grow | `src/expand_sources.py` | Title-search OpenAlex for OA papers, append new DOIs |
| Fetch | `src/fetch_pdfs.py` | OA via OpenAlex/Unpaywall; Elsevier/Wiley tokens; manual list |
| Extract | `src/extract.py` | PDF text → LLM forced-tool call → schema JSON + provenance |
| Validate | `src/validate.py` | Range/confounder/consistency flags, dedup, review split |
| Build | `src/build_dataset.py` | JSONL → validated `dataset.csv` + `to_review.csv` |
| Verify | `src/verify_provenance.py` | Locate each row's quoted value back in its source PDF |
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

## Provenance check

The schema asks every value to quote its source. `src/verify_provenance.py` tests that
claim against the downloaded PDFs: it normalises each row's `provenance_quote` and the
PDF text (lowercase, alphanumeric only, so spacing and minus-sign noise drop out) and
looks for the quote inside the paper. Each row gets a `quote_found` grade:

- **`found`** (155 rows): the quote appears verbatim in the PDF.
- **`number_only`** (28 rows): the reported value's digits are present, though the quote
  string broke up. These are table rows where PDF extraction scrambled the column order,
  so the run no longer matches even when the number is real.
- **`missing`** (0 rows): neither the quote nor the value is in the PDF. This is the
  state that would catch a hallucinated number. None of the 183 rows land here.

So every real row traces to a value in its source: 85% by a verbatim quote, the rest by
the value itself. This is a grounding test, not full verification. It proves the number
exists in the paper, not that the extractor mapped it to the right field or the right
sample. That last step is the human pass on `to_review.csv`. The check writes
`figures/provenance_report.csv` and is covered by `tests/test_provenance.py`.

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
python -m src.verify_provenance          # → quote_found column + provenance_report.csv
python -m src.analyze                    # → figures/ + sanity_checks.csv
pytest                                   # 95 tests
```

The seed, synthetic, build, analyze and test steps run offline from the committed
files, so a reviewer can rebuild `dataset.csv` and every figure without any keys.
`expand_sources` and `fetch_pdfs` need the network; `verify_provenance` needs the
downloaded PDFs in `data/raw/` (gitignored), and its result already ships as the
`quote_found` column.

The automated extractor scales past the 27 seed rows. Set a backend in `.env`:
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

The real data is now dense enough to test the physics on its own, not just the
synthetic model. With 58 to 118 real rows per relationship, it reproduces all of them
(see [Sanity checks](#sanity-checks)): d002 and surface area both fall with
temperature, ICE falls with surface area, and reversible and plateau capacity both
peak near 1500 °C. That the bulk extraction passes these checks is evidence it is not
noise; random numbers would not line up with the physics.

**Reversible capacity vs pyrolysis temperature** (the figure at the top). A rise then a
fall. The 118 real points (gold stars) span 700-2000 °C and trace their own volcano,
peaking near 1500 °C. They sit above the synthetic mean because published papers report
optimised samples while the model represents a typical carbon; the shape is the same.

**ICE vs surface area.** ICE climbs as BET area drops, on the 58 real rows that report
both (r = −0.60, close to the model's −0.62).

![ICE vs surface area](figures/05_ice_vs_ssa.png)

**What drives what (SHAP).** On the synthetic set, pyrolysis temperature dominates
reversible capacity and surface area dominates ICE, by a wide margin. Gradient-boosted
trees, 5-fold CV R² about 0.6 (capacity) and 0.8 (ICE). This checks that the method
recovers the model's drivers; it is not a result about real carbons.

![capacity drivers](figures/06_shap_capacity.png)

**Why n matters, shown.** The d002-versus-temperature correlation flipped to the wrong
sign at n=4, when one lignin sample at 0.43 nm dominated. At n=98 it is correct (r =
−0.30). Same relationship, more rows. That is the project's whole caution: a small
cross-study sample gives direction at best and firms up as data is added.

---

## Sanity checks

If the analysis could not reproduce the model's relationships, the code would be
broken. `src/analyze.py` checks each one and writes `figures/sanity_checks.csv`. Two
kinds: monotonic relationships (check the sign of the correlation) and volcano
relationships (check the binned-mean peak lands in the right temperature band, since a
linear sign is meaningless for a rise-then-fall). All five pass on the synthetic set,
and at the current dataset size the real data agrees on all five.

| check | kind | synthetic | real |
|---|---|---|---|
| d002 falls with temperature | sign | r = −0.94 | r = −0.30 (n=98) ✓ |
| surface area falls with temperature | sign | r = −0.45 | r = −0.41 (n=83) ✓ |
| ICE falls with surface area | sign | r = −0.62 | r = −0.60 (n=58) ✓ |
| reversible capacity peaks mid-T | peak | ~1375 °C | ~1525 °C ✓ |
| plateau capacity peaks mid/high-T | peak | ~1375 °C | ~1525 °C ✓ |

---

## Limits

- **Mostly machine-extracted, not yet human-verified.** 183 real rows, 5 human-verified,
  178 awaiting a human check. The [provenance check](#provenance-check) confirms all 183
  trace to a value in their source PDF, so fabricated numbers are ruled out, but it does
  not confirm the extractor put each value in the right field or against the right
  sample. That is the human pass on `to_review.csv`, and it is what turns a flagged row
  into a verified one. The pipeline is the deliverable; the dataset grows by pointing
  `src/extract.py` at more PDFs.
- **Cross-study confounders.** Capacities only compare within similar test
  conditions. The schema records cell type, current density, voltage window and
  electrolyte for that reason, and `validate.py` flags any capacity missing them.
  Headline comparisons should stay within half-cells in one current-density band.
- **Synthetic data is a test fixture.** It comes from the mechanistic model in
  `src/theory.py`, not from data. The SHAP rankings on it show the method recovers the
  model's drivers; they are not a discovery about real carbons.
- **Extraction errors will exist.** The subagents were held to the null-if-unstated
  rule and quote a source for each value, but reading 60+ papers from PDF text at
  scale produces some wrong numbers and some wrong sample-to-value matches. The
  human-verification pass on `to_review.csv` is what turns these into trusted rows.
- **Some downloads are junk.** About 15 of the 85 downloaded files are CAPTCHA or
  landing-page stubs or journal cover pages, and a few filenames map to a different
  DOI than their content. The subagents skipped the stubs and flagged the
  mismatches, so the corpus needs a cleanup pass before the next extraction run.
- **Review rows are coarser.** A few rows come from a review stating another group's
  result. They carry the review's DOI, a note that the number is cited rather than
  measured, a low confidence, and a review flag.

---

## Repo layout

```
hard-carbon-spp/
├── data/
│   ├── sources.csv            858 papers (DOI, title, year, precursor)
│   ├── curated_seed.jsonl     5 verified rows (provenance in src/seed_curated.py)
│   ├── native_extracted.jsonl 22 rows read from the PDFs (src/seed_literature.py)
│   ├── extracted.jsonl        232 rows from the subagent extraction run
│   ├── synthetic_dataset.csv  120 labelled synthetic rows
│   ├── dataset.csv            validated real dataset (183 rows, 58 papers, quote_found grade)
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
│   ├── verify_provenance.py   locate each row's value back in its source PDF
│   └── analyze.py             EDA + sanity checks + SHAP + figures
├── notebooks/analysis.ipynb   the narrative, run end to end
├── figures/
└── tests/                     95 tests (schema, validation, model, generator, build, provenance, stress)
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

---

## License

Code and pipeline are MIT licensed (`LICENSE`). The extracted numbers are facts that
belong to the original papers; every row carries the DOI and the source table or figure
it came from, so the provenance travels with the data.
