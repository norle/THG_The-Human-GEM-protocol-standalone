"""``publication/scripts/compare_builds.py``: release build against v7."""

import importlib.util
import json
from pathlib import Path

import cobra
import pytest

from thg_protocol.io.models import save_json

SCRIPT = Path(__file__).resolve().parents[2] / "publication/scripts/compare_builds.py"


@pytest.fixture(scope="module")
def compare():
    spec = importlib.util.spec_from_file_location("compare_builds", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _model():
    model = cobra.Model("toy")
    model.add_metabolites(
        [
            cobra.Metabolite("a_c", formula="C", charge=0, compartment="c"),
            cobra.Metabolite("a_e", formula="C", charge=0, compartment="e"),
        ]
    )
    reaction = cobra.Reaction("R1", lower_bound=-1000, upper_bound=1000)
    model.add_reactions([reaction])
    reaction.add_metabolites({"a_c": -1, "a_e": 1})
    reaction.gene_reaction_rule = "G1 or G2"
    reaction.annotation = {"rhea": ["RHEA:1"]}
    model.genes.G1.annotation = {}
    model.compartments = {"c": "Cytosol", "e": ""}
    return model


def _run(compare, tmp_path, change=None):
    a, b = _model(), _model()
    if change:
        change(b)
    pa, pb = save_json(a, tmp_path / "a.json"), save_json(b, tmp_path / "b.json")
    out = tmp_path / "out.json"
    code = compare.main(str(pa), str(pb), str(out))
    return code, json.loads(out.read_text())


def test_identical_models_pass(compare, tmp_path):
    code, result = _run(compare, tmp_path)
    assert code == 0
    assert result["passed"] is True
    assert result["structural"] == {}


def test_changed_bound_fails(compare, tmp_path):
    code, result = _run(
        compare, tmp_path, lambda m: setattr(m.reactions.R1, "lower_bound", 0)
    )
    assert code == 1
    assert result["structural"]["bounds"] == [
        {"id": "R1", "a": [-1000.0, 1000.0], "b": [0.0, 1000.0]}
    ]


def test_changed_gene_annotation_passes_and_is_listed(compare, tmp_path):
    def annotate(model):
        model.genes.G1.annotation = {"hgnc.symbol": "SYM1"}
        model.genes.G1.name = "SYM1"

    code, result = _run(compare, tmp_path, annotate)
    assert code == 0
    assert result["annotations"]["genes"] == ["G1"]


def test_rhea_annotation_and_compartment_name_are_listed_not_failed(compare, tmp_path):
    def fix(model):
        model.reactions.R1.annotation = {"rhea": ["1"]}
        model.compartments = {"c": "Cytosol", "e": "Extracellular"}

    code, result = _run(compare, tmp_path, fix)
    assert code == 0
    assert result["annotations"]["reactions"] == ["R1"]
    assert result["annotations"]["compartment_names"] == {"e": ["", "Extracellular"]}


@pytest.mark.parametrize(
    ("label", "change"),
    [
        ("stoichiometry", lambda m: m.reactions.R1.add_metabolites({"a_c": -1})),
        ("gene_rules", lambda m: setattr(m.reactions.R1, "gene_reaction_rule", "G1")),
        ("formulas", lambda m: setattr(m.metabolites.a_c, "formula", "C2")),
        ("charges", lambda m: setattr(m.metabolites.a_c, "charge", 1)),
    ],
)
def test_structural_differences_fail(compare, tmp_path, label, change):
    code, result = _run(compare, tmp_path, change)
    assert code == 1
    assert [d["id"] for d in result["structural"][label]] == [
        "R1" if label in ("stoichiometry", "gene_rules") else "a_c"
    ]


def test_missing_reaction_fails(compare, tmp_path):
    def add(model):
        model.add_reactions([cobra.Reaction("R2")])

    code, result = _run(compare, tmp_path, add)
    assert code == 1
    assert result["structural"]["reaction_ids"] == {"only_a": [], "only_b": ["R2"]}
