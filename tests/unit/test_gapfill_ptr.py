"""Putative-transport (sink-MILP) gapfill phases on small COBRApy models."""

import math
import random
import re

import cobra
import pytest

from thg_protocol.gapfill import (
    apply_gapfill_plan,
    gapfill_model,
    generate_gapfill_plan,
)
from thg_protocol.gapfill import ptr as ptr_module
from thg_protocol.gapfill.core import _resolved_parameters
from thg_protocol.gapfill.ptr import (
    ComponentCoverage,
    PtrCandidate,
    _add_ptr,
    candidate_costs,
    compute_coverage,
    generate_ptr_candidates,
    network_components,
    run_sink_milp,
    select_connectors,
    select_unblockers,
    unblockable,
)


def build(reactions, *, reversible=(), compartments=None, unused=()):
    """Build a model from ``{reaction_id: {metabolite_id: coefficient}}``.

    Compartments come from the trailing lowercase suffix unless overridden.
    """
    compartments = compartments or {}
    model = cobra.Model("ptr")
    metabolites = {}
    for metabolite_id in [
        *{mid for stoich in reactions.values() for mid in stoich},
        *unused,
    ]:
        if metabolite_id not in metabolites:
            suffix = re.search(r"[a-z]+$", metabolite_id)
            metabolites[metabolite_id] = cobra.Metabolite(
                metabolite_id,
                compartment=compartments.get(
                    metabolite_id, suffix.group(0) if suffix else ""
                ),
            )
    model.add_metabolites(sorted(metabolites.values(), key=lambda met: met.id))
    for reaction_id, stoich in reactions.items():
        reaction = cobra.Reaction(
            reaction_id,
            lower_bound=-1000.0 if reaction_id in reversible else 0.0,
            upper_bound=1000.0,
        )
        model.add_reactions([reaction])
        reaction.add_metabolites(
            {model.metabolites.get_by_id(mid): value for mid, value in stoich.items()}
        )
    return model


def candidates_of(model, connections=(("c", "e"),), types=("A", "B", "C")):
    return generate_ptr_candidates(
        model, list(connections), list(types), network_components(model)
    )


def two_islands():
    """Main island Xc/Yc cycle, small island Xe/We cycle: no dead ends."""
    return build(
        {
            "R1": {"Xc": -1, "Yc": 1},
            "R2": {"Yc": -1, "Xc": 1},
            "R3": {"Xe": -1, "We": 1},
            "R4": {"We": -1, "Xe": 1},
            "R5": {"Yc": -1, "Zc": 1},
        }
    )


def main_with_dead_ends():
    """One island with c and e metabolites: Ac substrate, Ae product dead end."""
    return build(
        {
            "R1": {"Ac": -1, "Bc": 1},
            "R2": {"Bc": -1, "Cc": 1},
            "R3": {"Cc": -1, "Bc": 1},
            "R4": {"Bc": -1, "Ce": 1},
            "R5": {"Ce": -1, "Bc": 1},
            "R6": {"Ce": -1, "Ae": 1},
        }
    )


def test_components_number_main_first():
    model = two_islands()
    model.add_metabolites([cobra.Metabolite("Qc", compartment="c")])
    components = network_components(model)
    assert components.of["Xc"] == components.of["R5"] == 1
    assert components.of["Xe"] == components.of["R3"] == 2
    assert "Qc" not in components.of
    assert components.sizes == {1: 6, 2: 4}


def test_cross_component_pair_is_a_candidate_of_any_type():
    (candidate,) = candidates_of(two_islands())
    assert candidate == PtrCandidate(
        met1="Xc",
        met2="Xe",
        base="X",
        compartments=("c", "e"),
        components=(1, 2),
        type="C",
        reaction_id="GAPFILL_PTR_Xc_Xe",
    )
    assert PtrCandidate.from_dict(candidate.to_dict()) == candidate


def test_main_component_pair_needs_a_dead_end():
    candidates = candidates_of(main_with_dead_ends())
    assert [(item.met1, item.met2, item.type) for item in candidates] == [
        ("Ac", "Ae", "A")
    ]
    assert candidates[0].components == (1, 1)


def test_rhea_created_pool_never_paired():
    model = two_islands()
    assert candidates_of(model)
    model.metabolites.Xe.annotation["thg_rhea_pool"] = ["RHEA:1"]
    assert candidates_of(model) == []


def test_pairs_outside_allowed_connections_are_dropped():
    assert candidates_of(two_islands(), connections=[("c", "m")]) == []


def test_existing_transport_suppresses_candidate():
    model = main_with_dead_ends()
    reaction = cobra.Reaction("T", lower_bound=-1000.0, upper_bound=1000.0)
    model.add_reactions([reaction])
    reaction.add_metabolites({model.metabolites.Ac: -1, model.metabolites.Ae: 1})
    (candidate,) = candidates_of(model)
    assert candidate.present


