"""Declared passages between neighbouring compartments.

Some exchanges need no transporter of their own: small molecules pass the
mitochondrial outer membrane through porins, and lipids reach other membranes
by vesicle flow and transfer proteins. Each is declared in the layout, never
inferred, and is reversible:

``{"between": ["c", "i"], "species": "all", "exclude": ["^H\\\\+$"], "reason": ...}``

``"species": "residents"`` takes only the resident species of the second
compartment, which must be a surface. ``between`` may name several sources
(``["r", "g", "c", "a"]``): each species uses the first that has a pool of the
source model, or else the first that has any. A link joins existing pools only
and never creates one.

Leaving protons out of a link does not keep them in: a reversible reaction that
consumes H+ on both sides carries them once its other participants are linked.
``drop_energy_links`` therefore drops the fewest links that keep the model from
making energy from nothing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from cobra import Reaction

from thg_protocol.curation.placement import compartment_types, is_resident

from .rhea import RHEA_POOL

LINK_SUBSYSTEM = "Compartment links"
#: Summed energy output, and link flux, above solver noise (tolerance 1e-7).
_NOISE = 1e-6


def _species(metabolite: Any) -> tuple[object, ...]:
    return (metabolite.name, metabolite.formula, metabolite.charge)


def _made(metabolites: list[Any]) -> bool:
    """Whether the build, not the source model, brought these pools in."""
    return all(
        "thg_source_metabolite" in item.annotation or RHEA_POOL in item.annotation
        for item in metabolites
    )


def add_compartment_links(
    model: Any,
    links: Iterable[Mapping[str, Any]],
    types: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Add the declared links in place; returns the added IDs per link."""
    specs = compartment_types(types)
    pools: dict[str, dict[tuple[object, ...], list[Any]]] = {}
    for metabolite in sorted(model.metabolites, key=lambda item: item.id):
        if metabolite.name and metabolite.formula and metabolite.charge is not None:
            pools.setdefault(metabolite.compartment, {}).setdefault(
                _species(metabolite), []
            ).append(metabolite)
    joined = {
        frozenset(item.id for item in reaction.metabolites)
        for reaction in model.reactions
        if len(reaction.metabolites) == 2
        and reaction.reversibility
        and sorted(reaction.metabolites.values()) == [-1, 1]
    }
    report: dict[str, Any] = {"links": [], "added": []}
    for link in links:
        *sources, target = link["between"]
        residents_only = link.get("species") == "residents"
        if not sources or target in sources:
            raise ValueError(f"a link needs two different compartments: {link}")
        if residents_only and specs.get(target, {}).get("type") != "surface":
            raise ValueError(f"'{target}' has no resident species: {link}")
        added, ambiguous, present = [], [], 0
        for species, found in sorted(
            pools.get(target, {}).items(), key=lambda item: item[1][0].id
        ):
            name = str(species[0])
            if any(re.search(p, name, re.IGNORECASE) for p in link.get("exclude", [])):
                continue
            if residents_only and not is_resident(
                specs[target], name, found[0].annotation
            ):
                continue
            having = [item for item in sources if species in pools.get(item, {})]
            source = next(
                (item for item in having if not _made(pools[item][species])),
                having[0] if having else None,
            )
            if source is None:
                continue
            others = pools[source][species]
            if len(found) != 1 or len(others) != 1:
                ambiguous.append(name)
                continue
            if frozenset((others[0].id, found[0].id)) in joined:
                present += 1
                continue
            reaction = Reaction(
                f"THG_LINK_{others[0].id}_{found[0].id}",
                name=f"{name}, {source} <=> {target}",
                subsystem=LINK_SUBSYSTEM,
                lower_bound=-1000,
                upper_bound=1000,
            )
            reaction.add_metabolites({others[0]: -1, found[0]: 1})
            reaction.annotation = {
                "sbo": "SBO:0000185",
                "thg_link_reason": str(link.get("reason", "")),
            }
            added.append(reaction)
        model.add_reactions(added)
        report["links"].append(
            {
                "between": list(link["between"]),
                "reason": link.get("reason", ""),
                "added": len(added),
                "present": present,
                "ambiguous": ambiguous,
            }
        )
        report["added"].extend(reaction.id for reaction in added)
    return report


