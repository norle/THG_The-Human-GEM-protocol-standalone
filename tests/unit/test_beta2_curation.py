from cobra import Metabolite, Model, Reaction

from thg_protocol.curation.beta2 import (
    apply_expansion_plan,
    generate_expansion_plan,
    resolve_gpr_locations,
)


def test_gpr_location_union_and_complex_intersection():
    assert resolve_gpr_locations(
        "A or B", {"A": {"Mitochondria"}, "B": {"Cytosol"}}
    ).rules == {
        "Cytosol": "B",
        "Mitochondria": "A",
    }
    result = resolve_gpr_locations(
        "A and B", {"A": {"Cytosol", "Mitochondria"}, "B": {"Mitochondria"}}
    )
    assert result.rules == {"Mitochondria": "(A and B)"}
    mixed = resolve_gpr_locations(
        "(A and B) or C",
        {"A": {"Mitochondria"}, "B": {"Mitochondria"}, "C": {"Cytosol"}},
    )
    assert mixed.rules == {"Cytosol": "C", "Mitochondria": "(A and B)"}
    unresolved = resolve_gpr_locations("A and Missing", {"A": {"Cytosol"}})
    assert unresolved.unresolved == ("Missing",)
    fallback = resolve_gpr_locations("Missing", {}, fallback_location="cytosol")
    assert fallback.rules == {"Cytosol": "Missing"}
    conflict = resolve_gpr_locations(
        "A and B", {"A": {"Cytosol"}, "B": {"Mitochondria"}}
    )
    assert {item["status"] for item in conflict.evidence} == {"rejected"}


def test_expansion_is_proposal_first_and_deterministic():
    model = Model("beta2")
    a = Metabolite("a_c", formula="C", charge=0, compartment="c")
    b = Metabolite("b_c", formula="C", charge=0, compartment="c")
    reaction = Reaction("R1")
    reaction.add_metabolites({a: -1, b: 1})
    reaction.gene_reaction_rule = "G1"
    model.add_reactions([reaction])
    plans = generate_expansion_plan(
        model,
        {"R1": {"Mitochondria": "G1"}},
        compartments={"c": "Cytosol", "m": "Mitochondria"},
    )
    assert len(plans) == 1
    assert len(model.reactions) == 1
    expanded, ledger = apply_expansion_plan(model, plans)
    assert len(expanded.reactions) == 2
    assert ledger[0]["status"] == "applied"
    assert (
        generate_expansion_plan(
            model,
            {"R1": {"Mitochondria": "G1"}},
            compartments={"c": "Cytosol", "m": "Mitochondria"},
        )
        == plans
    )


def test_expansion_rejects_decisions_for_unknown_proposals():
    model = Model("beta2")
    a = Metabolite("a_c", formula="C", charge=0, compartment="c")
    b = Metabolite("b_c", formula="C", charge=0, compartment="c")
    reaction = Reaction("R1")
    reaction.add_metabolites({a: -1, b: 1})
    reaction.gene_reaction_rule = "G1"
    model.add_reactions([reaction])
    plans = generate_expansion_plan(
        model,
        {"R1": {"Mitochondria": "G1"}},
        compartments={"c": "Cytosol", "m": "Mitochondria"},
    )
    try:
        apply_expansion_plan(model, plans, decisions={"unknown": "approve"})
    except ValueError as error:
        assert "unknown proposals" in str(error)
    else:
        raise AssertionError("unknown β2 decisions must be rejected")


def _expansion_fixture():
    model = Model("identity")
    reaction = Reaction("R1")
    reaction.gene_reaction_rule = "G1"
    reaction.add_metabolites(
        {
            Metabolite("a_c", formula="C6H12O6", charge=0, compartment="c"): -1,
            Metabolite("b_c", formula="C6H12O6", charge=0, compartment="c"): 1,
        }
    )
    model.add_reactions([reaction])
    return model


def _plans(model):
    return [
        plan
        for plan in generate_expansion_plan(
            model,
            {"R1": {"Mitochondria": "G1"}},
            compartments={"c": "Cytosol", "m": "Mitochondria"},
        )
        if plan["reaction_id"] == "R1"
    ]


