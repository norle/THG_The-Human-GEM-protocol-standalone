import json

import cobra
from cobra.io import write_sbml_model

import thg_protocol.pathway as pathway
from thg_protocol.pathway.workflow import implement_pathway


def test_pathway_api_exposes_legacy_public_helper_names():
    assert "add_compartment" in pathway.__all__
    assert "check_pathway_exists" in pathway.__all__
    assert "get_next_metabolite_id" in pathway.__all__
    assert "get_next_reaction_id" in pathway.__all__


def test_pathway_helpers_preserve_current_pure_behavior():
    model = {
        "compartments": {"c": "cytosol"},
        "metabolites": [
            {"id": "MAM00001c", "compartment": "c"},
            {"id": "MAM00027gc", "compartment": "gc"},
        ],
        "reactions": [
            {"id": "MAR00002", "metabolites": {"MAM00027gc": -1.0}},
            {"id": "MAR00009", "metabolites": {"MAM00001c": 1.0}},
        ],
    }

    updated_model, used_abbrev, already_existed = pathway.add_compartment(
        model, "gc", "glycocalyx"
    )

    assert updated_model is model
    assert used_abbrev == "gc"
    assert already_existed is False
    assert model["compartments"]["gc"] == "glycocalyx"
    assert pathway.get_next_metabolite_id(model) == "MAM00028"
    assert pathway.get_next_reaction_id(model) == "MAR00010"
    assert pathway.check_pathway_exists(model, "gc") == {
        "has_compartment": True,
        "compartment": "glycocalyx",
        "metabolite_count": 1,
        "reaction_count": 1,
        "metabolites": ["MAM00027gc"],
        "reactions": ["MAR00002"],
    }


def test_pathway_file_workflow_accepts_sbml_model_input(tmp_path):
    model_path = tmp_path / "model.xml"
    write_sbml_model(cobra.Model("source"), model_path)
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"compartments": []}), encoding="utf-8")
    database_path = tmp_path / "database.json"
    database_path.write_text("{}", encoding="utf-8")
    output_path = tmp_path / "output.json"

    result = pathway.implement_pathway_files(
        model_path, config_path, database_path, output_path
    )

    assert result["status"] == "validated"
    assert output_path.is_file()


def test_find_metabolite_robust_can_copy_formula_match_to_target_compartment():
    model = {
        "compartments": {"c": "cytosol", "gc": "glycocalyx"},
        "metabolites": [
            {
                "id": "MAM01234c",
                "name": "Example metabolite",
                "compartment": "c",
                "formula": "C2H4O2",
                "charge": -1,
                "annotation": {"kegg.compound": "C00001", "chebi": "123"},
            },
        ],
        "reactions": [],
    }

    metabolite = pathway.find_metabolite_robust(
        model,
        "example metabolite",
        {},
        compartment="gc",
        auto_create=True,
    )

    assert metabolite == {
        "id": "MAM01234gc",
        "name": "Example metabolite",
        "compartment": "gc",
        "formula": "C2H4O2",
        "charge": -1,
        "annotation": {"kegg.compound": "C00001", "chebi": "123"},
    }
    assert len(model["metabolites"]) == 2


def _named(identifier, name, compartment="c", formula="C2H5NO2"):
    return {
        "id": identifier,
        "name": name,
        "compartment": compartment,
        "formula": formula,
        "charge": 0,
    }


def test_find_metabolite_robust_refuses_a_name_inside_a_longer_name():
    # "L-glycine" is a substring of "Acetyl-Glycine"; that is not glycine.
    model = {"metabolites": [_named("MAM03397c", "Acetyl-Glycine", formula="C4H6NO3")]}

    assert pathway.find_metabolite_robust(model, "L-glycine", {}, "c") is None


def test_find_metabolite_robust_matches_a_bracketed_model_name():
    # Equations cannot spell "[...]", so "[myosin light chain]" is written bare.
    model = {
        "metabolites": [
            _named("MAM00191c", "[myosin light chain]-phosphate"),
            _named("MAM00190c", "[myosin light chain]"),
        ]
    }

    metabolite = pathway.find_metabolite_robust(model, "myosin light chain", {}, "c")

    assert metabolite["id"] == "MAM00190c"


def test_find_metabolite_robust_refuses_an_ambiguous_bracketed_name():
    model = {
        "metabolites": [
            _named("MAM00001c", "[x]", formula="C1"),
            _named("MAM00002c", "[X]", formula="C2"),
        ]
    }

    assert pathway.find_metabolite_robust(model, "x", {}, "c") is None


def test_parse_reaction_equation_preserves_names_with_plus_signs():
    parsed = pathway.parse_reaction_equation("2 ATP[c] + H+[m] <=> ADP[c] + H2O[m]")

    assert parsed == {
        "reversible": True,
        "terms": [
            {"name": "ATP", "compartment": "c", "stoich": -2.0},
            {"name": "H+", "compartment": "m", "stoich": -1.0},
            {"name": "ADP", "compartment": "c", "stoich": 1.0},
            {"name": "H2O", "compartment": "m", "stoich": 1.0},
        ],
    }


def test_parse_universal_reaction_resolves_model_metabolites():
    model = {
        "compartments": {"c": "cytosol"},
        "metabolites": [
            {"id": "MAM00001c", "name": "ATP", "compartment": "c"},
            {"id": "MAM00002c", "name": "ADP", "compartment": "c"},
        ],
        "reactions": [],
    }

    reaction = pathway.parse_universal_reaction("2 ATP[c] --> ADP[c]", model, {})

    assert reaction == {
        "metabolites": {"MAM00001c": -2.0, "MAM00002c": 1.0},
        "reversible": False,
    }


