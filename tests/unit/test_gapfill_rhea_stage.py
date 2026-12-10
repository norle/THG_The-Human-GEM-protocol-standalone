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


def test_compartment_copy_created_for_missing_side():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    report = place_rhea_transports(
        model, catalogue3(record()), energy_compartments=None
    )
    (created,) = report["created_pools"]
    info = report["created_pools"][created]
    assert info["kind"] == "copy"
    assert info["compartment"] == "l"
    assert info["source"] == "m35491_c"
    assert info["chebi"] == "CHEBI:35491"
    met = model.metabolites.get_by_id(created)
    assert (met.formula, met.charge, met.compartment) == ("C6H12N2O4S2", 0, "l")
    assert met.annotation["thg_rhea_pool"] == ["RHEA:66172"]
    assert met.annotation["thg_source_metabolite"] == "m35491_c"
    assert met.annotation["chebi"] == "CHEBI:35491"
    assert report["added"] == ["THG_RHEA_66172_lc"]
    assert report["added_new_pool"] == ["RHEA:66172"]
    assert report["per_record"][0]["outcome"] == "added-new-pool"
    assert report["per_record"][0]["reaction"] == "THG_RHEA_66172_lc"
    assert report["counts"]["created_pools"] == 1


def test_created_pool_ids_are_deterministic():
    ids = []
    for _ in range(2):
        model = toy()
        model.metabolites.m35491_l.remove_from_model()
        report = place_rhea_transports(
            model, catalogue3(record()), energy_compartments=None
        )
        ids.append(sorted(report["created_pools"]))
    assert ids[0] == ids[1]
    assert ids[0][0].startswith("THG_")


def test_new_metabolite_created_from_catalogue_chemical():
    model = toy()
    chem = {
        "CHEBI:9": {"mnx": "MNXM9", "name": "fluoride", "formula": "F", "charge": -1}
    }
    rec = record(
        rhea="RHEA:9",
        terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]],
        direction="both",
    )
    report = place_rhea_transports(
        model, catalogue3(rec, chemicals=chem), energy_compartments=None
    )
    kinds = sorted(v["kind"] for v in report["created_pools"].values())
    assert kinds == ["new", "new"]
    assert model.reactions.THG_RHEA_9_lc.bounds == (-1000, 1000)
    for identifier in report["created_pools"]:
        met = model.metabolites.get_by_id(identifier)
        assert (met.name, met.formula, met.charge) == ("fluoride", "F", -1)
        assert met.annotation["chebi"] == "CHEBI:9"
        assert met.annotation["metanetx.chemical"] == "MNXM9"
        assert met.annotation["thg_rhea_pool"] == ["RHEA:9"]
        assert met.annotation["sbo"] == "SBO:0000247"


def test_generic_formula_not_created():
    model = toy()
    chem = {
        "CHEBI:9": {
            "mnx": "MNXM9",
            "name": "a dipeptide",
            "formula": "C4H7N2O3R2",
            "charge": 0,
        }
    }
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]])
    n_before = len(model.metabolites)
    report = place_rhea_transports(
        model, catalogue3(rec, chemicals=chem), energy_compartments=None
    )
    assert report["generic_chemical"] == ["RHEA:9"]
    assert report["created_pools"] == {}
    assert report["per_record"][0]["outcome"] == "generic-chemical"
    assert len(model.metabolites) == n_before


@pytest.mark.parametrize(
    ("formula", "charge"),
    [(None, 0), ("C6H10O5", None), ("(C6H10O5)n", 0), ("C2H4*", 0), ("CHR", 0)],
)
def test_unusable_chemicals_are_generic(formula, charge):
    model = toy()
    chem = {"CHEBI:9": {"mnx": None, "name": "x", "formula": formula, "charge": charge}}
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]])
    report = place_rhea_transports(
        model, catalogue3(rec, chemicals=chem), energy_compartments=None
    )
    assert report["generic_chemical"] == ["RHEA:9"]


