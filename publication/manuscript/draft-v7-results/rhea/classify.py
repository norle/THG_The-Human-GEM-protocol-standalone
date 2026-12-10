"""Rhea transports of the v7 reference by outcome, membrane, mechanism and reason.

Reads the flux status from ``summary.json`` (``rhea_summary.py``, FVA at
fraction 0, threshold 1e-4) and the created pools from the
``add-rhea-transports`` report. A blocked transport gets one reason:

- ``new chemical``: it touches a pool created as a new metabolite (a chemical
  the model did not have); nothing else in the model makes or uses it
- ``compartment copy``: it touches a pool created as a copy of a model species
  into a compartment where the model had no pool for it; no other reaction
  uses that pool
- ``native pools``: every pool existed before placement; the pool on the far
  side has no other route in or out under the reference's bounds

Mechanism comes from the equation: species (compartment-free metabolite name)
that change compartment, and the direction each one moves. One species is a
uniport, two or more moving the same way a symport, opposite ways an antiport.
Species that cross in both directions with the same count (an exchange of
identical molecules) are ignored.

Usage, from the repository root:
    PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea/classify.py \
        RUN_DIR SUMMARY_JSON OUT_JSON
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from thg_protocol.io.models import load_model

ION_CARRIERS = {"H+", "Na+", "K+", "Cl-", "chloride"}


def _latest(run: Path, stage: str, name: str) -> Path:
    return sorted((run / "artifacts" / stage).glob(f"attempt-*/{name}"))[-1]


def mechanism(reaction) -> tuple[str, list[str]]:
    moves: dict[str, Counter] = defaultdict(Counter)
    for met, coefficient in reaction.metabolites.items():
        moves[met.name][met.compartment] += coefficient
    crossing = {}
    for species, by_comp in moves.items():
        net = {c: v for c, v in by_comp.items() if abs(v) > 1e-9}
        if not net:
            continue
        source = sorted(c for c, v in net.items() if v < 0)
        target = sorted(c for c, v in net.items() if v > 0)
        crossing[species] = (tuple(source), tuple(target))
    if len(crossing) <= 1:
        return "uniport", sorted(crossing)
    directions = set(crossing.values())
    return ("symport" if len(directions) == 1 else "antiport"), sorted(crossing)


def main(run: str, summary: str, out: str) -> None:
    run_dir = Path(run)
    model = load_model(_latest(run_dir, "export-reference", "thg-reference.json"))
    placement = json.loads(
        _latest(run_dir, "add-rhea-transports", "rhea-placement.json").read_text()
    )
    created = placement["created_pools"]
    flux = json.loads(Path(summary).read_text())["v7"]["rhea_flux"]
    rows = []
    for entry in flux:
        reaction = model.reactions.get_by_id(entry["reaction"])
        kinds = {created[m]["kind"] for m in entry["created_pools"] if m in created}
        if entry["flux_capable"]:
            reason = None
        elif "new" in kinds:
            reason = "new chemical"
        elif kinds:
            reason = "compartment copy"
        else:
            reason = "native pools"
        mech, species = mechanism(reaction)
        cargo = [s for s in species if s not in ION_CARRIERS] or species
        rows.append(
            {
                "reaction": reaction.id,
                "rhea": entry["rhea"],
                "membrane": "".join(
                    sorted({m.compartment for m in reaction.metabolites})
                ),
                "mechanism": mech,
                "species": species,
                "cargo": cargo,
                "flux_capable": entry["flux_capable"],
                "reason": reason,
                "created_pools": entry["created_pools"],
                "genes": sorted(g.id for g in reaction.genes),
                "equation": reaction.build_reaction_string(use_metabolite_names=True),
            }
        )

    def table(key):
        counts = defaultdict(Counter)
        for row in rows:
            status = row["reason"] or "flux-capable"
            counts[row[key]][status] += 1
        return {k: dict(v) for k, v in sorted(counts.items())}

    groups = defaultdict(list)
    for row in rows:
        if not row["flux_capable"]:
            groups[(", ".join(row["cargo"]), row["reason"])].append(row["reaction"])
    largest = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
    created_by_comp = defaultdict(Counter)
    for info in created.values():
        created_by_comp[info["compartment"]][info["kind"]] += 1
    result = {
        "outcome": dict(Counter(row["reason"] or "flux-capable" for row in rows)),
        "by_membrane": table("membrane"),
        "by_mechanism": table("mechanism"),
        "largest_blocked_groups": [
            {"cargo": cargo, "reason": reason, "reactions": ids}
            for (cargo, reason), ids in largest[:10]
        ],
        "created_pools_by_compartment": {
            k: dict(v) for k, v in sorted(created_by_comp.items())
        },
        "transports": rows,
    }
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("outcome", "by_mechanism")}))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
