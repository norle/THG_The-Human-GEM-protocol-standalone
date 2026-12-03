from types import SimpleNamespace

import cobra
import numpy as np
import pytest
from scipy.io import savemat

from thg_protocol.cell_specific import (
    build_cell_specific_model,
    evaluate_gpr_activity,
    extract_ensembl_ids,
    extract_gene_annotation_pairs,
    extract_sgpr_rules,
    reduce_model_by_activity,
    replace_gene_symbols,
    replace_index_tokens,
)


def test_reduce_model_by_activity_is_non_mutating_and_writes_output(tmp_path):
    model = cobra.Model("cell")
    model.compartments["c"] = "cytosol"
    a = cobra.Metabolite("a_c", compartment="c", formula="C1")
    b = cobra.Metabolite("b_c", compartment="c", formula="C1")
    first = cobra.Reaction("R1")
    first.add_metabolites({a: -1, b: 1})
    first.gene_reaction_rule = "G1"
    second = cobra.Reaction("R2")
    second.add_metabolites({b: -1})
    second.gene_reaction_rule = "G2"
    model.add_reactions([first, second])

    output = tmp_path / "nested" / "tailored.xml"
    tailored, report = reduce_model_by_activity(
        model,
        np.array([[1, 1, 0], [0, 0, 0]]),
        preserve_reactions=("R2",),
        output_path=output,
    )

    assert report.total_reactions == 2
    assert report.removed_reactions == 0
    assert report.retained_reactions == 2
    assert tailored.reactions.R1.gene_reaction_rule == "G1"
    assert len(model.reactions) == 2
    assert output.exists()


def test_reduce_model_by_activity_removes_zero_presence_rows():
    model = cobra.Model("cell")
    model.compartments["c"] = "cytosol"
    a = cobra.Metabolite("a_c", compartment="c")
    b = cobra.Metabolite("b_c", compartment="c")
    first = cobra.Reaction("R1")
    first.add_metabolites({a: -1, b: 1})
    second = cobra.Reaction("R2")
    second.add_metabolites({b: -1})
    model.add_reactions([first, second])

    tailored, report = reduce_model_by_activity(
        model,
        [[1, 0], [0, 0]],
    )

    assert tailored.reactions.has_id("R1")
    assert not tailored.reactions.has_id("R2")
    assert report.removed_reactions == 1
    assert report.orphan_metabolites_removed == 0


