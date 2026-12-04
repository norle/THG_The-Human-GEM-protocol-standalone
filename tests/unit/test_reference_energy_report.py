"""The reference report carries the energy assay and its denominator."""

from thg_protocol.workflow.reference_reporting import (
    _energy_markdown,
    _markdown,
    energy_section,
)

KEYS = {
    "requested",
    "tested",
    "not_found",
    "missing_pools",
    "ambiguous",
    "unassayed_pools",
    "cycles",
    "compartments",
    "by_compartment",
    "expansion_rejected",
    "gapfill_rejected",
    "export_passed",
}


def _assay(passed=True):
    return {
        "requested": ["MNXM3", "MNXM6"],
        "tested": ["atp_c"],
        "not_found": {"MNXM6": ["MNXM6"]},
        "missing_pools": {},
        "ambiguous": {},
        "unassayed_pools": {"MNXM3": ["atp_a", "atp_v"]},
        "cycles": {},
        "assays": [],
        "passed": passed,
        "status": "evaluated",
    }


def test_reference_report_carries_energy_section():
    section = energy_section(
        expansion_gate={"status": "checked", "rejected": {"R1_r": ["atp_c"]}},
        gapfill_gate={
            "energy_rejected": [{"reaction": "GAPFILL_x", "energy_metabolite": "atp_c"}]
        },
        energy_validation={"json": _assay(), "xml": _assay()},
    )
    assert set(section) == KEYS
    assert section["expansion_rejected"] == {"count": 1, "ids": ["R1_r"]}
    assert section["gapfill_rejected"] == [
        {"reaction": "GAPFILL_x", "energy_metabolite": "atp_c"}
    ]
    assert section["export_passed"] == {"json": True, "xml": True}
    assert section["unassayed_pools"] == {"MNXM3": ["atp_a", "atp_v"]}
    report = {
        "input": {"counts": {"reactions": 1}},
        "stages": [],
        "overall": {
            "counts_before": {"reactions": 1},
            "counts_after": {"reactions": 2},
        },
        "energy": section,
    }
    text = _markdown(report)
    assert "Energy-generating cycles" in text
    assert "atp_a" in text and "GAPFILL_x" in text and "MNXM6" in text


def test_export_reference_writes_the_energy_section(tmp_path):
    import json
    from types import SimpleNamespace

    import cobra
    import pytest

    pytest.importorskip("memote")
    from test_gapfill_energy_gate import egc_model

    from thg_protocol.runtime.stage import StageContext
    from thg_protocol.workflow.reference_reporting import ReferenceReportStage

    files = {
        "model.json": None,
        "report.json": {
            "input": {"counts": {"reactions": 3}},
            "stages": [],
            "overall": {
                "counts_before": {"reactions": 3},
                "counts_after": {"reactions": 3},
            },
        },
        "report.md": "",
        "beta2-energy-gate.json": {"status": "checked", "rejected": {"R_r": ["x"]}},
        "gapfill-gate.json": {
            "energy_rejected": [{"reaction": "GAPFILL_y", "energy_metabolite": "atp_c"}]
        },
    }
    cobra.io.save_json_model(
        egc_model(with_transport=False), str(tmp_path / "model.json")
    )
    for name, value in files.items():
        if value is not None:
            path = tmp_path / name
            path.write_text(value if isinstance(value, str) else json.dumps(value))

    def step(*outputs):
        return {
            "status": "completed",
            "outputs": [{"role": role, "path": path} for role, path in outputs],
        }

    manifest = {
        "steps": {
            "export-gapfilled-reference": step(("model", "model.json")),
            "summarize-reference": step(
                ("report", "report.json"), ("report-markdown", "report.md")
            ),
            "apply-expansion": step(("energy-gate", "beta2-energy-gate.json")),
            "gate-gapfill": step(("gate", "gapfill-gate.json")),
        }
    }
    config = SimpleNamespace(
        sections={"gapfill": {"require_energy_cycle_gate": True}},
        run=SimpleNamespace(name="toy"),
    )
    work = tmp_path / "work"
    work.mkdir()
    stage = ReferenceReportStage(
        "export-reference", ("summarize-reference", "export-gapfilled-reference")
    )
    result = stage.run(StageContext(config, tmp_path, manifest), work)
    outputs = dict(result.outputs)
    report = json.loads(outputs["report"].read_text())
    assert report["energy"]["expansion_rejected"] == {"count": 1, "ids": ["R_r"]}
    assert report["energy"]["gapfill_rejected"][0]["reaction"] == "GAPFILL_y"
    assert report["energy"]["export_passed"] == {"json": True, "xml": True}
    assert report["energy"]["tested"] == ["atp_c"]
    assert "Energy-generating cycles" in outputs["report-markdown"].read_text()


def test_reference_energy_report_shows_the_denominator_per_compartment():
    assay = {
        **_assay(),
        "tested": ["MNXM3@c", "MNXM3@m"],
        "not_found": {"MNXM6@m": ["MNXM6"]},
        "unassayed_pools": {},
        "compartments": ["c", "m"],
        "by_compartment": {
            "c": {
                "tested": ["MNXM3"],
                "not_found": [],
                "missing_pools": [],
                "cycles": [],
            },
            "m": {
                "tested": ["MNXM3"],
                "not_found": ["MNXM6"],
                "missing_pools": [],
                "cycles": [],
            },
        },
    }
    section = energy_section(
        expansion_gate=None,
        gapfill_gate=None,
        energy_validation={"json": assay, "xml": assay},
    )
    assert section["compartments"] == ["c", "m"]
    text = "\n".join(_energy_markdown(section))
    assert "| m | 1 | 1 (MNXM6) | 0 | 0 |" in text


def test_export_reference_assays_the_configured_compartments(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import thg_protocol.validation as validation
    from thg_protocol.workflow import reference_reporting

    seen = []
    monkeypatch.setattr(
        validation,
        "verify_exported_energy",
        lambda *args: seen.append(args[3] if len(args) > 3 else None),
    )
    config = SimpleNamespace(
        sections={
            "gapfill": {
                "require_energy_cycle_gate": True,
                "energy_assay_compartments": "all",
            }
        }
    )
    reference_reporting._verify_energy(
        config, tmp_path / "m.json", tmp_path / "m.xml", tmp_path / "e.json"
    )
    assert seen == ["all"]


def test_stage_table_attributes_direction_and_rhea_changes_to_their_stages():
    from thg_protocol.workflow.reference_reporting import _diff_chain

    def steps(*completed):
        return {"steps": {key: {"status": "completed"} for key in completed}}

    base = ("export-beta1", "export-beta2", "export-gapfilled-reference")
    assert _diff_chain(steps(*base)) == [
        ("beta1", "input", "export-beta1", "export-beta1"),
        ("beta2", "export-beta1", "export-beta2", "export-beta2"),
        ("gapfill", "export-beta2", "export-gapfilled-reference", "apply-gapfill"),
    ]
    full = steps(
        *base, "curate-directions", "integrate-human-database", "add-rhea-transports"
    )
    assert _diff_chain(full) == [
        ("beta1", "input", "export-beta1", "export-beta1"),
        ("directions", "export-beta1", "curate-directions", "curate-directions"),
        ("beta2", "curate-directions", "export-beta2", "export-beta2"),
        (
            "human-database",
            "export-beta2",
            "integrate-human-database",
            "integrate-human-database",
        ),
        (
            "rhea-transports",
            "integrate-human-database",
            "add-rhea-transports",
            "add-rhea-transports",
        ),
        (
            "gapfill",
            "add-rhea-transports",
            "export-gapfilled-reference",
            "apply-gapfill",
        ),
    ]
