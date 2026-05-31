"""Native literature extractions: rows read directly from the local PDFs by the
agent (Claude Code), not via an external API.

Same discipline as seed_curated.py: every value is quoted from the paper text in
provenance_quote, anything not clearly stated is null (e.g. cell type left null
when the abstract did not state it; "initial discharge" capacity is not recorded
as reversible capacity). verified=False, because these still want a human eyeball
against the source. The point is real, traceable rows at speed, with the model's
judgement applied to the messy distinctions an API call would flatten.

Run:  python -m src.seed_literature   ->  data/native_extracted.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

from .schema import HardCarbonRecord

# Each dict is one reported sample. Grouped by paper for readability.
LITERATURE: list[dict] = [

    # --- Pinecone HC, Zhang et al., RSC Adv. 2017, 10.1039/c7ra07231g ---
    dict(doi="10.1039/c7ra07231g",
         title="Pinecone biomass-derived hard carbon anodes for high-performance sodium-ion batteries",
         year=2017, precursor="pinecone", precursor_class="biomass-other",
         pyrolysis_temp_C=1400.0, pyrolysis_dwell_h=2.0, heating_rate_C_min=5.0,
         cell_type="half", current_density_mAg=30.0,
         electrolyte="1 M NaClO4 in EC/DEC (1:1 v/v)", bet_ssa_m2g=40.0,
         reversible_capacity_mAhg=370.0, ice_pct=85.4,
         source_table_or_figure="text; Table 1",
         verified=False, extraction_confidence=0.85,
         provenance_quote=("'The PHC carbonized at 1400 C ... reversible capacity of 370 "
                           "mA h g-1 (third cycle) at 30 mA g-1 ... ICE 85.4%.' Table 1 "
                           "SBET series (500-1600 C: 393/557/400/395/239/75/40/4 m2 g-1) "
                           "gives PHC-1400 = 40 m2 g-1. Half cells, 1 M NaClO4 in EC/DEC.")),

    # --- Rosewood low-T closed pore, Sustainable Energy 2022, 10.1002/sus2.60 ---
    dict(doi="10.1002/sus2.60",
         title="Regulating closed pore structure enables significantly improved sodium storage for hard carbon pyrolyzing at relatively low temperature",
         year=2022, precursor="waste rosewood (chemically treated, ChT-1100)",
         precursor_class="biomass-other",
         pyrolysis_temp_C=1100.0, d002_nm=0.386, current_density_mAg=20.0,
         reversible_capacity_mAhg=326.0,
         closed_pore_note="closed pore volume 0.055 cm3/g (Table 1)",
         source_table_or_figure="Abstract; Table 1",
         verified=False, extraction_confidence=0.85,
         provenance_quote=("'the optimum sample exhibits a high capacity of 326 mAh/g "
                           "at 20 mA/g'. Table 1: ChT-1100 d002 0.386 nm, closed pore "
                           "volume 0.055 cm3/g. Cell type not stated in abstract -> null.")),
    dict(doi="10.1002/sus2.60",
         title="Regulating closed pore structure enables significantly improved sodium storage for hard carbon pyrolyzing at relatively low temperature",
         year=2022, precursor="waste rosewood (untreated, UnT-1100)",
         precursor_class="biomass-other",
         pyrolysis_temp_C=1100.0, d002_nm=0.379,
         closed_pore_note="closed pore volume 0.039 cm3/g (Table 1); untreated reference",
         source_table_or_figure="Table 1",
         verified=False, extraction_confidence=0.8,
         cycling_note="untreated reference; only its 5000 mA/g rate capacity (33 mAh/g) is given, not a low-rate value -> capacity null",
         provenance_quote=("Table 1: UnT-1100 d002 0.379 nm, closed pore volume 0.039 "
                           "cm3/g. The chemically-treated ChT-1100 widens to 0.386 nm.")),

    # --- Waste wood closed pore, Nat. Commun. 2023, 10.1038/s41467-023-39637-5 ---
    dict(doi="10.1038/s41467-023-39637-5",
         title="Revealing the closed pore formation of waste wood-derived hard carbon for advanced sodium-ion battery",
         year=2023, precursor="waste wood (high-cellulose, H-1500)",
         precursor_class="biomass-other",
         pyrolysis_temp_C=1500.0, current_density_mAg=20.0,
         reversible_capacity_mAhg=430.0, plateau_capacity_mAhg=293.0,
         source_table_or_figure="Abstract",
         verified=False, extraction_confidence=0.8,
         provenance_quote=("'The optimized sample demonstrates a high reversible "
                           "capacity of 430 mAh g-1 at 20 mA g-1 (plateau capacity of "
                           "293 mAh g-1 for the second cycle)'. Samples formed at 1500 C.")),

    # --- Lignin vs cellulose from larch (DES), Energy Mater. 2025, 10.20517/energymater.2025.08 ---
    dict(doi="10.20517/energymater.2025.08",
         title="Partially graphitic structure-assisted hard carbon derived from lignin for sodium-ion battery anodes",
         year=2025, precursor="lignin (larch wood, DES-separated, LF-1300C)",
         precursor_class="lignin",
         pyrolysis_temp_C=1300.0, d002_nm=0.43, ice_pct=74.0,
         source_table_or_figure="Abstract",
         verified=False, extraction_confidence=0.75,
         cycling_note="initial discharge capacity 350 mAh/g (1st cycle, not reversible)",
         provenance_quote=("'LF-1300C ... interlayer spacing of approximately 0.43 nm ... "
                           "initial discharge capacity and Coulombic efficiency (350 mAh/g "
                           "and 74%)'. Reversible capacity not separately stated -> null.")),
    dict(doi="10.20517/energymater.2025.08",
         title="Partially graphitic structure-assisted hard carbon derived from lignin for sodium-ion battery anodes",
         year=2025, precursor="cellulose (larch wood, DES-separated, CF-1300C)",
         precursor_class="cellulose",
         pyrolysis_temp_C=1300.0, ice_pct=71.0,
         source_table_or_figure="Abstract",
         verified=False, extraction_confidence=0.75,
         cycling_note="initial discharge capacity 331 mAh/g (1st cycle, not reversible)",
         provenance_quote=("'CF-1300C (331 mAh/g and 71%, respectively)'. Initial "
                           "discharge, not reversible -> reversible null.")),

    # --- Cyclodextrin closed pores, ChemElectroChem 2025, 10.1002/celc.202500241 ---
    dict(doi="10.1002/celc.202500241",
         title="Controlling and understanding the impact of closed pore size on sodium storage in hard carbons via controlled pyrolysis of molecular precursors",
         year=2025, precursor="cyclodextrin (alpha/beta/gamma)", precursor_class="sugar",
         reversible_capacity_mAhg=289.0,
         source_table_or_figure="text (GCPL results)",
         verified=False, extraction_confidence=0.6,
         cycling_note="ICE >85%, CE 98%; CD series pyrolysed 1100/1400/1700 C, per-sample temp not pinned from text",
         provenance_quote=("'Galvanostatic ... measurements ... lead to reversible "
                           "capacities up to 289 mAh g-1, an ICE of >85%, and a CE of "
                           "98%.' Specific temp for the best sample not isolated -> null.")),

    # --- Industrial lignin, robust SEI, Carbon Energy 2024, 10.1002/cey2.538 ---
    dict(doi="10.1002/cey2.538",
         title="Lignin-derived hard carbon anode with a robust solid electrolyte interphase for boosted sodium storage performance",
         year=2024, precursor="industrial lignin (H-1400BW)", precursor_class="lignin",
         pyrolysis_temp_C=1400.0, reversible_capacity_mAhg=359.0,
         source_table_or_figure="text; Fig. 3",
         verified=False, extraction_confidence=0.7,
         cycling_note="best sample H-1400BW; 400 stable cycles",
         provenance_quote=("'sodium storage capabilities of lignin-derived hard carbon "
                           "(H-1400BW: 359 mAh g-1)'; 'a high temperature of 1400 C is "
                           "beneficial'. Current density / cell not stated here -> null.")),

    # --- F-doped hard carbon, Carbon Energy 2024, 10.1002/cey2.503 ---
    dict(doi="10.1002/cey2.503",
         title="Regulating solid electrolyte interphase film on fluorine-doped hard carbon anode for sodium-ion battery",
         year=2024, precursor="fluorine-doped hard carbon (optimized)",
         precursor_class="non-biomass",
         cell_type="half", current_density_mAg=20.0, reversible_capacity_mAhg=434.53,
         source_table_or_figure="text",
         verified=False, extraction_confidence=0.7,
         closed_pore_note="d002 series: PHC 0.371, FHCT1 0.388, FHCT2 0.390, FHCT3 0.397 nm (rises with F)",
         provenance_quote=("'the optimized sample with the appropriate F-doping content "
                           "exhibits the best ... high capacity (434.53 mA h g-1 at 20 "
                           "mA g-1)'; 'half coin cells using Na metal'. Which FHCT is "
                           "the optimum not pinned -> d002 left null.")),

    # --- Filter-paper micro-nano HC, Sci. Rep. 2016, 10.1038/srep35620 ---
    dict(doi="10.1038/srep35620",
         title="Micro-nano structure hard carbon as a high performance anode material for sodium-ion batteries",
         year=2016, precursor="filter paper (cellulose)", precursor_class="cellulose",
         current_density_mAg=20.0, reversible_capacity_mAhg=286.0, ice_pct=80.0,
         source_table_or_figure="Abstract",
         verified=False, extraction_confidence=0.6,
         cycling_note="286 mAh/g retained after 100 cycles at 20 mA/g; first pyrolysis 800 C, final carbonisation temp not in text -> temp null",
         provenance_quote=("'first-cycle Coulomb efficiency as high as 80% and 286 mAh "
                           "g-1 after 100 cycles ... at 20 mA g-1'. ICE recorded as 80 "
                           "(stated as 'above 80%').")),

    # --- Biomass HC d002 series, Energy Technol. 2021, 10.1002/ente.202000730 ---
    dict(doi="10.1002/ente.202000730",
         title="A stable biomass-derived hard carbon anode for high-performance sodium-ion full battery",
         year=2021, precursor="biomass (unspecified, HC-900)", precursor_class="biomass-other",
         pyrolysis_temp_C=900.0, d002_nm=0.3828, current_density_mAg=25.0,
         source_table_or_figure="text; Fig. 1",
         verified=False, extraction_confidence=0.7,
         provenance_quote=("'The values of d002 are 0.3828, 0.3768, and ...' for HC-900, "
                           "HC-1000, HC-1100; tested at 25 mA g-1. Per-sample capacity "
                           "not in the read text -> null.")),
    dict(doi="10.1002/ente.202000730",
         title="A stable biomass-derived hard carbon anode for high-performance sodium-ion full battery",
         year=2021, precursor="biomass (unspecified, HC-1000)", precursor_class="biomass-other",
         pyrolysis_temp_C=1000.0, d002_nm=0.3768, current_density_mAg=25.0,
         source_table_or_figure="text; Fig. 1",
         verified=False, extraction_confidence=0.7,
         provenance_quote=("'The values of d002 are 0.3828, 0.3768 ...' -> HC-1000 d002 "
                           "0.3768 nm; tested at 25 mA g-1. Capacity not in read text -> null.")),

    # --- Vanadium-modified glucose HC spheres, Carbon Energy 2022, 10.1002/cey2.191 ---
    dict(doi="10.1002/cey2.191",
         title="Vanadium-modified hard carbon spheres with sufficient pseudographitic domains as high-performance anode for sodium-ion batteries",
         year=2022, precursor="glucose (vanadium-modified, HC/VC-1300)", precursor_class="sugar",
         pyrolysis_temp_C=1300.0, cell_type="half", current_density_mAg=50.0,
         electrolyte="1 M NaClO4 in PC + 5% FEC", reversible_capacity_mAhg=420.0,
         source_table_or_figure="text",
         verified=False, extraction_confidence=0.7,
         closed_pore_note="interlayer spacing 0.36-0.40 nm (range, not per-sample)",
         provenance_quote=("'the HC/VC-1300 electrode exhibits ... a high capacity of 420 "
                           "mAh g-1 at 50 mA g-1'; '2032-type coin half cells with metallic "
                           "sodium foil'; '1 M NaClO4 in PC with 5% FEC'. V-modified glucose HC.")),

    # --- Semicoke (coal) HC, oxidation-crosslinking, Carbon Energy 2024, 10.1002/cey2.584 ---
    dict(doi="10.1002/cey2.584",
         title="Enhancing the electrochemical performance of semicoke-based hard carbon anode through oxidation-crosslinking strategy for low-cost sodium-ion batteries",
         year=2024, precursor="semicoke (coal, oxidation-crosslinked)", precursor_class="non-biomass",
         reversible_capacity_mAhg=307.0, ice_pct=81.0,
         source_table_or_figure="Abstract",
         verified=False, extraction_confidence=0.7,
         closed_pore_note="low-voltage plateau capacity increased 2.5x vs unmodified semicoke",
         provenance_quote=("'The optimized semicoke-based hard carbon shows both a high "
                           "initial Coulombic efficiency of 81% and a specific capacity of "
                           "307 mAh g-1'. Carbonisation temp / current not stated here -> null.")),

    # --- Sucrose HC temperature series, J. Mater. Chem. A 2016, 10.1039/c6ta04273b ---
    # A clean single-study volcano: capacity peaks at 1600 C, declines by 2000 C.
    dict(doi="10.1039/c6ta04273b",
         title="Combination of solid state NMR and DFT calculation to elucidate the state of sodium in hard carbon electrodes",
         year=2016, precursor="sucrose (HC-700)", precursor_class="sugar",
         pyrolysis_temp_C=700.0, reversible_capacity_mAhg=193.0,
         source_table_or_figure="text; Table 1",
         verified=False, extraction_confidence=0.8,
         cycling_note="initial irreversible capacity 98 mAh/g (ICE not recorded to avoid deriving it)",
         provenance_quote=("'The HC samples were prepared from sucrose'; 'The total charge "
                           "(desodiation) capacity of the cell of HC-700 is 193 mA h g-1.'")),
    dict(doi="10.1039/c6ta04273b",
         title="Combination of solid state NMR and DFT calculation to elucidate the state of sodium in hard carbon electrodes",
         year=2016, precursor="sucrose (HC-1600)", precursor_class="sugar",
         pyrolysis_temp_C=1600.0, reversible_capacity_mAhg=302.0,
         source_table_or_figure="text; Table 1",
         verified=False, extraction_confidence=0.8,
         cycling_note="initial irreversible capacity 64 mAh/g",
         provenance_quote="'The highest capacity of 302 mA h g-1 was achieved for a HC-1600 cell.'"),
    dict(doi="10.1039/c6ta04273b",
         title="Combination of solid state NMR and DFT calculation to elucidate the state of sodium in hard carbon electrodes",
         year=2016, precursor="sucrose (HC-2000)", precursor_class="sugar",
         pyrolysis_temp_C=2000.0, reversible_capacity_mAhg=139.0,
         source_table_or_figure="text; Table 1",
         verified=False, extraction_confidence=0.8,
         cycling_note="initial irreversible capacity 45 mAh/g; over-ordering above 1600 C cuts capacity",
         provenance_quote="'At HC-2000, the desodiation capacity decreased considerably to 139 mA h g-1.'"),

    # --- Ultra-microporous HC, Nano-Micro Lett. 2021, 10.1007/s40820-020-00587-y ---
    dict(doi="10.1007/s40820-020-00587-y",
         title="From micropores to ultra-micropores inside hard carbon: toward enhanced capacity in sodium-ion storage",
         year=2021, precursor="carbon via molten diffusion-carbonization (LCGC)",
         precursor_class="non-biomass",
         current_density_mAg=30.0, bet_ssa_m2g=48.0,
         reversible_capacity_mAhg=346.0, ice_pct=80.6,
         closed_pore_note="~90% of capacity below 1 V (ultra-micropores, high plateau)",
         source_table_or_figure="Abstract; text",
         verified=False, extraction_confidence=0.6,
         cycling_note="carbonisation temperature not isolated from read text -> temp null",
         provenance_quote=("'the designed carbon anode displays an enhanced capacity of 346 "
                           "mAh g-1 at 30 mA g-1 with a high ICE value of ~80.6% and most of "
                           "the capacity (~90%) is below 1 V'; 'SBET ... reduced ... to 48 "
                           "m2 g-1' for the designed ultra-microporous carbon (N2).")),

    # --- Electrolyte-desolvation HC, Nat. Commun. 2024, 10.1038/s41467-024-47522-y ---
    dict(doi="10.1038/s41467-024-47522-y",
         title="Consummating ion desolvation in hard carbon anodes for reversible sodium storage",
         year=2024, precursor="hard carbon (electrolyte-optimised)", precursor_class="non-biomass",
         cell_type="half", current_density_mAg=20.0,
         reversible_capacity_mAhg=311.0, ice_pct=98.21,
         source_table_or_figure="text",
         verified=False, extraction_confidence=0.55,
         cycling_note="ICE is electrolyte-/aging-engineered, not structural -> outlier vs the SSA-ICE trend",
         provenance_quote=("'the average ICE reaches 98.21% ... at 20 mA g-1'; 'a high "
                           "reversible capacity of 311.0 mAh g-1 based on the anode mass'.")),

    # --- Review-cited rows: number stated by the review, original work referenced. Flagged. ---
    dict(doi="10.20517/energymater.2024.63",
         title="A review of the preparation and characterization techniques for closed pores in hard carbon and their functions in sodium-ion batteries",
         year=2024, precursor="phenolic resin (PF-HCS, cited in review)", precursor_class="non-biomass",
         pyrolysis_temp_C=1250.0, reversible_capacity_mAhg=311.0,
         source_table_or_figure="review text (cited work)",
         verified=False, extraction_confidence=0.5,
         cycling_note="review-cited result (phenolic resin HC microspheres, Wang et al.), not the review's own measurement",
         provenance_quote="Review: 'The PF-HCSs carbonized at 1,250 C achieve a reversible capacity of up to 311 mAh g-1.'"),
    dict(doi="10.20517/energymater.2024.63",
         title="A review of the preparation and characterization techniques for closed pores in hard carbon and their functions in sodium-ion batteries",
         year=2024, precursor="polymer (MW-HC, microwave pyrolysis, cited in review)", precursor_class="non-biomass",
         pyrolysis_temp_C=900.0, reversible_capacity_mAhg=344.0,
         source_table_or_figure="review text (cited work)",
         verified=False, extraction_confidence=0.5,
         cycling_note="review-cited result (microwave-pyrolysis HC), not the review's own measurement",
         provenance_quote="Review: 'MW-HC carbonized at 900 C exhibited a reversible specific capacity of 344 mAh g-1.'"),
    dict(doi="10.1002/cey2.196",
         title="Understanding of the sodium storage mechanism in hard carbon anodes",
         year=2022, precursor="hard carbon (cited in review)", precursor_class="non-biomass",
         pyrolysis_temp_C=1500.0, reversible_capacity_mAhg=386.0,
         source_table_or_figure="review text (cited work)",
         verified=False, extraction_confidence=0.5,
         cycling_note="review-cited result; precursor not isolated from the read text",
         provenance_quote="Review: 'after carbonization at 1500 C, the hard carbon anode delivered a larger reversible capacity of 386 mAh g-1'."),
]


def build(out_path: Path = Path("data/native_extracted.jsonl")) -> list[dict]:
    rows = []
    for rec in LITERATURE:
        rec.setdefault("origin", "literature_extraction")
        model = HardCarbonRecord(**rec)        # validate every row
        d = model.model_dump()
        d["record_id"] = model.record_id()
        rows.append(d)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} native-extracted rows to {out_path}")
    return rows


if __name__ == "__main__":
    build()
