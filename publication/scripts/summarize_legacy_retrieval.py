"""Estimate the measured KEGG lookup subset and check a held-out batch."""

import argparse
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import mean


def participants(record):
    return record["substrates"], record["products"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("stage_table", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.loads(args.raw.read_text())
    groups = {
        identifier: key for key, ids in data["selected"].items() for identifier in ids
    }
    runs = {(r["batch"], r["cache"], r["path"]): r for r in data["runs"]}
    training = {key: [] for key in data["population"]}
    held_out = {}
    paired = []
    for batch in (0, 1):
        html = runs[batch, "cold", "html"]
        rest = runs[batch, "cold", "rest"]
        matched = {
            identifier
            for identifier, r in html["records"].items()
            if identifier in rest["records"]
            and participants(r) == participants(rest["records"][identifier])
        }
        paired.append(
            {
                "batch": batch,
                "requested": len(html["requested"]),
                "participant_sets_matched": len(matched),
                "ec_sets_matched": sum(
                    html["records"][identifier]["ec"]
                    == rest["records"][identifier]["ec"]
                    for identifier in matched
                ),
                "html_seconds": html["elapsed_seconds"],
                "rest_seconds": rest["elapsed_seconds"],
                "html_warm_seconds": runs[batch, "warm", "html"]["elapsed_seconds"],
                "rest_warm_seconds": runs[batch, "warm", "rest"]["elapsed_seconds"],
            }
        )
        for row in data["requests"]:
            if (
                row["batch"] != batch
                or row["path"] != "html"
                or row["cache"] != "cold"
                or row.get("status") != 200
                or "?rn:" not in row["url"]
            ):
                continue
            identifier = row["url"].rsplit(":", 1)[1]
            if identifier in matched:
                if batch == 0:
                    training[groups[identifier]].append(row["response_seconds"])
                else:
                    held_out[identifier] = row["response_seconds"]

    if any(not times for times in training.values()):
        raise ValueError("training batch lacks matched records in at least one stratum")
    rng = random.Random(20261130)
    estimate = {
        key: mean(times) * data["population"][key] for key, times in training.items()
    }
    bootstrap = sorted(
        sum(
            mean(rng.choices(times, k=len(times))) * data["population"][key]
            for key, times in training.items()
        )
        for _ in range(10_000)
    )
    modern = [
        row["rest_seconds"]
        for row in paired
        if row["participant_sets_matched"] == row["requested"]
    ]
    required_batches = math.ceil(sum(data["population"].values()) / 10)
    if not modern:
        raise ValueError("no complete participant-matched modern batches")
    with args.stage_table.open(newline="") as stream:
        stage_rows = list(csv.DictReader(stream))
    totals = Counter()
    for row in stage_rows:
        if row["status"] != "completed" or not row["runtime_seconds"]:
            continue
        stage = row["stage"]
        if stage.startswith(
            (
                "beta1",
                "collect-metabolite",
                "resolve-metabolite",
                "collect-reaction-evidence",
                "resolve-reaction-identities",
                "normalize-genes",
                "curate-gprs",
                "generate-curation",
                "apply-curation",
                "balance",
                "generate-balance",
                "apply-balance",
                "deduplicate",
                "validate-beta1",
                "export-beta1",
            )
        ):
            group = "beta1"
        elif stage in {"export-reference", "summarize-reference"}:
            group = "reference-report-and-export"
        elif "gapfill" in stage:
            group = "gapfill"
        else:
            group = "beta2"
        totals[group] += float(row["runtime_seconds"])
    args.output.write_text(
        json.dumps(
            {
                "paired_batches": paired,
                "legacy_successful_primary": {
                    "population": data["population"],
                    "training_by_stratum_seconds": training,
                    "seconds_by_stratum": estimate,
                    "total_seconds": sum(estimate.values()),
                    "bootstrap_95_percent_seconds": [bootstrap[250], bootstrap[9749]],
                    "held_out_count": len(held_out),
                    "held_out_predicted_seconds": sum(
                        mean(training[groups[identifier]]) for identifier in held_out
                    ),
                    "held_out_measured_seconds": sum(held_out.values()),
                },
                "modern_reaction_batch": {
                    "batches": required_batches,
                    "total_seconds": required_batches * mean(modern),
                    "observed_batch_range_scaled_seconds": [
                        required_batches * min(modern),
                        required_batches * max(modern),
                    ],
                },
                "standalone_archived_stage_sums_seconds": dict(totals),
                "standalone_archived_total_seconds": sum(totals.values()),
                "legacy_comparable_stage_total": None,
                "legacy_full_build_total": None,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