def test_element_symbols_with_n_or_r_are_not_generic():
    model = toy()
    chem = {"CHEBI:9": {"mnx": None, "name": "zinc", "formula": "Zn", "charge": 2}}
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]])
    report = place_rhea_transports(
        model, catalogue3(rec, chemicals=chem), energy_compartments=None
    )
    assert report["added"] == ["THG_RHEA_9_lc"]


def test_copy_sources_disagreeing_is_ambiguous():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    model.metabolites.m35491_e.charge = -2
    report = place_rhea_transports(
        model, catalogue3(record()), energy_compartments=None
    )
    assert report["ambiguous"] == ["RHEA:66172"]
    assert report["created_pools"] == {}


def test_unbalanced_with_created_pool_creates_nothing():
    model = toy()
    chem = {"CHEBI:9": {"mnx": None, "name": "x", "formula": "F", "charge": -1}}
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:3", "c", 1]])
    n_before = len(model.metabolites)
    report = place_rhea_transports(
        model, catalogue3(rec, chemicals=chem), energy_compartments=None
    )
    assert report["unbalanced"] == ["RHEA:9"]
    assert report["created_pools"] == {}
    assert len(model.metabolites) == n_before


def test_two_records_share_one_created_pool():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    second = record(
        rhea="RHEA:77",
        terms=[["CHEBI:35491", "l", -1], ["CHEBI:35491", "c", 1]],
        direction="both",
    )
    report = place_rhea_transports(
        model, catalogue3(record(), second), energy_compartments=None
    )
    (created,) = report["created_pools"]
    assert report["created_pools"][created]["rhea"] == ["RHEA:66172", "RHEA:77"]
    assert len(report["added"]) == 2
    assert sorted(report["added_new_pool"]) == ["RHEA:66172", "RHEA:77"]
    met = model.metabolites.get_by_id(created)
    assert len(met.reactions) == 2
    assert met.annotation["thg_rhea_pool"] == ["RHEA:66172", "RHEA:77"]


def test_schema_2_never_creates_pools():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert report["missing_pool"] == ["RHEA:66172"]
    assert report["created_pools"] == {}


def test_pools_removed_when_energy_gate_rejects():
    pytest.importorskip("memote")
    from test_gapfill_energy_gate import egc_model

    model = egc_model(with_transport=False)
    # y_e can return to x_c only through an antiport with z, whose
    # extracellular pool does not exist and must be created.
    model.remove_reactions(["R_t2"])
    model.metabolites.x_e.remove_from_model()
    model.add_metabolites([cobra.Metabolite("z_c", compartment="c")])
    for metabolite in model.metabolites:
        metabolite.formula, metabolite.charge = "C", 0
    model.metabolites.x_c.annotation["chebi"] = "CHEBI:3"
    model.metabolites.y_e.annotation["chebi"] = "CHEBI:4"
    model.metabolites.z_c.annotation["chebi"] = "CHEBI:5"
    antiport = record(
        rhea="RHEA:12",
        membrane="Cell membrane",
        direction="out-to-in",
        terms=[
            ["CHEBI:4", "e", -1],
            ["CHEBI:5", "c", -1],
            ["CHEBI:3", "c", 1],
            ["CHEBI:5", "e", 1],
        ],
    )
    uniport = record(
        rhea="RHEA:13",
        membrane="Cell membrane",
        direction="both",
        terms=[["CHEBI:5", "e", -1], ["CHEBI:5", "c", 1]],
    )
    report = place_rhea_transports(
        model, catalogue3(antiport, uniport), energy_compartments="all"
    )
    assert report["added"] == []
    assert set(report["rejected_energy"]) == {"THG_RHEA_12_ec", "THG_RHEA_13_ec"}
    assert report["created_pools"] == {}
    assert report["added_new_pool"] == []
    assert not [m for m in model.metabolites if "thg_rhea_pool" in m.annotation]
    assert {row["outcome"] for row in report["per_record"]} == {"rejected-energy"}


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
    assert reaction.annotation["rhea"] == ["66172"]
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