def test_reduce_model_by_activity_loads_single_sample_csv_and_mat(tmp_path):
    model = cobra.Model("cell")
    model.add_reactions([cobra.Reaction("R1"), cobra.Reaction("R2")])
    activity = np.array([[1], [0]])
    csv_path = tmp_path / "activity.csv"
    mat_path = tmp_path / "activity.mat"
    np.savetxt(csv_path, activity, delimiter=",")
    savemat(mat_path, {"all_Solutions_matrix5": activity})

    for path in (csv_path, mat_path):
        tailored, report = reduce_model_by_activity(
            model,
            path,
            legacy_row_order=True,
            model_signature="test-fixture",
        )
        assert tailored.reactions.has_id("R1")
        assert not tailored.reactions.has_id("R2")
        assert report.removed_reactions == 1

    labeled = tmp_path / "empty-labeled.csv"
    labeled.write_text("reaction_id\nR1\nR2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="at least one sample column"):
        reduce_model_by_activity(model, labeled)


def test_transcriptomics_helpers_transform_model_annotations(tmp_path):
    genes = [SimpleNamespace(id="HGNC1"), SimpleNamespace(id="x_ENSG000001")]
    reactions = [
        SimpleNamespace(
            annotation={"sGPR": "https://example/sGPR/rule-1"},
            gene_reaction_rule="x(0) and x(1)",
        ),
        SimpleNamespace(annotation={}, gene_reaction_rule="HGNC1 or ENSG000001"),
    ]
    model = SimpleNamespace(genes=genes, reactions=reactions)

    assert extract_sgpr_rules(model) == ["rule-1", None]
    assert extract_ensembl_ids(model) == ["", "ENSG000001"]
    assert replace_index_tokens(model, ["ENSG000010", "ENSG000011"]) == [
        "(ENSG000010) and (ENSG000011)",
        "HGNC1 or ENSG000001",
    ]
    assert replace_gene_symbols(model, {"HGNC1": "ENSG000099"})[1] == (
        "ENSG000099 or ENSG000001"
    )

    xml = tmp_path / "annotations.xml"
    xml.write_text(
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description><rdf:li rdf:resource="urn:hgnc.symbol/HGNC1"/>'
        '<rdf:li rdf:resource="urn:ensembl/ENSG000099"/></rdf:Description>'
        '<rdf:Description><rdf:li rdf:resource="urn:hgcn.symbol/HGNC1"/>'
        '<rdf:li rdf:resource="urn:ensembl/ENSG000100"/></rdf:Description>'
        "</rdf:RDF>",
        encoding="utf-8",
    )
    assert extract_gene_annotation_pairs(xml) == {"HGNC1": ["ENSG000099", "ENSG000100"]}


def test_gpr_context_specific_builder_reports_unknown_genes():
    model = cobra.Model("context")
    model.add_reactions([cobra.Reaction("R1"), cobra.Reaction("R2")])
    model.reactions.R1.gene_reaction_rule = "G1 and G2"
    model.reactions.R2.gene_reaction_rule = "G3"
    active, unknown = evaluate_gpr_activity("G1 and G2", {"G1": 1, "G2": 0})
    assert not active and unknown == ()
    tailored, report = build_cell_specific_model(model, {"G1": 1, "G2": 0})
    assert not tailored.reactions.has_id("R1")
    assert report.unknown_genes == ("G3",)


def _rules_model(*rules):
    return SimpleNamespace(
        reactions=[SimpleNamespace(gene_reaction_rule=rule) for rule in rules]
    )


def test_replace_gene_symbols_handles_hyphenated_symbols():
    model = _rules_model("MT-ND1 and HLA-A")
    mapping = {"MT-ND1": "ENSG1", "HLA-A": "ENSG2"}
    assert replace_gene_symbols(model, mapping) == ["ENSG1 and ENSG2"]


def test_replace_gene_symbols_keeps_unmapped_genes_so_rules_stay_valid():
    model = _rules_model("GENE1 and GENE3", "(GENE3 or GENE1) and GENE2")
    result = replace_gene_symbols(model, {"GENE1": "ENSG1", "GENE2": "ENSG2"})
    assert result == ["ENSG1 and GENE3", "(GENE3 or ENSG1) and ENSG2"]


def test_replace_gene_symbols_ors_together_every_mapped_identifier():
    model = _rules_model("DUP and GENE2", "DUP")
    mapping = {"DUP": ["ENSG5", "ENSG6"], "GENE2": "ENSG2"}
    assert replace_gene_symbols(model, mapping) == [
        "(ENSG5 or ENSG6) and ENSG2",
        "(ENSG5 or ENSG6)",
    ]


def test_replace_gene_symbols_does_not_rewrite_inside_other_symbols():
    model = _rules_model("GENE1 or GENE10")
    assert replace_gene_symbols(model, {"GENE1": "ENSG1"}) == ["ENSG1 or GENE10"]


def test_replace_index_tokens_supports_matlab_one_based_indices():
    model = _rules_model("x(1) and x(2)", "x(3) or x(1)")
    ids = ["ENSG1", "ENSG2", "ENSG3"]
    assert replace_index_tokens(model, ids, index_base=1) == [
        "(ENSG1) and (ENSG2)",
        "(ENSG3) or (ENSG1)",
    ]


def test_replace_index_tokens_default_stays_zero_based():
    assert replace_index_tokens(_rules_model("x(0) and x(1)"), ["A", "B"]) == [
        "(A) and (B)"
    ]


def test_replace_index_tokens_keeps_unresolvable_tokens_instead_of_empty_groups():
    model = _rules_model("x(0) and x(5)", "x(1)")
    # x(5) is out of range and ids[1] is blank: neither may become "()".
    assert replace_index_tokens(model, ["A", ""]) == ["(A) and x(5)", "x(1)"]
    # With a one-based file, x(0) cannot refer to any gene.
    assert replace_index_tokens(_rules_model("x(0)"), ["A"], index_base=1) == ["x(0)"]


def _gimme_toy(tmp_path, pathways=None):
    """The registered GIMME toy run, optionally with a pathway config."""
    import json

    model = cobra.Model("gimme")
    a = cobra.Metabolite("a_c", name="a", compartment="c", formula="C")
    b = cobra.Metabolite("b_c", name="b", compartment="c", formula="C")
    model.compartments = {"c": "cytosol"}
    uptake = cobra.Reaction("uptake", lower_bound=0, upper_bound=10)
    uptake.add_metabolites({a: 1})
    high = cobra.Reaction("high")
    high.add_metabolites({a: -1, b: 1})
    high.gene_reaction_rule = "H"
    objective = cobra.Reaction("objective")
    objective.add_metabolites({b: -1})
    model.add_reactions([uptake, high, objective])
    source = tmp_path / "model.json"
    cobra.io.save_json_model(model, str(source))
    expression = tmp_path / "expression.jsonl"
    expression.write_text(
        "\n".join(
            json.dumps(row)
            for row in (
                {"gene_id": "H", "value": 10, "sample_id": "sample"},
                {"gene_id": "Z", "value": 0, "sample_id": "sample"},
            )
        )
        + "\n"
    )
    section = {
        "input_model": str(source),
        "expression_file": str(expression),
        "gene_identifier_namespace": "symbol",
        "activity_strategy": "gimme",
        "sample_aggregation": "none",
        "gimme": {
            "expression_threshold": 1,
            "objectives": [
                {
                    "id": "objective",
                    "coefficients": {"objective": 1},
                    "minimum_fraction_of_optimum": 0.5,
                }
            ],
        },
        "consensus": {"presence_threshold": 0},
        "validation_profile": "structural-fast",
    }
    if pathways is not None:
        pathway = tmp_path / "pathway.json"
        pathway.write_text(
            json.dumps(
                {
                    "compartments": [
                        {"name": "cytosol", "abbreviation": "c"},
                        {"name": "cytoskeleton", "abbreviation": "ck"},
                    ],
                    "metabolites": {
                        "pathway_specific": {
                            "x": {"compartment": "ck", "formula": "C", "charge": 0}
                        }
                    },
                    "reactions": [
                        {"id": "R_pw", "equation": "a[c] --> x[ck]", "gpr": "Z"},
                        {"id": "DM_x", "equation": "x[ck] --> "},
                    ],
                }
            )
        )
        ids = tmp_path / "ids.json"
        ids.write_text("{}")
        section["pathways"] = {
            "configs": [str(pathway)],
            "id_database": str(ids),
            **pathways,
        }
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "workflow": "cell-specific",
                "run": {"name": "gimme", "output_dir": str(tmp_path / "run")},
                "cell_specific": section,
            }
        )
    )
    return source, config


