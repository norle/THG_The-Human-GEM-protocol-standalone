"""Metabolite leaks and energy-generating cycles under closed boundaries.

Both checks close every boundary reaction and bound internal reactions to
``[-1, 1]`` or ``[0, 1]`` by reversibility (MEMOTE's
``close_boundaries_sensibly``), so fixed bounds cannot make the problem
infeasible. Unlike the stoichiometric-consistency check they respect reaction
directions: a metabolite is reported only if flux can actually make or
destroy it, and an energy metabolite only if flux can actually charge it.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from itertools import product
from math import isfinite
from typing import Any

from optlang.symbolics import Zero

#: Drain cap per metabolite; internal reactions are bounded to 1.
LEAK_FLUX = 1e-3
#: Solver feasibility and optimality tolerance for the leak search. At the
#: usual 1e-7 a simplex solution can spend bound slack of ~1e-8, amplified by
#: large stoichiometric ratios, on a drain of the full ``LEAK_FLUX``; which
#: metabolites then "leak" depends on the warm-start basis left by earlier solves.
LEAK_TOLERANCE = 1e-9
#: Extra metabolites in MEMOTE's dissipation reactions, by charged metabolite
#: (``memote.support.consistency.detect_energy_generating_cycles``).
_NUCLEOTIDE = {"MNXM2": -1, "MNXM1": 1, "MNXM9": 1}
_DISSIPATION: dict[str, dict[str, int]] = {
    **dict.fromkeys(["MNXM3", "MNXM63", "MNXM51", "MNXM121", "MNXM423"], _NUCLEOTIDE),
    **dict.fromkeys(["MNXM6", "MNXM10"], {"MNXM1": 1}),
    **dict.fromkeys(
        ["MNXM38", "MNXM208", "MNXM191", "MNXM223", "MNXM7517", "MNXM12233", "MNXM558"],
        {"MNXM1": 2},
    ),
    "MNXM21": {"MNXM2": -1, "MNXM1": 1, "MNXM26": 1},
    "MNXM89557": {"MNXM2": -1, "MNXM1": 2, "MNXM15": 1},
}


@contextmanager
def _strict_tolerances(model: Any, tolerance: float = LEAK_TOLERANCE) -> Iterator[None]:
    """Tighten the solver's feasibility and optimality tolerances, then restore them."""
    tolerances = model.solver.configuration.tolerances
    saved = {name: getattr(tolerances, name) for name in ("feasibility", "optimality")}
    try:
        for name, value in saved.items():
            setattr(tolerances, name, min(value, tolerance))
        yield
    finally:
        for name, value in saved.items():
            setattr(tolerances, name, value)


def _leaking(model: Any, coefficient: int) -> list[str]:
    """Metabolites a drain (``-1``) or source (``1``) can exchange.

    Each solve maximises the summed flux of the drains not yet found, so one
    LP proves the rest cannot leak or names at least one more that can.
    Capping each drain at ``LEAK_FLUX`` (as FASTCC does) makes the LP spread
    flux over as many leaks as it can; any leak scales below the cap, so the
    result is unchanged.
    """
    from memote.support.helpers import close_boundaries_sensibly

    tolerance = model.tolerance
    with model, _strict_tolerances(model):
        close_boundaries_sensibly(model)
        exchanges = {
            metabolite.id: model.problem.Variable(f"__leak_{index}", lb=0, ub=LEAK_FLUX)
            for index, metabolite in enumerate(model.metabolites)
        }
        model.add_cons_vars(list(exchanges.values()))
        model.solver.update()
        for metabolite_id, variable in exchanges.items():
            model.constraints[metabolite_id].set_linear_coefficients(
                {variable: coefficient}
            )
        # Set the objective once: replacing it makes cobra build a symbolic
        # copy of the old one, which takes minutes at genome scale.
        model.objective = model.problem.Objective(Zero, direction="max")
        model.objective.set_linear_coefficients(dict.fromkeys(exchanges.values(), 1))
        remaining = dict(exchanges)
        leaking: set[str] = set()
        while remaining and model.slim_optimize(error_value=0.0) > tolerance:
            found = {k for k, v in remaining.items() if v.primal > tolerance}
            if not found:
                break
            leaking |= found
            model.objective.set_linear_coefficients(
                {remaining.pop(k): 0 for k in found}
            )
    return sorted(leaking)


