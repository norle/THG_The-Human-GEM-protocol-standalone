from thg_protocol.workflow.beta2 import BETA2_STAGE_IDS, BETA2_WORKFLOW
from thg_protocol.workflow.beta2._stages import beta2_stages


def test_beta2_workflow_contract_is_unchanged():
    stages = beta2_stages()
    assert BETA2_WORKFLOW.id == "beta2"
    assert tuple(stage.id for stage in stages) == BETA2_STAGE_IDS
    assert {stage.id: stage.dependencies for stage in stages} == {
        "load-beta1": (),
        "collect-catalysis-evidence": ("load-beta1",),
        "collect-gpr-evidence": ("collect-catalysis-evidence",),
        "resolve-gprs": ("collect-catalysis-evidence", "collect-gpr-evidence"),
        "normalize-compartments": ("resolve-gprs",),
        "collect-location-evidence": ("normalize-compartments",),
        "collect-reaction-location-evidence": ("collect-location-evidence",),
        "resolve-compartment-evidence": (
            "normalize-compartments",
            "collect-location-evidence",
            "collect-reaction-location-evidence",
        ),
        "infer-complex-and-isoenzyme-locations": (
            "resolve-compartment-evidence",
            "resolve-gprs",
        ),
        "generate-expansion-plan": ("infer-complex-and-isoenzyme-locations",),
        "apply-expansion-decisions": ("generate-expansion-plan",),
        "apply-expansion": ("apply-expansion-decisions",),
        "consolidate-expanded-model": ("apply-expansion",),
        "validate-beta2": ("consolidate-expanded-model",),
        "export-beta2": ("validate-beta2",),
    }


def test_reference_beta2_declares_its_beta1_dependency():
    from thg_protocol.workflow.reference import REFERENCE_STAGES

    load = next(stage for stage in REFERENCE_STAGES if stage.id == "load-beta1")
    assert load.dependencies == ("export-beta1", "curate-directions")


def test_reference_fingerprint_tracks_artifacts_not_its_own_manifest(tmp_path):
    import json
    from types import SimpleNamespace

    from thg_protocol.runtime.hashing import artifact_record, sha256_json
    from thg_protocol.runtime.stage import StageContext
    from thg_protocol.workflow.beta2._stages import Beta2Stage

    source = tmp_path / "model.json"
    source.write_text("{}")
    manifest = {
        "steps": {
            "export-beta1": {
                "status": "completed",
                "outputs": [artifact_record("model", source, tmp_path)],
            }
        }
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    config = SimpleNamespace(
        workflow="reference",
        sections={"beta2": {}},
        source_path=tmp_path / "config.json",
    )
    context = StageContext(config, tmp_path, manifest)
    stage = Beta2Stage("load-beta1", ("export-beta1",))
    before = sha256_json(stage.fingerprint_data(context))
    external_config = SimpleNamespace(
        workflow="beta2",
        source_path=config.source_path,
        sections={
            "beta2": {
                "upstream": {
                    "run_dir": str(tmp_path),
                    "stage_id": "export-beta1",
                    "role": "model",
                }
            }
        },
    )
    external = StageContext(external_config, tmp_path, manifest)
    external_before = sha256_json(stage.fingerprint_data(external))
    manifest["updated_at"] = "downstream stage finished"
    path.write_text(json.dumps(manifest))
    assert sha256_json(stage.fingerprint_data(context)) == before
    assert sha256_json(stage.fingerprint_data(external)) != external_before
    source.write_text('{"changed": true}')
    manifest["steps"]["export-beta1"]["outputs"] = [
        artifact_record("model", source, tmp_path)
    ]
    path.write_text(json.dumps(manifest))
    assert sha256_json(stage.fingerprint_data(context)) != before
    source.write_text("tampered")
    assert "upstream_error" in stage.fingerprint_data(context)


def test_fill_compartment_names_fills_only_empty():
    from thg_protocol.curation.beta2 import fill_compartment_names

    names = {"a": "", "c": "Cytosol"}
    assert fill_compartment_names(names, {"a": "cell membrane", "c": "cytosol"}) == [
        "a"
    ]
    assert names == {"a": "Cell membrane", "c": "Cytosol"}


def test_fill_compartment_names_skips_ids_without_config_name():
    from thg_protocol.curation.beta2 import fill_compartment_names

    names = {"v": "", "z": None}
    assert fill_compartment_names(names, {"v": "vesicle"}) == ["v"]
    assert names == {"v": "Vesicle", "z": None}


def test_export_beta2_writes_compartment_names_to_json_and_sbml(tmp_path):
    import json

    import cobra

    from thg_protocol.io.models import load_model, save_json
    from thg_protocol.workflow.beta2._stages import _write_beta2_export

    model = cobra.Model("toy")
    model.add_metabolites(
        [
            cobra.Metabolite("x_a", compartment="a", formula="C", charge=0),
            cobra.Metabolite("x_c", compartment="c", formula="C", charge=0),
        ]
    )
    reaction = cobra.Reaction("R1", lower_bound=-1000, upper_bound=1000)
    model.add_reactions([reaction])
    reaction.add_metabolites({"x_a": -1, "x_c": 1})
    model.compartments = {"a": "", "c": "Cytosol"}
    source = save_json(model, tmp_path / "consolidated.json")
    before = json.loads(source.read_text())

    filled = _write_beta2_export(
        source,
        tmp_path / "out.json",
        tmp_path / "out.xml",
        {"a": "cell membrane", "c": "cytosol"},
    )

    assert filled == ["a"]
    written = json.loads((tmp_path / "out.json").read_text())
    assert written["compartments"] == {"a": "Cell membrane", "c": "Cytosol"}
    assert {k: v for k, v in written.items() if k != "compartments"} == {
        k: v for k, v in before.items() if k != "compartments"
    }
    assert load_model(tmp_path / "out.xml").compartments["a"] == "Cell membrane"


def test_export_beta2_with_names_present_copies_bytes(tmp_path):
    import cobra

    from thg_protocol.io.models import save_json
    from thg_protocol.workflow.beta2._stages import _write_beta2_export

    model = cobra.Model("toy")
    model.add_metabolites([cobra.Metabolite("x_c", compartment="c")])
    model.compartments = {"c": "Cytosol"}
    source = save_json(model, tmp_path / "consolidated.json")
    assert (
        _write_beta2_export(
            source, tmp_path / "out.json", tmp_path / "out.xml", {"c": "cytosol"}
        )
        == []
    )
    assert (tmp_path / "out.json").read_bytes() == source.read_bytes()
