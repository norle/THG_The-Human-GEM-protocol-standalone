"""Graph connectivity of metabolic models, per compartment.

Usage: ``measure_connectivity.py OUT_JSON label=path [label=path ...]``

The graph is bipartite (metabolite and reaction nodes). Boundary reactions
(one metabolite side only) and currency metabolites are left out, so two
pathways that share only ATP, water or protons stay apart. For each model the
output gives the number of components with at least two nodes, the size of
the largest component in reactions, the compartment pairs joined by at least
one reaction, the components lying entirely in one compartment (other than
the largest), and the dead-end metabolites.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import networkx as nx

from thg_protocol.analysis.consistency import dead_end_metabolites
from thg_protocol.io.models import load_model

# H+, H2O, ATP, O2, NADP+, NADPH, ADP, NAD+, Pi, NADH, PPi, CoA, CO2. MetaNetX
# 4.4 renamed several of these (water is WATER, O2 MNXM735438, ADP MNXM40333,
# NADPH MNXM738702, CoA MNXM727276); models annotated from older releases
# carry the old IDs, so both are listed.
CURRENCY_MNX = frozenset(
    {
        "MNXM1",
        "MNXM2",
        "WATER",
        "MNXM3",
        "MNXM4",
        "MNXM735437",
        "MNXM735438",
        "MNXM5",
        "MNXM6",
        "MNXM738702",
        "MNXM7",
        "MNXM40333",
        "MNXM8",
        "MNXM9",
        "MNXM10",
        "MNXM11",
        "MNXM12",
        "MNXM727276",
        "MNXM13",
    }
)
CURRENCY_BIGG = frozenset(
    {"h", "h2o", "atp", "o2", "nadp", "nadph", "adp", "nad", "pi", "nadh", "ppi"}
    | {"coa", "co2"}
)


def _values(annotation: Any) -> list[str]:
    if isinstance(annotation, str):
        return [annotation]
    return list(annotation or [])


def is_currency(metabolite: Any) -> bool:
    mnx = _values(metabolite.annotation.get("metanetx.chemical"))
    if any(value in CURRENCY_MNX for value in mnx):
        return True
    base = metabolite.id
    if metabolite.compartment and base.endswith(f"_{metabolite.compartment}"):
        base = base[: -len(metabolite.compartment) - 1]
    return base in CURRENCY_BIGG


def connectivity(model: Any) -> dict[str, Any]:
    currency = {m.id for m in model.metabolites if is_currency(m)}
    graph = nx.Graph()
    links: set[tuple[str, str]] = set()
    for reaction in model.reactions:
        metabolites = reaction.metabolites
        if len(metabolites) < 2 or reaction.boundary:
            continue
        compartments = {m.compartment for m in metabolites}
        for a in compartments:
            for b in compartments:
                if a < b:
                    links.add((a, b))
        node = ("r", reaction.id)
        for met in metabolites:
            if met.id not in currency:
                graph.add_edge(node, ("m", met.id))
    compartment_of = {m.id: m.compartment for m in model.metabolites}
    components = [c for c in nx.connected_components(graph) if len(c) >= 2]
    sizes = [sum(1 for kind, _ in c if kind == "r") for c in components]
    largest = max(range(len(components)), key=sizes.__getitem__, default=None)
    total = sum(sizes)
    isolated: Counter[str] = Counter()
    for index, component in enumerate(components):
        if index == largest:
            continue
        comps = {compartment_of[mid] for kind, mid in component if kind == "m"}
        if len(comps) == 1:
            isolated[comps.pop()] += 1
    return {
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "currency_metabolites": len(currency),
        "components": len(components),
        "largest_component_reactions": sizes[largest] if largest is not None else 0,
        "largest_component_fraction": (
            sizes[largest] / total if largest is not None and total else 0.0
        ),
        "compartment_links": [list(pair) for pair in sorted(links)],
        "isolated_subnetworks": dict(sorted(isolated.items())),
        "dead_ends": len(dead_end_metabolites(model)),
    }


def main(out: str, models: list[str]) -> None:
    result: dict[str, Any] = {}
    for spec in models:
        label, _, path = spec.partition("=")
        if not path:
            raise SystemExit(f"expected label=path, got {spec!r}")
        result[label] = {"path": path, **connectivity(load_model(path))}
    Path(out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