def test_pathway_configuration_helpers_select_and_translate_without_mutation():
    config = {
        "metabolites": {
            "specific": {
                "Example": {"compartment": "gl", "formula": "C2"},
                "Other": {"compartment": "c", "formula": "C3"},
            }
        }
    }

    selected = pathway.select_pathway_metabolites(
        config, "specific", "gc", {"gl": "gc"}
    )

    assert selected == {"Example": {"compartment": "gl", "formula": "C2"}}
    assert config["metabolites"]["specific"]["Example"]["compartment"] == "gl"
    assert (
        pathway.substitute_compartment_abbreviations("A[gl] --> B[c]", {"gl": "gc"})
        == "A[gc] --> B[c]"
    )


def test_build_reaction_from_config_maps_optional_fields():
    reaction = pathway.build_reaction_from_config(
        {
            "id": "MAR00001",
            "name": "Example",
            "gpr": "geneA",
            "notes": "A note",
            "ec": "1.2.3.4",
            "sbo": "SBO:0000176",
        },
        {"metabolites": {"MAM00001c": -1.0}},
    )

    assert reaction == {
        "id": "MAR00001",
        "name": "Example",
        "metabolites": {"MAM00001c": -1.0},
        "lower_bound": 0.0,
        "upper_bound": 1000.0,
        "gene_reaction_rule": "geneA",
        "subsystem": "",
        "notes": {"description": "A note"},
        "annotation": {"ec-code": "1.2.3.4", "sbo": "SBO:0000176"},
    }


def test_create_compartment_metabolites_promotes_targets_and_configured_entries():
    model = {
        "compartments": {"c": "cytosol", "gc": "glycocalyx"},
        "metabolites": [
            {
                "id": "MAM00001c",
                "name": "ATP",
                "compartment": "c",
                "formula": "C10H16N5O13P3",
            }
        ],
        "reactions": [],
    }
    config = {
        "metabolites": {
            "targets": {"ATP": {}},
            "specific": {
                "Carrier": {
                    "compartment": "gl",
                    "formula": "C2H4",
                    "chebi": "123",
                }
            },
        },
        "reactions": [{"equation": "ATP[gc] --> Carrier[gc]"}],
    }

    count = pathway.create_compartment_metabolites(
        model, {}, "gc", config, "specific", {"gl": "gc"}
    )

    assert count == 2
    assert {metabolite["id"] for metabolite in model["metabolites"]} == {
        "MAM00001c",
        "MAM00001gc",
        "MAM00002gc",
    }
    assert model["metabolites"][-1]["annotation"] == {"chebi": "123"}


def test_create_compartment_reactions_uses_package_builder():
    model = {
        "compartments": {"c": "cytosol"},
        "metabolites": [
            {"id": "MAM00001c", "name": "A", "compartment": "c"},
            {"id": "MAM00002c", "name": "B", "compartment": "c"},
        ],
        "reactions": [],
    }
    config = {
        "reactions": [{"id": "MAR00001", "equation": "A[c] --> B[c]", "name": "A to B"}]
    }

    assert pathway.create_compartment_reactions(model, {}, "c", config) == 1
    assert model["reactions"][0]["id"] == "MAR00001"


def test_pathway_workflow_copies_input_and_returns_validation_provenance():
    model = {
        "compartments": {"c": "cytosol"},
        "metabolites": [{"id": "MAM00001c", "name": "A", "compartment": "c"}],
        "reactions": [],
    }
    result = implement_pathway(
        model,
        {"compartments": [{"abbreviation": "c", "name": "cytosol"}]},
        {},
    )
    assert result["status"] == "validated"
    assert result["provenance"]["model_sha256"]
    assert result["model"] is not model


def _balance_model():
    return {
        "compartments": {"c": "cytosol"},
        "metabolites": [
            {
                "id": "MAM00001c",
                "name": "A",
                "compartment": "c",
                "formula": "C2H4O2",
                "charge": 0,
            },
            {
                "id": "MAM00002c",
                "name": "B",
                "compartment": "c",
                "formula": "C2H3O2",
                "charge": -1,
            },
            {
                "id": "MAM00003c",
                "name": "H+",
                "compartment": "c",
                "formula": "H",
                "charge": 1,
            },
        ],
        "reactions": [],
    }


def test_apply_pathway_rejects_imbalanced_reaction():
    config = {
        "compartments": [{"abbreviation": "c", "name": "cytosol"}],
        "reactions": [
            {"id": "PW_BAD", "equation": "A[c] --> B[c]"},
            {"id": "PW_GOOD", "equation": "A[c] --> B[c] + H+[c]"},
            {"id": "DM_A", "equation": "A[c] --> "},
        ],
    }
    result = implement_pathway(_balance_model(), config, {})
    assert result["status"] == "failed"
    assert result["imbalanced"] == {"PW_BAD": {"H": -1.0, "charge": -1.0}}
    assert any("PW_BAD" in error and "H" in error for error in result["errors"])
    assert not any("PW_GOOD" in error or "DM_A" in error for error in result["errors"])


def test_lumped_reaction_imbalance_is_reported_not_refused():
    config = {
        "compartments": [{"abbreviation": "c", "name": "cytosol"}],
        "reactions": [
            {"id": "PW_LUMP", "equation": "A[c] --> B[c]", "balance": "lumped"},
        ],
    }
    result = implement_pathway(_balance_model(), config, {})
    assert result["status"] == "validated"
    assert result["imbalanced"] == {}
    assert result["imbalanced_lumped"] == {"PW_LUMP": {"H": -1.0, "charge": -1.0}}
