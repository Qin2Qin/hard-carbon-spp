# Field context: sustainable hard carbon for sodium-ion batteries

Background on the science and the literature this repo sits in. Not part of the pipeline.

## Why this field

Sodium-ion batteries are the low-cost, abundant-element alternative to lithium-ion for
grid storage and entry-level EVs. Their anode of choice is hard carbon: disordered,
non-graphitising carbon that stores sodium where graphite cannot. The sustainable
version makes that hard carbon from biomass waste instead of fossil precursors.

The open problem is consistency. Variable biomass gives variable carbon, and turning a
messy feedstock into one reliable anode is what stands between lab results and
industrial scale. That is a structure-process-property mapping problem, and this repo
explores it as a data problem.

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

## The consistency problem (why this exploration exists)

Lignocellulosic biomass varies in cellulose, hemicellulose and lignin content, and
each component pyrolyses differently. Across four common feedstocks the crystalline
cellulose content runs from 20% (rice husk) to 65% (bamboo), and that drives different
microstructures and different capacities from the same furnace program. Reported
carbon yields sit at 30-45%. Getting one consistent anode out of variable feedstock is
the barrier to industrial scale, and it is a mapping from synthesis and structure to
performance. That mapping is what the dataset here is built to test.

## Groups and people working on this

The Titirici group at Imperial College London is one of the central groups on
sustainable hard carbon, and much of the mechanistic and scale-up literature cited here
comes from it.

- Magda Titirici: Chair in Sustainable Energy Materials, moved to Imperial in 2019;
  sustainable carbons for energy storage.
- Heather Au: glucose hydrothermal carbonisation then pyrolysis at 1500 C; lead on the
  revised mechanistic model and a cross-alkali-ion study
  ([10.1002/adma.202304091](https://doi.org/10.1002/adma.202304091)).
- Hande Alptekin: SEI formation in micro-mesoporous hard carbons and the
  structural-changes work.
- Emma Antonio: scaling UK-waste-derived hard carbon, with half-cells, single-layer
  pouch cells, and techno-economic and life-cycle assessment.
- Kamogelo Modisane: food waste (cassava peels, plantain skins) into hard carbon,
  paired with sodium and minerals such as iron and vanadium, for pouch cells.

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

## The field is already going data-driven

The consistency question is increasingly treated as a data problem.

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
The science feeds a live supply chain.

## How this repo fits

hard-carbon-spp is a personal exploration of that structure-process-property question.
It pulls synthesis, structure and electrochemistry out of the literature with a DOI and
a quoted source on every value, validates each row against a schema, and ranks the
drivers of capacity and ICE. It holds 183 real rows across 58 papers, backed by an
858-paper bibliography, with real cross-study confounders, so it gives direction rather
than prediction. The descriptor set it captures is the same one the recent
machine-learning papers use, so it doubles as the clean-data layer those models need.
It grows as more papers come in.
