"""Reaction directions from chemistry rules and UniProt physiological direction."""

import gzip
import json

import cobra
import pytest

from thg_protocol.curation.directions import (
    RULES,
    curate_directions,
    freeze_direction_evidence,
    proposals,
)

CHEBI = {
    "o2": "CHEBI:15379",
    "h2o": "CHEBI:15377",
    "pi": "CHEBI:43474",
    "ppi": "CHEBI:33019",
    "h": "CHEBI:15378",
    "nadph": "CHEBI:57783",
    "nadp": "CHEBI:58349",
    "a": "CHEBI:1",
    "b": "CHEBI:2",
    "c": "CHEBI:3",
    "d": "CHEBI:4",
}


def metabolite(name, compartment="c"):
    item = cobra.Metabolite(f"{name}_{compartment}", name=name, compartment=compartment)
    item.annotation = {"chebi": CHEBI[name]}
    return item


def model_with(*equations, genes=None):
    model = cobra.Model("toy")
    for identifier, stoichiometry, bounds in equations:
        reaction = cobra.Reaction(
            identifier, lower_bound=bounds[0], upper_bound=bounds[1]
        )
        model.add_reactions([reaction])
        reaction.add_metabolites(stoichiometry)
        if genes and identifier in genes:
            reaction.gene_reaction_rule = genes[identifier][0]
            reaction.annotation["rhea"] = genes[identifier][1]
    for gene in model.genes:
        gene.annotation["uniprot"] = "P" + gene.id[-1]
    return model


def m(*names):
    return {
        name: metabolite(name.split("@")[0], *name.split("@")[1:]) for name in names
    }


def oxygenase(identifier="OXY", sign=1, bounds=(-1000, 1000)):
    s = m("a", "nadph", "o2", "b", "nadp", "h2o")
    left, right = ("a", "nadph", "o2"), ("b", "nadp", "h2o")
    stoichiometry = {s[k]: -sign for k in left} | {s[k]: sign for k in right}
    return identifier, stoichiometry, bounds


def test_oxygenation_is_made_irreversible_in_the_o2_consuming_direction():
    model = model_with(oxygenase())
    report = curate_directions(model, rules=["oxygenation"])
    reaction = model.reactions.OXY
    assert reaction.bounds == (0, 1000)
    assert report["applied"][0]["reaction"] == "OXY"
    assert report["applied"][0]["sources"] == ["rule:oxygenation"]
    assert report["applied"][0]["reoriented"] is False


def test_reverse_written_oxygenation_is_reoriented_not_reverse_only():
    model = model_with(oxygenase(sign=-1))
    report = curate_directions(model, rules=["oxygenation"])
    reaction = model.reactions.OXY
    assert reaction.bounds == (0, 1000)
    consumed = {item.id for item, value in reaction.metabolites.items() if value < 0}
    assert consumed == {"a_c", "nadph_c", "o2_c"}
    assert report["applied"][0]["reoriented"] is True


def test_irreversible_reactions_and_o2_transport_are_untouched():
    s = m("o2", "o2@e")
    model = model_with(
        oxygenase(bounds=(0, 1000)),
        ("O2t", {s["o2"]: -1, s["o2@e"]: 1}, (-1000, 1000)),
    )
    report = curate_directions(model, rules=["oxygenation"])
    assert report["applied"] == []
    assert model.reactions.O2t.bounds == (-1000, 1000)


def test_phosphate_hydrolysis_is_made_irreversible():
    s = m("a", "h2o", "b", "pi", "ppi", "c", "d")
    model = model_with(
        ("HYD", {s["a"]: -1, s["h2o"]: -1, s["b"]: 1, s["pi"]: 1}, (-1000, 1000)),
        ("PPA", {s["pi"]: -2, s["ppi"]: 1, s["h2o"]: 1}, (-1000, 1000)),
        ("KIN", {s["c"]: -1, s["d"]: 1}, (-1000, 1000)),
    )
    report = curate_directions(model, rules=["phosphate-hydrolysis"])
    assert model.reactions.HYD.bounds == (0, 1000)
    assert model.reactions.PPA.bounds == (0, 1000)
    assert model.reactions.PPA.metabolites[model.metabolites.ppi_c] == -1
    assert model.reactions.KIN.bounds == (-1000, 1000)
    assert {row["reaction"] for row in report["applied"]} == {"HYD", "PPA"}