def test_metabolite_without_suffix_uses_compartment_attribute():
    model = build(
        {
            "R1": {"GLC1": -1, "Yc": 1},
            "R2": {"Yc": -1, "GLC1": 1},
            "R3": {"GLC1e": -1, "We": 1},
            "R4": {"We": -1, "GLC1e": 1},
        },
        compartments={"GLC1": "c"},
    )
    (candidate,) = candidates_of(model)
    assert (candidate.met1, candidate.met2) == ("GLC1", "GLC1e")
    assert candidate.base == "GLC1"
    assert candidate.compartments == ("c", "e")


@pytest.mark.parametrize("types", [["A", "B"], ["C"]])
def test_candidate_types_filter(types):
    found = candidates_of(two_islands(), types=types)
    assert [item.type for item in found] == [t for t in ["C"] if t in types]


def ptr(base, components, kind, compartments=("c", "e")):
    met1, met2 = (f"{base}{compartment}" for compartment in compartments)
    return PtrCandidate(
        met1,
        met2,
        base,
        compartments,
        components,
        kind,
        f"GAPFILL_PTR_{met1}_{met2}",
    )


def test_connectors_join_every_component_once():
    candidates = [
        ptr("X", (1, 2), "C"),
        ptr("Y", (1, 2), "A"),
        ptr("Z", (2, 3), "B"),
        ptr("W", (1, 3), "C"),
    ]
    assert [item.base for item in select_connectors(candidates)] == ["Y", "Z"]


def test_connector_prefers_type_a_then_base():
    candidates = [
        ptr("Q", (1, 2), "B"),
        ptr("N", (1, 2), "A"),
        ptr("M", (1, 2), "A", ("c", "m")),
        ptr("M", (1, 2), "A"),
    ]
    (connector,) = select_connectors(candidates)
    assert (connector.met1, connector.met2) == ("Mc", "Me")


def test_main_only_candidates_are_never_connectors():
    assert select_connectors([ptr("A", (1, 1), "A")]) == []


def _fva_unblocked(model, epsilon):
    """Oracle: cobra's FVA, counting a reaction that reaches epsilon either way.

    Forcing a bound to epsilon is not used: GLPK accepts lb = 1e-4 on
    reactions whose maximum flux is exactly 0.
    """
    from cobra.flux_analysis import flux_variability_analysis

    ranges = flux_variability_analysis(model, fraction_of_optimum=0)
    threshold = 0.99 * epsilon
    return {
        rid
        for rid, row in ranges.iterrows()
        if row["maximum"] >= threshold or row["minimum"] <= -threshold
    }


@pytest.mark.parametrize("seed", range(12))
def test_unblockable_matches_per_reaction_fba(seed):
    rng = random.Random(seed)
    metabolites = [f"M{index}c" for index in range(7)]
    reactions = {}
    for index in range(12):
        chosen = rng.sample(metabolites, rng.choice([1, 2, 2, 3]))
        reactions[f"R{index}"] = {mid: rng.choice([-2, -1, 1, 1, 2]) for mid in chosen}
    model = build(
        reactions, reversible={rid for rid in reactions if rng.random() < 0.4}
    )
    epsilon = 1e-4
    expected = _fva_unblocked(model, epsilon)
    assert unblockable(model, set(reactions), epsilon) == expected


def surplus_island():
    """Main exports Ac; the island cycle Ae -> Be -> 2 Ae only runs with a drain.

    The island has no dead ends, so temporary sinks cannot unblock it.
    """
    return build(
        {
            "EXA": {"Ac": -1},
            "R1": {"Ac": -1, "Dc": 1},
            "EXD": {"Dc": -1},
            "I1": {"Ae": -1, "Be": 1},
            "I2": {"Be": -1, "Ae": 2},
        },
        reversible={"EXA"},
    )


def coverage_of(model, **kwargs):
    components = network_components(model)
    candidates = generate_ptr_candidates(
        model, [("c", "e")], ["A", "B", "C"], components
    )
    return candidates, compute_coverage(model, candidates, components, **kwargs)


def by_component(coverages):
    return {item.component: item for item in coverages}


def test_candidate_covers_reactions_it_unblocks():
    (candidate,), coverages = coverage_of(surplus_island())
    island = by_component(coverages)[2]
    assert island.targets == ["I1", "I2"]
    assert island.sink_only == []
    assert island.coverage == {candidate.reaction_id: ["I1", "I2"]}


def test_sink_only_unblocked_reactions_are_not_credited():
    model = build(
        {
            "EXA": {"Ac": -1},
            "R1": {"Ac": -1, "Dc": 1},
            "EXD": {"Dc": -1},
            "I1": {"Ae": -1, "Be": 1},
            "I2": {"Be": -1, "Ce": 1},
        },
        reversible={"EXA"},
    )
    _, coverages = coverage_of(model)
    island = by_component(coverages)[2]
    assert island.targets == island.sink_only == ["I1", "I2"]
    assert island.coverage == {}


def test_temporary_sinks_do_not_leak_into_model():
    model = surplus_island()
    before = sorted(reaction.id for reaction in model.reactions)
    objective = str(model.objective.expression)
    coverage_of(model)
    assert sorted(reaction.id for reaction in model.reactions) == before
    assert str(model.objective.expression) == objective


