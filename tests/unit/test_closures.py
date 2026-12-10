"""Reopened closures: a stage must not undo a closed or one-way reaction."""

import cobra

from thg_protocol.analysis.closures import reopened_closures


def _model(*reactions):
    model = cobra.Model("toy")
    model.add_metabolites(
        [cobra.Metabolite(f"{name}_{c}", compartment=c) for name in "ab" for c in "ce"]
    )
    for identifier, equation, bounds in reactions:
        reaction = cobra.Reaction(identifier)
        model.add_reactions([reaction])
        reaction.add_metabolites(equation)
        reaction.bounds = bounds
    return model


EXPORT = {"a_c": -1, "b_c": -1, "a_e": 1, "b_e": 1}  # succinate/H+ efflux-like
BACKWARDS = {k: -v for k, v in EXPORT.items()}


def test_reversible_copy_of_closed_reaction_is_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 0)))
    model = _model(("ORIG", EXPORT, (0, 0)), ("COPY", EXPORT, (-1000, 1000)))
    found = reopened_closures(baseline, model)
    assert sorted({r["reaction"] for r in found}) == ["COPY"]
    assert sorted(r["direction"] for r in found) == ["forward", "reverse"]
    assert all(r["baseline_reaction"] == "ORIG" for r in found)


def test_reversible_copy_of_one_way_reaction_is_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (0, 1000)), ("COPY", EXPORT, (-1000, 1000)))
    found = reopened_closures(baseline, model)
    assert len(found) == 1
    assert found[0]["reaction"] == "COPY"
    assert found[0]["direction"] == "reverse"


def test_one_way_copy_in_allowed_direction_is_not_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (0, 1000)), ("COPY", EXPORT, (0, 500)))
    assert reopened_closures(baseline, model) == []


def test_backwards_written_copy_with_mirrored_bounds_is_not_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (0, 1000)), ("COPY", BACKWARDS, (-1000, 0)))
    assert reopened_closures(baseline, model) == []


def test_backwards_written_copy_running_the_forbidden_way_is_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (0, 1000)), ("COPY", BACKWARDS, (0, 1000)))
    found = reopened_closures(baseline, model)
    assert [(r["reaction"], r["direction"]) for r in found] == [("COPY", "reverse")]


def test_scaled_copy_is_compared_by_stoichiometry():
    doubled = {k: 2 * v for k, v in EXPORT.items()}
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (0, 1000)), ("COPY", doubled, (-1000, 1000)))
    assert [r["reaction"] for r in reopened_closures(baseline, model)] == ["COPY"]


def test_unchanged_reaction_is_not_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 0)), ("ONEWAY", BACKWARDS, (-1000, 0)))
    model = _model(("ORIG", EXPORT, (0, 0)), ("ONEWAY", BACKWARDS, (-1000, 0)))
    assert reopened_closures(baseline, model) == []


def test_reaction_reopened_in_place_is_flagged():
    baseline = _model(("ORIG", EXPORT, (0, 1000)))
    model = _model(("ORIG", EXPORT, (-1000, 1000)))
    found = reopened_closures(baseline, model)
    assert found[0]["reaction"] == found[0]["baseline_reaction"] == "ORIG"
    assert found[0]["direction"] == "reverse"


def test_reversible_baseline_reactions_are_ignored():
    baseline = _model(("ORIG", EXPORT, (-1000, 1000)))
    model = _model(("ORIG", EXPORT, (-1000, 1000)), ("COPY", EXPORT, (-1000, 1000)))
    assert reopened_closures(baseline, model) == []


def test_direction_allowed_by_another_baseline_reaction_is_not_flagged():
    baseline = _model(("CLOSED", EXPORT, (0, 0)), ("OPEN", BACKWARDS, (-1000, 0)))
    model = _model(
        ("CLOSED", EXPORT, (0, 0)),
        ("OPEN", BACKWARDS, (-1000, 0)),
        ("COPY", EXPORT, (0, 1000)),
    )
    assert reopened_closures(baseline, model) == []


def test_direction_reported_in_the_closed_reactions_orientation():
    baseline = _model(("ONEWAY", BACKWARDS, (-1000, 0)))
    model = _model(("ONEWAY", BACKWARDS, (-1000, 0)), ("COPY", EXPORT, (-1000, 1000)))
    found = reopened_closures(baseline, model)
    assert [(r["reaction"], r["direction"]) for r in found] == [("COPY", "forward")]


def test_baseline_reaction_removed_from_model_is_not_an_error():
    baseline = _model(("ORIG", EXPORT, (0, 0)))
    model = _model()
    assert reopened_closures(baseline, model) == []