def _cystine_transport(model, reaction_id, bounds, sign=1):
    existing = cobra.Reaction(reaction_id, lower_bound=bounds[0], upper_bound=bounds[1])
    model.add_reactions([existing])
    existing.add_metabolites(
        {
            model.metabolites.m35491_l: -sign,
            model.metabolites.m15378_l: -sign,
            model.metabolites.m35491_c: sign,
            model.metabolites.m15378_c: sign,
        }
    )
    return existing


@pytest.mark.parametrize(
    ("bounds", "sign"),
    [((0, 1000), 1), ((0, 0), 1), ((-1000, 0), 1), ((0, 1000), -1)],
    ids=["one-way", "closed", "backward-only", "written-reversed"],
)
def test_existing_stoichiometry_is_present_whatever_its_bounds(bounds, sign):
    """A reversible Rhea record never duplicates a reaction the model has."""
    model = toy()
    existing = _cystine_transport(model, "CYSt", bounds, sign)
    report = place_rhea_transports(
        model, catalogue(record(direction="both")), energy_compartments=None
    )
    assert report["added"] == []
    assert report["present"] == ["RHEA:66172"]
    assert not [r for r in model.reactions if r.id.startswith("THG_RHEA_")]
    assert existing.bounds == bounds
    assert existing.annotation["rhea"] == ["66172"]
    assert report["annotated"] == {"CYSt": ["66172"]}


def test_present_rhea_annotation_appended_once():
    model = toy()
    existing = _cystine_transport(model, "CYSt", (0, 1000))
    existing.annotation["rhea"] = "12345"
    place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert existing.annotation["rhea"] == ["12345", "66172"]
    existing.annotation["rhea"] = ["66172"]
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert existing.annotation["rhea"] == ["66172"]
    assert report["annotated"] == {}


def test_second_rhea_id_with_same_equation_annotates_the_first():
    model = toy()
    report = place_rhea_transports(
        model,
        catalogue(record(), record(rhea="RHEA:99999", direction="both")),
        energy_compartments=None,
    )
    assert report["added"] == ["THG_RHEA_66172_lc"]
    assert report["present"] == ["RHEA:99999"]
    reaction = model.reactions.THG_RHEA_66172_lc
    assert reaction.annotation["rhea"] == ["66172", "99999"]
    assert reaction.bounds == (0, 1000)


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


def test_placed_transport_uses_bare_rhea_number():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    report = place_rhea_transports(
        model, catalogue3(record()), energy_compartments=None
    )
    (added_id,) = report["added"]
    assert model.reactions.get_by_id(added_id).annotation["rhea"] == ["66172"]
    assert report["added_new_pool"] == ["RHEA:66172"]
    (created,) = report["created_pools"]
    assert report["created_pools"][created]["rhea"] == ["RHEA:66172"]
    met = model.metabolites.get_by_id(created)
    assert met.annotation["thg_rhea_pool"] == ["RHEA:66172"]


def test_new_genes_are_annotated_from_catalogue():
    model = toy()
    place_rhea_transports(
        model,
        catalogue3(record(genes=["ENSG_NEW"], symbol="SYM1")),
        energy_compartments=None,
    )
    gene = model.genes.get_by_id("ENSG_NEW")
    assert gene.name == "SYM1"
    assert gene.annotation == {
        "ensembl": ["ENSG_NEW"],
        "uniprot": "O60931",
        "hgnc.symbol": "SYM1",
        "sbo": "SBO:0000243",
    }


def test_new_gene_from_several_proteins_lists_every_accession():
    model = toy()
    place_rhea_transports(
        model,
        catalogue3(
            record(genes=["ENSG_NEW"], symbol="SYM1"),
            record(uniprot="P99999", genes=["ENSG_NEW"], symbol="SYM1"),
        ),
        energy_compartments=None,
    )
    assert model.genes.ENSG_NEW.annotation["uniprot"] == ["O60931", "P99999"]


