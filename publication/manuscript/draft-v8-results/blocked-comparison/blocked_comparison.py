"""Blocked reactions across the Table 1 models, overall and per compartment.

Blocked is the Table 1 call: ``thg_protocol.analysis.consistency.blocked_reactions``
(COBRApy ``find_blocked_reactions``, zero cutoff 1e-4, FVA at
``fraction_of_optimum=0``) under the pinned Gurobi settings of
``publication/ws1/run_build.py`` (tolerance 1e-7, one process, two threads),
as run by ``draft-v4-results/quality/compare_versions.py``.

Two conditions per model:

``default``
    the model's own bounds as stored in the file (Table 1);
``open``
    every boundary reaction (exchange, demand, sink; ``model.boundary``) opened
    to [-1000, 1000] with MEMOTE's ``helpers.open_boundaries``; internal
    bounds unchanged.

Usage, from the repo root (``PYTHONPATH=src``):

    python .../blocked_comparison.py run LABEL CONDITION OUT_DIR
    python .../blocked_comparison.py summarize OUT_DIR

``run`` writes ``OUT_DIR/LABEL.CONDITION.json`` (blocked IDs and the
compartment key of every reaction); ``summarize`` writes
``blocked-comparison.json`` and ``blocked-comparison.csv`` next to this file
(``OUT_DIR`` may hold the gzipped run files, as ``raw/`` does).
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]

# Table 1 order. The earlier THG build with uncurated directions is v4
# (17,184 reactions; draft-v4-results/quality/version-comparison.json).
MODELS = {
    "THG-2023": "models/THG-2023-02-25.xml",
    "Human1 2022-06-21": "models/Human-GEM_2022-06-21.xml",
    "Patched Human-GEM 2.1.1": "runs/human211-patched/Human_211_patched.xml",
    "Recon3D (BiGG)": "publication/comparison-models/source/Recon3D.json",
    "Earlier THG build, uncurated directions": (
        "runs/draft-v4-reference/artifacts/export-reference/attempt-0001/"
        "thg-reference.json"
    ),
    "THG reference (updated)": (
        "runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json"
    ),
    "Lung (THG)": (
        "runs/v8-lung-preserved/artifacts/export-cell-specific/attempt-0001/"
        "cell-specific-model.json"
    ),
    "Lung + endothelial module (THG)": (
        "runs/v8-endothelial/artifacts/export-cell-specific/attempt-0001/"
        "cell-specific-model.json"
    ),
}
SLUG = {
    "THG-2023": "thg2023",
    "Human1 2022-06-21": "human1",
    "Patched Human-GEM 2.1.1": "hg211",
    "Recon3D (BiGG)": "recon3d",
    "Earlier THG build, uncurated directions": "v4",
    "THG reference (updated)": "v8",
    "Lung (THG)": "lung",
    "Lung + endothelial module (THG)": "endothelial",
}
TABLE1 = {
    "THG-2023": 5022,
    "Human1 2022-06-21": None,
    "Patched Human-GEM 2.1.1": 1257,
    "Recon3D (BiGG)": None,
    "Earlier THG build, uncurated directions": 4379,
    "THG reference (updated)": 6238,
    "Lung (THG)": 6578,
    "Lung + endothelial module (THG)": 6571,
}
CONDITIONS = ("default", "open")
# Human-GEM letters and BiGG suffixes share these IDs; Recon3D's "inner
# mitochondrial compartment" (i) is Human-GEM's "Inner mitochondria".
NAMES = {
    "c": "Cytosol",
    "e": "Extracellular",
    "m": "Mitochondria",
    "i": "Inner mitochondria",
    "r": "Endoplasmic reticulum",
    "x": "Peroxisome",
    "l": "Lysosome",
    "g": "Golgi",
    "n": "Nucleus",
    "a": "Cell membrane",
    "v": "Vesicle",
    "gl": "Glycocalyx",
}
TRANSPORT = "Transport (multi-compartment)"
BOUNDARY = "Boundary (exchange/demand/sink)"
CLASSES = [*NAMES.values(), TRANSPORT, BOUNDARY]


def run(label: str, condition: str, out_dir: Path) -> None:
    sys.path.insert(0, str(ROOT / "src"))
    run_path(str(ROOT / "publication/ws1/run_build.py"))["pin_solver"]()
    from memote.support.helpers import open_boundaries

    from thg_protocol.analysis.consistency import blocked_reactions
    from thg_protocol.validation import load_model, reaction_compartment

    path = ROOT / MODELS[label]
    start = time.time()
    model = load_model(path)
    boundary = {r.id for r in model.boundary}
    uptake_open = sum(r.lower_bound < 0 for r in model.boundary)
    with model:
        if condition == "open":
            open_boundaries(model)
        optimum = model.slim_optimize()
        blocked = blocked_reactions(model)
    result = {
        "label": label,
        "condition": condition,
        "path": MODELS[label],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "reactions": len(model.reactions),
        "boundary_reactions": len(boundary),
        "boundary_open_for_uptake_by_default": uptake_open,
        "objective": [r.id for r in model.reactions if r.objective_coefficient],
        "objective_value": None if optimum != optimum else optimum,
        "seconds": round(time.time() - start, 1),
        "blocked": sorted(blocked),
        "compartment_key": {
            r.id: ("boundary" if r.id in boundary else reaction_compartment(r))
            for r in model.reactions
        },
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{SLUG[label]}.{condition}.json"
    out.write_text(json.dumps(result) + "\n")
    print(f"{label} {condition}: {len(blocked)} blocked, {result['seconds']} s")


def compartment_class(key: str) -> str:
    if key == "boundary":
        return BOUNDARY
    if "+" in key:
        return TRANSPORT
    return NAMES.get(key, key)


def _load(out_dir: Path, label: str, condition: str) -> dict:
    """Read ``SLUG.CONDITION.json`` or its gzipped copy (as archived in raw/)."""
    path = out_dir / f"{SLUG[label]}.{condition}.json"
    if not path.exists():
        return json.loads(gzip.decompress(path.with_suffix(".json.gz").read_bytes()))
    return json.loads(path.read_text())


def summarize(out_dir: Path) -> None:
    models = {}
    rows = []
    for label in MODELS:
        entry = {"path": MODELS[label], "table1_blocked": TABLE1[label]}
        for condition in CONDITIONS:
            raw = _load(out_dir, label, condition)
            blocked = set(raw["blocked"])
            keys = raw["compartment_key"]
            total = Counter(compartment_class(k) for k in keys.values())
            hit = Counter(compartment_class(keys[r]) for r in blocked)
            pairs_total = Counter(k for k in keys.values() if "+" in k)
            pairs_hit = Counter(keys[r] for r in blocked if "+" in keys[r])
            per = {
                name: {
                    "reactions": total[name],
                    "blocked": hit[name],
                    "percent_blocked": round(100 * hit[name] / total[name], 2),
                }
                for name in CLASSES
                if total[name]
            }
            entry.setdefault("sha256", raw["sha256"])
            entry.setdefault("reactions", raw["reactions"])
            entry.setdefault("boundary_reactions", raw["boundary_reactions"])
            entry.setdefault(
                "boundary_open_for_uptake_by_default",
                raw["boundary_open_for_uptake_by_default"],
            )
            entry.setdefault("objective", raw["objective"])
            entry[condition] = {
                "blocked": len(blocked),
                "percent_blocked": round(100 * len(blocked) / raw["reactions"], 2),
                "objective_value": raw["objective_value"],
                "by_compartment": per,
                "transport_pairs": {
                    k: {"reactions": n, "blocked": pairs_hit[k]}
                    for k, n in sorted(pairs_total.items())
                },
            }
            for name, values in per.items():
                rows.append(
                    {
                        "model": label,
                        "condition": condition,
                        "compartment": name,
                        **values,
                    }
                )
            rows.append(
                {
                    "model": label,
                    "condition": condition,
                    "compartment": "All reactions",
                    "reactions": raw["reactions"],
                    "blocked": len(blocked),
                    "percent_blocked": entry[condition]["percent_blocked"],
                }
            )
        default = set(_load(out_dir, label, "default")["blocked"])
        opened = set(_load(out_dir, label, "open")["blocked"])
        entry["unblocked_by_opening"] = len(default - opened)
        entry["blocked_only_when_open"] = len(opened - default)
        entry["matches_table1"] = (
            None
            if TABLE1[label] is None
            else entry["default"]["blocked"] == TABLE1[label]
        )
        models[label] = entry
    result = {
        "method": {
            "blocked_call": (
                "thg_protocol.analysis.consistency.blocked_reactions = "
                "cobra.flux_analysis.find_blocked_reactions(zero_cutoff=1e-4); "
                "FVA fraction_of_optimum=0"
            ),
            "solver": "Gurobi via optlang; pin_solver(): tolerance 1e-7, "
            "FeasibilityTol/OptimalityTol 1e-7, 1 process, 2 threads",
            "conditions": {
                "default": "bounds as stored in the model file (Table 1)",
                "open": "all model.boundary reactions set to [-1000, 1000] "
                "(memote.support.helpers.open_boundaries)",
            },
            "compartment_classes": (
                "boundary reactions (model.boundary) form their own class; a "
                "non-boundary reaction whose metabolites are all in one "
                "compartment is assigned to it; a reaction spanning two or more "
                "compartments is 'Transport (multi-compartment)' (per-pair "
                "counts in transport_pairs)"
            ),
            "compartment_names": NAMES,
        },
        "models": models,
    }
    (HERE / "blocked-comparison.json").write_text(json.dumps(result, indent=1) + "\n")
    with (HERE / "blocked-comparison.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            [
                "model",
                "condition",
                "compartment",
                "reactions",
                "blocked",
                "percent_blocked",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    for label, entry in models.items():
        print(
            f"{label:42s} default {entry['default']['blocked']:5d} "
            f"open {entry['open']['blocked']:5d} table1 {entry['table1_blocked']} "
            f"match {entry['matches_table1']}"
        )


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3], Path(sys.argv[4]))
    elif sys.argv[1] == "summarize":
        summarize(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
