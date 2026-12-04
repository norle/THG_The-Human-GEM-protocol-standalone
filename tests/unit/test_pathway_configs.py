"""The legacy endothelial pathway configs shipped in files/pathways/endothelial."""

import json
from pathlib import Path

import pytest

from thg_protocol.pathway.workflow import implement_pathway

ROOT = Path(__file__).resolve().parents[2]
PATHWAYS = ROOT / "files" / "pathways" / "endothelial"
FIXTURE = ROOT / "tests" / "fixtures" / "pathway" / "endothelial_base_metabolites.json"
CONTRACTILE = PATHWAYS / "config_glycocalyx_cytoskeleton_contractile.corrected.json"
V4_REFERENCE = (
    ROOT
    / "runs"
    / "draft-v4-reference"
    / "artifacts"
    / "export-reference"
    / "attempt-0001"
    / "thg-reference.json"
)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _configs():
    return sorted(
        path
        for path in PATHWAYS.rglob("*.json")
        if path.name != "metabolite_id_database.json"
    )


def test_shipped_pathway_configs_load():
    configs = _configs()
    assert len(configs) == 21
    for path in configs:
        config = _load(path)
        assert isinstance(config["compartments"], list), path.name
        assert isinstance(config["metabolites"], dict), path.name
        assert isinstance(config["reactions"], list), path.name


def test_contractile_config_reproduces_legacy_reaction_set():
    config = _load(CONTRACTILE)
    model = _load(FIXTURE)
    before = set(model["compartments"])
    result = implement_pathway(
        model, config, _load(PATHWAYS / "metabolite_id_database.json")
    )
    assert result["status"] == "validated", result["errors"]
    added = {r["id"] for r in result["model"]["reactions"]} - {
        r["id"] for r in model["reactions"]
    }
    assert added == {r["id"] for r in config["reactions"]}
    assert len(added) == 307
    # v5: the cytoskeleton reactions run in the cytosol (no `ck`), as in the
    # v4 reference; amino acids and nucleotides come from its cytosolic pools.
    assert set(result["model"]["compartments"]) - before == {"gl"}
    assert result["imbalanced"] == {}


def test_legacy_contractile_equation_fails_instead_of_dropping_atp():
    # The legacy file lacks a '+' between ATP and H2O in R_Myosin_Contract; the
    # legacy parser skipped both, the standalone parser must report it.
    result = implement_pathway(
        _load(FIXTURE),
        _load(PATHWAYS / "config_glycocalyx_cytoskeleton_contractile.json"),
        _load(PATHWAYS / "metabolite_id_database.json"),
    )
    assert result["status"] == "failed"
    assert any("R_Myosin_Contract" in error for error in result["errors"])


def test_unmatched_pathway_metabolite_fails_with_its_name():
    model = _load(FIXTURE)
    config = {
        "compartments": [{"name": "cytosol", "abbreviation": "c"}],
        "metabolites": {},
        "reactions": [
            {"id": "R_unknown", "equation": "unobtainium[c] --> PAPS[c]"},
        ],
    }
    result = implement_pathway(model, config, {})
    assert result["status"] == "failed"
    assert any("unobtainium[c]" in error for error in result["errors"])
    assert not any(
        m.get("name") == "unobtainium" for m in result["model"]["metabolites"]
    )


@pytest.mark.skipif(not V4_REFERENCE.is_file(), reason="draft v4 reference not built")
def test_pathway_metabolites_resolve_against_reference():
    result = implement_pathway(
        _load(V4_REFERENCE),
        _load(CONTRACTILE),
        _load(PATHWAYS / "metabolite_id_database.json"),
    )
    assert result["status"] == "validated", result["errors"]
