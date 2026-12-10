"""Dead-end metabolites of the v6 and v7 references, split by cause.

v6 and v7 differ only in Rhea transports and the pools created for them, so
the difference between their dead ends is the Rhea effect on connectivity.

Usage, from the repository root:
    PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea/deadends.py \
        V6_MODEL.json V7_MODEL.json OUT.json

Keys of OUT.json:
    v6, v7       dead-end metabolites (``consistency.dead_end_metabolites``)
    resolved     v6 dead ends that are not dead ends in v7
    new_native   v7 dead ends that are not created pools and not dead in v6
    created      v7 dead ends that are pools created for Rhea placement
                 (``thg_rhea_pool`` in the metabolite annotation)
"""

import json
import sys
from pathlib import Path

from thg_protocol.analysis.consistency import dead_end_metabolites
from thg_protocol.gapfill.rhea import RHEA_POOL
from thg_protocol.io.models import load_model


def main(v6_model: str, v7_model: str, out: str) -> None:
    v6 = load_model(Path(v6_model))
    v7 = load_model(Path(v7_model))
    dead6 = set(dead_end_metabolites(v6))
    dead7 = set(dead_end_metabolites(v7))
    created = {m.id for m in v7.metabolites if RHEA_POOL in m.annotation}
    result = {
        "v6_model": v6_model,
        "v7_model": v7_model,
        "counts": {
            "v6": len(dead6),
            "v7": len(dead7),
            "resolved": len(dead6 - dead7),
            "new_native": len(dead7 - dead6 - created),
            "created": len(dead7 & created),
            "created_pools_total": len(created),
        },
        "v6": sorted(dead6),
        "v7": sorted(dead7),
        "resolved": sorted(dead6 - dead7),
        "new_native": sorted(dead7 - dead6 - created),
        "created": sorted(dead7 & created),
    }
    Path(out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["counts"]))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
