"""Flux status of every Human Database (Rhea enzyme) reaction in a reference.

Usage, from the repository root (Gurobi):
    PYTHONPATH=src python \\
        publication/manuscript/draft-v8-results/human_database_flux.py \\
        RUN_DIR OUT_JSON

Reads ``RUN_DIR``'s final reference (``export-reference``) and the
``add-human-database`` placement report. Every ``THG_RHEA_*`` reaction with SBO
``SBO:0000176`` is flux-capable or blocked by
``thg_protocol.analysis.consistency.blocked_reactions`` (cutoff 1e-4, model
bounds), and touches a pool created for Rhea placement (``RHEA_POOL``) or not.
The four classes are ``capable_native``, ``capable_created_pools``,
``blocked_created_pools`` and ``blocked_native``. Counts are also given per
compartment and per subsystem neighbourhood (the most common subsystem among
the non-Human-Database reactions sharing a non-currency metabolite).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from thg_protocol.analysis.consistency import blocked_reactions
from thg_protocol.gapfill.rhea import ENZYME_SBO, ENZYME_SUBSYSTEM, RHEA_POOL

ROOT = Path(__file__).resolve().parents[3]
CLASSES = (
    "capable_native",
    "capable_created_pools",
    "blocked_created_pools",
    "blocked_native",
)


def _is_currency():
    spec = importlib.util.spec_from_file_location(
        "measure_connectivity", ROOT / "publication/scripts/measure_connectivity.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module.is_currency


def _neighbourhood(reaction: Any, currency) -> str:
    subsystems: Counter[str] = Counter()
    for met in reaction.metabolites:
        if currency(met):
            continue
        for other in met.reactions:
            if other.id != reaction.id and other.subsystem != ENZYME_SUBSYSTEM:
                subsystems[other.subsystem or "(none)"] += 1
    return subsystems.most_common(1)[0][0] if subsystems else "(no neighbour)"


def classify(model: Any) -> dict[str, Any]:
    currency = _is_currency()
    created = {m.id for m in model.metabolites if RHEA_POOL in m.annotation}
    targets = [
        r
        for r in sorted(model.reactions, key=lambda r: r.id)
        if r.id.startswith("THG_RHEA_") and r.annotation.get("sbo") == ENZYME_SBO
    ]
    blocked = set(blocked_reactions(model))
    rows = []
    per_compartment: dict[str, Counter[str]] = defaultdict(Counter)
    per_neighbourhood: dict[str, Counter[str]] = defaultdict(Counter)
    for reaction in targets:
        pools = sorted(m.id for m in reaction.metabolites if m.id in created)
        state = "blocked" if reaction.id in blocked else "capable"
        kind = f"{state}_{'created_pools' if pools else 'native'}"
        compartment = "".join(sorted(reaction.compartments))
        neighbourhood = _neighbourhood(reaction, currency)
        per_compartment[compartment][kind] += 1
        per_neighbourhood[neighbourhood][kind] += 1
        rows.append(
            {
                "reaction": reaction.id,
                "rhea": reaction.annotation.get("rhea"),
                "class": kind,
                "compartment": compartment,
                "created_pools": pools,
                "neighbourhood": neighbourhood,
            }
        )
    counts = Counter(row["class"] for row in rows)
    return {
        "reactions_total": len(model.reactions),
        "human_database_reactions": len(rows),
        "counts": {key: counts.get(key, 0) for key in CLASSES},
        "per_compartment": {
            key: dict(sorted(value.items()))
            for key, value in sorted(per_compartment.items())
        },
        "per_neighbourhood": {
            key: dict(sorted(value.items()))
            for key, value in sorted(
                per_neighbourhood.items(), key=lambda item: -sum(item[1].values())
            )
        },
        "reactions": rows,
    }


def _latest(run: Path, stage: str) -> Path:
    attempts = sorted((run / "artifacts" / stage).glob("attempt-*"))
    if not attempts:
        raise SystemExit(f"{run}: no {stage} attempt")
    return attempts[-1]


def main(run: Path, out: Path) -> None:
    from thg_protocol.io.models import load_model

    reference = _latest(run, "export-reference") / "thg-reference.json"
    model = load_model(reference)
    model.solver = "gurobi"
    result = {"reference": str(reference), **classify(model)}
    placement = _latest(run, "add-human-database") / "human-database-placement.json"
    if placement.is_file():
        result["placement_counts"] = json.loads(placement.read_text())["counts"]
    out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
