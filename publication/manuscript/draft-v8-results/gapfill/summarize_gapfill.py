"""Summarize the gap-filling stages of a THG build (v8 and the release).

Reads ``generate-gapfill-plan/gapfill-report.json`` and
``select-gapfill-connectors/ptr-connectors.jsonl`` of each run and writes
``summary.json`` next to this script.

Terms:
- targets: blocked reactions in components the MILP tries to connect;
- sink_only: targets that temporary sinks unblock without any PTR (the
  credit the 2025 scripts counted as covered; the update excludes them);
- MILP-selected PTRs = kept + dropped as inactive in the recheck without
  sinks + rejected by the all-compartment energy gate.

Usage, from the repo root:
    python publication/manuscript/draft-v8-results/gapfill/summarize_gapfill.py
"""

import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUNS = {"v8": "runs/v8-reference", "release": "runs/release-reference"}


def summarize(run: Path) -> dict:
    art = run / "artifacts"
    report = json.loads(
        (art / "generate-gapfill-plan/attempt-0001/gapfill-report.json").read_text()
    )
    solver = report["solver"]
    coverage = collections.Counter(report["candidate_coverage"].values())
    connectors = [
        json.loads(line)
        for line in (
            art / "select-gapfill-connectors/attempt-0001/ptr-connectors.jsonl"
        )
        .read_text()
        .splitlines()
        if line.strip()
    ]
    milp_selected = (
        coverage["selected"]
        + coverage["selected-inactive"]
        + coverage["rejected-energy-cycle"]
    )
    return {
        "method": report["method"],
        "status": report["status"],
        "stop_reason": report["stop_reason"],
        "targets": solver["targets"],
        "coverable_targets": solver["coverable_targets"],
        "sink_only": solver["sink_only"],
        "candidates_in_milp": solver["candidates"],
        "candidate_coverage": dict(sorted(coverage.items())),
        "connectors_proposed": len(connectors),
        "connectors_kept": coverage["connector"],
        "connectors_inactive": coverage["connector-inactive"],
        "milp_selected": milp_selected,
        "kept_after_recheck": coverage["selected"],
        "dropped_inactive": coverage["selected-inactive"],
        "rejected_energy": coverage["rejected-energy-cycle"],
        "rejected_energy_reactions": sorted(solver["energy_cycle_gate"]["rejected"]),
        "final_ptrs": len(report["selected_reactions"]),
        "milp_status": solver["milp_status"],
        "mip_gap": solver["mip_gap"],
        "before_metrics": report["before_metrics"],
        "after_metrics": report["after_metrics"],
    }


def main() -> int:
    out = {label: summarize(ROOT / path) for label, path in RUNS.items()}
    path = Path(__file__).with_name("summary.json")
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