def test_expansion_does_not_conflate_isomers_or_different_bounds():
    model = _expansion_fixture()
    isomers = Reaction("ISOMERS")
    isomers.add_metabolites(
        {
            Metabolite("x_m", formula="C6H12O6", charge=0, compartment="m"): -1,
            Metabolite("y_m", formula="C6H12O6", charge=0, compartment="m"): 1,
        }
    )
    model.add_reactions([isomers])
    assert _plans(model)[0]["action"] == "create"
    equivalent = Reaction("EQUIVALENT", upper_bound=1)
    equivalent.add_metabolites(
        {
            Metabolite("a_m", formula="C6H12O6", charge=0, compartment="m"): -1,
            Metabolite("b_m", formula="C6H12O6", charge=0, compartment="m"): 1,
        }
    )
    model.add_reactions([equivalent])
    assert _plans(model)[0]["action"] == "create"
    equivalent.upper_bound = model.reactions.R1.upper_bound
    assert _plans(model)[0]["equivalent_existing"] == ["EQUIVALENT"]


def test_expansion_does_not_reopen_existing_one_way_or_closed_reaction():
    model = _expansion_fixture()
    # Parent R1 is reversible (-1000, 1000) in cytosol; target m has a one-way reaction.
    model.reactions.R1.bounds = (-1000.0, 1000.0)
    one_way = Reaction("EXISTING_IRREV", lower_bound=0.0, upper_bound=1000.0)
    one_way.add_metabolites(
        {
            Metabolite("a_m", formula="C6H12O6", charge=0, compartment="m"): -1,
            Metabolite("b_m", formula="C6H12O6", charge=0, compartment="m"): 1,
        }
    )
    model.add_reactions([one_way])
    plan = _plans(model)[0]
    assert plan["action"] == "retain"
    assert plan["equivalent_existing"] == ["EXISTING_IRREV"]
    # Also prevents reopening a closed reaction (0, 0).
    one_way.bounds = (0.0, 0.0)
    plan_closed = _plans(model)[0]
    assert plan_closed["action"] == "retain"
    assert plan_closed["equivalent_existing"] == ["EXISTING_IRREV"]


def test_expansion_provenance_supports_equivalence_and_transport_pairing():
    from thg_protocol.gapfill.core import _as_mapping, _transport_candidates
    from thg_protocol.gapfill.ptr import generate_ptr_candidates, network_components

    model = _expansion_fixture()
    plans = _plans(model)
    expanded, _ = apply_expansion_plan(model, plans)
    assert _plans(expanded)[0]["equivalent_existing"] == [plans[0]["new_reaction_id"]]
    candidates = _transport_candidates(
        _as_mapping(expanded), [("c", "m")], ["A", "B", "C"]
    )
    assert len(candidates) == 2
    assert {frozenset(candidate.metabolites) for candidate in candidates} == {
        frozenset((source, target))
        for source, target in plans[0]["metabolite_ids"].items()
    }
    components = network_components(expanded)
    ptr = generate_ptr_candidates(expanded, [("c", "m")], ["A", "B", "C"], components)
    assert len(ptr) == 2


def test_report_only_ignores_approvals_and_replacement_decisions():
    model = _expansion_fixture()
    plans = _plans(model)
    pid = plans[0]["proposal_id"]
    for decisions in (
        {pid: "approve"},
        {pid: {"action": "replace", "replacement": plans[0]}},
    ):
        expanded, ledger = apply_expansion_plan(
            model, plans, mode="report-only", approved={pid}, decisions=decisions
        )
        assert len(expanded.reactions) == len(model.reactions)
        assert len(expanded.metabolites) == len(model.metabolites)
        assert ledger[0]["status"] == "not-applied"


def test_base_ids_strip_suffix_when_source_parent_was_removed():
    from thg_protocol.workflow.ids import metabolite_base_ids

    bases = metabolite_base_ids(
        {
            "THG_copy_e": {
                "compartment": "e",
                "annotation": {"thg_source_metabolite": "MAM01234c"},
            },
            "MAM01234e": {"compartment": "e"},
        }
    )
    assert bases == {"THG_copy_e": "MAM01234", "MAM01234e": "MAM01234"}


