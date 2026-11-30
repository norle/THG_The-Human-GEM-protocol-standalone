"""Build draft structural table and figures from checked publication evidence."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path("publication")
FIG = ROOT / "figures"
COLORS = ("#547897", "#237463", "#713e87")


def load(path):
    return json.loads(path.read_text())


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(fig, name):
    for extension in ("pdf", "svg"):
        fig.savefig(FIG / f"{name}.{extension}", bbox_inches="tight")
    plt.close(fig)


def compartments():
    data = load(ROOT / "ws2/compartment-resolution/summary.json")["variants"]
    labels = (
        "Earlier standalone rules",
        "Keep multi-location genes",
        "Also update GO mapping",
    )
    assert [row["variant"] for row in data] == [
        "both-older-rules",
        "retain-multi-location-genes",
        "current",
    ]
    fig, axes = plt.subplots(
        1, 2, sharey=True, figsize=(8.4, 2.6), layout="constrained"
    )
    for ax, key, title in zip(
        axes,
        ("genes_localised", "copies"),
        ("A   Genes assigned a location", "B   Reaction copies proposed"),
        strict=True,
    ):
        bars = ax.barh(labels, [row[key] for row in data], color=COLORS[1], height=0.5)
        ax.bar_label(bars, fmt="{:,.0f}", padding=4)
        ax.set_title(title, loc="left", fontsize=11, weight="bold")
        ax.set_xlim(0, 3000)
        ax.set_xticks([0, 1000, 2000, 3000], ["0", "1,000", "2,000", "3,000"])
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].invert_yaxis()
    save(fig, "figure2_compartment_ablation")


def tasks():
    stage_paths = (
        ROOT / "ws1/numerical-refresh/task_results_stage-b-beta1",
        ROOT / "ws1/numerical-refresh/task_results_stage-b-beta2",
        ROOT / "ws1/rebuild-b/gates/task_results_b-rebuilt-final-verify",
    )
    stage_ids = ("export-beta1", "export-beta2", "export-reference")
    steps = load(Path("runs/thg-ws1-b/manifest.json"))["steps"]
    passed = []
    for stage, path in zip(stage_ids, stage_paths, strict=True):
        expected = next(
            o["sha256"] for o in steps[stage]["outputs"] if o["role"] == "model"
        )
        assert load(path.with_suffix(".json"))["model_sha256"] == expected
        rows = read_csv(path.with_suffix(".csv"))
        verify = [r for r in rows if r["table"] == "VerifyModel"]
        assert len(verify) == 21
        passed.append(sum(r["status"] == "passed" for r in verify))
    paths = (
        ROOT / "ws2/historical-failure/task_results_archived-beta1.csv",
        ROOT / "ws0/unpatched-recheck/task_results_human211-unpatched.csv",
    )
    residuals = [
        float(
            next(
                r["max_bound_violation"] for r in read_csv(path) if r["task_id"] == "21"
            )
        )
        for path in paths
    ]
    threshold = load(ROOT / "benchmark_settings.json")["tasks"][
        "residual_reliability_threshold"
    ]
    fig, (left, right) = plt.subplots(1, 2, figsize=(8.4, 2.7), layout="constrained")
    left.set_title(
        "A   Closed-medium checks in Build B", loc="left", fontsize=11, weight="bold"
    )
    bars = left.barh(
        ["β1 curation", "β2 expansion", "Final export"],
        passed,
        color=COLORS[1],
        height=0.5,
    )
    left.bar_label(bars, fmt="%d / 21", padding=4)
    left.set(
        xlim=(0, 27),
        xticks=[0, 7, 14, 21],
        xlabel="Tasks with the expected infeasible result",
    )
    right.set_title(
        "B   Task 21 in two earlier checks", loc="left", fontsize=11, weight="bold"
    )
    bars = right.barh(
        ["Archived β1", "Unpatched 2.1.1"],
        [v / threshold for v in residuals],
        color="#996027",
        height=0.45,
    )
    right.bar_label(bars, fmt="%.2f×", padding=4)
    right.axvline(1, color="#222222", linestyle="--", label="Acceptance limit (1×)")
    right.set(
        xlim=(0, 7),
        xticks=[0, 1, 2, 3, 4, 5, 6],
        xlabel="Bound violation / acceptance limit",
    )
    right.legend(loc="lower right", frameon=False, fontsize=8)
    right.set_ylim(-0.5, 1.7)
    for ax in (left, right):
        ax.invert_yaxis()
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    save(fig, "figure3_expansion_safeguards")


def table():
    outputs = (
        ("THG-2023 (historical)", ROOT / "ws3/model_stats_thg-2023.csv", ()),
        (
            "Patched Human-GEM 2.1.1",
            ROOT / "ws0/model_stats_patched.csv",
            (ROOT / "ws0/pinned-refresh/task_results_human211-patched.csv",),
        ),
        (
            "Rebuilt THG",
            ROOT / "ws3/model_stats_rebuilt-b.csv",
            (
                ROOT / "ws1/rebuild-b/gates/task_results_b-rebuilt-final.csv",
                ROOT / "ws1/rebuild-b/gates/task_results_b-rebuilt-final-verify.csv",
            ),
        ),
    )
    stats = ("reactions", "metabolites", "genes", "compartments")
    tables = ("VerifyModel", "Essential", "Full")
    with (ROOT / "manuscript/table1.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "model",
                *stats,
                *(
                    f"{name}_{status}"
                    for name in tables
                    for status in ("passed", "total", "invalid", "error")
                ),
            )
        )
        for label, path, reports in outputs:
            (row,) = read_csv(path)
            counts = Counter(
                (task["table"], task["status"])
                for report in reports
                for task in read_csv(report)
            )
            outcomes = []
            for name in tables:
                total = sum(
                    count for (table, _), count in counts.items() if table == name
                )
                outcomes.extend(
                    (
                        counts[name, "passed"],
                        total,
                        counts[name, "invalid"],
                        counts[name, "error"],
                    )
                    if total
                    else ("",) * 4
                )
            writer.writerow((label, *(row[k] for k in stats), *outcomes))


def flux_coverage():
    run = Path("runs/thg-ws1-b")
    steps = load(run / "manifest.json")["steps"]

    def artifact(stage, role):
        row = next(o for o in steps[stage]["outputs"] if o["role"] == role)
        path = run / row["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        return path, row["sha256"]

    gate, gate_hash = artifact("validate-gapfill", "validation")
    applied, applied_hash = artifact("apply-gapfill", "model")
    final, final_hash = artifact("export-reference", "model")
    plan, plan_hash = artifact("generate-gapfill-plan", "plan")
    result = load(gate)
    assert result["result_model_checksum"] == applied_hash
    applied_model, final_model = load(applied), load(final)
    assert {k: v for k, v in applied_model.items() if k != "annotation"} == {
        k: v for k, v in final_model.items() if k != "annotation"
    }, "Construction-stage flux classification cannot be applied to final export"
    before = set(result["before"]["blocked_reactions"])
    after = set(result["after"]["blocked_reactions"])
    reaction_ids = {r["id"] for r in final_model["reactions"]}
    plan_rows = [json.loads(line) for line in plan.read_text().splitlines()[1:]]
    groups = {
        "β2 copies": {rid for rid in reaction_ids if rid.startswith("THG_")},
        "Gapfill connectors": {r["reaction_id"] for r in plan_rows if r["phase"] == 2},
        "Selected transports": {r["reaction_id"] for r in plan_rows if r["phase"] == 3},
    }
    assert after <= reaction_ids and set.union(*groups.values()) <= reaction_ids
    counts = {
        label: {"flux_capable": len(ids - after), "blocked": len(ids & after)}
        for label, ids in groups.items()
    }
    summary = {
        "sources": {
            str(path): checksum
            for path, checksum in (
                (gate, gate_hash),
                (applied, applied_hash),
                (final, final_hash),
                (plan, plan_hash),
            )
        },
        "method": "COBRApy blocked reaction check with model exchange bounds",
        "model_scope": "Applied model and final JSON differ only in model annotation",
        "blocked_before_gapfill": len(before),
        "blocked_after_gapfill": len(after),
        "previously_blocked_now_flux_capable": len(before - after),
        "previously_blocked_copies_now_flux_capable": len(
            (before - after) & groups["β2 copies"]
        ),
        "newly_blocked_preexisting_reactions": len(
            (after - before)
            - groups["Selected transports"]
            - groups["Gapfill connectors"]
        ),
        "additions": counts,
    }
    (ROOT / "ws4/coverage-rebuilt-b/flux_coverage.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    fig, (ax, quality) = plt.subplots(1, 2, figsize=(9, 3.3), layout="constrained")
    ax.set_title(
        "A   Flux-capable additions in Build B", loc="left", fontsize=11, weight="bold"
    )
    for index, (label, group) in enumerate(counts.items()):
        yes = group["flux_capable"]
        total = yes + group["blocked"]
        percent = 100 * yes / total
        ax.plot([0, percent], [index, index], lw=2, color=COLORS[1])
        ax.scatter(percent, index, color=COLORS[1])
        ax.text(
            0,
            index - 0.24,
            f"{label}    {yes:,} / {total:,} ({percent:.1f}%)",
            fontsize=9,
        )
    ax.set(
        xlim=(-2, 103),
        ylim=(2.4, -0.65),
        yticks=[],
        xticks=[0, 25, 50, 75, 100],
        xlabel="Flux-capable share of each class (%)",
    )
    quality.set_title("B   Whole-model counts", loc="left", fontsize=11, weight="bold")
    metrics = {
        row["metric"]: row
        for row in read_csv(ROOT / "ws4/matched-refresh/quality_table.csv")
    }
    keys = ("blocked_reactions", "dead_end_metabolites")
    for offset, (column, label, color) in enumerate(
        (
            ("patched", "Patched baseline", COLORS[0]),
            ("rebuilt-b", "Rebuilt THG", COLORS[2]),
        )
    ):
        bars = quality.barh(
            [i + (offset - 0.5) * 0.28 for i in range(len(keys))],
            [int(metrics[key][column]) for key in keys],
            height=0.24,
            label=label,
            color=color,
        )
        quality.bar_label(bars, fmt="{:,.0f}", padding=3, fontsize=9)
    quality.set_yticks([0, 1], ["Blocked reactions", "Dead-end metabolites"])
    quality.invert_yaxis()
    quality.set_xlim(0, 4350)
    quality.set_xlabel("Count in matched validation")
    quality.legend(loc="lower right", frameon=False, fontsize=8)
    quality.set_ylim(2.0, -0.55)
    for axis in (ax, quality):
        axis.spines[["top", "right"]].set_visible(False)
    save(fig, "figure4_flux_coverage")


if __name__ == "__main__":
    compartments()
    tasks()
    table()
    flux_coverage()
