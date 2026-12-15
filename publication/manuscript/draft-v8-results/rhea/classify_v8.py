"""Rhea transports of the v8 reference by outcome, membrane and mechanism.

Same classes as ``draft-v7-results/rhea/classify.py`` (flux-capable, or
blocked on a new chemical, a compartment copy, or native pools only), with
two v8 differences: flux status comes from the v8 full validation
(``runs/v8-rigs/compare/v8.json``, ``flux-consistency`` blocked list, 1e-4),
and created pools are those of both the Human Database and the Rhea transport
stages, because in v8 the Human Database creates many species first.

Usage, from the repository root:
    PYTHONPATH=src python publication/manuscript/draft-v8-results/rhea/classify_v8.py
"""

import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUN = ROOT / "runs/v8-reference/artifacts"
spec = importlib.util.spec_from_file_location(
    "classify_v7", ROOT / "publication/manuscript/draft-v7-results/rhea/classify.py"
)
classify_v7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(classify_v7)


def main() -> int:
    from thg_protocol.io.models import load_model

    model = load_model(RUN / "export-reference/attempt-0001/thg-reference.json")
    transports = json.loads(
        (RUN / "add-rhea-transports/attempt-0001/rhea-placement.json").read_text()
    )
    enzymes = json.loads(
        (
            RUN / "add-human-database/attempt-0001/human-database-placement.json"
        ).read_text()
    )
    created = {**enzymes["created_pools"], **transports["created_pools"]}
    report = json.loads((ROOT / "runs/v8-rigs/compare/v8.json").read_text())
    checks = {c.get("name") or c["id"]: c for c in report["checks"]}
    blocked = set(checks["flux-consistency"]["details"]["blocked"])
    hd = set(enzymes["added"])
    rows = []
    for reaction in model.reactions:
        if not reaction.id.startswith("THG_RHEA_") or reaction.id in hd:
            continue
        pools = sorted(m.id for m in reaction.metabolites if m.id in created)
        kinds = {created[m]["kind"] for m in pools}
        capable = reaction.id not in blocked
        if capable:
            reason = None
        elif "new" in kinds:
            reason = "new chemical"
        elif kinds:
            reason = "compartment copy"
        else:
            reason = "native pools"
        mech, _ = classify_v7.mechanism(reaction)
        rows.append(
            {
                "reaction": reaction.id,
                "membrane": "".join(
                    sorted({m.compartment for m in reaction.metabolites})
                ),
                "mechanism": mech,
                "flux_capable": capable,
                "reason": reason,
                "created_pools": pools,
                "created_by": sorted(
                    "human-database" if m in enzymes["created_pools"] else "transports"
                    for m in pools
                ),
            }
        )

    def table(key):
        counts = defaultdict(Counter)
        for row in rows:
            counts[row[key]][row["reason"] or "flux-capable"] += 1
        return {k: dict(v) for k, v in sorted(counts.items())}

    created_by_comp = defaultdict(Counter)
    for info in transports["created_pools"].values():
        created_by_comp[info["compartment"]][info["kind"]] += 1
    result = {
        "outcome": dict(Counter(row["reason"] or "flux-capable" for row in rows)),
        "flux_capable_native_only": sum(
            1 for row in rows if row["flux_capable"] and not row["created_pools"]
        ),
        "by_membrane": table("membrane"),
        "by_mechanism": table("mechanism"),
        "created_pools_by_compartment": {
            k: dict(v) for k, v in sorted(created_by_comp.items())
        },
        "transports": rows,
    }
    out = Path(__file__).with_name("classification.json")
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "outcome",
                    "flux_capable_native_only",
                    "by_mechanism",
                    "created_pools_by_compartment",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