def evidence(directions, left=("CHEBI:1",), right=("CHEBI:2",)):
    return {
        "reactions": {
            "RHEA:100": {
                "left": list(left),
                "right": list(right),
                "proteins": {
                    accession: {"directions": value, "evidence": ["ECO:0000269"]}
                    for accession, value in directions.items()
                },
            }
        }
    }


def converter(sign=1):
    s = m("a", "b")
    return ("CONV", {s["a"]: -sign, s["b"]: sign}, (-1000, 1000))


def test_uniprot_direction_is_applied_when_every_protein_agrees():
    model = model_with(converter(-1), genes={"CONV": ("G1 or G2", "RHEA:101")})
    report = curate_directions(
        model,
        evidence=evidence({"P1": ["left-to-right"], "P2": ["left-to-right"]}),
    )
    reaction = model.reactions.CONV
    assert reaction.bounds == (0, 1000)
    assert reaction.metabolites[model.metabolites.a_c] == -1
    row = report["applied"][0]
    assert row["sources"] == ["uniprot"]
    assert row["reoriented"] is True
    assert row["evidence"]["uniprot"]["RHEA:100"] == {
        "P1": {"directions": ["left-to-right"], "evidence": ["ECO:0000269"]},
        "P2": {"directions": ["left-to-right"], "evidence": ["ECO:0000269"]},
    }


@pytest.mark.parametrize(
    "directions",
    [
        {"P1": ["left-to-right"], "P2": ["right-to-left"]},
        {"P1": ["left-to-right", "right-to-left"]},
        {"P1": []},
    ],
)
def test_uniprot_without_one_agreed_direction_is_not_applied(directions):
    model = model_with(converter(), genes={"CONV": ("G1 or G2", "RHEA:100")})
    report = curate_directions(model, evidence=evidence(directions))
    assert report["applied"] == []
    assert model.reactions.CONV.bounds == (-1000, 1000)


def test_uniprot_orientation_that_cannot_be_matched_is_reported():
    model = model_with(converter(), genes={"CONV": ("G1", "RHEA:100")})
    report = curate_directions(
        model,
        evidence=evidence(
            {"P1": ["left-to-right"]}, left=["CHEBI:9"], right=["CHEBI:8"]
        ),
    )
    assert report["applied"] == []
    assert report["skipped"] == [
        {"reaction": "CONV", "reason": "orientation-unresolved"}
    ]


def test_rule_and_uniprot_in_opposite_directions_are_skipped():
    identifier, stoichiometry, bounds = oxygenase()
    model = model_with(
        (identifier, stoichiometry, bounds), genes={"OXY": ("G1", "RHEA:100")}
    )
    report = curate_directions(
        model,
        rules=["oxygenation"],
        evidence=evidence({"P1": ["right-to-left"]}),
    )
    assert report["applied"] == []
    assert report["skipped"] == [{"reaction": "OXY", "reason": "sources-disagree"}]
    assert model.reactions.OXY.bounds == (-1000, 1000)


def test_task_gate_reverts_only_the_restriction_that_breaks_a_task():
    first = oxygenase("OXY1")
    second = oxygenase("OXY2")
    model = model_with(first, second)

    def check(model, only=None):
        # Task T needs OXY2 to run backwards.
        failing = set()
        if (only is None or "T" in only) and model.reactions.OXY2.lower_bound >= 0:
            failing.add("T")
        return failing

    report = curate_directions(model, rules=["oxygenation"], check=check)
    assert model.reactions.OXY1.bounds == (0, 1000)
    assert model.reactions.OXY2.bounds == (-1000, 1000)
    assert [row["reaction"] for row in report["applied"]] == ["OXY1"]
    assert report["reverted"] == [{"reaction": "OXY2", "breaks": ["T"]}]
    assert report["checks"]["baseline_failures"] == []


def test_task_gate_reverts_a_reoriented_reaction_exactly():
    model = model_with(oxygenase(sign=-1))
    before = {item.id: value for item, value in model.reactions.OXY.metabolites.items()}
    report = curate_directions(
        model,
        rules=["oxygenation"],
        check=lambda model, only=None: (
            {"T"} if model.reactions.OXY.lower_bound >= 0 else set()
        ),
    )
    assert report["applied"] == []
    after = {item.id: value for item, value in model.reactions.OXY.metabolites.items()}
    assert after == before
    assert model.reactions.OXY.bounds == (-1000, 1000)


