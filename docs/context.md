# Project context: the Titirici group and the UROP

Background for the interview. Not part of the pipeline.

## The role

UROP in Prof Magda Titirici's group, Department of Chemical Engineering, Imperial
(South Kensington). Supervisors: Dr Monaly Depala and Dr Kamogelo Modisane. Funded by
a Faraday Institution grant. The work has two parts.

1. Scale up a hard carbon anode the group already developed, send it to partners and
   national facilities for multi-layer pouch cells, build a pack, and run an off-grid
   streetlight demonstrator in September.
2. Materials discovery: purification and synthesis routes that turn variable biomass
   into a consistent, high-performance anode.

Part 2 is the structure-process-property problem this repo addresses.

## The science problem

Sodium stores in hard carbon two ways: a sloping region (adsorption at defects, edges
and surfaces, plus some intercalation) and a low-voltage plateau (pore-filling in
closed nanopores). The plateau sets energy density and depends on closed nanoporosity
and a low interlayer spacing. Biomass is heterogeneous, so the same process gives
different carbons. Getting one consistent anode out of variable feedstock is a mapping
from synthesis and structure to performance.

## Titirici group work (with DOIs)

- Au, Alptekin, Titirici et al. A revised mechanistic model for sodium insertion in
  hard carbons. Energy Environ. Sci. 2020. [10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C).
  The adsorption-then-pore-filling model, and the closed-pore / plateau link this repo
  uses as ground truth.
- Alptekin, Au, Titirici et al. Sodium storage mechanism investigations through
  structural changes in hard carbons. ACS Appl. Energy Mater. 2020.
  [10.1021/acsaem.0c01614](https://doi.org/10.1021/acsaem.0c01614).
- A life cycle assessment of hard carbon anodes for sodium-ion batteries. Phil. Trans.
  R. Soc. A 2020. [10.1098/rsta.2020.0340](https://doi.org/10.1098/rsta.2020.0340).
- NEXGENNA (Faraday Institution): scaling sustainable hard carbon to kg scale, pouch
  cells at the University of St Andrews scale-up facility, with cost and environmental
  assessment. This is the home of the streetlight demonstrator.
- Dr Kamogelo Modisane works on food-waste-derived hard carbon and African mineral
  feedstocks. Dr Monaly Depala is the corresponding supervisor for the UROP.

## The data approach is already in the field

- From Waste Biomass to Hard Carbon Anodes: Predicting the Relationship between Biomass
  Processing Parameters and Performance. Processes 2023.
  [10.3390/pr11030764](https://doi.org/10.3390/pr11030764). A review of how processing
  parameters map to performance.
- Data-Augmented Machine Learning for Predicting Biomass-Derived Hard Carbon Anode
  Performance. arXiv 2025, [2510.12833](https://arxiv.org/abs/2510.12833).

The group's question, consistency from variable biomass, is already being treated as a
data problem. This repo builds the piece those papers assume: a clean,
provenance-tracked dataset with validation, so the mapping can be learned and audited.

## How this repo fits

hard-carbon-spp pulls synthesis, structure and electrochemistry out of the literature
with a DOI and a quoted source on every value, validates each row against a schema,
and ranks the drivers of capacity and ICE. It holds 27 real rows so far across 17
papers, with cross-study confounders, so it gives direction rather than prediction. It
is infrastructure that grows as more papers and the group's own measurements come in.

## Interview line

Their bottleneck is consistency from variable biomass, which is a
structure-process-property data problem. I built a reproducible pipeline that pulls
that data from the literature with provenance and validation, assembled a clean
dataset, and ranked which synthesis and structural variables drive plateau capacity
and ICE. It is small and the cross-study confounders are real, so I treat it as
direction and as infrastructure that scales with more data, including the group's own.
