"""Tests for the extraction tooling, synthetic generator, and dataset build.

These check the properties that matter: the LLM tool schema is self-contained,
every synthetic row is schema-valid, the generator actually encodes the known
physics, the curated seed validates, and a build round-trips to a dataset.
"""

import json

from src import seed_curated
from src.analyze import sanity_checks
from src.build_dataset import build, load_jsonl
from src.extract import build_tool, find_doi_in_text
from src.make_synthetic import generate
from src.schema import HardCarbonRecord


def test_tool_schema_is_self_contained():
    tool = build_tool()
    blob = json.dumps(tool)
    assert "$ref" not in blob, "unresolved $ref would break the Anthropic tools API"
    items = tool["input_schema"]["properties"]["samples"]["items"]
    assert "precursor_class" in items["properties"]
    assert "enum" in json.dumps(items["properties"]["precursor_class"])


def test_find_doi_in_text():
    assert find_doi_in_text("see 10.1039/D0EE01363C for details") == "10.1039/D0EE01363C"
    assert find_doi_in_text("no identifier here") is None


def test_every_synthetic_row_validates():
    rows = generate(n=60, seed=1)
    assert len(rows) == 60
    for r in rows:
        r = {k: v for k, v in r.items() if k != "record_id"}
        HardCarbonRecord(**r)  # raises if any row is off-schema
        assert r["origin"] == "synthetic_demo"
        assert r["doi"] == "10.0000/synthetic"
        assert r["verified"] is False


def test_synthetic_encodes_known_physics():
    import pandas as pd
    df = pd.DataFrame(generate(n=200, seed=2))
    # ICE should fall as surface area rises
    assert df.ice_pct.corr(df.bet_ssa_m2g) < -0.4
    # reversible capacity should peak in the middle, not at the extremes
    lo = df[df.pyrolysis_temp_C < 1100].reversible_capacity_mAhg.mean()
    mid = df[df.pyrolysis_temp_C.between(1300, 1600)].reversible_capacity_mAhg.mean()
    hi = df[df.pyrolysis_temp_C > 1800].reversible_capacity_mAhg.mean()
    assert mid > lo and mid > hi
    # plateau capacity also peaks mid/high-T (closed pores form then graphitise away)
    p_lo = df[df.pyrolysis_temp_C < 1100].plateau_capacity_mAhg.mean()
    p_mid = df[df.pyrolysis_temp_C.between(1400, 1700)].plateau_capacity_mAhg.mean()
    p_hi = df[df.pyrolysis_temp_C > 1850].plateau_capacity_mAhg.mean()
    assert p_mid > p_lo and p_mid > p_hi


def test_sanity_harness_passes_on_synthetic():
    import pandas as pd
    syn = pd.DataFrame(generate(n=200, seed=3))
    checks = sanity_checks(syn, pd.DataFrame())
    assert checks["pass"].all(), "mechanistic synthetic data must reproduce all checks"


def test_curated_seed_builds_and_validates(tmp_path):
    out = tmp_path / "curated.jsonl"
    rows = seed_curated.build(out)
    assert len(rows) == 5
    assert all(r["verified"] for r in rows)
    # reload and revalidate
    for r in load_jsonl(out):
        r = {k: v for k, v in r.items() if k != "record_id"}
        HardCarbonRecord(**r)


def test_build_dataset_roundtrips(tmp_path):
    curated = tmp_path / "curated.jsonl"
    seed_curated.build(curated)
    dataset = tmp_path / "dataset.csv"
    review = tmp_path / "to_review.csv"
    build(curated, tmp_path / "missing_native.jsonl",
          tmp_path / "missing_extracted.jsonl", dataset, review)
    import pandas as pd
    df = pd.read_csv(dataset)
    assert len(df) == 5
    assert df["verified"].all()
    assert (df["pyrolysis_temp_C"] >= 1000).all()