def test_proposals_list_every_candidate_with_its_rule():
    model = model_with(oxygenase(), oxygenase("OXY2", sign=-1))
    rows = proposals(model, rules=["oxygenation"])
    assert [(row["reaction"], row["orientation"]) for row in rows] == [
        ("OXY", 1),
        ("OXY2", -1),
    ]


def test_freeze_direction_evidence(tmp_path):
    uniprot = {
        "results": [
            {
                "primaryAccession": "P05093",
                "comments": [
                    {
                        "commentType": "CATALYTIC ACTIVITY",
                        "reaction": {
                            "name": "A + O2 = B + acetate",
                            "reactionCrossReferences": [
                                {"database": "Rhea", "id": "RHEA:50244"},
                                {"database": "ChEBI", "id": "CHEBI:15379"},
                            ],
                            "evidences": [{"evidenceCode": "ECO:0000269"}],
                        },
                        "physiologicalReactions": [
                            {
                                "directionType": "left-to-right",
                                "reactionCrossReference": {
                                    "database": "Rhea",
                                    "id": "RHEA:50245",
                                },
                                "evidences": [{"evidenceCode": "ECO:0000250"}],
                            }
                        ],
                    }
                ],
            }
        ]
    }
    uniprot_path = tmp_path / "uniprot.json.gz"
    uniprot_path.write_bytes(gzip.compress(json.dumps(uniprot).encode()))
    rhea_path = tmp_path / "rhea-reactions.txt.gz"
    rhea_path.write_bytes(
        gzip.compress(
            b"ENTRY       RHEA:50244\n"
            b"DEFINITION  A + O2 = B + 2 H(+)\n"
            b"EQUATION    CHEBI:1 + CHEBI:15379 = CHEBI:2 + 2 CHEBI:15378\n"
            b"///\n"
            b"ENTRY       RHEA:50245\n"
            b"DEFINITION  A + O2 => B + 2 H(+)\n"
            b"EQUATION    CHEBI:1 + CHEBI:15379 => CHEBI:2 + 2 CHEBI:15378\n"
            b"///\n"
        )
    )
    frozen = freeze_direction_evidence(uniprot_path, rhea_path)
    assert frozen["schema_version"] == 1
    assert len(frozen["uniprot_sha256"]) == len(frozen["rhea_sha256"]) == 64
    assert frozen["reactions"] == {
        "RHEA:50244": {
            "left": ["CHEBI:1", "CHEBI:15379"],
            "right": ["CHEBI:2", "CHEBI:15378"],
            "proteins": {
                "P05093": {"directions": ["left-to-right"], "evidence": ["ECO:0000250"]}
            },
        }
    }


def _stage_context(tmp_path, model, settings):
    from types import SimpleNamespace

    from thg_protocol.io.models import save_json
    from thg_protocol.runtime.hashing import sha256_file
    from thg_protocol.runtime.stage import StageContext

    path = tmp_path / "beta1.json"
    save_json(model, path)
    manifest = {
        "steps": {
            "export-beta1": {
                "status": "completed",
                "outputs": [
                    {"role": "model", "path": "beta1.json", "sha256": sha256_file(path)}
                ],
            }
        }
    }
    config = SimpleNamespace(
        workflow="reference",
        sections={"reference": {"direction_curation": settings}, "gapfill": {}},
        run=SimpleNamespace(name="toy"),
    )
    return StageContext(config, tmp_path, manifest)


def test_direction_stage_is_off_without_its_setting():
    from types import SimpleNamespace

    from thg_protocol.workflow.directions import DirectionCurationStage

    stage = DirectionCurationStage()
    assert not stage.enabled(SimpleNamespace(sections={"reference": {}}))
    assert not stage.enabled(SimpleNamespace(sections={}))
    assert stage.enabled(
        SimpleNamespace(sections={"reference": {"direction_curation": {"rules": []}}})
    )