def test_done_components_are_not_recomputed():
    finished = ComponentCoverage(2, ["I1"], [], {"X": ["I1"]})
    seen = []
    _, coverages = coverage_of(
        surplus_island(), done={2: finished}, on_component=seen.append
    )
    assert [item.component for item in seen] == [1]
    assert by_component(coverages)[2] == finished
    assert ComponentCoverage.from_dict(finished.to_dict()) == finished


def test_small_components_are_skipped():
    _, coverages = coverage_of(surplus_island(), min_component_size=5)
    assert [item.component for item in coverages] == [1]


def linked_islands():
    """Island e makes surplus Ae, island m lacks Am: either transport runs both."""
    return build(
        {
            "I1": {"Ae": -1, "Be": 1},
            "I2": {"Be": -1, "Ae": 2},
            "J1": {"Am": -1, "Bm": 1},
            "J2": {"Bm": -2, "Am": 1},
        }
    )


def linked_coverage(**kwargs):
    model = linked_islands()
    components = network_components(model)
    candidates = generate_ptr_candidates(
        model, [("e", "m")], ["A", "B", "C"], components
    )
    return compute_coverage(model, candidates, components, **kwargs)


LINKED = [
    ComponentCoverage(
        1,
        ["I1", "I2"],
        [],
        {"GAPFILL_PTR_Ae_Am": ["I1", "I2"], "GAPFILL_PTR_Be_Bm": ["I1", "I2"]},
    ),
    ComponentCoverage(
        2,
        ["J1", "J2"],
        [],
        {"GAPFILL_PTR_Ae_Am": ["J1", "J2"], "GAPFILL_PTR_Be_Bm": ["J1", "J2"]},
    ),
]


def test_candidate_between_two_components_is_tested_once(monkeypatch):
    added = []
    real = ptr_module._add_ptr

    def spy(model, candidate):
        added.append(candidate.reaction_id)
        real(model, candidate)

    monkeypatch.setattr(ptr_module, "_add_ptr", spy)
    assert linked_coverage() == LINKED
    assert sorted(added) == ["GAPFILL_PTR_Ae_Am", "GAPFILL_PTR_Be_Bm"]


def test_parallel_coverage_equals_serial_coverage():
    seen = []
    assert linked_coverage(workers=2, on_component=seen.append) == LINKED
    assert seen == LINKED


def test_parallel_coverage_leaves_the_model_unchanged():
    model = linked_islands()
    before = sorted(reaction.id for reaction in model.reactions)
    components = network_components(model)
    candidates = generate_ptr_candidates(
        model, [("e", "m")], ["A", "B", "C"], components
    )
    compute_coverage(model, candidates, components, workers=2)
    assert sorted(reaction.id for reaction in model.reactions) == before


def overlapping_coverage():
    return [
        ComponentCoverage(
            2,
            ["a", "b", "c", "d"],
            [],
            {"P1": ["a", "b"], "P2": ["b", "c"], "P3": ["c", "d"]},
        )
    ]


INTERFACE = cobra.Model("solver").solver.interface


def test_milp_picks_fewest_candidates_for_full_coverage():
    selection = select_unblockers(
        overlapping_coverage(), tradeoff_lambda=0.01, budget=10, interface=INTERFACE
    )
    assert selection.status == "solved"
    assert selection.selected == ["P1", "P3"]
    assert selection.covered == ["a", "b", "c", "d"]


def test_lambda_drops_candidates_worth_less_than_their_cost():
    coverage = [
        ComponentCoverage(2, ["a", "b", "c"], [], {"P1": ["a", "b"], "P2": ["c"]})
    ]
    selection = select_unblockers(
        coverage, tradeoff_lambda=1.5, budget=10, interface=INTERFACE
    )
    assert selection.status == "solved"
    assert selection.selected == ["P1"]


def test_budget_binding_gives_partial():
    selection = select_unblockers(
        overlapping_coverage(), tradeoff_lambda=0.01, budget=1, interface=INTERFACE
    )
    assert selection.status == "partial"
    assert len(selection.selected) == 1
    assert len(selection.covered) == 2


def test_empty_coverage_is_solved_with_no_selection():
    selection = select_unblockers(
        [ComponentCoverage(2, ["a"], [], {})],
        tradeoff_lambda=0.01,
        budget=10,
        interface=INTERFACE,
    )
    assert (selection.status, selection.selected) == ("solved", [])


def test_solver_failure_is_reported(monkeypatch):
    monkeypatch.setattr(INTERFACE.Model, "optimize", lambda self: "infeasible")
    selection = select_unblockers(
        overlapping_coverage(), tradeoff_lambda=0.01, budget=10, interface=INTERFACE
    )
    assert selection.status == "failed"
    assert selection.selected == []
    assert "infeasible" in selection.failure


