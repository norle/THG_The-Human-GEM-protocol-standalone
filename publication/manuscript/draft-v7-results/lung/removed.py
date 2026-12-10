"""Reactions the v7 lung model lacks, by origin and subsystem, with Rhea details.

Origin: ``rhea`` (``THG_RHEA_*``), ``ptr`` (``GAPFILL_*``), ``copy``
(``THG_mar*``), otherwise ``human-gem``. For each removed Rhea transport: genes
(with symbols), membrane, equation and the genes' lung CPM median over the 604
samples. Gene symbols come from configs/rhea-transports-v4.json.

Usage, from the repo root:
    python removed.py REFERENCE LUNG_MODEL EXPRESSION_CSV V5_REMOVED_JSON OUT_JSON
"""

import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path


def origin(reaction_id):
    if reaction_id.startswith("THG_RHEA_"):
        return "rhea"
    if reaction_id.startswith("GAPFILL_"):
        return "ptr"
    if reaction_id.startswith("THG_"):
        return "copy"
    return "human-gem"


def main(reference, lung, expression, v5_removed, out):
    ref = json.loads(Path(reference).read_text())
    kept = {r["id"] for r in json.loads(Path(lung).read_text())["reactions"]}
    reactions = {r["id"]: r for r in ref["reactions"]}
    removed = sorted(set(reactions) - kept)
    rhea = [r for r in removed if origin(r) == "rhea"]
    wanted = {
        g
        for r in rhea
        for g in reactions[r].get("gene_reaction_rule", "").replace("(", " ").split()
        if g.startswith("ENSG")
    }
    values = defaultdict(list)
    with open(expression, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["gene_id"] in wanted:
                values[row["gene_id"]].append(float(row["value"]))
    names = {
        m["id"]: f"{m.get('name')}[{m['compartment']}]" for m in ref["metabolites"]
    }
    catalogue = json.loads(
        (
            Path(__file__).resolve().parents[4] / "configs/rhea-transports-v4.json"
        ).read_text()
    )
    symbols = {
        g: r["symbol"]
        for r in catalogue["records"]
        for g in r["genes"]
        if "symbol" in r
    }

    def equation(r):
        mets = r["metabolites"]
        left = " + ".join(f"{-v:g} {names[m]}" for m, v in mets.items() if v < 0)
        right = " + ".join(f"{v:g} {names[m]}" for m, v in mets.items() if v > 0)
        arrow = "<=>" if r.get("lower_bound", 0) < 0 else "-->"
        return f"{left} {arrow} {right}"

    v5 = json.loads(Path(v5_removed).read_text())
    result = {
        "reference": reference,
        "lung_model": lung,
        "removed": len(removed),
        "by_origin": dict(Counter(origin(r) for r in removed)),
        "by_subsystem": dict(
            Counter(reactions[r].get("subsystem") or "" for r in removed).most_common()
        ),
        "rhea": [
            {
                "reaction": r,
                "membrane": r.rsplit("_", 1)[1],
                "genes": [
                    {
                        "gene": g,
                        "symbol": symbols.get(g),
                        "lung_cpm_median": round(statistics.median(values[g]), 3)
                        if values[g]
                        else None,
                    }
                    for g in sorted(
                        x
                        for x in reactions[r]["gene_reaction_rule"].split()
                        if x.startswith("ENSG")
                    )
                ],
                "equation": equation(reactions[r]),
            }
            for r in rhea
        ],
        "removed_ids": removed,
        "v5_inherited_counts": v5.get("origin_counts"),
    }
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(result["removed"], result["by_origin"])


if __name__ == "__main__":
    main(*sys.argv[1:6])