def test_direction_stage_writes_the_curated_model_and_report(tmp_path):
    from thg_protocol.io.models import load_model
    from thg_protocol.workflow.directions import DirectionCurationStage

    model = model_with(oxygenase())
    for name in ("a", "nadph", "o2", "b", "nadp", "h2o"):
        exchange = cobra.Reaction(f"EX_{name}", lower_bound=-10, upper_bound=1000)
        model.add_reactions([exchange])
        exchange.add_metabolites({model.metabolites.get_by_id(f"{name}_c"): -1})
    model.objective = "EX_b"
    context = _stage_context(
        tmp_path, model, {"rules": ["oxygenation"], "energy_assay": False}
    )
    work = tmp_path / "work"
    work.mkdir()
    stage = DirectionCurationStage()
    result = stage.run(context, work)
    stage.validate(result)
    outputs = dict(result.outputs)
    curated = load_model(outputs["model"])
    assert curated.reactions.OXY.bounds == (0, 1000)
    report = json.loads(outputs["report"].read_text())
    assert report["counts"]["applied"] == 1
    assert report["checks"]["baseline_failures"] == []
    assert result.summary["applied"] == 1


def test_direction_stage_fingerprint_follows_the_evidence_file(tmp_path):
    from thg_protocol.workflow.directions import DirectionCurationStage

    evidence_path = tmp_path / "evidence.json"
    evidence_path.write_text(json.dumps({"reactions": {}}))
    context = _stage_context(
        tmp_path, model_with(oxygenase()), {"evidence_file": str(evidence_path)}
    )
    stage = DirectionCurationStage()
    before = stage.fingerprint_data(context)
    evidence_path.write_text(json.dumps({"reactions": {"RHEA:4": {}}}))
    assert stage.fingerprint_data(context) != before


def test_load_beta1_takes_the_curated_model_when_curation_ran(tmp_path):
    from types import SimpleNamespace

    from thg_protocol.runtime.stage import StageContext
    from thg_protocol.workflow.beta2._stages import _reference_beta1_upstream

    def step(path):
        return {
            "status": "completed",
            "outputs": [{"role": "model", "path": path, "sha256": "x"}],
        }

    config = SimpleNamespace(workflow="reference")
    manifest = {"steps": {"export-beta1": step("b1.json")}}
    upstream = _reference_beta1_upstream(StageContext(config, tmp_path, manifest))
    assert upstream["stage_id"] == "export-beta1"
    manifest["steps"]["curate-directions"] = step("curated.json")
    upstream = _reference_beta1_upstream(StageContext(config, tmp_path, manifest))
    assert upstream["stage_id"] == "curate-directions"
    manifest["steps"]["curate-directions"] = {"status": "skipped", "outputs": []}
    upstream = _reference_beta1_upstream(StageContext(config, tmp_path, manifest))
    assert upstream["stage_id"] == "export-beta1"


def test_reference_workflow_runs_direction_curation_before_beta2():
    from thg_protocol.workflow.reference import REFERENCE_STAGES

    ids = [stage.id for stage in REFERENCE_STAGES]
    assert ids.index("export-beta1") < ids.index("curate-directions")
    assert ids.index("curate-directions") < ids.index("load-beta1")
    load = next(stage for stage in REFERENCE_STAGES if stage.id == "load-beta1")
    assert "curate-directions" in load.dependencies


def test_boundary_reactions_are_never_restricted():
    # Review finding: the O2 exchange (O2 on one side only) was made
    # secretion-only by the oxygenation rule, closing O2 uptake.
    s = m("o2@e", "pi")
    model = model_with(
        ("EX_o2", {s["o2@e"]: -1}, (-1000, 1000)),
        ("EX_pi", {s["pi"]: 1}, (-1000, 1000)),
    )
    report = curate_directions(model, rules=list(RULES))
    assert report["applied"] == []
    assert model.reactions.EX_o2.bounds == (-1000, 1000)
    assert model.reactions.EX_pi.bounds == (-1000, 1000)


def test_uniprot_protein_without_a_direction_blocks_agreement():
    model = model_with(converter(), genes={"CONV": ("G1 or G2", "RHEA:100")})
    report = curate_directions(
        model, evidence=evidence({"P1": ["left-to-right"], "P2": []})
    )
    assert report["applied"] == []
    assert model.reactions.CONV.bounds == (-1000, 1000)
