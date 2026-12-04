"""Metabolite leaks and energy-generating cycles under closed boundaries.

Both checks close every boundary reaction and bound internal reactions to
``[-1, 1]`` or ``[0, 1]`` by reversibility (MEMOTE's
``close_boundaries_sensibly``), so fixed bounds cannot make the problem
infeasible. Unlike the stoichiometric-consistency check they respect reaction
directions: a metabolite is reported only if flux can actually make or
destroy it, and an energy metabolite only if flux can actually charge it.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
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


def _assay_compartments(
    model: Any, requested: str | Sequence[str] | None, cytosol: str
) -> list[str]:
    if requested is None:
        return [cytosol]
    present = list(dict.fromkeys(m.compartment for m in model.metabolites))
    if isinstance(requested, str):
        if requested != "all":
            raise ValueError("compartments must be None, 'all' or a list of IDs")
        return [cytosol, *sorted(item for item in present if item != cytosol)]
    chosen = list(dict.fromkeys(requested))
    unknown = sorted(set(chosen) - set(present))
    if unknown:
        raise ValueError(f"no metabolites in compartment(s): {', '.join(unknown)}")
    return chosen


def energy_generating_cycles(
    model: Any,
    couples: Iterable[str] | None = None,
    compartments: str | Sequence[str] | None = None,
) -> dict[str, Any]:
    """Assay MEMOTE energy couples without uptake, resolving explicit pools.

    ``compartments=None`` assays the cytosol only (MEMOTE parity) and keys
    results by energy metabolite. ``"all"`` or a list assays each compartment
    with its own coupled and dissipation partners; ``tested``, ``cycles``,
    ``not_found`` and ``missing_pools`` are then keyed ``<target>@<compartment>``
    and ``by_compartment`` summarises the denominator per compartment.
    """
    from cobra.exceptions import OptimizationError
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
    report: dict[str, Any] = {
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
    keyed = compartments is not None
    if keyed:
        report["by_compartment"] = {}
    if not requested:
        return report
    try:
        cytosol = find_compartment_id_in_model(model, "c")
    except (RuntimeError, KeyError):
        if keyed:
            raise
        not_found.update({key: [key] for key in requested})
        return report
    assayed = _assay_compartments(model, compartments, cytosol)
    report["compartments"] = assayed

    # Name each target's pools in compartments that were not requested (best
    # MetaNetX match per compartment) so the report shows what was left out.
    for charged in requested:
        references = _values(METANETX_SHORTLIST[charged])
        by_compartment: dict[str, dict[Any, int]] = {}
        for metabolite in model.metabolites:
            if metabolite.compartment in assayed:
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

    def key(charged: str, compartment: str) -> str:
        return f"{charged}@{compartment}" if keyed else charged

    with model:
        close_boundaries_sensibly(model)
        model.objective = model.problem.Objective(Zero, direction="max")
        for compartment in assayed:
            summary = {"tested": [], "not_found": [], "missing_pools": [], "cycles": []}
            if keyed:
                report["by_compartment"][compartment] = summary
            pools = _compartment_pools(
                model,
                requested,
                compartment,
                METANETX_SHORTLIST,
                ENERGY_COUPLES,
                candidates if compartment == cytosol else None,
            )
            for charged in requested:
                label = key(charged, compartment)
                coefficients = {
                    charged: -1,
                    ENERGY_COUPLES[charged]: 1,
                    **_DISSIPATION[charged],
                }
                missing = [item for item in coefficients if not pools[item]]
                if missing:
                    not_found[label] = missing
                    summary["not_found"].append(charged)
                    continue
                for items, dissipation, origin in _dissipations(
                    model,
                    pools,
                    coefficients,
                    charged,
                    compartment,
                    label,
                    missing_pools,
                    ambiguous,
                    single_pools=keyed,
                ):
                    row: dict[str, Any] = {
                        "target": charged,
                        "compartment": compartment,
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
                    _solve_assay(model, dissipation, row, OptimizationError)
                    if row["maximum"] is None:
                        continue
                    name = label if keyed else items[0].id
                    if name not in tested:
                        tested.append(name)
                    if charged not in summary["tested"]:
                        summary["tested"].append(charged)
                    if row["maximum"] > model.tolerance:
                        name = label if keyed else row["energy_metabolite"]
                        cycles[name] = sorted(
                            set(cycles.get(name, [])) | row["witness"].keys()
                        )
                        if charged not in summary["cycles"]:
                            summary["cycles"].append(charged)
                if label in missing_pools:
                    summary["missing_pools"].append(charged)
    return report


def _compartment_pools(
    model: Any,
    requested: list[str],
    compartment: str,
    shortlist: Any,
    couples: Any,
    candidates: dict[str, list[dict[str, Any]]] | None,
) -> dict[str, list[tuple[Any, str]]]:
    """Best MetaNetX matches in one compartment, each with its origin pool."""
    pools: dict[str, list[tuple[Any, str]]] = {}
    local = [
        (metabolite, _values(metabolite.annotation.values()))
        for metabolite in model.metabolites
        if metabolite.compartment == compartment
    ]
    for key in dict.fromkeys(
        partner
        for charged in requested
        for partner in (charged, couples[charged], *_DISSIPATION[charged])
    ):
        references = _values(shortlist[key])
        scores = {
            metabolite: len(ids & references)
            for metabolite, ids in local
            if ids & references
        }
        best = max(scores.values(), default=0)
        pools[key] = [
            (metabolite, _pool(model, metabolite, compartment))
            for metabolite in scores
            if scores[metabolite] == best
        ]
        if candidates is not None:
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
    return pools


def _dissipations(
    model: Any,
    pools: dict[str, list[tuple[Any, str]]],
    coefficients: dict[str, int],
    charged: str,
    compartment: str,
    label: str,
    missing_pools: dict[str, list[dict[str, Any]]],
    ambiguous: dict[str, list[dict[str, Any]]],
    *,
    single_pools: bool,
) -> Iterator[tuple[tuple[Any, ...], Any, str]]:
    """Dissipation reactions for one target in one compartment, per origin.

    Partners come from the target's origin pool, else from the compartment's
    native pool. With ``single_pools`` a partner (charged and reduced forms
    included) whose matches in the compartment all share one pool is used for
    every origin: a THG copy compartment holds one pool per chemical, copied
    from different source compartments.
    """
    from cobra import Reaction

    reduced = next(key for key, value in coefficients.items() if value == 1)
    sole = {
        key: [item for item, _ in pools[key]]
        for key in coefficients
        if single_pools and len({pool for _, pool in pools[key]}) == 1
    }
    origins = {origin for key in (charged, reduced) for _, origin in pools[key]}
    seen: set[frozenset[str]] = set()
    for origin in sorted(origins):
        options = {}
        for key in coefficients:
            local = [item for item, pool in pools[key] if pool == origin]
            native = [item for item, pool in pools[key] if pool == compartment]
            options[key] = (
                local
                or (native if key not in (charged, reduced) else [])
                or sole.get(key, [])
            )
        absent = [key for key, items in options.items() if not items]
        if absent:
            missing_pools.setdefault(label, []).append(
                {"origin": origin, "missing_pool_partners": absent}
            )
            continue
        combinations = []
        repeated = False
        for items in product(*options.values()):
            if len(set(items)) != len(items):
                continue
            identity = frozenset(item.id for item in items)
            if identity in seen:
                # Assayed already under another origin: not a new equation.
                repeated = True
                continue
            seen.add(identity)
            dissipation = Reaction("__energy_dissipation", lower_bound=0, upper_bound=1)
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
                {"charge": 2} if charged in {"MNXM6", "MNXM10", "MNXM89557"} else {}
            )
            combinations = [
                (items, reaction)
                for items, reaction in combinations
                if all(item.elements and item.charge is not None for item in items)
                and reaction.check_mass_balance() == expected
            ]
        if not combinations and not repeated:
            ambiguous.setdefault(label, []).append(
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
            yield items, dissipation, origin


def _solve_assay(
    model: Any, dissipation: Any, row: dict[str, Any], error_type: type
) -> None:
    """Maximise one dissipation; keep a least-flux witness if it is positive."""
    from cobra.flux_analysis import pfba

    with model:
        model.add_reactions([dissipation])
        model.objective.set_linear_coefficients({dissipation.forward_variable: 1})
        try:
            maximum = model.slim_optimize()
            row["status"] = model.solver.status
            if row["status"] != "optimal" or not isfinite(maximum):
                return
            row["maximum"] = maximum
            if maximum <= model.tolerance:
                return
            # Keep the optimal primal as evidence if pFBA fails.
            fluxes = {reaction.id: reaction.flux for reaction in model.reactions}
            try:
                fluxes = pfba(model).fluxes.to_dict()
            except error_type as error:
                row["witness_warning"] = str(error)
            row["witness"] = {
                identifier: flux
                for identifier, flux in fluxes.items()
                if identifier != dissipation.id and abs(flux) > model.tolerance
            }
        except error_type as error:
            row.update(status=str(model.solver.status), error=str(error))


def energy_assay_complete(result: dict[str, Any]) -> bool:
    """Whether all resolved equations could be solved."""
    return (
        bool(result["tested"])
        and not result["ambiguous"]
        and all(row["maximum"] is not None for row in result["assays"])
    )


__all__ = ["energy_generating_cycles", "metabolite_leaks"]
