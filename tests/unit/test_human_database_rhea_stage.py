"""``add-human-database``: Rhea enzyme reactions placed before Rhea transports."""

import json
from pathlib import Path
from types import SimpleNamespace

import cobra
import pytest

from thg_protocol.io.models import save_json
from thg_protocol.runtime.hashing import sha256_file
from thg_protocol.runtime.stage import StageContext

ROOT = Path(__file__).resolve().parents[2]


def _config(**gapfill):
    return SimpleNamespace(workflow="reference", sections={"gapfill": gapfill})


def _toy():
    model = cobra.Model("toy")
    for comp in ("c", "m"):
        for chebi, formula in (("CHEBI:1", "C3H6O3"), ("CHEBI:2", "C3H6O3")):
            met = cobra.Metabolite(
                f"m{chebi[6:]}_{comp}", formula=formula, charge=0, compartment=comp
            )
            met.annotation = {"chebi": chebi}
            model.add_metabolites([met])
    return model


def _step(run_dir, path, role="model"):
    return {
        "status": "completed",
        "outputs": [
            {
                "role": role,
                "path": str(path.relative_to(run_dir)),
                "sha256": sha256_file(path),
            }
        ],
    }


def _manifest(run_dir, **models):
    gate = run_dir / "gate.json"
    gate.write_text(json.dumps({"status": "passed"}))
    steps = {"gate-beta2": _step(run_dir, gate, "gate")}
    for stage_id, model in models.items():
        path = run_dir / f"{stage_id}.json"
        save_json(model, path)
        steps[stage_id] = _step(run_dir, path)
    return {"steps": steps}


ENZYME_CATALOGUE = {
    "schema_version": 3,
    "kind": "enzyme",
    "taxon": 9606,
    "aliases": {},
    "chemicals": {},
    "records": [
        {
            "rhea": "RHEA:1000",
            "uniprot": "P1",
            "genes": ["ENSG1"],
            "reference": "PMID:1",
            "location": "m",
            "membrane": "m",
            "equation": "A = B",
            "direction": "both",
            "stoichiometry": "defined",
            "terms": [["CHEBI:1", "m", -1], ["CHEBI:2", "m", 1]],
        }
    ],
}
TRANSPORT_CATALOGUE = {
    "schema_version": 3,
    "taxon": 9606,
    "aliases": {},
    "chemicals": {},
    "records": [],
}
ADDITIONS = {
    "schema_version": 1,
    "additions": [{"model_chebi": "CHEBI:1", "add_chebi": "CHEBI:9", "reason": "t"}],
}


def test_stage_disabled_without_catalogue():
    from thg_protocol.workflow.human_database_rhea import HumanDatabaseRheaStage

    stage = HumanDatabaseRheaStage()
    assert not stage.enabled(_config(rhea_before_ptr=True))
    assert stage.enabled(_config(rhea_enzyme_catalogue="x.json"))
    assert stage.id == "add-human-database" and stage.dependencies == ("gate-beta2",)


def test_stage_places_enzymes_on_beta2_export(tmp_path):
    from thg_protocol.workflow.human_database_rhea import HumanDatabaseRheaStage

    catalogue = tmp_path / "enzymes.json"
    catalogue.write_text(json.dumps(ENZYME_CATALOGUE))
    additions = tmp_path / "additions.json"
    additions.write_text(json.dumps(ADDITIONS))
    config = _config(
        rhea_enzyme_catalogue=str(catalogue),
        rhea_chebi_additions=str(additions),
        energy_assay_compartments=None,
    )
    context = StageContext(
        config, tmp_path, _manifest(tmp_path, **{"export-beta2": _toy()})
    )
    work = tmp_path / "work"
    work.mkdir()
    result = HumanDatabaseRheaStage().run(context, work)
    outputs = dict(result.outputs)
    assert outputs["model"].name == "human-database.json"
    report = json.loads(outputs["report"].read_text())
    assert report["added"] == ["THG_RHEA_1000_m"]
    assert report["source"]["stage"] == "export-beta2"
    assert report["chebi_additions"]["metabolites"]
    assert result.summary["added"] == 1
    model = cobra.io.load_json_model(str(outputs["model"]))
    assert "CHEBI:9" in model.metabolites.m1_c.annotation["chebi"]


def test_fingerprint_follows_enzyme_catalogue(tmp_path):
    from thg_protocol.workflow.human_database_rhea import HumanDatabaseRheaStage

    catalogue = tmp_path / "enzymes.json"
    catalogue.write_text(json.dumps(ENZYME_CATALOGUE))
    context = StageContext(
        _config(rhea_enzyme_catalogue=str(catalogue)), tmp_path, {"steps": {}}
    )
    stage = HumanDatabaseRheaStage()
    before = stage.fingerprint_data(context)
    catalogue.write_text(json.dumps({**ENZYME_CATALOGUE, "records": []}))
    assert stage.fingerprint_data(context) != before


