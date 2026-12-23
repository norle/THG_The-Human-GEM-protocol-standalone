"""Loop-free flux capability against models whose answer is known."""

import cobra
import pytest

pytest.importorskip("gurobipy")

from thg_protocol.analysis.loopless import LooplessSearch  # noqa: E402


def network(**reactions):
    """``name="a -> b"`` or ``"a <-> b"``; an empty side is the boundary."""
    model = cobra.Model("m")
    pools = {}
    for name, text in reactions.items():
        arrow = "<->" if "<->" in text else "->"
        left, right = (side.split() for side in text.split(arrow))
        reaction = cobra.Reaction(
            name, lower_bound=-1000 if arrow == "<->" else 0, upper_bound=1000
        )
        for sign, side in ((-1, left), (1, right)):
            reaction.add_metabolites(
                {
                    pools.setdefault(m, cobra.Metabolite(m, compartment="c")): sign
                    for m in side
                }
            )
        model.add_reactions([reaction])
    return model


CASES = {
    "route": (dict(IN="-> a", R="a -> b", OUT="b ->"), True),
    "pure loop": (dict(R="a -> b", B="b -> a"), False),
    # A loop hangs off a route but its own members connect nothing new.
    "loop beside a route": (
        dict(IN="-> a", OUT="a ->", R="a -> b", B="b -> a"),
        False,
    ),
    # The two-step loop is the easy flux; the route needs it to be cut.
    "route hidden behind a loop": (
        dict(IN="-> a", R="a -> b", B="b -> a", C="b -> c", D="c -> d", OUT="d ->"),
        True,
    ),
    "two loops to cut": (
        dict(R="a -> b", B="b -> a", C="b -> c", D="c -> a", IN="-> a", E="c d -> f"),
        False,
    ),
    "only the reverse direction is a route": (
        dict(IN="-> b", R="a <-> b", B="b -> a", OUT="a ->"),
        True,
    ),
    "dead end": (dict(IN="-> a", R="a -> b"), False),
}


@pytest.mark.parametrize("name", CASES)
def test_single_search(name):
    reactions, expected = CASES[name]
    search = LooplessSearch(network(**reactions))
    assert search.capable("R") is expected


@pytest.mark.parametrize("name", CASES)
def test_sampling_never_claims_a_loop(name):
    reactions, expected = CASES[name]
    found = LooplessSearch(network(**reactions)).sample(["R"])
    assert found <= ({"R"} if expected else set())


def test_agrees_with_the_exact_loopless_milp_on_the_textbook_model():
    from cobra.flux_analysis.loopless import add_loopless

    model = cobra.io.load_model("textbook")
    # A duplicate closes a loop; a dead-end pair that only loops is added too.
    twin = model.reactions.PGI.copy()
    twin.id = "PGI_twin"
    lonely = cobra.Metabolite("lonely_c", compartment="c")
    pair = [cobra.Reaction("L1", lower_bound=0), cobra.Reaction("L2", lower_bound=0)]
    pair[0].add_metabolites({model.metabolites.g6p_c: -1, lonely: 1})
    pair[1].add_metabolites({model.metabolites.g6p_c: 1, lonely: -1})
    model.add_reactions([twin, *pair])
    for reaction in model.reactions:  # as the search does
        reaction.bounds = min(reaction.lower_bound, 0), max(reaction.upper_bound, 0)
    internal = [r.id for r in model.reactions if not r.boundary]
    # loopless FVA in COBRApy is a heuristic: it calls PGI blocked, its twin not.
    expected = set()
    with model as exact:
        exact.solver = "gurobi"
        add_loopless(exact)
        for rid in internal:
            for direction in ("max", "min"):
                exact.objective = exact.reactions.get_by_id(rid)
                exact.objective_direction = direction
                if abs(exact.slim_optimize()) >= 1e-4:
                    expected.add(rid)
    search = LooplessSearch(model)
    assert {rid for rid in internal if search.capable(rid)} == expected
    assert {"L1", "L2"}.isdisjoint(expected) and "PGI_twin" in expected
    assert search.sample(internal) <= expected
