"""Gap-filled transports that close an energy-generating cycle are rejected."""

import json

import cobra
import pytest

from thg_protocol.gapfill import gapfill_model
from thg_protocol.gapfill.gate import apply_energy_cycle_gate
from thg_protocol.gapfill.ptr import PtrCandidate, run_sink_milp

pytest.importorskip("memote")

PTR_ID = "GAPFILL_PTR_x_c_x_e"


def egc_model(*, with_transport: bool) -> cobra.Model:
    """ATP is made from ADP + Pi when x_c is converted to y_c.

    y_c can only get back to x_c through the extracellular compartment and the
    transport PTR, so PTR closes a cycle that charges ATP from nothing.
    """
    model = cobra.Model("egc")
    model.compartments = {"c": "cytosol", "e": "extracellular space"}

    def metabolite(identifier, mnx=None, compartment="c"):
        item = cobra.Metabolite(identifier, compartment=compartment)
        if mnx:
            item.annotation = {"metanetx.chemical": mnx}
        return item

    atp = metabolite("atp_c", "MNXM3")
    adp = metabolite("adp_c", "MNXM7")
    phosphate = metabolite("pi_c", "MNXM9")
    proton = metabolite("h_c", "MNXM1")
    water = metabolite("h2o_c", "MNXM2")
    x_c, y_c = metabolite("x_c"), metabolite("y_c")
    x_e, y_e = metabolite("x_e", compartment="e"), metabolite("y_e", compartment="e")

    def add(identifier, stoichiometry, lower=0, upper=1000):
        reaction = cobra.Reaction(identifier, lower_bound=lower, upper_bound=upper)
        model.add_reactions([reaction])
        reaction.add_metabolites(stoichiometry)

    add(
        "R_down",
        {x_c: -1, adp: -1, phosphate: -1, proton: -1, y_c: 1, atp: 1, water: 1},
    )
    add("R_t1", {y_c: -1, y_e: 1})
    add("R_t2", {y_e: -1, x_e: 1})
    if with_transport:
        add(PTR_ID, {x_e: -1, x_c: 1})
    return model


def transport_candidate() -> PtrCandidate:
    # x_e is only produced, x_c only consumed: x_e must drain into x_c.
    return PtrCandidate(
        "x_c", "x_e", "x", ("c", "e"), (1, 1), "A", PTR_ID, direction=-1
    )


def test_gate_rejects_an_added_reaction_that_closes_an_energy_cycle():
    model = egc_model(with_transport=True)
    report = apply_energy_cycle_gate(model, [PTR_ID])
    assert report["status"] == "checked"
    assert report["rejected"] == {PTR_ID: ["atp_c"]}
    assert PTR_ID not in model.reactions
    assert report["final"]["cycles"] == {}
    assert report["final"]["assays"][0]["maximum"] == 0


def test_gate_passes_a_model_without_energy_cycles():
    model = egc_model(with_transport=False)
    report = apply_energy_cycle_gate(model, ["R_t1"])
    assert report["status"] == "checked" and report["rejected"] == {}
    assert "R_t1" in model.reactions


def test_gate_never_removes_reactions_it_was_not_asked_about():
    model = egc_model(with_transport=True)
    report = apply_energy_cycle_gate(model, [PTR_ID])
    assert {"R_down", "R_t1", "R_t2"} <= {r.id for r in model.reactions}
    assert set(report["rejected"]) == {PTR_ID}


def test_gate_is_skipped_when_energy_metabolites_cannot_be_identified():
    model = cobra.Model("plain")
    model.compartments = {"c": "cytosol"}
    first = cobra.Metabolite("alpha_c", compartment="c")
    second = cobra.Metabolite("beta_c", compartment="c")
    reaction = cobra.Reaction("R1")
    model.add_reactions([reaction])
    reaction.add_metabolites({first: -1, second: 1})
    report = apply_energy_cycle_gate(model, ["R1"])
    assert report["status"] == "skipped" and report["rejected"] == {}
    assert "R1" in model.reactions


