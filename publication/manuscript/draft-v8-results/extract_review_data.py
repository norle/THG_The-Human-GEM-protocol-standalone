"""Extract figure data and Supplementary Data S11 and S12 from archived runs."""

import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODELS = {
    "human1_2022": "Human1 2022-06-21",
    "thg2023": "THG-2023",
    "humangem211": "Patched Human-GEM 2.1.1",
    "recon3d": "Recon3D (BiGG)",
    "legacy2025": "2025 follow-up before gap filling",
    "legacy2025ptr": "2025 follow-up after gap filling",
    "release": "Updated THG without Human Database",
    "v8": "Updated THG",
}


RUN = ROOT / "runs/v8-reference/artifacts"
STATE = ROOT / "runs/v8-rigs"
COMPARTMENTS = {
    "a": "Cell membrane",
    "c": "Cytosol",
    "e": "Extracellular",
    "g": "Golgi",
    "i": "Inner mitochondria",
    "l": "Lysosome",
    "m": "Mitochondria",
    "n": "Nucleus",
    "r": "Endoplasmic reticulum",
    "v": "Vesicle",
    "x": "Peroxisome",
}


def gap_filling(energy):
    """Match the experiment to the post-Rhea model and both independent gates."""
    arms = json.loads((STATE / "analyses/ptr-ceiling.json").read_text())
    rhea = RUN / "add-rhea-transports/attempt-0001"
    digest = hashlib.sha256((rhea / "rhea-augmented.json").read_bytes()).hexdigest()
    assert {arm["source_sha256"] for arm in arms.values()} == {digest}
    gate = json.loads((rhea / "rhea-placement.json").read_text())["energy_gate"]
    assert set(gate["final"]["tested"]) == set(energy["tested"])
    assert not gate["final"]["cycles"] and not energy["cycles"]
    assert "MNXM21@c" in energy["tested"]
    assert arms["all"]["energy_cycles"]["positive"] == ["MAM01261c"]
    # The all-candidate analysis called the cytosol-only energy assay.
    with (HERE.parent / "supplementary-data-s12.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "Condition",
                "Putative transports added",
                "Compartment",
                "Reaction copies",
                "Flux-capable copies",
                "Blocked copies",
                "Flux-capable (%)",
                "Model energy assay scope",
                "Cytosolic cycle detected",
            ]
        )
        for key, name in [
            ("source", "None"),
            ("selected", "Selective"),
            ("all", "All candidates"),
        ]:
            arm = arms[key]
            by_comp = {
                COMPARTMENTS[k[5:]]: (v["total"], v["flux_capable"])
                for k, v in arm["by_kind"].items()
                if k.startswith("copy:")
            }
            totals = tuple(map(sum, zip(*by_comp.values(), strict=True)))
            assert len(by_comp) == 11 and totals[0] == 4314
            scope = "Cytosol only" if key == "all" else "All compartments"
            cycle = "Acetyl-CoA" if key == "all" else "None"
            for compartment, (total, active) in {"All": totals, **by_comp}.items():
                writer.writerow(
                    [
                        name,
                        arm["ptrs_added"],
                        compartment,
                        total,
                        active,
                        total - active,
                        f"{100 * active / total:.1f}",
                        scope,
                        cycle,
                    ]
                )


