"""Quality table rows for v8 and its cell-specific models.

Uses ``row`` from ``draft-v7-results/quality/extend_table.py`` (same report
profile, same columns) and splits its ``rhea_transports`` group, which in v8
also holds the Human Database enzyme reactions, into ``human_database`` (the
``added`` list of the ``add-human-database`` stage) and ``rhea_transports``.

Usage, from the repo root:
    python publication/manuscript/draft-v8-results/quality/v8_rows.py
"""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location(
    "extend_table",
    ROOT / "publication/manuscript/draft-v7-results/quality/extend_table.py",
)
extend_table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extend_table)

STATE = ROOT / "runs/v8-rigs"
PLACEMENT = (
    ROOT / "runs/v8-reference/artifacts/add-human-database/attempt-0001/"
    "human-database-placement.json"
)
MODELS = {
    "v8": (
        STATE / "compare/v8.json",
        ROOT / "runs/v8-reference/artifacts/export-reference/attempt-0001/"
        "thg-reference.json",
    ),
    "v8-lung": (
        STATE / "compare-cell/lung.json",
        ROOT / "runs/v8-lung-preserved/artifacts/export-cell-specific/"
        "attempt-0001/cell-specific-model.json",
    ),
    "v8-endothelial": (
        STATE / "compare-cell-endothelial/endothelial.json",
        ROOT / "runs/v8-endothelial/artifacts/export-cell-specific/"
        "attempt-0001/cell-specific-model.json",
    ),
}


def main() -> int:
    hd_ids = set(json.loads(PLACEMENT.read_text())["added"])
    table = {}
    for label, (report, model) in MODELS.items():
        result = extend_table.row(report, model)
        checks = {
            c.get("name") or c["id"]: c
            for c in json.loads(report.read_text())["checks"]
        }
        blocked = set(checks["flux-consistency"]["details"]["blocked"])
        ids = [r["id"] for r in json.loads(model.read_text())["reactions"]]
        rhea = [i for i in ids if i.startswith("THG_RHEA_")]
        for key, group in (
            ("human_database", [i for i in rhea if i in hd_ids]),
            ("rhea_transports", [i for i in rhea if i not in hd_ids]),
        ):
            result[key] = {
                "total": len(group),
                "flux_capable": sum(i not in blocked for i in group),
            }
        table[label] = result
    out = Path(__file__).with_name("rows.json")
    out.write_text(json.dumps(table, indent=2) + "\n")
    print(json.dumps(table, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