def test_gate_records_an_inherited_cycle_without_removing_reactions():
    model = egc_model(with_transport=True)
    report = apply_energy_cycle_gate(model, [])
    assert report["status"] == "checked"
    assert report["baseline"]["cycles"] == report["final"]["cycles"]
    assert PTR_ID in report["final"]["cycles"]["atp_c"]
    assert report["rejected"] == {}
    assert PTR_ID in model.reactions


def test_sink_milp_drops_a_connector_that_creates_an_energy_cycle():
    candidate = transport_candidate()
    parameters = {"allowed_connections": [["c", "e"]], "max_additions": 10}
    result = run_sink_milp(
        egc_model(with_transport=False),
        parameters,
        candidates=[candidate],
        connectors=[candidate],
        coverage=[],
    )
    assert result.selected == []
    assert PTR_ID not in result.model.reactions
    assert result.status == "partial"
    assert result.stop_reason == "energy-cycle-gate"
    assert result.candidate_coverage[PTR_ID] == "rejected-energy-cycle"
    assert result.solver["energy_cycle_gate"]["rejected"] == {PTR_ID: ["atp_c"]}


def test_sink_milp_keeps_the_connector_when_the_gate_is_off():
    candidate = transport_candidate()
    parameters = {
        "allowed_connections": [["c", "e"]],
        "max_additions": 10,
        "energy_cycle_gate": False,
    }
    # Supply and drain, so the transport can carry flux; an inactive connector
    # would be dropped whatever the gate does.
    model = egc_model(with_transport=False)
    for identifier, sign in (
        ("adp_c", 1),
        ("pi_c", 1),
        ("h_c", 1),
        ("atp_c", -1),
        ("h2o_c", -1),
    ):
        boundary = cobra.Reaction(f"EX_{identifier}", lower_bound=0, upper_bound=1000)
        model.add_reactions([boundary])
        boundary.add_metabolites({model.metabolites.get_by_id(identifier): sign})
    result = run_sink_milp(
        model,
        parameters,
        candidates=[candidate],
        connectors=[candidate],
        coverage=[],
    )
    assert result.selected == [PTR_ID]
    assert result.solver["energy_cycle_gate"]["status"] == "disabled"


def test_greedy_gapfill_is_gated_too():
    # x_c/x_e carry no cofactor annotation, so only the gate can stop the cycle.
    parameters = {"allowed_connections": [["c", "e"]], "candidate_types": ["A"]}
    gated = gapfill_model(
        egc_model(with_transport=False), method="greedy", parameters=parameters
    )
    assert gated.selected == []
    assert gated.solver["energy_cycle_gate"]["rejected"] == {
        "GAPFILL_x_c_x_e": ["atp_c"]
    }
    ungated = gapfill_model(
        egc_model(with_transport=False),
        method="greedy",
        parameters={**parameters, "energy_cycle_gate": False},
    )
    assert ungated.selected == ["GAPFILL_x_c_x_e"]


def test_registered_gapfill_verifies_retained_model_after_rejection(tmp_path):
    from thg_protocol.workflow.runner import get_status, start

    source = tmp_path / "source.json"
    cobra.io.save_json_model(egc_model(with_transport=False), str(source))
    config = tmp_path / "config.json"
    run = tmp_path / "run"
    config.write_text(
        json.dumps(
            {
                "workflow": "gapfill",
                "run": {"name": "egc", "output_dir": str(run)},
                "gapfill": {
                    "input_model": str(source),
                    "external_input": True,
                    "method": "greedy",
                    "max_additions": 10,
                    "allowed_connections": [["c", "e"]],
                    "candidate_types": ["A"],
                    "validation_profile": "structural-fast",
                    "require_energy_cycle_gate": True,
                },
            }
        )
    )
    start(config)
    steps = get_status(run)["steps"]
    report_path = next(
        row["path"]
        for row in steps["generate-gapfill-plan"]["outputs"]
        if row["role"] == "report"
    )
    report = json.loads((run / report_path).read_text())
    gate = report["solver"]["energy_cycle_gate"]
    assert gate["rejected"] == {"GAPFILL_x_c_x_e": ["atp_c"]}
    assert gate["final"]["cycles"] == {}
    assert steps["export-gapfilled-reference"]["status"] == "completed"


