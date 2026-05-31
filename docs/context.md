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

## The science

Sodium stores in hard carbon in two regimes: a sloping region (adsorption at defects,
edges and surfaces, plus some intercalation) and a low-voltage plateau (pore-filling
in closed nanopores). The plateau sets energy density and depends on closed
nanoporosity and a low interlayer spacing. Pyrolysis temperature is the main control:
it anneals out defects, collapses surface area, contracts d002, and grows closed
pores, so capacity peaks around 1300-1600 C. A 2025 update (enhanced three-stage
model, [10.1039/D4EE06029F](https://doi.org/10.1039/D4EE06029F)) refines the plateau
into accumulation then pore-filling and argues intercalation plays a minor role. This
repo's model uses the established two-reservoir picture as its baseline.

## The consistency problem (why the project exists)

Lignocellulosic biomass varies in cellulose, hemicellulose and lignin content, and
each component pyrolyses differently. Across four common feedstocks the crystalline
cellulose content runs from 20% (rice husk) to 65% (bamboo), and that drives different
microstructures and different capacities from the same furnace program. Reported
carbon yields sit at 30-45%. Getting one consistent anode out of variable feedstock is
the barrier to industrial scale, and it is a mapping from synthesis and structure to
performance. This is the second UROP component.

## The group's people and work

- Prof Magda Titirici: Chair in Sustainable Energy Materials, moved to Imperial in 2019.
- Dr Heather Au: glucose hydrothermal carbonisation then pyrolysis at 1500 C; lead on
  the revised mechanistic model (Wakeham award 2022) and the cross-alkali-ion study
  ([10.1002/adma.202304091](https://doi.org/10.1002/adma.202304091)).
- Hande Alptekin: SEI formation in micro-mesoporous hard carbons and the
  structural-changes work.
- Emma Antonio: scaling UK-waste-derived hard carbon toward a spin-out, with half-cells,
  single-layer pouch cells, and techno-economic and life-cycle assessment.
- Dr Monaly Depala: Materials PhD at Imperial, won best scientific content of a lecture
  at the 2024 Postgraduate Research Day; the corresponding supervisor for the UROP.
- Dr Kamogelo Modisane: food waste (cassava peels, plantain skins) into hard carbon,
  paired with sodium and African minerals such as iron and vanadium, for pouch cells.

Selected papers (DOIs):

- Au, Alptekin, Titirici et al. A revised mechanistic model for sodium insertion in
  hard carbons. Energy Environ. Sci. 2020.
  [10.1039/D0EE01363C](https://doi.org/10.1039/D0EE01363C). The adsorption-then-pore-
  filling model and the closed-pore / plateau link this repo uses as ground truth.
- Xie, Titirici et al. Hard-soft carbon composite anodes with synergistic sodium
  storage. Adv. Funct. Mater. 2019. [10.1002/adfm.201901072](https://doi.org/10.1002/adfm.201901072).
  282 mAh/g at 80% ICE at only 1000 C, from biomass and oil waste, by tuning the
  hard-to-soft ratio.
- Guo, Au, Titirici et al. Sustainable hard carbon for Na-ion batteries: from
  laboratory to upscaling. Batteries & Supercaps 2025.
  [10.1002/batt.202400428](https://doi.org/10.1002/batt.202400428).
- Hard carbon life cycle assessment. Phil. Trans. R. Soc. A 2020.
  [10.1098/rsta.2020.0340](https://doi.org/10.1098/rsta.2020.0340).
- NEXGENNA (Faraday Institution): scaling sustainable hard carbon to kg scale, pouch
  cells at the University of St Andrews facility, with cost and environmental assessment.

## The data approach is already in the field

The group's question is being treated as a data problem.

- Machine learning prediction of reversible capacities of a biomass-derived hard carbon
  anode. RSC Sustainability 2025. [10.1039/D5SU00360A](https://doi.org/10.1039/d5su00360a).
  XGBoost reaches R² 0.854 for capacity.
- A two-step framework infers the structural descriptors (SSA, d002, ID/IG, La, Lc)
  from biomass composition and thermal parameters, then predicts performance from those
  plus current density.
- From Waste Biomass to Hard Carbon Anodes: Predicting the Relationship between Biomass
  Processing Parameters and Performance. Processes 2023.
  [10.3390/pr11030764](https://doi.org/10.3390/pr11030764).

Those models need clean, labelled rows. This repo builds that layer: every value
carries a DOI and a quoted source, every row validates against a schema, and the
descriptor set it captures (pyrolysis temperature, d002, ID/IG, BET area, cell type,
current density, capacity, ICE) is the same set those models use.

## Commercial context

Hard carbon is the anode across commercial sodium-ion cells. CATL's Naxtra (announced
2025, mass production planned) uses a hard carbon anode at 175 Wh/kg. Faradion reaches
160 Wh/kg with hard carbon. HiNa uses an anthracite-based carbon. Full cells pairing
hard carbon with layered-oxide or Prussian-blue cathodes reach roughly 200-235 Wh/kg.
The group's work feeds a live supply chain.

## How this repo fits

hard-carbon-spp pulls synthesis, structure and electrochemistry out of the literature
with a DOI and a quoted source on every value, validates each row against a schema, and
ranks the drivers of capacity and ICE. It holds 27 real rows so far across 17 papers,
backed by an 858-paper bibliography, with cross-study confounders, so it gives
direction rather than prediction. It grows as more papers and the group's own
measurements come in.

## Interview line

Their bottleneck is consistency from variable biomass, which is a
structure-process-property data problem. I built a reproducible pipeline that pulls
that data from the literature with provenance and validation, assembled a clean
dataset, and ranked which synthesis and structural variables drive plateau capacity and
ICE. It is small and the cross-study confounders are real, so I treat it as direction
and as infrastructure that scales with more data, including the group's own. The same
descriptor set the recent ML papers use is what the schema captures, so the dataset is
the clean-data layer those models need.