def three_components():
    """Main (c), island e (Ae surplus cycle), island m (Ym surplus cycle).

    Kruskal joins e-m through the type-A pair Ke/Km and main-e through Ac/Ae.
    Ke -> Km only feeds island m, so its Ym surplus stays blocked until phase
    3 adds Yc/Ym.
    """
    return build(
        {
            "EXA": {"Ac": -1},
            "R1": {"Ac": -1, "Dc": 1},
            "EXD": {"Dc": -1},
            "EXY": {"Yc": -1},
            "R2": {"Yc": -1, "Dc": 1},
            "I1": {"Ae": -1, "Be": 1},
            "I2": {"Be": -1, "Ae": 2},
            "I3": {"Be": -1, "Ke": 1},
            "J1": {"Ym": -1, "Wm": 1},
            "J2": {"Wm": -1, "Ym": 2},
            "J3": {"Km": -1, "Wm": 1},
        },
        reversible={"EXA", "EXY"},
    )


SINK_MILP = {
    "allowed_connections": [["c", "e"], ["c", "m"], ["e", "m"]],
    "max_additions": 10,
}


def test_sink_milp_end_to_end_adds_connector_and_unblocker():
    model = three_components()
    plan = generate_gapfill_plan(model, method="sink-milp", parameters=SINK_MILP)
    assert plan["header"]["status"] == "solved"
    phases = {item["reaction_id"]: item["phase"] for item in plan["proposals"]}
    assert phases == {
        "GAPFILL_PTR_Ac_Ae": 2,
        "GAPFILL_PTR_Ke_Km": 2,
        "GAPFILL_PTR_Yc_Ym": 3,
    }
    assert all("transport" in item for item in plan["proposals"])
    verification = plan["header"]["solver"]["verification"]
    assert {"J1", "J2", "J3"} <= set(verification["verified_unblocked"])
    assert verification["inactive_connectors"] == []
    result = plan["result"]["candidate_coverage"]
    assert result["GAPFILL_PTR_Ke_Km"] == "connector"
    assert result["GAPFILL_PTR_Yc_Ym"] == "selected"
    applied, ledger = apply_gapfill_plan(model, plan)
    added = {reaction.id for reaction in applied.reactions} - {
        reaction.id for reaction in model.reactions
    }
    assert added == set(phases)
    assert len(ledger) == 3


def test_verification_reports_inactive_connectors():
    result = run_sink_milp(
        three_components(),
        {**SINK_MILP, "allowed_connections": [("c", "e"), ("e", "m")]},
    )
    assert result.status == "solved"
    assert result.solver["verification"]["inactive_connectors"] == ["GAPFILL_PTR_Ke_Km"]


def test_selected_transport_that_carries_no_flux_is_dropped():
    # Coverage credits Xc/Xm with J only through the temporary sink on Zm.
    # Without that sink J and the transport stay blocked.
    model = build(
        {
            "EXX": {"Xc": -1},
            "R1": {"Xc": -1, "Dc": 1},
            "EXD": {"Dc": -1},
            "J": {"Xm": -1, "Zm": 1},
        },
        reversible={"EXX"},
    )
    candidate = PtrCandidate(
        "Xc", "Xm", "X", ("c", "m"), (1, 2), "C", "GAPFILL_PTR_Xc_Xm"
    )
    result = run_sink_milp(
        model,
        {**SINK_MILP, "energy_cycle_gate": False},
        candidates=[candidate],
        connectors=[],
        coverage=[ComponentCoverage(2, ["J"], [], {candidate.reaction_id: ["J"]})],
    )
    assert result.selected == []
    assert candidate.reaction_id not in result.model.reactions
    assert result.candidate_coverage[candidate.reaction_id] == "selected-inactive"
    assert result.solver["verification"]["inactive_selected"] == [candidate.reaction_id]


def test_connector_that_carries_no_flux_is_not_proposed():
    result = run_sink_milp(
        three_components(),
        {**SINK_MILP, "allowed_connections": [("c", "e"), ("e", "m")]},
    )
    assert result.status == "solved"
    assert result.selected == ["GAPFILL_PTR_Ac_Ae"]
    assert "GAPFILL_PTR_Ke_Km" not in result.model.reactions
    assert "GAPFILL_PTR_Ac_Ae" in result.model.reactions
    assert result.candidate_coverage["GAPFILL_PTR_Ke_Km"] == "connector-inactive"
    assert result.candidate_coverage["GAPFILL_PTR_Ac_Ae"] == "connector"
    assert result.solver["connectors"] == 1


def test_already_present_component_gets_no_proposal():
    model = main_with_dead_ends()
    reaction = cobra.Reaction("T", lower_bound=-1000.0, upper_bound=1000.0)
    model.add_reactions([reaction])
    reaction.add_metabolites({model.metabolites.Ac: -1, model.metabolites.Ae: 1})
    result = run_sink_milp(model, {**SINK_MILP, "allowed_connections": [("c", "e")]})
    assert result.status == "solved"
    assert result.selected == []
    assert result.candidate_coverage == {"GAPFILL_PTR_Ac_Ae": "already-present"}


def test_no_candidates_is_solved_with_no_proposals():
    result = run_sink_milp(
        main_with_dead_ends(), {**SINK_MILP, "allowed_connections": [("c", "m")]}
    )
    assert (result.status, result.selected) == ("solved", [])


