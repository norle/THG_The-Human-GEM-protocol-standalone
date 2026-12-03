"""Archive per-sample GIMME counts and removed reactions from the lung-informed run.

The activity matrix (reactions x samples, 0/1) and the reference model are too
large to keep with the manuscript results. This script checks both against the
checksums recorded in the run summary and saves only what Figure 4 draws: the
per-sample counts and the subsystem of each removed reaction. A THG copy takes
the subsystem of the Human-GEM reaction it was copied from.

Usage:
    python publication/scripts/summarize_lung_activity.py \
        runs/draft-v2-lung-preserved-export/gimme-activity-matrix.csv \
        path/to/thg-reference.json
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd

RESULTS = (
    Path(__file__).resolve().parents[1] / "manuscript/draft-v2-results/lung-preserved"
)


def checked(path, expected, label):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError(f"{label} checksum {digest} does not match the run summary")
    return digest


def origin(reaction_id):
    if reaction_id.startswith("GAPFILL_"):
        return "transfer", None
    copy = re.match(r"THG_(mar\d+)_", reaction_id)
    if copy:
        return "copy", copy.group(1).upper()
    return "inherited", reaction_id


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("matrix", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument(
        "--results",
        type=Path,
        default=RESULTS,
        help="directory holding lung-result.json and model-diff.json",
    )
    args = parser.parse_args()
    results = args.results
    result = json.loads((results / "lung-result.json").read_text())

    digest = checked(
        args.matrix,
        result["artifacts"]["gimme-activity-matrix"]["sha256"],
        "activity matrix",
    )
    active = pd.read_csv(args.matrix, index_col=0) > 0
    per_sample = active.sum(axis=0)
    summary = {
        "source": "gimme-activity-matrix.csv",
        "source_sha256": digest,
        "reactions": int(active.shape[0]),
        "samples": int(active.shape[1]),
        "active_in_every_sample": int(active.all(axis=1).sum()),
        "active_in_any_sample": int(active.any(axis=1).sum()),
        "active_in_at_least_half": int((active.mean(axis=1) >= 0.5).sum()),
        "per_sample_active": {sample: int(n) for sample, n in per_sample.items()},
    }
    out = results / "per-sample-activity.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"wrote {out}")

    reference_digest = checked(
        args.reference, result["source_model_checksum"], "reference model"
    )
    reactions = {
        r["id"]: r for r in json.loads(args.reference.read_text())["reactions"]
    }
    diff = json.loads((results / "model-diff.json").read_text())
    removed = sorted(
        change["id"]
        for changes in diff["categories"].values()
        for change in changes
        if change["collection"] == "reactions" and change["change"] == "removed"
    )
    records = []
    for reaction_id in removed:
        kind, parent = origin(reaction_id)
        source = reactions.get(parent) if parent else None
        subsystem = (source or reactions[reaction_id]).get("subsystem") or "unassigned"
        records.append({"id": reaction_id, "origin": kind, "subsystem": subsystem})
    out = results / "removed-reactions.json"
    out.write_text(
        json.dumps(
            {
                "reference": args.reference.name,
                "reference_sha256": reference_digest,
                "subsystem_of_copies": "parent Human-GEM reaction",
                "origin_counts": dict(Counter(r["origin"] for r in records)),
                "subsystem_counts": dict(
                    Counter(r["subsystem"] for r in records).most_common()
                ),
                "reactions": records,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