def test_expansion_skips_unbalanced_parent_reactions():
    model = Model("beta2")
    a = Metabolite("a_c", formula="C", charge=0, compartment="c")
    b = Metabolite("b_c", formula="CO", charge=0, compartment="c")
    reaction = Reaction("R1")
    reaction.add_metabolites({a: -1, b: 1})
    reaction.gene_reaction_rule = "G1"
    model.add_reactions([reaction])
    plans = generate_expansion_plan(
        model,
        {"R1": {"Mitochondria": "G1"}},
        compartments={"c": "Cytosol", "m": "Mitochondria"},
    )
    assert [(p["action"], p["reason"]) for p in plans] == [
        ("retain", "unbalanced-parent")
    ]


_GLUCOSE_INCHI = "InChI=1S/C6H12O6/c7-1-2-3(8)4(9)5(10)6(11)12-2/h2-11H,1H2"


def _pool_model(*, native_inchi=_GLUCOSE_INCHI):
    """Human-GEM style IDs: the compartment suffix leaves the MAM stem intact."""
    model = Model("pools")

    def met(stem, compartment, inchi=native_inchi):
        item = Metabolite(
            f"MAM{stem}{compartment}",
            name=f"metabolite {stem}",
            formula="C6H12O6",
            charge=0,
            compartment=compartment,
        )
        item.annotation = {"inchi": inchi}
        return item

    a_c, b_c = met("00001", "c"), met("00002", "c")
    a_m = met("00001", "m")  # native mitochondrial pool of the first metabolite only
    reaction = Reaction("R1")
    reaction.gene_reaction_rule = "G1"
    reaction.add_metabolites({a_c: -1, b_c: 1})
    anchor = Reaction("ANCHOR")  # keeps the native mitochondrial pool in the model
    anchor.add_metabolites({a_m: -1})
    model.add_reactions([reaction, anchor])
    return model


def test_expansion_reuses_a_matching_native_pool_and_creates_the_rest():
    model = _pool_model()
    (plan,) = [p for p in _plans(model) if p["action"] == "create"]
    assert plan["metabolite_ids"]["MAM00001c"] == "MAM00001m"
    assert plan["metabolite_ids"]["MAM00002c"].startswith("THG_")
    assert plan["reused_pools"] == {"MAM00001c": "MAM00001m"}
    expanded, _ = apply_expansion_plan(model, [plan])
    copy = expanded.reactions.get_by_id(plan["new_reaction_id"])
    assert expanded.metabolites.MAM00001m in copy.metabolites
    # The copy now shares the native pool with the existing reaction.
    assert {r.id for r in expanded.metabolites.MAM00001m.reactions} >= {
        "ANCHOR",
        copy.id,
    }


def test_expansion_does_not_reuse_a_pool_with_a_different_structure():
    model = _pool_model()
    model.metabolites.MAM00001m.annotation["inchi"] = "InChI=1S/C6H12O6/other"
    (plan,) = [p for p in _plans(model) if p["action"] == "create"]
    assert plan["metabolite_ids"]["MAM00001c"].startswith("THG_")
    assert plan["reused_pools"] == {}


def test_expansion_can_still_isolate_pools_when_reuse_is_off():
    model = _pool_model()
    (plan,) = [
        p
        for p in generate_expansion_plan(
            model,
            {"R1": {"Mitochondria": "G1"}},
            compartments={"c": "Cytosol", "m": "Mitochondria"},
            reuse_pools=False,
        )
        if p["reaction_id"] == "R1"
    ]
    assert plan["metabolite_ids"]["MAM00001c"].startswith("THG_")


def test_expansion_reuses_a_native_pool_when_neither_side_has_an_inchi():
    model = _pool_model(native_inchi=None)
    (plan,) = [p for p in _plans(model) if p["action"] == "create"]
    assert plan["reused_pools"] == {"MAM00001c": "MAM00001m"}


