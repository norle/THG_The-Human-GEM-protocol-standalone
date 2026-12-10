"""Find reactions that reopen a closed or one-way reaction of a baseline model.

A later stage must not undo a curated or patched closure: neither by changing
the reaction's bounds in place nor by adding another reaction with the same
stoichiometry (a copy, a Rhea transport, a transfer) whose bounds allow the
forbidden direction.
"""

from collections import defaultdict
from typing import Any

_DIGITS = 9


def _key(reaction: Any) -> tuple[tuple, float] | None:
    """Stoichiometry scaled so the first metabolite (by ID) has coefficient 1.

    Returns the key and the first metabolite's coefficient, or ``None`` for a
    reaction without metabolites.
    """
    coefficients = sorted((m.id, v) for m, v in reaction.metabolites.items())
    if not coefficients:
        return None
    first = coefficients[0][1]
    return tuple((m, round(v / first, _DIGITS)) for m, v in coefficients), first


def _allows(lower: float, upper: float, ratio: float) -> set[str]:
    """Directions of the baseline equation a reaction scaled by ``ratio`` allows."""
    forward = upper > 0 if ratio > 0 else lower < 0
    reverse = lower < 0 if ratio > 0 else upper > 0
    return {name for name, on in (("forward", forward), ("reverse", reverse)) if on}


_FLIP = {"forward": "reverse", "reverse": "forward"}


def reopened_closures(baseline: Any, model: Any) -> list[dict[str, str]]:
    """Reactions of ``model`` that allow a direction ``baseline`` forbids.

    A baseline reaction counts if it is closed or one-way. A model reaction
    reopens it if its stoichiometry equals the baseline's up to a non-zero
    factor and its bounds allow flux in a direction that no baseline reaction
    with that stoichiometry allows. The model's own copy of the baseline
    reaction counts too, so a closure undone in place is found. ``direction``
    is given in the closed reaction's own orientation. Rows are sorted by
    baseline reaction, reaction and direction.
    """
    allowed: dict[tuple, set[str]] = defaultdict(set)  # in the key's orientation
    restricted: dict[tuple, list[tuple[str, float]]] = defaultdict(list)
    for reaction in baseline.reactions:
        keyed = _key(reaction)
        if keyed is None:
            continue
        key, first = keyed
        allowed[key] |= _allows(reaction.lower_bound, reaction.upper_bound, first)
        own = _allows(reaction.lower_bound, reaction.upper_bound, 1.0)
        if own != {"forward", "reverse"}:
            restricted[key].append((reaction.id, first))
    found = []
    for reaction in model.reactions:
        keyed = _key(reaction)
        if keyed is None or keyed[0] not in restricted:
            continue
        key, first = keyed
        opened = _allows(reaction.lower_bound, reaction.upper_bound, first)
        for direction in opened - allowed[key]:
            for baseline_id, baseline_first in restricted[key]:
                found.append(
                    {
                        "baseline_reaction": baseline_id,
                        "reaction": reaction.id,
                        "direction": direction
                        if baseline_first > 0
                        else _FLIP[direction],
                    }
                )
    return sorted(
        found, key=lambda r: (r["baseline_reaction"], r["reaction"], r["direction"])
    )


__all__ = ["reopened_closures"]