def test_expansion_gate_rejects_a_copy_that_closes_an_energy_cycle():
    from thg_protocol.curation.beta2 import energy_gate_expansion

    model = egc_model(with_transport=True)
    # Treat the closing reaction as a β2 copy and leave the rest as inherited.
    ledger = [{"proposal_id": "p1", "status": "applied", "object_id": PTR_ID}]
    report = energy_gate_expansion(model, ledger)
    assert report["status"] == "checked"
    assert PTR_ID not in model.reactions
    assert ledger[0]["status"] == "rejected-energy-cycle"
    assert ledger[0]["energy_metabolites"] == ["atp_c"]


def test_expansion_gate_over_all_compartments_rejects_a_mitochondrial_copy():
    from thg_protocol.curation.beta2 import energy_gate_expansion

    def mito():
        model = egc_model(with_transport=True)
        for metabolite in list(model.metabolites):
            if metabolite.compartment == "c":
                metabolite.id = metabolite.id[:-2] + "_m"
                metabolite.compartment = "m"
        model.repair()
        idle = cobra.Metabolite("atp_c", compartment="c")
        idle.annotation = {"metanetx.chemical": "MNXM3"}
        model.add_metabolites([idle])
        return model

    ledger = [{"proposal_id": "p1", "status": "applied", "object_id": PTR_ID}]
    model = mito()
    assert energy_gate_expansion(model, [dict(ledger[0])])["rejected"] == {}
    model = mito()
    report = energy_gate_expansion(model, ledger, compartments="all")
    assert report["rejected"] == {PTR_ID: ["atp_m"]}
    assert ledger[0]["status"] == "rejected-energy-cycle"


def test_expansion_gate_keeps_harmless_copies():
    from thg_protocol.curation.beta2 import energy_gate_expansion

    model = egc_model(with_transport=False)
    ledger = [{"proposal_id": "p1", "status": "applied", "object_id": "R_t1"}]
    report = energy_gate_expansion(model, ledger)
    assert report["rejected"] == {}
    assert ledger[0]["status"] == "applied" and "R_t1" in model.reactions


def _registered_config(tmp_path, model, *, name="egc"):
    source = tmp_path / "source.json"
    cobra.io.save_json_model(model, str(source))
    config = tmp_path / "config.json"
    run = tmp_path / "run"
    config.write_text(
        json.dumps(
            {
                "workflow": "gapfill",
                "run": {"name": name, "output_dir": str(run)},
                "gapfill": {
                    "input_model": str(source),
                    "external_input": True,
                    "method": "greedy",
                    "max_additions": 10,
                    "allowed_connections": [["c", "e"]],
                    "candidate_types": ["A"],
                    "validation_profile": "structural-fast",
                    "require_energy_cycle_gate": True,
                },
            }
        )
    )
    return source, config, run


def _output(run, steps, stage, role):
    path = next(row["path"] for row in steps[stage]["outputs"] if row["role"] == role)
    return run / path


def harmless_model() -> cobra.Model:
    """x_e is made from an uptake and x_c drained; a transport joins them."""
    model = egc_model(with_transport=False)
    x_c = model.metabolites.x_c
    x_e = model.metabolites.x_e
    a_e = cobra.Metabolite("a_e", compartment="e")
    b_c = cobra.Metabolite("b_c", compartment="c")
    for identifier, stoichiometry in (
        ("EX_a_e", {a_e: 1}),
        ("R_make_x", {a_e: -1, x_e: 1}),
        ("R_use_x", {x_c: -1, b_c: 1}),
        ("EX_b_c", {b_c: -1}),
    ):
        reaction = cobra.Reaction(identifier, lower_bound=0, upper_bound=1000)
        model.add_reactions([reaction])
        reaction.add_metabolites(stoichiometry)
    # Without R_down's cycle partner the ATP couple stays uncharged.
    model.remove_reactions(["R_t2"])
    return model