def metabolite_leaks(model: Any) -> dict[str, list[str]]:
    """Metabolites the network can make (``produced``) or destroy
    (``consumed``) with every boundary reaction closed."""
    return {"produced": _leaking(model, -1), "consumed": _leaking(model, 1)}


def _values(items: Iterable[object]) -> set[str]:
    flat: set[str] = set()
    for item in items:
        if isinstance(item, str):
            flat.add(item)
        elif isinstance(item, Iterable):
            flat |= _values(item)
    return flat


def _pool(model: Any, metabolite: Any, compartment: str) -> str:
    source = metabolite.annotation.get("thg_source_metabolite")
    if isinstance(source, list) and len(source) == 1:
        source = source[0]
    if source is None:
        return compartment
    if isinstance(source, str) and model.metabolites.has_id(source):
        return model.metabolites.get_by_id(source).compartment
    return str(source)


def energy_generating_cycles(
    model: Any, couples: Iterable[str] | None = None
) -> dict[str, Any]:
    """Assay MEMOTE energy couples without uptake, resolving explicit pools."""
    from cobra import Reaction
    from cobra.exceptions import OptimizationError
    from cobra.flux_analysis import pfba
    from memote.support.consistency import ENERGY_COUPLES
    from memote.support.helpers import (
        METANETX_SHORTLIST,
        close_boundaries_sensibly,
        find_compartment_id_in_model,
    )

    requested = list(ENERGY_COUPLES if couples is None else couples)
    cycles: dict[str, list[str]] = {}
    tested: list[str] = []
    not_found: dict[str, list[str]] = {}
    ambiguous: dict[str, list[dict[str, Any]]] = {}
    missing_pools: dict[str, list[dict[str, Any]]] = {}
    unassayed_pools: dict[str, list[str]] = {}
    assays: list[dict[str, Any]] = []
    candidates: dict[str, list[dict[str, Any]]] = {}
    report = {
        "requested": requested,
        "cycles": cycles,
        "tested": tested,
        "not_found": not_found,
        "ambiguous": ambiguous,
        "missing_pools": missing_pools,
        "unassayed_pools": unassayed_pools,
        "assays": assays,
        "candidates": candidates,
        "solver": model.solver.interface.__name__,
        "tolerance": model.tolerance,
    }
    if not requested:
        return report
    try:
        compartment = find_compartment_id_in_model(model, "c")
    except RuntimeError:
        not_found.update({key: [key] for key in requested})
        return report

    # Each target is assayed only in the cytosol; name its pools elsewhere
    # (best MetaNetX match per compartment) so the report shows what was left out.
    for charged in requested:
        references = _values(METANETX_SHORTLIST[charged])
        by_compartment: dict[str, dict[Any, int]] = {}
        for metabolite in model.metabolites:
            if metabolite.compartment == compartment:
                continue
            score = len(_values(metabolite.annotation.values()) & references)
            if score:
                by_compartment.setdefault(metabolite.compartment, {})[metabolite] = (
                    score
                )
        found = sorted(
            metabolite.id
            for scores in by_compartment.values()
            for metabolite, score in scores.items()
            if score == max(scores.values())
        )
        if found:
            unassayed_pools[charged] = found

    pools: dict[str, list[tuple[Any, str]]] = {}
    cytosol = [
        (metabolite, _values(metabolite.annotation.values()))
        for metabolite in model.metabolites
        if metabolite.compartment == compartment
    ]
    for key in dict.fromkeys(
        partner
        for charged in requested
        for partner in (charged, ENERGY_COUPLES[charged], *_DISSIPATION[charged])
    ):
        references = _values(METANETX_SHORTLIST[key])
        scores = {
            metabolite: len(ids & references)
            for metabolite, ids in cytosol
            if ids & references
        }
        best = max(scores.values(), default=0)
        pools[key] = [
            (metabolite, _pool(model, metabolite, compartment))
            for metabolite in scores
            if scores[metabolite] == best
        ]
        candidates[key] = [
            {
                "id": metabolite.id,
                "name": metabolite.name,
                "compartment": metabolite.compartment,
                "formula": metabolite.formula,
                "charge": metabolite.charge,
                "source": metabolite.annotation.get("thg_source_metabolite"),
                "inchi": metabolite.annotation.get("inchi"),
                "matched_references": sorted(
                    _values(metabolite.annotation.values()) & references
                ),
                "shortlisted": scores[metabolite] == best,
            }
            for metabolite in scores
        ]

    with model:
        close_boundaries_sensibly(model)
        model.objective = model.problem.Objective(Zero, direction="max")
        for charged in requested:
            coefficients = {
                charged: -1,
                ENERGY_COUPLES[charged]: 1,
                **_DISSIPATION[charged],
            }
            missing = [key for key in coefficients if not pools[key]]
            if missing:
                not_found[charged] = missing
                continue
            reduced = ENERGY_COUPLES[charged]
            origins = {origin for key in (charged, reduced) for _, origin in pools[key]}
            for origin in sorted(origins):
                options = {}
                for key in coefficients:
                    local = [item for item, pool in pools[key] if pool == origin]
                    native = [item for item, pool in pools[key] if pool == compartment]
                    options[key] = local or (
                        native if key not in (charged, reduced) else []
                    )
                absent = [key for key, items in options.items() if not items]
                if absent:
                    missing_pools.setdefault(charged, []).append(
                        {"origin": origin, "missing_pool_partners": absent}
                    )
                    continue
                combinations = []
                for items in product(*options.values()):
                    if len(set(items)) != len(items):
                        continue
                    dissipation = Reaction(
                        "__energy_dissipation", lower_bound=0, upper_bound=1
                    )
                    dissipation.add_metabolites(
                        dict(zip(items, coefficients.values(), strict=False))
                    )
                    combinations.append((items, dissipation))
                # MetaNetX can conflate protonation states. Resolve those ties
                # using the whole equation, allowing the redox half-reaction charge.
                if any(
                    len({(item.formula, item.charge) for item in items}) > 1
                    for items in options.values()
                ):
                    expected = (
                        {"charge": 2}
                        if charged in {"MNXM6", "MNXM10", "MNXM89557"}
                        else {}
                    )
                    combinations = [
                        (items, reaction)
                        for items, reaction in combinations
                        if all(
                            item.elements and item.charge is not None for item in items
                        )
                        and reaction.check_mass_balance() == expected
                    ]
                if not combinations:
                    ambiguous.setdefault(charged, []).append(
                        {
                            "origin": origin,
                            "candidates": {
                                key: [item.id for item in items]
                                for key, items in options.items()
                            },
                            "reason": "no unambiguous dissipation chemistry",
                        }
                    )
                for items, dissipation in combinations:
                    row: dict[str, Any] = {
                        "target": charged,
                        "energy_metabolite": items[0].id,
                        "origin": origin,
                        "partners": dict(
                            zip(coefficients, (item.id for item in items), strict=False)
                        ),
                        "equation": {
                            item.id: value
                            for item, value in dissipation.metabolites.items()
                        },
                        "maximum": None,
                        "witness": {},
                    }
                    assays.append(row)
                    with model:
                        model.add_reactions([dissipation])
                        model.objective.set_linear_coefficients(
                            {dissipation.forward_variable: 1}
                        )
                        try:
                            maximum = model.slim_optimize()
                            row["status"] = model.solver.status
                            if row["status"] != "optimal" or not isfinite(maximum):
                                continue
                            row["maximum"] = maximum
                            if items[0].id not in tested:
                                tested.append(items[0].id)
                            if maximum <= model.tolerance:
                                continue
                            # Keep the optimal primal as evidence if pFBA fails.
                            fluxes = {
                                reaction.id: reaction.flux
                                for reaction in model.reactions
                            }
                            try:
                                fluxes = pfba(model).fluxes.to_dict()
                            except OptimizationError as error:
                                row["witness_warning"] = str(error)
                            row["witness"] = {
                                identifier: flux
                                for identifier, flux in fluxes.items()
                                if identifier != dissipation.id
                                and abs(flux) > model.tolerance
                            }
                            energy = items[0].id
                            cycles[energy] = sorted(
                                set(cycles.get(energy, [])) | row["witness"].keys()
                            )
                        except OptimizationError as error:
                            row.update(
                                status=str(model.solver.status), error=str(error)
                            )
    return report


def energy_assay_complete(result: dict[str, Any]) -> bool:
    """Whether all resolved equations could be solved."""
    return (
        bool(result["tested"])
        and not result["ambiguous"]
        and all(row["maximum"] is not None for row in result["assays"])
    )


__all__ = ["energy_generating_cycles", "metabolite_leaks"]