def test_new_gene_without_symbol_has_no_hgnc_symbol():
    model = toy()
    place_rhea_transports(
        model, catalogue3(record(genes=["ENSG_NEW"])), energy_compartments=None
    )
    gene = model.genes.ENSG_NEW
    assert "hgnc.symbol" not in gene.annotation
    assert gene.annotation["uniprot"] == "O60931"
    assert gene.annotation["sbo"] == "SBO:0000243"


def test_existing_gene_annotation_is_untouched():
    model = toy()
    gene = model.genes.get_by_id("ENSG_OLD")
    gene.annotation = {"ensembl": ["ENSG_OLD"], "hgnc.symbol": "OLD"}
    before = dict(gene.annotation)
    place_rhea_transports(
        model, catalogue3(record(symbol="SYM1")), energy_compartments=None
    )
    assert model.genes.get_by_id("ENSG_OLD").annotation == before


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


def test_schema_2_missing_pool_reported_before_ambiguity():
    model = toy(pool("CHEBI:35491", "l", suffix="b"))
    rec = record(
        rhea="RHEA:4",
        terms=[["CHEBI:35491", "l", -1], ["CHEBI:4", "c", 1]],
    )
    report = place_rhea_transports(model, catalogue(rec), energy_compartments=None)
    assert report["missing_pool"] == ["RHEA:4"]
    assert report["ambiguous"] == []


def additions(*pairs):
    return {
        "schema_version": 1,
        "additions": [
            {"model_chebi": a, "add_chebi": b, "reason": "test"} for a, b in pairs
        ],
    }


def test_chebi_additions_extend_every_compartment():
    from thg_protocol.gapfill.rhea import add_chebi_crossrefs

    model = toy()
    for met in model.metabolites:
        if met.annotation["chebi"] == "CHEBI:15378":
            met.annotation["chebi"] = "CHEBI:24636"
    report = add_chebi_crossrefs(model, additions(("CHEBI:24636", "CHEBI:15378")))
    assert report == {
        "CHEBI:24636 -> CHEBI:15378": ["m15378_c", "m15378_e", "m15378_l"]
    }
    assert model.metabolites.m15378_l.annotation["chebi"] == [
        "CHEBI:24636",
        "CHEBI:15378",
    ]
    placed = place_rhea_transports(
        model, catalogue3(record()), energy_compartments=None
    )
    assert placed["added"] == ["THG_RHEA_66172_lc"]
    assert placed["created_pools"] == {}


def test_chebi_addition_is_idempotent_and_keeps_lists():
    from thg_protocol.gapfill.rhea import add_chebi_crossrefs

    model = toy()
    model.metabolites.m3_c.annotation["chebi"] = ["CHEBI:3", "CHEBI:4"]
    add_chebi_crossrefs(model, additions(("CHEBI:3", "CHEBI:4")))
    assert model.metabolites.m3_c.annotation["chebi"] == ["CHEBI:3", "CHEBI:4"]
    assert model.metabolites.m3_l.annotation["chebi"] == ["CHEBI:3", "CHEBI:4"]


def test_chebi_addition_matching_nothing_is_an_error():
    from thg_protocol.gapfill.rhea import add_chebi_crossrefs

    with pytest.raises(ValueError, match="CHEBI:999"):
        add_chebi_crossrefs(toy(), additions(("CHEBI:999", "CHEBI:3")))


def test_chebi_additions_file_in_fingerprint_only_when_configured(tmp_path):
    from thg_protocol.workflow.rhea_transports import RheaTransportStage

    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(catalogue(record())))
    stage = RheaTransportStage()
    context = _stage_context(tmp_path, path)
    assert "chebi_additions_sha256" not in stage.fingerprint_data(context)
    extra = tmp_path / "additions.json"
    extra.write_text(json.dumps(additions(("CHEBI:3", "CHEBI:4"))))
    context.config.sections["gapfill"]["rhea_chebi_additions"] = str(extra)
    before = stage.fingerprint_data(context)
    assert before["chebi_additions_sha256"]
    extra.write_text(json.dumps(additions(("CHEBI:3", "CHEBI:35491"))))
    assert stage.fingerprint_data(context) != before
