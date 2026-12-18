"""Trace v8 membrane-compartment copies (a, i, v) to the genes that placed them.

A copy is "driven" by the genes of its GPR whose resolved locations include
the target compartment (UniProt subcellular location resolved through
GO; see resolve-compartment-evidence). Reads only archived v8 artifacts.

Writes ``copies-traced.csv`` and ``genes-traced.csv`` next to this script.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
V8 = ROOT / "runs/v8-reference/artifacts"
PLAN = V8 / "generate-expansion-plan/attempt-0001/beta2-expansion-plan.jsonl"
RESOLUTION = (V8 / "resolve-compartment-evidence/attempt-0001/"
              "beta2-compartment-resolution-evidence.json")
BETA1 = V8 / "export-beta1/attempt-0001/thg-beta1-candidate.json"
REFERENCE = V8 / "export-reference/attempt-0001/thg-reference.json"
BLOCKED = ROOT / "runs/v8-rigs/compare/v8.json"
TARGETS = {"a": "cell membrane", "i": "inner mitochondria", "v": "vesicle"}
GENE = re.compile(r"ENSG\d+")


def load(path: Path):
    return json.loads(path.read_text())


def trace() -> tuple[list[dict], list[dict]]:
    plan = [json.loads(x) for x in PLAN.open() if x.strip()]
    resolution = load(RESOLUTION)
    beta1 = load(BETA1)
    ref = load(REFERENCE)
    checks = {c.get("name") or c["id"]: c for c in load(BLOCKED)["checks"]}
    blocked = set(checks["flux-consistency"]["details"]["blocked"])

    gene_locs = {g: v["locations"] for g, v in resolution["gene_locations"].items()}
    raw_by_gene: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for e in resolution["evidence"]:
        for t in e.get("target_compartment_ids", []):
            raw_by_gene[e["gene_id"]][t].add(e["raw_location"])
    b1_comp = {m["id"]: m["compartment"] for m in beta1["metabolites"]}
    b1_rx = {r["id"]: r for r in beta1["reactions"]}
    ref_ids = {r["id"] for r in ref["reactions"]}
    symbol = {g["id"]: g.get("name") or g["id"] for g in beta1["genes"]}
    symbol.update({g["id"]: g.get("name") or g["id"] for g in ref["genes"]})

    copies = []
    per_gene: dict[str, Counter] = defaultdict(Counter)
    per_gene_capable: dict[str, Counter] = defaultdict(Counter)
    for r in plan:
        t = r.get("target_compartment")
        if t not in TARGETS or r["action"] != "create":
            continue
        source = b1_rx[r["source_reaction"]]
        genes = GENE.findall(r["gpr"])
        drivers = [g for g in genes if TARGETS[t] in gene_locs.get(g, [])]
        rid = r["new_reaction_id"]
        capable = rid in ref_ids and rid not in blocked
        for g in drivers:
            per_gene[g][t] += 1
            if capable:
                per_gene_capable[g][t] += 1
        copies.append({
            "copy_id": rid,
            "target": t,
            "parent_id": r["source_reaction"],
            "parent_name": source.get("name", ""),
            "parent_compartments": "".join(sorted({b1_comp[m] for m in source["metabolites"]})),
            "parent_subsystem": source.get("subsystem", ""),
            "gpr": r["gpr"],
            "driver_genes": " ".join(drivers),
            "driver_symbols": " ".join(symbol.get(g, g) for g in drivers),
            "in_reference": rid in ref_ids,
            "flux_capable_reference": capable,
        })

    genes = []
    for g in sorted(per_gene):
        genes.append({
            "gene": g,
            "symbol": symbol.get(g, g),
            "compartments": "".join(sorted(per_gene[g])),
            "copies_a": per_gene[g]["a"],
            "copies_i": per_gene[g]["i"],
            "copies_v": per_gene[g]["v"],
            "flux_capable_copies": sum(per_gene_capable[g].values()),
            "resolved_locations": "; ".join(gene_locs.get(g, [])),
            "placing_uniprot_locations": " | ".join(
                f"{t}: " + "; ".join(sorted(raw_by_gene[g][t])) for t in sorted(per_gene[g])),
        })
    # Genes resolved to a/i/v that drive no copy (for coverage context).
    resolved_only = sorted(
        g for g, locs in gene_locs.items()
        if any(TARGETS[t] in locs for t in TARGETS) and g not in per_gene)
    return copies, genes, resolved_only, symbol


def main() -> None:
    copies, genes, resolved_only, _ = trace()
    for name, rows in (("copies-traced.csv", copies), ("genes-traced.csv", genes)):
        with (HERE / name).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(Counter(c["target"] for c in copies), len(genes), "driver genes;",
          len(resolved_only), "resolved but drive no copy")


if __name__ == "__main__":
    main()