def activity(run):
    """Distinguish the active union from the exported model and omit sample IDs."""
    folder = ROOT / f"runs/v8-{run}/artifacts/export-cell-specific/attempt-0001"
    matrix = folder / "gimme-activity-matrix.csv"
    active = set()
    core = 0
    with matrix.open() as stream:
        rows = csv.reader(stream)
        samples = next(rows)[1:]
        counts = [0] * len(samples)
        for rid, *values in rows:
            assert set(values) <= {"0", "1"}
            if "1" in values:
                active.add(rid)
            core += "0" not in values
            counts = [c + (v == "1") for c, v in zip(counts, values, strict=True)]
    model = json.loads((folder / "cell-specific-model.json").read_text())
    kept = {r["id"] for r in model["reactions"]}
    assert (
        len(samples) == 604
        and active <= kept
        and kept - active <= {"MAR06914", "MAR06916"}
    )
    if run == "endothelial":
        pathway = json.loads((STATE / "endothelial/pathway-report.json").read_text())
        module = set(pathway["configs"][0]["reactions"])
        report = json.loads((STATE / "endothelial/validation-report.json").read_text())
        assert len(module) == 307 and module <= kept
        assert pathway["preserve"] and module == set(pathway["preserved"])
        assert module.isdisjoint(report["after"]["blocked_reactions"])
    return {
        "matrix_sha256": hashlib.sha256(matrix.read_bytes()).hexdigest(),
        "core": core,
        "union": len(active),
        "retained": len(kept),
        "preserved_outside_union": sorted(kept - active),
        "active_counts": sorted(counts),
    }


def panel_data():
    corrections = json.loads(
        (RUN / "curate-directions/attempt-0001/direction-curation.json").read_text()
    )
    rules = {}
    for entry in corrections["applied"]:
        (rule,) = entry["sources"]
        row = rules.setdefault(rule, {"restricted": 0, "reoriented": 0})
        row["reoriented" if entry["reoriented"] else "restricted"] += 1
    comparisons = json.loads(
        (ROOT / "runs/comparison-rigs/energy/summary.json").read_text()
    )
    data = {
        "directions": rules,
        "energy": {
            item["label"]: [len(item["cycles"]), item["assays"]] for item in comparisons
        },
        "lung": activity("lung-preserved"),
        "endothelial": activity("endothelial"),
    }
    (HERE / "figure-data.json").write_text(json.dumps(data, indent=2) + "\n")


def main():
    source = "runs/v8-rigs/energy-all/v8.json"
    energy = json.loads((ROOT / source).read_text())
    assert len(energy["tested"]) == len(energy["assays"]) == 99
    pools = {
        "source": source,
        **{k: energy[k] for k in ("tested", "cycles", "tolerance")},
    }
    (HERE / "quality/energy-pools.json").write_text(json.dumps(pools, indent=2) + "\n")

    gap_filling(energy)
    panel_data()
    connectivity, agreement = {}, {}
    for folder in ("comparison-rigs", "v8-rigs"):
        base = ROOT / "runs" / folder
        connectivity.update(json.loads((base / "connectivity.json").read_text()))
        summary = json.loads((base / "hpa/summary.json").read_text())
        for key, model in summary["models"].items():
            counts = model["all_compartments"]
            assert key not in agreement or agreement[key] == counts
            agreement[key] = counts

    assert MODELS.keys() - agreement.keys() == {
        "recon3d",
        "legacy2025",
        "legacy2025ptr",
    }
    with (HERE.parent / "supplementary-data-s11.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "Model",
                "Connected components",
                "Largest component share (%)",
                "Linked compartment pairs",
                "Single-compartment subnetworks",
                "Dead-end metabolites",
                "Genes compared with HPA",
                "Exact matches",
                "Genes with any overlap",
                "Any overlap (%)",
            ]
        )
        for key, label in MODELS.items():
            graph = connectivity[key]
            hpa = agreement.get(key)
            overlap = (
                [
                    hpa["genes"],
                    hpa["exact_match"],
                    hpa["any_overlap"],
                    f"{100 * hpa['any_overlap'] / hpa['genes']:.1f}",
                ]
                if hpa
                else ["NA"] * 4
            )
            writer.writerow(
                [
                    label,
                    graph["components"],
                    f"{100 * graph['largest_component_fraction']:.1f}",
                    len(graph["compartment_links"]),
                    sum(graph["isolated_subnetworks"].values()),
                    graph["dead_ends"],
                    *overlap,
                ]
            )


if __name__ == "__main__":
    main()