def test_ids_without_a_base_never_pair():
    model = build(
        {
            "R1": {"atp": -1, "Yc": 1},
            "R2": {"Yc": -1, "atp": 1},
            "R3": {"coa": -1, "We": 1},
            "R4": {"We": -1, "coa": 1},
        },
        compartments={"atp": "c", "coa": "e"},
    )
    assert candidates_of(model) == []


def test_unblockable_fails_loudly_on_unbounded_lp():
    model = build(
        {
            "EX": {"Ac": 1},
            "S": {"Ac": -1},
            "F": {"Ac": -1, "Bc": 1},
            "G": {"Bc": -1, "Ac": 1},
        },
        reversible={"F", "G"},
    )
    for reaction_id in ("F", "G"):
        model.reactions.get_by_id(reaction_id).bounds = (-math.inf, math.inf)
    with pytest.raises(RuntimeError, match="unbounded"):
        unblockable(model, {"F", "G"}, 1e-4)


def test_components_reject_ids_shared_by_reaction_and_metabolite():
    model = build({"Xc": {"Xc": -1, "Yc": 1}})
    with pytest.raises(ValueError, match="Xc"):
        network_components(model)


# --- constrained transports ---------------------------------------------------


def cofactor_islands():
    """Two islands joined only by a would-be ATP transport (annotated MNXM3).

    The boundary reactions let flux run through that transport; a closed
    network would leave it inactive and the sink-MILP would drop it.
    """
    model = build(
        {
            "R1": {"Pc": -1, "Yc": 1},
            "R2": {"Yc": -1, "Pc": 1},
            "R3": {"Pe": -1, "We": 1},
            "R4": {"We": -1, "Pe": 1},
            "EX_Pc": {"Pc": 1},
            "EX_We": {"We": -1},
        }
    )
    for identifier in ("Pc", "Pe"):
        model.metabolites.get_by_id(identifier).annotation = {
            "metanetx.chemical": "MNXM3"
        }
    return model


def test_type_a_transport_runs_only_from_product_to_substrate():
    (candidate,) = candidates_of(main_with_dead_ends())
    # Ae is only produced and Ac only consumed: Ae must be drained into Ac.
    assert (candidate.type, candidate.direction) == ("A", -1)
    transport = candidate.as_gapfill_candidate()
    assert transport.metabolites == {"Ae": -1.0, "Ac": 1.0}
    assert (transport.lower_bound, transport.upper_bound) == (0.0, 1000.0)


def test_ambiguous_transport_stays_reversible():
    (candidate,) = candidates_of(two_islands())
    assert candidate.direction == 0
    transport = candidate.as_gapfill_candidate()
    assert transport.metabolites == {"Xc": -1.0, "Xe": 1.0}
    assert (transport.lower_bound, transport.upper_bound) == (-1000.0, 1000.0)


@pytest.mark.parametrize("make", [main_with_dead_ends, two_islands])
def test_coverage_test_adds_exactly_what_the_final_model_gets(make):
    model = make()
    (candidate,) = candidates_of(model)
    expected = candidate.as_gapfill_candidate()
    _add_ptr(model, candidate)
    reaction = model.reactions.get_by_id(candidate.reaction_id)
    assert reaction.bounds == (expected.lower_bound, expected.upper_bound)
    assert {m.id: c for m, c in reaction.metabolites.items()} == expected.metabolites


def test_candidates_saved_before_direction_existed_load_as_reversible():
    (candidate,) = candidates_of(main_with_dead_ends())
    payload = candidate.to_dict()
    del payload["direction"]
    assert PtrCandidate.from_dict(payload).direction == 0


def test_greedy_type_a_transport_is_irreversible():
    result = gapfill_model(
        main_with_dead_ends(),
        method="greedy",
        parameters={"allowed_connections": [("c", "e")], "candidate_types": ["A"]},
    )
    assert result.selected == ["GAPFILL_Ac_Ae"]
    reaction = result.model.reactions.get_by_id("GAPFILL_Ac_Ae")
    assert reaction.bounds == (0.0, 1000.0)
    assert {m.id: c for m, c in reaction.metabolites.items()} == {"Ae": -1, "Ac": 1}


def test_cofactors_are_not_proposed_as_transports():
    parameters = {**SINK_MILP, "allowed_connections": [("c", "e")]}
    assert run_sink_milp(cofactor_islands(), parameters).selected == []
    allowed = run_sink_milp(
        cofactor_islands(), {**parameters, "excluded_metabolites": []}
    )
    assert allowed.selected == ["GAPFILL_PTR_Pc_Pe"]


def test_cofactor_blocklist_also_applies_to_greedy_gapfill():
    parameters = {"allowed_connections": [("c", "e")], "candidate_types": ["C"]}
    blocked = gapfill_model(cofactor_islands(), method="greedy", parameters=parameters)
    free = gapfill_model(
        cofactor_islands(),
        method="greedy",
        parameters={**parameters, "excluded_metabolites": []},
    )
    assert blocked.selected == [] and free.selected == ["GAPFILL_Pc_Pe"]