def test_registered_gapfill_blocks_release_when_required_gate_is_unevaluable(
    tmp_path, monkeypatch
):
    from thg_protocol.gapfill import gate as gate_module
    from thg_protocol.workflow.runner import WorkflowError, get_status, start

    def unevaluable(model, couples=None, compartments=None):
        return {
            "requested": ["MNXM3"],
            "cycles": {},
            "tested": [],
            "not_found": {"MNXM3": ["MNXM3"]},
            "ambiguous": {},
            "missing_pools": {},
            "assays": [],
            "candidates": {},
            "solver": "stub",
            "tolerance": 1e-7,
        }

    monkeypatch.setattr(gate_module, "energy_generating_cycles", unevaluable)
    _, config, run = _registered_config(tmp_path, egc_model(with_transport=False))
    with pytest.raises(WorkflowError):
        start(config)
    steps = get_status(run)["steps"]
    # A blocked gate fails its stage; the decision is kept with the failed attempt.
    gate = json.loads(
        (
            run / "failed" / "gate-gapfill" / "attempt-0001" / "gapfill-gate.json"
        ).read_text()
    )
    assert gate["status"] == "blocked"
    assert "required energy-cycle gate was unevaluable" in gate["blocking_findings"]
    assert steps["export-gapfilled-reference"]["status"] != "completed"


def test_export_rechecks_energy_when_the_last_candidate_was_rejected(tmp_path):
    from thg_protocol.workflow.runner import get_status, start

    source, config, run = _registered_config(tmp_path, egc_model(with_transport=False))
    start(config)
    steps = get_status(run)["steps"]
    plan_lines = [
        json.loads(line)
        for line in _output(run, steps, "generate-gapfill-plan", "plan")
        .read_text()
        .splitlines()
        if line.strip()
    ]
    assert not [row for row in plan_lines if row.get("reaction_id")]
    energy = json.loads(
        _output(
            run, steps, "export-gapfilled-reference", "energy-validation"
        ).read_text()
    )
    assert energy["json"]["passed"] is True
    exported = json.loads(
        _output(run, steps, "export-gapfilled-reference", "model").read_text()
    )
    assert {r["id"] for r in exported["reactions"]} == {
        r["id"] for r in json.loads(source.read_text())["reactions"]
    }


def test_resumed_gapfill_reuses_the_saved_plan(tmp_path, monkeypatch):
    from thg_protocol.runtime.hashing import sha256_file
    from thg_protocol.workflow import gapfill as workflow_gapfill
    from thg_protocol.workflow.runner import WorkflowError, get_status, resume, start

    _, config, run = _registered_config(tmp_path, harmless_model())
    original = workflow_gapfill.GapfillStage.run

    def stop_in_gate(self, context, work_dir):
        if self.id == "gate-gapfill":
            raise RuntimeError("stopped in gate-gapfill")
        return original(self, context, work_dir)

    monkeypatch.setattr(workflow_gapfill.GapfillStage, "run", stop_in_gate)
    with pytest.raises(WorkflowError):
        start(config)
    before = get_status(run)["steps"]
    assert before["gate-gapfill"]["status"] != "completed"
    plan_path = _output(run, before, "generate-gapfill-plan", "plan")
    selected = _output(run, before, "generate-gapfill-plan", "report")
    plan_sum = sha256_file(plan_path)
    selected_ids = json.loads(selected.read_text())["selected"]
    assert selected_ids
    monkeypatch.setattr(workflow_gapfill.GapfillStage, "run", original)
    resume(run)
    after = get_status(run)["steps"]
    assert after["generate-gapfill-plan"]["attempt"] == 1
    assert sha256_file(_output(run, after, "generate-gapfill-plan", "plan")) == plan_sum
    assert (
        json.loads(_output(run, after, "generate-gapfill-plan", "report").read_text())[
            "selected"
        ]
        == selected_ids
    )
    assert after["export-gapfilled-reference"]["status"] == "completed"


def test_exported_reactions_match_retained_plan(tmp_path):
    from thg_protocol.workflow.runner import get_status, start

    source, config, run = _registered_config(tmp_path, harmless_model())
    start(config)
    steps = get_status(run)["steps"]
    report = json.loads(
        _output(run, steps, "generate-gapfill-plan", "report").read_text()
    )
    retained = (
        set(report["selected"])
        - set(report.get("inactive_selected", []))
        - set(report.get("inactive_connectors", []))
    )
    assert retained
    exported = json.loads(
        _output(run, steps, "export-gapfilled-reference", "model").read_text()
    )
    added = {r["id"] for r in exported["reactions"]} - {
        r["id"] for r in json.loads(source.read_text())["reactions"]
    }
    assert added == retained
    assert {i for i in added if i.startswith("GAPFILL_")} == retained


