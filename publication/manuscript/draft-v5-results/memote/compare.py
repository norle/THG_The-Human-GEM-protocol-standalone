"""Compare MEMOTE results test by test (v5 plan Task 7 Step 6).

Reads raw MEMOTE ``result.json`` files, checks each against the SHA-256 in
its ``scores.json``, and reports per model: outcome counts per
parameter (pytest's own summary can count one more skip; take that from the
run log), the scores, and
the metrics of the connectivity and duplication tests reported for the
draft v2 pair. Also lists every test whose outcome differs from the first
model's.

Usage, from the repo root:
    python compare.py OUT_JSON label=DIR [label=DIR ...]
"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

METRICS = {
    "blocked_reactions": "test_blocked_reactions",
    "dead_end_metabolites": "test_find_deadends",
    "orphan_metabolites": "test_find_orphans",
    "not_consumed_open_bounds": "test_find_metabolites_not_consumed_with_open_bounds",
    "not_produced_open_bounds": "test_find_metabolites_not_produced_with_open_bounds",
    "duplicate_metabolites": "test_find_duplicate_metabolites_in_compartments",
    "duplicate_reactions": "test_find_duplicate_reactions",
    "unconserved_metabolites": "test_unconserved_metabolites",
    "inconsistent_min_stoichiometry": "test_inconsistent_min_stoichiometry",
    "conservation_relations": "test_number_independent_conservation_relations",
}


def outcomes(test):
    result = test["result"]
    if isinstance(result, dict):
        return {f"[{key}]": value for key, value in result.items()}
    return {"": result}


def summarize(directory):
    directory = Path(directory)
    raw = directory / "result.json"
    scores = json.loads((directory / "scores.json").read_text())
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    assert digest == scores["raw_sha256"], directory
    tests = json.loads(raw.read_text())["tests"]
    flat = {
        name + suffix: value
        for name, test in tests.items()
        for suffix, value in outcomes(test).items()
    }
    metrics = {}
    for label, name in METRICS.items():
        if name in tests:
            metrics[label] = tests[name]["metric"]
    energy = tests["test_detect_energy_generating_cycles"]["result"]
    return {
        "result_sha256": digest,
        "tests": len(tests),
        "outcomes_per_parameter": dict(Counter(flat.values())),
        "energy_cycle_checks": dict(Counter(energy.values())),
        "total_score": scores["score"]["total_score"],
        "sections": {s["section"]: s["score"] for s in scores["score"]["sections"]},
        "metrics": metrics,
        "flat": flat,
    }


def main(out, *pairs):
    models = {}
    for pair in pairs:
        label, directory = pair.split("=", 1)
        models[label] = summarize(directory)
    first = next(iter(models))
    for label, model in models.items():
        if label != first:
            model["differs_from_" + first] = {
                test: [models[first]["flat"].get(test), value]
                for test, value in sorted(model["flat"].items())
                if models[first]["flat"].get(test) != value
            }
    for model in models.values():
        model.pop("flat")
    Path(out).write_text(json.dumps(models, indent=1) + "\n")
    for label, model in models.items():
        print(
            label,
            model["outcomes_per_parameter"],
            model["energy_cycle_checks"],
            round(model["total_score"], 4),
            model["metrics"],
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