def test_rhea_transports_take_human_database_model_when_completed(tmp_path):
    from thg_protocol.workflow.rhea_transports import RheaTransportStage

    catalogue = tmp_path / "transports.json"
    catalogue.write_text(json.dumps(TRANSPORT_CATALOGUE))
    additions = tmp_path / "additions.json"
    additions.write_text(json.dumps(ADDITIONS))
    config = _config(
        rhea_before_ptr=True,
        rhea_catalogue=str(catalogue),
        rhea_chebi_additions=str(additions),
        energy_assay_compartments=None,
    )
    manifest = _manifest(
        tmp_path, **{"export-beta2": _toy(), "add-human-database": _toy()}
    )
    work = tmp_path / "work"
    work.mkdir()
    result = RheaTransportStage().run(StageContext(config, tmp_path, manifest), work)
    report = json.loads(dict(result.outputs)["report"].read_text())
    assert report["source"]["stage"] == "add-human-database"
    assert report["chebi_additions"] == {"applied_in": "add-human-database"}
    assert "add-human-database" in RheaTransportStage.dependencies


def test_gapfill_source_prefers_rhea_then_human_database():
    from thg_protocol.workflow.gapfill import _gapfill_source_stage, gapfill_stages

    def steps(*completed):
        return {"steps": {key: {"status": "completed"} for key in completed}}

    assert _gapfill_source_stage(steps("add-human-database")) == "add-human-database"
    assert (
        _gapfill_source_stage(steps("add-human-database", "add-rhea-transports"))
        == "add-rhea-transports"
    )
    load = gapfill_stages(reference=True)[0]
    assert "add-human-database" in load.dependencies


def test_reference_workflow_runs_human_database_before_rhea_transports():
    from thg_protocol.workflow.reference import REFERENCE_STAGES

    ids = [stage.id for stage in REFERENCE_STAGES]
    assert ids.index("gate-beta2") < ids.index("add-human-database")
    assert ids.index("add-human-database") < ids.index("add-rhea-transports")


def test_config_accepts_rhea_enzyme_catalogue(tmp_path):
    from thg_protocol.workflow.config import load_workflow_config

    payload = json.loads((ROOT / "configs/reference.json").read_text())
    payload["run"]["output_dir"] = str(tmp_path / "run")
    # Only has to exist: the real input model is not in the repository.
    model = tmp_path / "model.xml"
    model.touch()
    payload["beta1"]["input_model"] = str(model)
    payload["gapfill"]["rhea_transport_file"] = str(
        ROOT / "configs/rhea-transports.json"
    )
    payload["gapfill"]["task_suite"] = str(
        ROOT / "files/metabolic_tasks/metabolicTasks_Essential.txt"
    )
    payload["gapfill"]["rhea_enzyme_catalogue"] = str(
        ROOT / "configs/rhea-enzymes-v1.json"
    )
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload))
    load_workflow_config(path)  # no ConfigError


def test_stage_table_has_human_database_row():
    from thg_protocol.workflow.reference_reporting import _diff_chain

    manifest = {
        "steps": {
            key: {"status": "completed"}
            for key in ("export-beta2", "add-human-database", "add-rhea-transports")
        }
    }
    rows = [row[0] for row in _diff_chain(manifest)]
    assert rows.index("human-database-rhea") < rows.index("rhea-transports")


@pytest.mark.parametrize("key", ["rhea_enzyme_catalogue"])
def test_enzyme_catalogue_not_a_gapfill_parameter(key):
    from thg_protocol.workflow.gapfill import _parameters

    assert key not in _parameters({key: "x", "tradeoff_lambda": 1})


def test_config_rejects_missing_enzyme_catalogue(tmp_path):
    from thg_protocol.workflow.config import ConfigError, load_workflow_config

    payload = json.loads((ROOT / "configs/reference.json").read_text())
    payload["run"]["output_dir"] = str(tmp_path / "run")
    # Only has to exist: the real input model is not in the repository.
    model = tmp_path / "model.xml"
    model.touch()
    payload["beta1"]["input_model"] = str(model)
    payload["gapfill"]["rhea_transport_file"] = str(
        ROOT / "configs/rhea-transports.json"
    )
    payload["gapfill"]["task_suite"] = str(
        ROOT / "files/metabolic_tasks/metabolicTasks_Essential.txt"
    )
    payload["gapfill"]["rhea_enzyme_catalogue"] = str(tmp_path / "missing.json")
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload))
    with pytest.raises(ConfigError, match="rhea_enzyme_catalogue"):
        load_workflow_config(path)