def test_connection_costs_steer_the_milp_choice():
    coverage = [ComponentCoverage(2, ["a"], [], {"P1": ["a"], "P2": ["a"]})]
    kwargs = {"tradeoff_lambda": 0.01, "budget": 10, "interface": INTERFACE}
    cheap_second = select_unblockers(coverage, costs={"P1": 5.0, "P2": 1.0}, **kwargs)
    cheap_first = select_unblockers(coverage, costs={"P1": 1.0, "P2": 5.0}, **kwargs)
    assert (cheap_second.selected, cheap_first.selected) == (["P2"], ["P1"])


def test_equal_covers_are_settled_by_rank_then_id():
    coverage = [
        ComponentCoverage(2, ["a"], [], {"P1": ["a"], "P2": ["a"], "P3": ["a"]})
    ]
    kwargs = {"tradeoff_lambda": 0.01, "budget": 10, "interface": INTERFACE}

    def chosen(ranks):
        return select_unblockers(coverage, ranks=ranks, **kwargs).selected

    assert chosen({"P1": 2, "P2": 0, "P3": 1}) == ["P2"]
    assert chosen({"P1": 1, "P2": 2, "P3": 0}) == ["P3"]
    assert chosen({"P1": 1, "P2": 1, "P3": 1}) == ["P1"]
    assert chosen({"P1": 1, "P2": 0, "P3": 0}) == ["P2"]


def test_rank_never_buys_a_larger_or_dearer_selection():
    coverage = [
        ComponentCoverage(
            2, ["a", "b"], [], {"P1": ["a", "b"], "P2": ["a"], "P3": ["b"]}
        )
    ]
    kwargs = {"tradeoff_lambda": 0.01, "budget": 10, "interface": INTERFACE}
    ranks = {"P1": 2, "P2": 0, "P3": 0}
    assert select_unblockers(coverage, ranks=ranks, **kwargs).selected == ["P1"]
    dear = select_unblockers(
        [ComponentCoverage(2, ["a"], [], {"P1": ["a"], "P2": ["a"]})],
        ranks={"P1": 0, "P2": 2},
        costs={"P1": 3.0, "P2": 1.0},
        **kwargs,
    )
    assert dear.selected == ["P2"]


def test_tie_break_keeps_the_optimum_and_reports_an_exact_mip():
    plain = select_unblockers(
        overlapping_coverage(), tradeoff_lambda=0.01, budget=10, interface=INTERFACE
    )
    assert plain.solver["objective"] == pytest.approx(4 - 0.02)
    assert plain.solver["mip_gap"] == 0


@pytest.mark.parametrize(("drain", "shuttle"), [("m", "e"), ("e", "m")])
def test_sink_milp_prefers_the_better_typed_of_two_equal_transports(drain, shuttle):
    """Draining Xc into a substrate-only X (type A) or a product-only X (type B)
    unblocks T either way; the type-A transport wins wherever its ID sorts.

    The product-only X is drained through its reversible reactions, so it gets
    no temporary sink.
    """
    model = build(
        {
            "EXS": {"Sc": 1},
            "T": {"Sc": -1, "Xc": 1},
            "U": {f"X{drain}": -1, "Sc": -1},
            "EXQ": {f"Q{shuttle}": -1},
            "W1": {f"Q{shuttle}": -1, f"X{shuttle}": 1},
            "W2": {f"P{shuttle}": -1, f"X{shuttle}": 1},
            "EXP": {f"P{shuttle}": -1, "Sc": -1},
        },
        reversible={"T", "EXQ", "W1", "W2"},
    )
    connections = [("c", "e"), ("c", "m")]
    types = {item.reaction_id: item.type for item in candidates_of(model, connections)}
    assert types == {
        f"GAPFILL_PTR_Xc_X{drain}": "A",
        f"GAPFILL_PTR_Xc_X{shuttle}": "B",
    }
    result = run_sink_milp(model, {**SINK_MILP, "allowed_connections": connections})
    assert result.solver["coverable_targets"] == 1
    assert result.solver["candidates"] == 2
    assert result.selected == [f"GAPFILL_PTR_Xc_X{drain}"]
    assert result.solver["verification"]["verified_unblocked"] == ["T", "U"]


def test_candidate_too_costly_for_its_coverage_is_dropped():
    coverage = [ComponentCoverage(2, ["a"], [], {"P1": ["a"]})]
    selection = select_unblockers(
        coverage,
        tradeoff_lambda=0.5,
        budget=10,
        interface=INTERFACE,
        costs={"P1": 4.0},
    )
    assert selection.selected == []


def test_connection_costs_are_keyed_by_unordered_compartment_pair():
    (candidate,) = candidates_of(two_islands())  # compartments (c, e)
    expected = {candidate.reaction_id: 3.0}
    assert candidate_costs([candidate], {"c:e": 3.0}) == expected
    assert candidate_costs([candidate], {"e:c": 3.0}) == expected
    assert candidate_costs([candidate], {"c:m": 3.0}) == {candidate.reaction_id: 1.0}


