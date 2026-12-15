"""Every v8 number in draft v6, with the file it comes from.

Writes ``draft-v6-numbers.json``: one entry per draft placeholder key
(``⟦v8:<key>⟧``) with ``value`` (as printed in the draft) and ``source``
(path and field). Reads only files in ``runs/`` and ``draft-v8-results/``.

Usage, from the repo root:
    python publication/manuscript/draft-v8-results/draft_v6_numbers.py
"""

import csv
import hashlib
import json
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
STATE = ROOT / "runs/v8-rigs"
REF_DIR = ROOT / "runs/v8-reference/artifacts/export-reference/attempt-0001"
REF = REF_DIR / "thg-reference.json"
PLACEMENT = ROOT / (
    "runs/v8-reference/artifacts/add-human-database/attempt-0001/"
    "human-database-placement.json"
)
ENDO_MODEL = ROOT / (
    "runs/v8-endothelial/artifacts/export-cell-specific/attempt-0001/"
    "cell-specific-model.json"
)
NAMES = {"x": "peroxisomes", "v": "vesicles"}


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def load(path: Path):
    return json.loads(path.read_text())


def fmt(n: int) -> str:
    return f"{n:,}"


def main() -> int:
    out: dict[str, dict] = {}

    def put(key, value, source):
        out[key] = {"value": value, "source": source}

    for kind, name in (("json", "thg-reference.json"), ("xml", "thg-reference.xml")):
        path = REF_DIR / name
        put(f"sha256.{kind}", hashlib.sha256(path.read_bytes()).hexdigest(), rel(path))

    rows_path = HERE / "quality/rows.json"
    row = load(rows_path)["v8"]
    for key in ("reactions", "metabolites", "genes"):
        put(f"quality.{key}", fmt(row[key]), f"{rel(rows_path)} v8.{key}")
    for key, field in (
        ("mass_imbalanced", "mass_imbalanced"),
        ("charge_imbalanced", "charge_imbalanced"),
        ("unconserved", "unconserved_metabolites"),
        ("leaks", "leaking_metabolites"),
    ):
        put(f"quality.{key}", fmt(row[field]), f"{rel(rows_path)} v8.{field}")
    summary_path = STATE / "compare/summary.json"
    biomass = load(summary_path)["v8"]["objective_value_default_bounds"]
    put(
        "quality.biomass",
        f"{biomass:.2f}",
        f"{rel(summary_path)} v8.objective_value_default_bounds",
    )

    # beta2 copies in the reference, per compartment, and flux capability.
    report_path = STATE / "compare/v8.json"
    checks = {c.get("name") or c["id"]: c for c in load(report_path)["checks"]}
    blocked = set(checks["flux-consistency"]["details"]["blocked"])
    model = load(REF)
    ids = [r["id"] for r in model["reactions"]]
    copies = [
        i
        for i in ids
        if i.startswith("THG_") and not i.startswith(("THG_RHEA_", "THG_RHEA"))
    ]
    by_comp: Counter[str] = Counter(i.split("_")[2] for i in copies)
    capable_by_comp: Counter[str] = Counter(
        i.split("_")[2] for i in copies if i not in blocked
    )
    src = f"{rel(REF)} THG_ copies; blocked from {rel(report_path)} flux-consistency"
    capable = sum(capable_by_comp.values())
    put("beta2.copies", fmt(len(copies)), src)
    put("beta2.copies_a", fmt(by_comp["a"]), src)
    put("beta2.copies_v", fmt(by_comp["v"]), src)
    put("quality.copies_flux", fmt(capable), src)
    put("quality.copies_flux_pct", f"{100 * capable / len(copies):.1f}", src)
    share = {c: capable_by_comp[c] / by_comp[c] for c in by_comp}
    for comp in ("x", "v"):
        put(
            f"quality.copies_flux_{comp}",
            f"{100 * share[comp]:.1f}% ({capable_by_comp[comp]} of {by_comp[comp]})",
            src,
        )
    put("quality.copies_flux_a", fmt(capable_by_comp["a"]), src)
    out["quality.copies_flux_by_compartment"] = {
        "value": {
            c: [capable_by_comp[c], by_comp[c], round(100 * share[c], 1)]
            for c in sorted(by_comp)
        },
        "source": src,
    }

    hpa_path = STATE / "hpa/summary.json"
    hpa = load(hpa_path)["models"]["v8"]["all_compartments"]
    for key in ("genes", "exact_match", "any_overlap"):
        put(
            f"hpa.v8.{key}",
            fmt(hpa[key]),
            f"{rel(hpa_path)} models.v8.all_compartments",
        )

    placement = load(PLACEMENT)
    counts = placement["counts"]
    for key in (
        "records",
        "annotated",
        "direction_rules",
        "direction_conflicts",
        "rejected_energy",
        "new_genes",
        "created_pools",
    ):
        put(f"hd.{key}", fmt(counts[key]), f"{rel(PLACEMENT)} counts.{key}")
    put("hd.added", fmt(counts["added"]), f"{rel(PLACEMENT)} counts.added (reactions)")
    records = Counter(r["outcome"] for r in placement["per_record"])
    rhea_of = {}
    for r in placement["per_record"]:
        rhea_of.setdefault(r["outcome"], set()).add(r["rhea"])
    added_rhea = rhea_of.get("added", set()) | rhea_of.get("added-new-pool", set())
    put(
        "hd.added_rhea",
        fmt(len(added_rhea)),
        f"{rel(PLACEMENT)} per_record, unique rhea with outcome added*",
    )
    put(
        "hd.added_records",
        fmt(records["added"] + records["added-new-pool"]),
        f"{rel(PLACEMENT)} per_record",
    )
    for key, outcome in (
        ("present", "present"),
        ("generic_chemical", "generic-chemical"),
        ("ambiguous", "ambiguous"),
        ("unbalanced", "unbalanced"),
    ):
        put(
            f"hd.{key}",
            f"{fmt(counts[key])} ({fmt(records[outcome])} records)",
            f"{rel(PLACEMENT)} counts.{key} (Rhea reactions); per_record {outcome}",
        )
    put(
        "hd.rejected_energy",
        f"{fmt(counts['rejected_energy'])} ({fmt(records['rejected-energy'])} records)",
        f"{rel(PLACEMENT)} counts.rejected_energy; per_record rejected-energy",
    )

    flux_path = STATE / "hd-flux.json"
    flux = load(flux_path)
    put("hd-flux.total", fmt(flux["human_database_reactions"]), rel(flux_path))
    for key, value in flux["counts"].items():
        put(f"hd-flux.{key}", fmt(value), f"{rel(flux_path)} counts.{key}")

    for label, path in (
        ("v8", STATE / "energy-all/v8.json"),
        ("lung", STATE / "energy-all/lung.json"),
        ("endothelial", STATE / "energy-all-endothelial/endothelial.json"),
    ):
        energy = load(path)
        put(f"energy-all.{label}.cycles", fmt(len(energy["cycles"])), rel(path))
        put(f"energy-all.{label}.pools", fmt(len(energy["assays"])), rel(path))

    gates_path = STATE / "gates.json"
    rhea = load(gates_path)["rhea_placement"]
    for key in (
        "added",
        "present",
        "annotated",
        "generic_chemical",
        "undefined_stoichiometry",
        "ambiguous",
        "rejected_energy",
        "new_genes",
        "created_pools",
    ):
        put(f"rhea.{key}", fmt(rhea[key]), f"{rel(gates_path)} rhea_placement.{key}")
    hd_ids = set(placement["added"])
    created = {
        m["id"]
        for m in model["metabolites"]
        if "thg_rhea_pool" in (m.get("annotation") or {})
    }
    transports = [
        r
        for r in model["reactions"]
        if r["id"].startswith("THG_RHEA_") and r["id"] not in hd_ids
    ]
    capable_t = [r for r in transports if r["id"] not in blocked]
    native_t = [r for r in capable_t if not set(r["metabolites"]) & created]
    src_t = (
        f"{rel(REF)} Rhea transports (THG_RHEA_* not in Human Database); "
        f"{rel(report_path)}"
    )
    put("rhea-flux.capable", f"{len(capable_t)} of {len(transports)}", src_t)
    put(
        "rhea-flux.capable_native",
        fmt(len(native_t)),
        src_t + "; no thg_rhea_pool pool",
    )

    conn_path = STATE / "connectivity.json"
    conn = load(conn_path)["v8"]
    put("connectivity.v8.components", fmt(conn["components"]), rel(conn_path))
    put(
        "connectivity.v8.largest_fraction",
        f"{100 * conn['largest_component_fraction']:.1f}%",
        rel(conn_path),
    )
    put(
        "connectivity.v8.isolated",
        fmt(sum(conn["isolated_subnetworks"].values())),
        rel(conn_path),
    )

    gap_path = HERE / "gapfill/summary.json"
    gap = load(gap_path)["v8"]
    for key, field in (
        ("targets", "targets"),
        ("sink_only", "sink_only"),
        ("selected", "milp_selected"),
        ("kept", "kept_after_recheck"),
        ("rejected_energy", "rejected_energy"),
    ):
        put(f"gapfill.{key}", fmt(gap[field]), f"{rel(gap_path)} v8.{field}")

    protons_path = STATE / "analyses/protons.json"
    protons = load(protons_path)
    up, fc = protons["unusual_protons"], protons["fractional_coefficients"]
    put(
        "protons.summary",
        (
            f"all {up['flagged']} unusual-proton flags: "
            f"{up['by_category'].get('native-inherited', 0)} native, "
            f"{up['by_category'].get('copy-inherits-parent', 0)} copies; "
            f"all {fc['flagged']} fractional-coefficient flags: "
            f"{fc['by_category'].get('native-inherited', 0)} native, "
            f"{fc['by_category'].get('copy-inherits-parent', 0)} copies; "
            f"{len(up['not_inherited']) + len(fc['not_inherited'])} new"
        ),
        rel(protons_path),
    )

    tasks_dir = STATE / "tasks"
    local_tasks = HERE / "tasks"

    def task_counts(path: Path) -> dict[str, Counter[str]]:
        table: dict[str, Counter[str]] = {}
        for line in csv.DictReader(path.open()):
            table.setdefault(line["table"], Counter())[line["status"]] += 1
        return table

    glpk_path = tasks_dir / "task_results_v8-glpk.csv"
    glpk = task_counts(glpk_path)
    gurobi_verify = task_counts(tasks_dir / "task_results_v8.csv")
    out["tasks.by_table"] = {
        "value": {
            "glpk": {k: dict(v) for k, v in glpk.items()},
            "gurobi_verify": {k: dict(v) for k, v in gurobi_verify.items()},
        },
        "source": rel(tasks_dir),
    }

    def frac(c: Counter[str]) -> str:
        return f"{c['passed']}/{sum(c.values())}"

    verify = [t for t in glpk if "Verify" in t][0]
    essential = [t for t in glpk if "Essential" in t][0]
    full = [t for t in glpk if "Full" in t][0]
    put(
        "tasks.verify",
        frac(glpk[verify]),
        f"{rel(glpk_path)}; Gurobi {frac(gurobi_verify[verify])}",
    )
    put("tasks.essential", frac(glpk[essential]), rel(glpk_path))
    put("tasks.full_glpk", frac(glpk[full]), rel(glpk_path))
    gurobi_files = sorted(local_tasks.glob("task_results_*.csv"))
    if gurobi_files:
        gurobi_full = task_counts(gurobi_files[0])[full]
        mapped = sum(gurobi_full.values()) - gurobi_full["invalid"]
        put(
            "tasks.full_gurobi",
            f"{gurobi_full['passed']}/{mapped}",
            f"{rel(gurobi_files[0])} (Gurobi, local 2026-12-15; invalid excluded)",
        )

    memote_path = HERE / "memote/memote-v8/scores.json"
    put(
        "memote.total",
        f"{load(memote_path)['score']['total_score']:.4f}",
        f"{rel(memote_path)} score.total_score",
    )

    activity_path = STATE / "lung-preserved/per-sample-activity.json"
    activity = load(activity_path)
    per_sample = list(activity["per_sample_active"].values())
    lung_path = STATE / "lung-preserved/lung-result.json"
    lung = load(lung_path)
    put("lung.samples_ok", fmt(lung["successful_samples"]), rel(lung_path))
    put("lung.active_min", fmt(min(per_sample)), rel(activity_path))
    put("lung.active_max", fmt(max(per_sample)), rel(activity_path))
    put(
        "lung.active_median",
        fmt(int(statistics.median(per_sample))),
        rel(activity_path),
    )
    put("lung.core", fmt(activity["active_in_every_sample"]), rel(activity_path))
    put("lung.kept", fmt(lung["retained_reaction_count"]), rel(lung_path))
    put("lung.removed", fmt(lung["removed_reaction_count"]), rel(lung_path))
    lung_val_path = STATE / "lung-preserved/validation-report.json"
    lung_tasks = load(lung_val_path)["tasks"]
    c = lung_tasks["counts"]
    put(
        "lung.tasks",
        f"{c['passed']} of {c['passed'] + c['failed']}",
        f"{rel(lung_val_path)} tasks.counts (invalid excluded)",
    )
    failed = [t["id"] for t in lung_tasks["tasks"] if t["status"] == "failed"]
    put(
        "lung.failures",
        "tasks " + "–".join([failed[0], failed[-1]]) if failed else "none",
        rel(lung_val_path),
    )

    pathway_path = STATE / "endothelial/pathway-report.json"
    pathway = load(pathway_path)
    put(
        "endothelial.module_flux",
        fmt(pathway["configs"][0]["flux_capable"]),
        f"{rel(pathway_path)} configs[0].flux_capable",
    )
    endo = load(ENDO_MODEL)
    endo_ids = {r["id"] for r in endo["reactions"]}
    module = set(pathway["preserved"])
    put(
        "endothelial.module_kept",
        fmt(len(module & endo_ids)),
        f"{rel(pathway_path)} preserved ∩ {rel(ENDO_MODEL)}",
    )
    endo_rows = load(HERE / "quality/rows.json")["v8-endothelial"]
    put(
        "endothelial.unconserved",
        fmt(endo_rows["unconserved_metabolites"]),
        f"{rel(HERE / 'quality/rows.json')} v8-endothelial.unconserved_metabolites",
    )

    log_path = STATE / "pipeline.log"
    times = {}
    for line in log_path.read_text().splitlines():
        stamp, *rest = line.split(" ", 1)
        if rest and rest[0] in ("START reference", "END reference rc=0"):
            times[rest[0].split()[0]] = datetime.fromisoformat(stamp)
    minutes = int((times["END"] - times["START"]).total_seconds() // 60)
    put(
        "pipeline.reference_time",
        f"{minutes // 60} h {minutes % 60} min",
        f"{rel(log_path)} START/END reference",
    )

    path = HERE / "draft-v6-numbers.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    for key, entry in out.items():
        print(f"{key:40} {entry['value']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