def _outputs(run, stage):
    import json

    manifest = json.loads((run / "manifest.json").read_text())
    return {
        item["role"]: run / item["path"] for item in manifest["steps"][stage]["outputs"]
    }


def test_cell_specific_without_pathways_is_unchanged(tmp_path):
    import json

    from thg_protocol.runtime.hashing import sha256_file
    from thg_protocol.workflow._scientific import cell_specific_stages
    from thg_protocol.workflow.runner import start

    source, config = _gimme_toy(tmp_path)
    run = start(config)
    pathways = _outputs(run, "apply-pathways")
    assert sha256_file(pathways["model"]) == sha256_file(source)
    assert json.loads(pathways["report"].read_text())["status"] == "not-configured"
    stages = {stage.id: stage.dependencies for stage in cell_specific_stages()}
    for stage in (
        "map-expression-to-model",
        "compute-reaction-expression",
        "run-gimme",
        "evaluate-gpr-activity",
        "apply-reduction",
        "validate-cell-specific",
    ):
        assert "apply-pathways" in stages[stage]
        assert "load-source-model" not in stages[stage]


def test_pathway_reactions_reach_gimme(tmp_path):
    import json

    from thg_protocol.workflow.runner import start

    _, config = _gimme_toy(tmp_path, pathways={"preserve": True})
    run = start(config)
    pathways = _outputs(run, "apply-pathways")
    gimme_input = cobra.io.load_json_model(str(pathways["model"]))
    assert gimme_input.reactions.has_id("R_pw")
    assert "ck" in gimme_input.compartments
    report = json.loads(pathways["report"].read_text())
    assert report["status"] == "validated"
    (entry,) = report["configs"]
    assert entry["reactions"] == ["DM_x", "R_pw"]
    assert entry["compartments"] == ["ck"]
    assert entry["flux_capable"] == 2
    exported = cobra.io.load_json_model(
        str(_outputs(run, "export-cell-specific")["model"])
    )
    assert exported.reactions.has_id("R_pw")


def test_pathway_reactions_can_be_dropped_when_not_preserved(tmp_path):
    from thg_protocol.workflow.runner import start

    _, config = _gimme_toy(tmp_path, pathways={"preserve": False})
    run = start(config)
    exported = cobra.io.load_json_model(
        str(_outputs(run, "export-cell-specific")["model"])
    )
    assert not exported.reactions.has_id("R_pw")


def test_unvalidated_pathway_config_fails_the_run(tmp_path):
    import json

    from thg_protocol.workflow.runner import WorkflowError, start

    _, config = _gimme_toy(tmp_path, pathways={"preserve": True})
    pathway = tmp_path / "pathway.json"
    data = json.loads(pathway.read_text())
    data["reactions"].append({"id": "R_bad", "equation": "nothing[c] --> x[ck]"})
    pathway.write_text(json.dumps(data))
    with pytest.raises(WorkflowError):
        start(config)


def test_reference_workflow_has_no_pathway_stage(tmp_path):
    import json

    from thg_protocol.workflow.config import ConfigError, load_workflow_config
    from thg_protocol.workflow.reference import REFERENCE_STAGES

    assert not [stage.id for stage in REFERENCE_STAGES if "pathway" in stage.id]
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "reference",
                "run": {"name": "r", "output_dir": str(tmp_path / "run")},
                "reference": {"pathways": {"configs": []}},
            }
        )
    )
    with pytest.raises(ConfigError):
        load_workflow_config(path)