@pytest.mark.parametrize(
    ("method", "extra"),
    [
        ("sink-milp", {"connection_costs": {"c:e": -1}}),
        ("sink-milp", {"connection_costs": {"ce": 1}}),
        ("sink-milp", {"connection_costs": {"c:e": float("nan")}}),
        ("greedy", {"connection_costs": {"c:e": 1}}),
        ("milp", {"energy_cycle_gate": True}),
        ("milp", {"excluded_metabolites": []}),
        ("sink-milp", {"excluded_metabolites": "MNXM3"}),
        ("sink-milp", {"excluded_metabolites": [""]}),
        ("sink-milp", {"energy_cycle_gate": "yes"}),
    ],
)
def test_new_gapfill_parameters_are_validated(method, extra):
    base = {"allowed_connections": [("c", "e")]} if method != "milp" else {}
    with pytest.raises(ValueError):
        _resolved_parameters(method, {**base, **extra})


def test_transport_methods_default_to_the_cofactor_blocklist_and_gate():
    from thg_protocol.gapfill.exclusions import DEFAULT_EXCLUDED_METABOLITES

    for method in ("greedy", "deadends", "sink-milp"):
        values = _resolved_parameters(method, {"allowed_connections": [("c", "e")]})
        assert values["excluded_metabolites"] == list(DEFAULT_EXCLUDED_METABOLITES)
        assert values["energy_cycle_gate"] is True
    assert (
        _resolved_parameters("sink-milp", {"allowed_connections": [("c", "e")]})[
            "connection_costs"
        ]
        == {}
    )


def test_gurobi_parameters_are_forwarded_to_workers():
    gurobipy = pytest.importorskip("gurobipy")
    from thg_protocol.gapfill.ptr import _gurobi_parameters
    from thg_protocol.gapfill.solvers import gurobi_usable

    if not gurobi_usable():
        pytest.skip("Gurobi is installed but cannot start (license)")

    assert _gurobi_parameters("glpk") == {}
    old = gurobipy.getParamInfo("FeasibilityTol")[2]
    try:
        gurobipy.setParam("FeasibilityTol", 1e-8)
        assert _gurobi_parameters("gurobi")["FeasibilityTol"] == 1e-8
    finally:
        gurobipy.setParam("FeasibilityTol", old)


def test_rhea_preference_retains_necessary_ptrs():
    coverage = [
        ComponentCoverage(
            1, ["a", "b"], [], {"plain": ["a"], "rhea": ["a"], "needed": ["b"]}
        )
    ]
    selection = select_unblockers(
        coverage,
        tradeoff_lambda=0.01,
        budget=2,
        interface=INTERFACE,
        supported={"rhea"},
        ranks={"plain": 0, "rhea": 2},
    )
    assert selection.selected == ["needed", "rhea"]
    assert selection.solver["minimum_putative"] == 1


def test_hybrid_equations_connectors_and_plan(tmp_path):
    import json

    model = two_islands()
    for mid, cid in {
        "Xc": "CHEBI:1",
        "Xe": "CHEBI:1",
        "Yc": "CHEBI:2",
        "We": "CHEBI:2",
    }.items():
        model.metabolites.get_by_id(mid).annotation["chebi"] = cid
        model.metabolites.get_by_id(mid).formula = "C"
        model.metabolites.get_by_id(mid).charge = 0
    path = tmp_path / "rhea.json"
    record = {
        "rhea": "RHEA:123",
        "uniprot": "P12345",
        "reference": "PMID:123",
        "reversible": False,
        "terms": [
            ["CHEBI:1", "c", -1],
            ["CHEBI:1", "e", 1],
            ["CHEBI:2", "e", -2],
            ["CHEBI:2", "c", 2],
        ],
    }
    path.write_text(
        json.dumps({"schema_version": 1, "taxon": 9606, "records": [record]})
    )

    def candidates(mode):
        return generate_ptr_candidates(
            model,
            [("c", "e")],
            ["A", "B", "C"],
            network_components(model),
            transport_mode=mode,
            rhea_transport_file=str(path),
        )

    hybrid = candidates("hybrid")
    (backed,) = candidates("rhea-only")
    assert len(hybrid) == 2
    assert select_connectors(hybrid) == [backed]
    assert PtrCandidate.from_dict(json.loads(json.dumps(backed.to_dict()))) == backed
    reaction = backed.as_gapfill_candidate()
    assert reaction.metabolites == {"Xc": -1, "Xe": 1, "We": -2, "Yc": 2}
    assert reaction.lower_bound == 0
    assert reaction.annotation["rhea"] == ["RHEA:123"]
    _add_ptr(model, backed)
    assert not [c for c in candidates("rhea-only") if not c.present]