def _fewest(cycles: list[set[str]], cost: Mapping[str, float]) -> set[str]:
    """The cheapest links that together break every cycle."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    if not cycles:
        return set()
    links = sorted(set().union(*cycles))
    rows = np.array([[float(rid in cycle) for rid in links] for cycle in cycles])
    result = milp(
        [cost[rid] for rid in links],
        constraints=LinearConstraint(rows, lb=1),
        integrality=np.ones(len(links)),
        bounds=Bounds(0, 1),
    )
    if not result.success:
        raise RuntimeError(f"link selection failed: {result.message}")
    return {rid for rid, on in zip(links, result.x, strict=True) if on > 0.5}


def drop_energy_links(model: Any, added: Iterable[str]) -> dict[str, Any]:
    """Remove the fewest links that leave no energy-generating cycle, in place.

    Cycles are collected one by one, each reduced to links it cannot do
    without; the smallest set that breaks all of them is dropped, and the search
    ends when no cycle is left. Between sets of equal size the heavier
    molecules go, so water and ions stay linked. The full energy assay in every
    compartment confirms the result.
    """
    from memote.support.helpers import close_boundaries_sensibly

    from thg_protocol.analysis.leakage import energy_generating_cycles

    links = sorted(added)
    if not links:
        return {"rejected": [], "cycles": [], "status": "nothing to test"}
    bounds = {rid: model.reactions.get_by_id(rid).bounds for rid in links}
    cost = {}
    for rid in links:
        # Generic formulas have no weight and count as heavy.
        weights = [
            m.formula_weight or 1e4 for m in model.reactions.get_by_id(rid).metabolites
        ]
        cost[rid] = 1 + 0.1 / (1 + min(weights))

    def switch(on: set[str]) -> None:
        for rid in links:
            model.reactions.get_by_id(rid).bounds = bounds[rid] if rid in on else (0, 0)

    switch(set())
    baseline = energy_generating_cycles(model, compartments="all")
    if baseline["cycles"]:
        raise ValueError(
            f"energy cycles without any link: {sorted(baseline['cycles'])}"
        )
    cycles: list[set[str]] = []
    with model:
        close_boundaries_sensibly(model)
        assays = []
        for number, row in enumerate(baseline["assays"]):
            assay = Reaction(f"LINK_ASSAY_{number}", lower_bound=0, upper_bound=1)
            assays.append(assay)
            assay.add_metabolites(
                {
                    model.metabolites.get_by_id(mid): value
                    for mid, value in row["equation"].items()
                }
            )
        model.add_reactions(assays)
        energy = model.problem.Constraint(
            sum(assay.forward_variable for assay in assays), lb=0
        )
        model.add_cons_vars(energy)
        most = model.problem.Objective(energy.expression, direction="max")
        use = [model.reactions.get_by_id(rid) for rid in links]
        least = model.problem.Objective(
            sum(r.forward_variable + r.reverse_variable for r in use), direction="min"
        )

        def solve(objective: Any) -> float:
            model.objective = objective
            value = model.slim_optimize(error_value=None)
            return float(value)

        def cycle(on: set[str]) -> set[str] | None:
            """Links of one cycle that needs no others than ``on``, if any."""
            switch(on)
            energy.lb = 0
            available = solve(most)
            if available <= _NOISE:
                return None
            # The same cycle at half its reach, with as little link use as it can.
            energy.lb = available / 2
            solve(least)
            flux = {r.id: abs(r.flux) for r in use}
            found = {rid for rid, value in flux.items() if value > _NOISE}
            if not found:
                raise RuntimeError("an energy cycle appeared that uses no link")
            return found

        while True:
            dropped = _fewest(cycles, cost)
            found = cycle(set(links) - dropped)
            if found is None:
                break
            for rid in sorted(found):
                if rid in found and (smaller := cycle(found - {rid})):
                    found = smaller
            cycles.append(found)
    switch(set(links))
    model.remove_reactions(sorted(dropped))
    final = energy_generating_cycles(model, compartments="all")
    if final["cycles"]:
        raise ValueError(f"kept links still close cycles: {sorted(final['cycles'])}")
    return {
        "rejected": sorted(dropped),
        "cycles": [sorted(item) for item in cycles],
        "status": "checked",
    }


__all__ = ["LINK_SUBSYSTEM", "add_compartment_links", "drop_energy_links"]
