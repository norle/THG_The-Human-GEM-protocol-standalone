"""Rhea transports placed before PTR gapfill (``add-rhea-transports``)."""

import json

import cobra
import pytest

from thg_protocol.gapfill.rhea import place_rhea_transports

FORMULAS = {
    "CHEBI:35491": ("C6H12N2O4S2", 0),  # cystine
    "CHEBI:15378": ("H", 1),
    "CHEBI:3": ("C3", 0),
    "CHEBI:4": ("C4", 0),
}


def pool(chebi, compartment, suffix=""):
    formula, charge = FORMULAS[chebi]
    item = cobra.Metabolite(
        f"m{chebi.split(':')[1]}{suffix}_{compartment}",
        formula=formula,
        charge=charge,
        compartment=compartment,
    )
    item.annotation = {"chebi": chebi}
    return item


def toy(*extra):
    model = cobra.Model("toy")
    model.add_metabolites(
        [
            pool(chebi, compartment)
            for chebi in ("CHEBI:35491", "CHEBI:15378", "CHEBI:3")
            for compartment in ("c", "l", "e")
        ]
        + list(extra)
    )
    model.add_reactions([cobra.Reaction("R_existing")])
    model.reactions.R_existing.gene_reaction_rule = "ENSG_OLD"
    return model


def record(rhea="RHEA:66172", uniprot="O60931", genes=("ENSG_OLD",), **changes):
    value = {
        "rhea": rhea,
        "uniprot": uniprot,
        "genes": list(genes),
        "reference": "PMID:1",
        "membrane": "Lysosome membrane",
        "equation": "L-cystine(out) + H(+)(out) = L-cystine(in) + H(+)(in)",
        "direction": "out-to-in",
        "terms": [
            ["CHEBI:35491", "l", -1],
            ["CHEBI:15378", "l", -1],
            ["CHEBI:35491", "c", 1],
            ["CHEBI:15378", "c", 1],
        ],
    }
    value.update(changes)
    return value


def catalogue(*records):
    return {"schema_version": 2, "taxon": 9606, "aliases": {}, "records": list(records)}


def catalogue3(*records, chemicals=None):
    return {
        "schema_version": 3,
        "taxon": 9606,
        "aliases": {},
        "chemicals": chemicals or {},
        "records": list(records),
    }


PROTON = {"mnx": "MNXM1", "name": "H(+)", "formula": "H", "charge": 1}


def _relabel_protons(model):
    for met in model.metabolites:
        if met.annotation["chebi"] == "CHEBI:15378":
            met.annotation = {"chebi": "CHEBI:24636", "metanetx.chemical": "MNXM1"}


def test_metanetx_matches_pool_with_other_chebi():
    model = toy()
    _relabel_protons(model)
    cat = catalogue3(record(), chemicals={"CHEBI:15378": PROTON})
    report = place_rhea_transports(model, cat, energy_compartments=None)
    assert report["added"] == ["THG_RHEA_66172_lc"]


def test_schema_2_ignores_metanetx():
    model = toy()
    _relabel_protons(model)
    cat = {**catalogue(record()), "chemicals": {"CHEBI:15378": PROTON}}
    report = place_rhea_transports(model, cat, energy_compartments=None)
    assert report["missing_pool"] == ["RHEA:66172"]
    assert report["added"] == []


def test_chebi_and_metanetx_hitting_two_pools_is_ambiguous():
    extra = pool("CHEBI:15378", "l", suffix="b")
    extra.annotation = {"chebi": "CHEBI:24636", "metanetx.chemical": ["MNXM1"]}
    model = toy(extra)
    cat = catalogue3(record(), chemicals={"CHEBI:15378": PROTON})
    report = place_rhea_transports(model, cat, energy_compartments=None)
    assert report["ambiguous"] == ["RHEA:66172"]
    assert report["added"] == []


def test_undefined_stoichiometry_not_placed():
    model = toy()
    report = place_rhea_transports(
        model,
        catalogue3(record(stoichiometry="undefined")),
        energy_compartments=None,
    )
    assert report["added"] == []
    assert report["undefined_stoichiometry"] == ["RHEA:66172"]
    assert report["per_record"][0]["outcome"] == "undefined-stoichiometry"
    assert report["counts"]["undefined_stoichiometry"] == 1


def test_places_balanced_symport_with_gene_rule():
    model = toy()
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert report["added"] == ["THG_RHEA_66172_lc"]
    reaction = model.reactions.THG_RHEA_66172_lc
    assert reaction.bounds == (0, 1000)
    assert {m.id: v for m, v in reaction.metabolites.items()} == {
        "m35491_l": -1,
        "m15378_l": -1,
        "m35491_c": 1,
        "m15378_c": 1,
    }
    assert reaction.gene_reaction_rule == "ENSG_OLD"
    assert reaction.subsystem == "Transport reactions"
    assert reaction.annotation["rhea"] == ["RHEA:66172"]
    assert reaction.annotation["uniprot"] == ["O60931"]
    assert reaction.annotation["pubmed"] == ["1"]
    assert report["per_record"][0]["outcome"] == "added"


def test_both_directions_are_reversible():
    model = toy()
    place_rhea_transports(
        model, catalogue(record(direction="both")), energy_compartments=None
    )
    assert model.reactions.THG_RHEA_66172_lc.bounds == (-1000, 1000)


def test_skips_equation_already_present():
    model = toy()
    existing = cobra.Reaction("CYSt", lower_bound=-1000, upper_bound=1000)
    model.add_reactions([existing])
    existing.add_metabolites(
        {
            model.metabolites.m35491_l: -1,
            model.metabolites.m15378_l: -1,
            model.metabolites.m35491_c: 1,
            model.metabolites.m15378_c: 1,
        }
    )
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert report["added"] == []
    assert report["present"] == ["RHEA:66172"]