def test_hybrid_reads_schema_2_catalogue_and_skips_coupled_records(tmp_path):
    import json

    model = two_islands()
    for mid, cid in {
        "Xc": "CHEBI:1",
        "Xe": "CHEBI:1",
        "Yc": "CHEBI:2",
        "We": "CHEBI:2",
    }.items():
        model.metabolites.get_by_id(mid).annotation["chebi"] = cid
        model.metabolites.get_by_id(mid).formula = "C"
        model.metabolites.get_by_id(mid).charge = 0
    path = tmp_path / "rhea.json"
    record = {
        "rhea": "RHEA:123",
        "uniprot": "P12345",
        "genes": ["ENSG1"],
        "reference": "PMID:123",
        "direction": "in-to-out",
        "terms": [
            ["CHEBI:1", "c", -1],
            ["CHEBI:1", "e", 1],
            ["CHEBI:2", "e", -2],
            ["CHEBI:2", "c", 2],
        ],
    }
    antiport = {
        **record,
        "rhea": "RHEA:456",
        "direction": "both",
        "terms": [
            ["CHEBI:1", "c", -1],
            ["CHEBI:2", "e", -1],
            ["CHEBI:1", "e", 1],
            ["CHEBI:2", "c", 1],
        ],
    }
    path.write_text(
        json.dumps({"schema_version": 2, "taxon": 9606, "records": [record, antiport]})
    )
    (backed,) = generate_ptr_candidates(
        model,
        [("c", "e")],
        ["A", "B", "C"],
        network_components(model),
        transport_mode="rhea-only",
        rhea_transport_file=str(path),
    )
    assert backed.as_gapfill_candidate().lower_bound == 0
    assert backed.evidence["rhea"] == ["RHEA:123"]


def test_hybrid_plan_replay_preserves_evidence_and_fallback(tmp_path):
    import json

    model = three_components()
    for mid in ("Ke", "Km"):
        met = model.metabolites.get_by_id(mid)
        met.annotation["chebi"] = "CHEBI:1"
        met.formula, met.charge = "C", 0
    path = tmp_path / "rhea.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "taxon": 9606,
                "records": [
                    {
                        "rhea": "RHEA:123",
                        "uniprot": "P12345",
                        "reference": "PMID:123",
                        "reversible": False,
                        "terms": [["CHEBI:1", "e", -1], ["CHEBI:1", "m", 1]],
                    }
                ],
            }
        )
    )
    plan = generate_gapfill_plan(
        model,
        method="sink-milp",
        parameters={
            **SINK_MILP,
            "rhea_transport_file": str(path),
            "transport_mode": "hybrid",
        },
    )
    applied, _ = apply_gapfill_plan(model, plan)
    assert plan["header"]["status"] == "solved"
    assert applied.reactions.get_by_id("GAPFILL_PTR_Ke_Km").annotation["rhea"] == [
        "RHEA:123"
    ]
    assert "GAPFILL_PTR_Yc_Ym" in applied.reactions


def carrier_pools():
    """ATP and H+ in c (cycling), a dead-end ATP pool in a, H+ also in m."""
    model = build(
        {
            "R1": {"ATPc": -1, "Hc": -1, "Yc": 1},
            "R2": {"Yc": -1, "ATPc": 1, "Hc": 1},
            "R3": {"ATPa": -1, "Za": 1},
            "R4": {"Za": -1, "Qa": 1},
            "R5": {"Qa": -1, "Za": 1},
            "R6": {"Hm": -1, "Wm": 1},
            "R7": {"Wm": -1, "Hm": 1},
        }
    )
    for identifier, mnx in (
        ("ATPc", "MNXM3"),
        ("ATPa", "MNXM3"),
        ("Hc", "MNXM1"),
        ("Hm", "MNXM1"),
    ):
        model.metabolites.get_by_id(identifier).annotation = {"metanetx.chemical": mnx}
    return model


def _carrier_candidates(carrier_compartments):
    from thg_protocol.gapfill.exclusions import DEFAULT_EXCLUDED_METABOLITES

    model = carrier_pools()
    return {
        candidate.reaction_id
        for candidate in generate_ptr_candidates(
            model,
            [("a", "c"), ("c", "m")],
            ["A", "B", "C"],
            network_components(model),
            excluded_metabolites=DEFAULT_EXCLUDED_METABOLITES,
            carrier_compartments=carrier_compartments,
        )
    }


def test_carriers_pair_into_carrier_compartments():
    assert "GAPFILL_PTR_ATPa_ATPc" in _carrier_candidates(["a"])
    assert "GAPFILL_PTR_ATPa_ATPc" not in _carrier_candidates([])


def test_carriers_stay_excluded_on_other_pairs():
    assert not {c for c in _carrier_candidates(["a"]) if "_Hc" in c or "Hm" in c}


def test_carrier_compartments_are_validated_and_not_for_milp():
    assert _resolved_parameters(
        "sink-milp",
        {"allowed_connections": [("a", "c")], "carrier_compartments": ["a", "v"]},
    )["carrier_compartments"] == ["a", "v"]
    with pytest.raises(ValueError, match="carrier_compartments"):
        _resolved_parameters(
            "sink-milp",
            {"allowed_connections": [("a", "c")], "carrier_compartments": "a"},
        )
    with pytest.raises(ValueError, match="carrier_compartments"):
        _resolved_parameters("milp", {"carrier_compartments": ["a"]})
