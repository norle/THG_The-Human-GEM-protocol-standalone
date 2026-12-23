"""β2 with membrane faces, end to end from GO annotations."""

import json

import pytest
from cobra import Metabolite, Model, Reaction
from cobra.io import load_json_model, save_json_model

from thg_protocol.curation.placement import freeze_sides
from thg_protocol.workflow.config import ConfigError, load_workflow_config
from thg_protocol.workflow.runner import WorkflowError, get_status, start

GRAPH = {
    "GO:0016020": {"name": "membrane", "parents": []},
    "GO:0005829": {"name": "cytosol", "parents": []},
    "GO:0005739": {"name": "mitochondrion", "parents": []},
    "GO:0005758": {
        "name": "mitochondrial intermembrane space",
        "parents": [{"relation": "part_of", "id": "GO:0005739"}],
    },
    "GO:0005759": {
        "name": "mitochondrial matrix",
        "parents": [{"relation": "part_of", "id": "GO:0005739"}],
    },
    "GO:0005743": {
        "name": "mitochondrial inner membrane",
        "parents": [
            {"relation": "is_a", "id": "GO:0016020"},
            {"relation": "part_of", "id": "GO:0005739"},
        ],
    },
}
PROTEINS = [
    {
        "primaryAccession": accession,
        "uniProtKBCrossReferences": [
            {
                "database": "Ensembl",
                "properties": [
                    {"key": "GeneId", "value": accession.replace("P_", "G_")}
                ],
            }
        ],
        "features": [
            {
                "type": "Topological domain",
                "description": domain,
                "location": {"start": {"value": 1}, "end": {"value": 200}},
            },
            {
                "type": "Active site",
                "location": {"start": {"value": 9}, "end": {"value": 9}},
            },
        ],
    }
    for accession, domain in (
        ("P_MAT", "Mitochondrial matrix"),
        ("P_IMS", "Mitochondrial intermembrane"),
    )
]


def configuration(tmp_path, inner="GO:0005758", **changes):
    model = Model("faces")
    left = Metabolite("left_c", formula="C", charge=0, compartment="c")
    right = Metabolite("right_c", formula="C", charge=0, compartment="c")
    for reaction_id, gene in (("R_MAT", "G_MAT"), ("R_IMS", "G_IMS")):
        reaction = Reaction(reaction_id, lower_bound=0, upper_bound=1000)
        reaction.add_metabolites(
            {left: -1, right: 1} if gene == "G_MAT" else {right: -1, left: 1}
        )
        reaction.gene_reaction_rule = gene
        model.add_reactions([reaction])
    save_json_model(model, tmp_path / "beta1.json")
    (tmp_path / "goa.gaf").write_text(
        "".join(
            "\t".join(
                ["UniProt", f"P_{x}", f"G_{x}", "", "GO:0005743", "PMID:1", "IDA"]
                + ["", "C"]
                + [""] * 5
                + ["GOA"]
            )
            + "\n"
            for x in ("MAT", "IMS")
        )
    )
    (tmp_path / "sides.json").write_text(json.dumps(freeze_sides(PROTEINS)))
    beta2 = {
        "input_model": str(tmp_path / "beta1.json"),
        "external_beta1_equivalent": True,
        "compartments": {"c": "cytosol", "m": "mitochondria", "i": "inner"},
        "compartment_go_terms": {
            "c": "GO:0005829",
            "m": "GO:0005739",
            "i": inner,
        },
        "go_graph": GRAPH,
        "membrane_sides": str(tmp_path / "sides.json"),
        "location_sources": ["goa"],
        "go_annotation_file": str(tmp_path / "goa.gaf"),
        "run_solver_checks": False,
        "energy_cycle_gate": False,
        **changes,
    }
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "beta2",
                "run": {"name": "faces", "output_dir": str(tmp_path / "run")},
                "beta2": {k: v for k, v in beta2.items() if v is not None},
            }
        )
    )
    return path


def exported(run):
    outputs = get_status(run)["steps"]["export-beta2"]["outputs"]
    path = next(item["path"] for item in outputs if item["role"] == "model")
    return load_json_model(str(run / path))


def test_inner_membrane_enzymes_split_by_the_side_they_face(tmp_path):
    start(configuration(tmp_path))
    placed = {
        reaction.gene_reaction_rule: reaction.compartments
        for reaction in exported(tmp_path / "run").reactions
        if reaction.id.startswith("THG")
    }
    assert placed == {"G_MAT": {"m"}, "G_IMS": {"i"}}


def test_a_membrane_configured_as_a_volume_stops_the_run(tmp_path):
    with pytest.raises(WorkflowError, match="is a membrane"):
        start(configuration(tmp_path, inner="GO:0005743"))


def test_without_side_evidence_older_configurations_run_unchanged(tmp_path, caplog):
    start(configuration(tmp_path, inner="GO:0005743", membrane_sides=None))
    placed = {
        reaction.gene_reaction_rule: reaction.compartments
        for reaction in exported(tmp_path / "run").reactions
        if reaction.id.startswith("THG")
    }
    assert placed == {"G_MAT": {"i"}, "G_IMS": {"i"}}
    assert "is a membrane" in caplog.text


def test_compartment_types_are_checked_when_the_config_loads(tmp_path):
    for types, message in (
        ({"q": "volume"}, "keys must exist"),
        ({"i": "surface"}, "resident species"),
        ({"i": "tube"}, "volume or a surface"),
    ):
        path = configuration(tmp_path, compartment_types=types)
        with pytest.raises(ConfigError, match=message):
            load_workflow_config(path)