def test_gapfill_gate_names_rejected_additions(tmp_path):
    from thg_protocol.workflow.runner import get_status, start

    _, config, run = _registered_config(tmp_path, egc_model(with_transport=False))
    start(config)
    steps = get_status(run)["steps"]
    gate = json.loads(_output(run, steps, "gate-gapfill", "gate").read_text())
    assert gate["energy_rejected"] == [
        {"reaction": "GAPFILL_x_c_x_e", "energy_metabolite": "atp_c"}
    ]


def proton_motive_model() -> cobra.Model:
    """ATP synthase driven by H+ moving from a to c; h_a is only consumed.

    A free H+ transport c -> a would return the proton and charge ATP from
    nothing.
    """
    model = egc_model(with_transport=False)
    model.remove_reactions(["R_down", "R_t1", "R_t2"])
    met = model.metabolites
    h_a = cobra.Metabolite("h_a", compartment="a")
    h_a.annotation = {"metanetx.chemical": "MNXM1"}
    model.compartments = {"c": "cytosol", "e": "extracellular space", "a": "membrane"}
    synthase = cobra.Reaction("R_synthase", lower_bound=0, upper_bound=1000)
    model.add_reactions([synthase])
    synthase.add_metabolites(
        {
            met.adp_c: -1,
            met.pi_c: -1,
            h_a: -2,
            met.atp_c: 1,
            met.h2o_c: 1,
            met.h_c: 1,
        }
    )
    return model


def test_gate_rejects_a_proton_transport_that_closes_a_cycle():
    from thg_protocol.gapfill.ptr import generate_ptr_candidates, network_components

    model = proton_motive_model()
    parameters = {
        "allowed_connections": [["a", "c"]],
        "max_additions": 10,
        "carrier_compartments": ["a"],
    }
    candidates = generate_ptr_candidates(
        model,
        [("a", "c")],
        ["A", "B", "C"],
        network_components(model),
        excluded_metabolites=["MNXM1", "MNXM3", "MNXM7"],
        carrier_compartments=["a"],
    )
    proton = [c for c in candidates if c.base == "h"]
    assert [c.reaction_id for c in proton] == ["GAPFILL_PTR_h_a_h_c"]
    result = run_sink_milp(
        model, parameters, candidates=proton, connectors=proton, coverage=[]
    )
    rejected = result.solver["energy_cycle_gate"]["rejected"]
    assert rejected == {"GAPFILL_PTR_h_a_h_c": ["atp_c"]}
    assert "GAPFILL_PTR_h_a_h_c" not in result.model.reactions


def test_gate_rejects_addition_cycling_in_mitochondria():
    """The same cycle as ``egc_model`` but in ``m``: the default (cytosol) gate
    misses it, the gate over every compartment rejects it."""

    def mito():
        model = egc_model(with_transport=True)
        model.compartments = {"c": "cytosol", "e": "extracellular space", "m": "mito"}
        renamed = {}
        for metabolite in model.metabolites:
            if metabolite.compartment == "c":
                renamed[metabolite] = metabolite.id[:-2] + "_m"
        for metabolite, identifier in renamed.items():
            metabolite.id = identifier
            metabolite.compartment = "m"
        model.repair()
        # Keep a cytosol, or MEMOTE takes the largest compartment for it.
        idle = cobra.Metabolite("atp_c", compartment="c")
        idle.annotation = {"metanetx.chemical": "MNXM3"}
        model.add_metabolites([idle])
        return model

    missed = mito()
    assert apply_energy_cycle_gate(missed, [PTR_ID])["rejected"] == {}
    model = mito()
    report = apply_energy_cycle_gate(model, [PTR_ID], compartments="all")
    assert report["status"] == "checked"
    assert report["rejected"] == {PTR_ID: ["atp_m"]}
    assert PTR_ID not in model.reactions
    assert report["final"]["cycles"] == {}
