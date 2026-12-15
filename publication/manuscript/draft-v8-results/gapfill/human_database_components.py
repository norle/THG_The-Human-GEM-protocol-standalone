"""How Human Database reactions sit in the v8 connectivity graph.

Builds the same graph as ``publication/scripts/measure_connectivity.py``
(boundary reactions and currency metabolites removed, components with at
least 2 nodes) and counts the components outside the largest by whether they
hold Human Database reactions (the ``added`` list of ``add-human-database``).

Usage, from the repo root, in the thg_standalone env:
    python publication/manuscript/draft-v8-results/gapfill/human_database_components.py
"""

import collections
import json
import sys
from pathlib import Path

import cobra
import networkx as nx

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "publication/scripts"))
from measure_connectivity import is_currency  # noqa: E402

REF = (
    ROOT
    / "runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json"
)
PLACEMENT = ROOT / (
    "runs/v8-reference/artifacts/add-human-database/attempt-0001/"
    "human-database-placement.json"
)


def main() -> int:
    hd = set(json.loads(PLACEMENT.read_text())["added"])
    model = cobra.io.load_json_model(REF)
    currency = {m.id for m in model.metabolites if is_currency(m)}
    graph = nx.Graph()
    for reaction in model.reactions:
        if len(reaction.metabolites) < 2 or reaction.boundary:
            continue
        for met in reaction.metabolites:
            if met.id not in currency:
                graph.add_edge(("r", reaction.id), ("m", met.id))
    components = [c for c in nx.connected_components(graph) if len(c) >= 2]
    components.sort(key=lambda c: -sum(kind == "r" for kind, _ in c))
    kinds: collections.Counter[str] = collections.Counter()
    sizes: collections.Counter[str] = collections.Counter()
    for component in components[1:]:
        reactions = [i for kind, i in component if kind == "r"]
        n_hd = sum(i in hd for i in reactions)
        if n_hd == len(reactions):
            kinds["only_human_database"] += 1
            sizes[str(len(reactions)) if len(reactions) < 3 else "3+"] += 1
        elif n_hd:
            kinds["mixed"] += 1
        else:
            kinds["no_human_database"] += 1
    out = {
        "components": len(components),
        "outside_largest": dict(kinds),
        "human_database_only_by_reactions": dict(sorted(sizes.items())),
        "human_database_in_largest": sum(
            i in hd for kind, i in components[0] if kind == "r"
        ),
        "largest_component_reactions": sum(kind == "r" for kind, _ in components[0]),
    }
    path = Path(__file__).with_name("human-database-components.json")
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
