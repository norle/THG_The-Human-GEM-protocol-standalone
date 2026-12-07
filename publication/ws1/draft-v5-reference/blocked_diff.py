"""Blocked-reaction diff between the v4 and v5 references (Task 6 Step 5).

Lists reactions present in both exports whose blocked status differs, with
their parent Human-GEM reaction, whether direction curation changed that
parent, and the bounds in each model; plus the reactions only one model has.
Blocked calls use ``consistency.blocked_reactions`` with pinned Gurobi, as in
the transport-arms measurement.

Run from the repo root on rigs-server:
    python publication/ws1/draft-v5-reference/blocked_diff.py OUT_JSON
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path
from runpy import run_path


def _latest(run: str, stage: str, name: str) -> Path:
    return sorted(Path(run, "artifacts", stage).glob("attempt-*"))[-1] / name


def _parent(reaction_id: str) -> str:
    match = re.match(r"THG_mar(\d+)_", reaction_id)
    return f"MAR{match.group(1)}" if match else reaction_id


def main(out: str) -> None:
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis import consistency
    from thg_protocol.io.models import load_model

    m4 = load_model(
        _latest("runs/draft-v4-reference", "export-reference", "thg-reference.json")
    )
    m5 = load_model(
        _latest("runs/draft-v5-reference", "export-reference", "thg-reference.json")
    )
    b4 = set(consistency.blocked_reactions(m4))
    b5 = set(consistency.blocked_reactions(m5))
    curation = json.loads(
        _latest(
            "runs/draft-v5-reference", "curate-directions", "direction-curation.json"
        ).read_text()
    )
    curated = {a["reaction"] for a in curation["applied"]}
    ids4 = {r.id for r in m4.reactions}
    ids5 = {r.id for r in m5.reactions}
    result = {
        "newly_blocked": [],
        "newly_unblocked": [],
        "only_v4": sorted(ids4 - ids5),
        "only_v5": sorted(ids5 - ids4),
    }
    for rid in sorted(ids4 & ids5):
        if (rid in b5) == (rid in b4):
            continue
        r4, r5 = m4.reactions.get_by_id(rid), m5.reactions.get_by_id(rid)
        key = "newly_blocked" if rid in b5 else "newly_unblocked"
        result[key].append(
            {
                "id": rid,
                "parent": _parent(rid),
                "parent_curated": _parent(rid) in curated,
                "bounds_v4": list(r4.bounds),
                "bounds_v5": list(r5.bounds),
                "same_eq": r4.reaction == r5.reaction,
                "eq": r5.reaction,
            }
        )
    print(json.dumps({k: len(v) for k, v in result.items()}))
    print("parents", Counter(x["parent"] for x in result["newly_blocked"]))
    Path(out).write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