def test_ambiguous_pool_is_reported_not_placed():
    model = toy(pool("CHEBI:35491", "l", suffix="b"))
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert report["added"] == []
    assert report["ambiguous"] == ["RHEA:66172"]
    assert not [r for r in model.reactions if r.id.startswith("THG_RHEA")]


def test_missing_pool_and_unbalanced_are_reported():
    model = toy()
    missing = record(
        rhea="RHEA:4",
        terms=[["CHEBI:4", "l", -1], ["CHEBI:4", "c", 1]],
    )
    unbalanced = record(
        rhea="RHEA:8",
        terms=[["CHEBI:35491", "l", -1], ["CHEBI:15378", "c", 1]],
    )
    report = place_rhea_transports(
        model, catalogue(missing, unbalanced), energy_compartments=None
    )
    assert report["missing_pool"] == ["RHEA:4"]
    assert report["unbalanced"] == ["RHEA:8"]


def test_new_gene_is_created_and_listed():
    model = toy()
    report = place_rhea_transports(
        model, catalogue(record(genes=["ENSG_NEW"])), energy_compartments=None
    )
    assert model.reactions.THG_RHEA_66172_lc.gene_reaction_rule == "ENSG_NEW"
    assert report["new_genes"] == ["ENSG_NEW"]
    assert model.genes.has_id("ENSG_NEW")


def test_one_reaction_per_rhea_id_with_or_rule():
    model = toy()
    report = place_rhea_transports(
        model,
        catalogue(
            record(),
            record(uniprot="Q00001", genes=["ENSG_NEW"]),
        ),
        energy_compartments=None,
    )
    assert report["added"] == ["THG_RHEA_66172_lc"]
    reaction = model.reactions.THG_RHEA_66172_lc
    assert reaction.gene_reaction_rule == "ENSG_NEW or ENSG_OLD"
    assert reaction.annotation["uniprot"] == ["O60931", "Q00001"]
    assert [row["outcome"] for row in report["per_record"]] == ["added", "added"]


def test_energy_cycle_addition_rejected_and_model_reassayed():
    pytest.importorskip("memote")
    from test_gapfill_energy_gate import PTR_ID, egc_model

    model = egc_model(with_transport=False)
    for metabolite in model.metabolites:
        metabolite.formula, metabolite.charge = "C", 0
    model.metabolites.x_c.annotation["chebi"] = "CHEBI:3"
    model.metabolites.x_e.annotation["chebi"] = "CHEBI:3"
    model.metabolites.x_c.formula = model.metabolites.x_e.formula = "C3"
    rule = record(
        rhea="RHEA:12",
        membrane="Cell membrane",
        direction="out-to-in",
        terms=[["CHEBI:3", "e", -1], ["CHEBI:3", "c", 1]],
    )
    report = place_rhea_transports(model, catalogue(rule), energy_compartments="all")
    assert report["added"] == []
    assert report["rejected_energy"] == {"THG_RHEA_12_ec": ["atp_c"]}
    assert not model.reactions.has_id("THG_RHEA_12_ec")
    assert report["energy_gate"]["final"]["cycles"] == {}
    assert report["per_record"][0]["outcome"] == "rejected-energy"
    assert PTR_ID not in model.reactions


def test_stage_disabled_load_source_uses_export_beta2():
    from thg_protocol.workflow.gapfill import _gapfill_source_stage

    def steps(**status):
        return {"steps": {key: {"status": value} for key, value in status.items()}}

    assert (
        _gapfill_source_stage(steps(**{"add-rhea-transports": "skipped"}))
        == "export-beta2"
    )
    assert (
        _gapfill_source_stage(
            steps(
                **{
                    "add-rhea-transports": "skipped",
                    "integrate-human-database": "completed",
                }
            )
        )
        == "integrate-human-database"
    )
    assert (
        _gapfill_source_stage(
            steps(
                **{
                    "add-rhea-transports": "completed",
                    "integrate-human-database": "completed",
                }
            )
        )
        == "add-rhea-transports"
    )


def _stage_context(tmp_path, catalogue_path, *, enabled=True):
    from types import SimpleNamespace

    from thg_protocol.runtime.stage import StageContext

    gapfill = {"rhea_catalogue": str(catalogue_path)}
    if enabled:
        gapfill["rhea_before_ptr"] = True
    config = SimpleNamespace(workflow="reference", sections={"gapfill": gapfill})
    return StageContext(config, tmp_path, {"steps": {}})


def test_catalogue_change_invalidates_stage_fingerprint(tmp_path):
    from thg_protocol.workflow.rhea_transports import RheaTransportStage

    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(catalogue(record())))
    stage = RheaTransportStage()
    context = _stage_context(tmp_path, path)
    before = stage.fingerprint_data(context)
    path.write_text(json.dumps(catalogue(record(direction="both"))))
    assert stage.fingerprint_data(context) != before
    assert stage.enabled(context.config)
    assert not stage.enabled(_stage_context(tmp_path, path, enabled=False).config)


def test_reference_workflow_places_rhea_before_the_gapfill_source():
    from thg_protocol.workflow.reference import REFERENCE_STAGES

    ids = [stage.id for stage in REFERENCE_STAGES]
    assert ids.index("integrate-human-database") < ids.index("add-rhea-transports")
    assert ids.index("add-rhea-transports") < ids.index("load-gapfill-source")
    load = next(
        stage for stage in REFERENCE_STAGES if stage.id == "load-gapfill-source"
    )
    assert "add-rhea-transports" in load.dependencies