def test_expansion_reuses_a_native_pool_when_only_one_side_has_an_inchi():
    model = _pool_model()
    model.metabolites.MAM00001m.annotation.pop("inchi")
    (plan,) = [p for p in _plans(model) if p["action"] == "create"]
    assert plan["reused_pools"] == {"MAM00001c": "MAM00001m"}


def _two_source_model(*, second_formula="C6H12O6"):
    """The same metabolite in c and r, each used by a reaction copied to m."""
    model = Model("shared")

    def met(stem, compartment, formula="C6H12O6"):
        return Metabolite(
            f"MAM{stem}{compartment}",
            name=f"metabolite {stem}",
            formula=formula,
            charge=0,
            compartment=compartment,
        )

    first = Reaction("R1")
    first.gene_reaction_rule = "G1"
    first.add_metabolites({met("00001", "c"): -1, met("00002", "c"): 1})
    second = Reaction("R2")
    second.gene_reaction_rule = "G2"
    second.add_metabolites(
        {met("00001", "r", second_formula): -1, met("00003", "r", second_formula): 1}
    )
    model.add_reactions([first, second])
    return model


def _shared_plans(model):
    return {
        plan["reaction_id"]: plan
        for plan in generate_expansion_plan(
            model,
            {"R1": {"Mitochondria": "G1"}, "R2": {"Mitochondria": "G2"}},
            compartments={"c": "Cytosol", "r": "ER", "m": "Mitochondria"},
        )
        if plan["action"] == "create"
    }


def test_copies_into_one_compartment_share_one_generated_pool_per_metabolite():
    model = _two_source_model()
    plans = _shared_plans(model)
    from_c = plans["R1"]["metabolite_ids"]["MAM00001c"]
    from_r = plans["R2"]["metabolite_ids"]["MAM00001r"]
    assert from_c == from_r
    expanded, _ = apply_expansion_plan(model, list(plans.values()))
    pool = expanded.metabolites.get_by_id(from_c)
    assert pool.compartment == "m"
    assert {r.id for r in pool.reactions} == {
        plans["R1"]["new_reaction_id"],
        plans["R2"]["new_reaction_id"],
    }


def test_generated_pools_stay_separate_when_the_chemistry_differs():
    model = _two_source_model(second_formula="C6H12O7")
    plans = _shared_plans(model)
    assert (
        plans["R1"]["metabolite_ids"]["MAM00001c"]
        != plans["R2"]["metabolite_ids"]["MAM00001r"]
    )


def test_isolated_pools_stay_per_source_when_reuse_is_off():
    model = _two_source_model()
    plans = {
        plan["reaction_id"]: plan
        for plan in generate_expansion_plan(
            model,
            {"R1": {"Mitochondria": "G1"}, "R2": {"Mitochondria": "G2"}},
            compartments={"c": "Cytosol", "r": "ER", "m": "Mitochondria"},
            reuse_pools=False,
        )
        if plan["action"] == "create"
    }
    assert (
        plans["R1"]["metabolite_ids"]["MAM00001c"]
        != plans["R2"]["metabolite_ids"]["MAM00001r"]
    )


def test_reused_pools_expose_a_copy_that_repeats_an_existing_reaction():
    model = _pool_model()
    # Native mitochondrial MAM00002 as well, plus the reaction the copy would repeat.
    b_m = Metabolite(
        "MAM00002m",
        name="metabolite 00002",
        formula="C6H12O6",
        charge=0,
        compartment="m",
    )
    b_m.annotation = {"inchi": model.metabolites.MAM00001c.annotation["inchi"]}
    twin = Reaction("TWIN")
    twin.add_metabolites({model.metabolites.MAM00001m: -1, b_m: 1})
    model.add_reactions([twin])
    (plan,) = _plans(model)
    assert plan["action"] == "retain"
    assert plan["equivalent_existing"] == ["TWIN"]


def test_validation_accepts_native_pools_without_generated_provenance():
    from thg_protocol.curation.beta2 import validate_beta2

    model = _pool_model()
    (plan,) = [p for p in _plans(model) if p["action"] == "create"]
    expanded, ledger = apply_expansion_plan(model, [plan])
    report = validate_beta2(expanded, [plan], ledger)
    assert report["missing_metabolite_provenance"] == []
    assert report["valid"]
