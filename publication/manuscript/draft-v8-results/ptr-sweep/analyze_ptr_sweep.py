"""Tables, knee and figure for the budgeted PTR sweep (``ptr_sweep.py``).

Usage, from the repo root:
    python publication/manuscript/draft-v8-results/ptr-sweep/analyze_ptr_sweep.py

Reads ``out/`` (copied back from rigs) next to this file and writes
``sweep.csv``, ``sweep-by-compartment.csv``, ``summary.json`` and
``ptr-sweep.{svg,pdf}`` in this folder (set PTR_SWEEP_PNG for a preview).
"""

import csv
import json
import math
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
ORIGINS = ["copy", "native", "humandb", "rhea"]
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
# Copies per compartment (Supplementary Data S12, 4,314 in all).
COPY_TOTALS = dict(a=546, c=166, e=366, g=180, i=491, l=100, m=572, n=467, r=738,
                   v=386, x=302)
INK, MUTED, RULE = "#15344A", "#466075", "#CEDDE4"
TEAL, BLUE, RUST, GOLD = "#006D65", "#27649A", "#BD4528", "#D78835"
MINT = "#D7F2ED"


def load(name):
    return json.loads((OUT / name).read_text())


def kneedle(xs, ys, log=False):
    """Kneedle (Satopaa et al. 2011) for a concave increasing curve."""
    pts = [(math.log10(x) if log else x, y) for x, y in zip(xs, ys) if not log or x > 0]
    x0, x1 = pts[0][0], pts[-1][0]
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    diff = [((x - x0) / (x1 - x0)) for x, _ in pts]
    norm = [(y - y0) / (y1 - y0) for _, y in pts]
    d = [n - x for x, n in zip(diff, norm)]
    best = max(range(len(d)), key=d.__getitem__)
    return best + (len(xs) - len(pts)), d


def main():
    prep = load("prepare.json")
    selections = load("selections.json")
    evals = {p.stem: json.loads(p.read_text()) for p in (OUT / "evals").glob("*.json")}
    blocked = set(prep["blocked_source"])
    base_copies_total = 4314
    # Baseline from the first evaluation's totals minus its gains.
    any_eval = next(iter(evals.values()))
    base = {
        o: any_eval["flux_capable_by_origin"].get(o, 0)
        - any_eval["unblocked_by_origin"].get(o, 0)
        for o in ORIGINS
    }
    base_all = any_eval["flux_capable_all"] - any_eval["unblocked_all"]
    base_comp = {}
    for c in COMPARTMENTS:
        gained = sum(
            1
            for rid in any_eval["unblocked_ids"]
            if rid.startswith("THG_mar") and f"_{c}_" in rid.split("THG_mar")[1][:12]
        )
        base_comp[c] = any_eval["flux_capable_copies_by_compartment"].get(c, 0) - gained

    # Map every (arm, k) to its evaluation (identical selections share one).
    rows = []
    pool_sizes = {}
    for arm in ("protocol", "bundle"):
        by_sel = {}
        for k, row in selections[arm].items():
            if "selected" in row:
                by_sel.setdefault(tuple(row["selected"]), []).append(k)
        for k, row in selections[arm].items():
            if "same_as" in row:
                row = selections[arm][row["same_as"]]
                src_k = "all"
            else:
                src_k = k
            first = next(
                x for x in by_sel[tuple(row["selected"])] if f"{arm}-{x}" in evals
            )
            ev = evals[f"{arm}-{first}"]
            pool_sizes[arm] = row["pool"]
            rows.append((arm, k, row, ev, src_k))
    rows.append(("all-addable", "all", None, evals["all-addable"], "all"))

    def kval(k, arm):
        return prep["addable"] if k == "all" else int(k)

    table = []
    for arm, k, row, ev, _ in rows:
        gap = row["primary"]["mip_gap"] if row else None
        table.append(
            {
                "arm": arm,
                "k": k,
                "k_numeric": kval(k, arm),
                "selected": ev["selected"],
                "connectors_added": ev["connectors_added"],
                "milp_status": row["primary"]["status"] if row else "",
                "mip_gap": "" if gap is None else f"{gap:.2e}",
                "milp_seconds": row["primary"]["runtime"] if row else "",
                "milp_covered_targets": row["milp_covered"] if row else "",
                "gate_rejected": len(ev["gate_rejected"]),
                "active_ptrs": len(ev["active_ptrs"]),
                "inactive_ptrs": len(ev["inactive_ptrs"]),
                "flux_capable_copies": ev["flux_capable_copies"],
                "flux_capable_copies_pct": round(
                    100 * ev["flux_capable_copies"] / base_copies_total, 1
                ),
                "flux_capable_all": ev["flux_capable_all"],
                "unblocked_all": ev["unblocked_all"],
                **{
                    f"unblocked_{o}": ev["unblocked_by_origin"].get(o, 0)
                    for o in ORIGINS
                },
                "energy_cycle": "yes" if ev["cycle_in_selection"] else "no",
                "cycle_metabolites": ";".join(ev["cycle_metabolites"]),
                "cycle_compartments": ";".join(ev["cycle_compartments"]),
            }
        )
    table.sort(key=lambda r: (r["arm"], r["k_numeric"]))
    with (HERE / "sweep.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerow(
            {
                **{key: "" for key in table[0]},
                "arm": "none",
                "k": 0,
                "k_numeric": 0,
                "selected": 0,
                "active_ptrs": 0,
                "flux_capable_copies": base["copy"],
                "flux_capable_copies_pct": round(100 * base["copy"] / 4314, 1),
                "flux_capable_all": base_all,
                "unblocked_all": 0,
                **{f"unblocked_{o}": 0 for o in ORIGINS},
                "energy_cycle": "no",
            }
        )
        w.writerows(table)

    with (HERE / "sweep-by-compartment.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["arm", "k", "compartment", "copies", "flux_capable_copies", "baseline"]
        )
        for arm, k, row, ev, _ in sorted(rows, key=lambda r: (r[0], kval(r[1], r[0]))):
            for c, name in COMPARTMENTS.items():
                w.writerow(
                    [
                        arm,
                        k,
                        name,
                        COPY_TOTALS[c],
                        ev["flux_capable_copies_by_compartment"].get(c, 0),
                        base_comp[c],
                    ]
                )

    # ---------------------------------------------------------- knee
    bundle = [r for r in table if r["arm"] == "bundle"]
    # unique curve points by selection size
    seen, curve = set(), []
    for r in bundle:
        key = (r["active_ptrs"], r["unblocked_all"])
        if r["k"] != "all" and key in seen:
            continue
        seen.add(key)
        curve.append(r)
    xs = [0] + [r["active_ptrs"] for r in curve]
    y_all = [0] + [r["unblocked_all"] for r in curve]
    y_copy = [0] + [r["flux_capable_copies"] - base["copy"] for r in curve]
    knees = {}
    for label, ys in (("all", y_all), ("copies", y_copy)):
        lin, _ = kneedle(xs, ys)
        lg, _ = kneedle(xs, ys, log=True)
        knees[label] = {
            "kneedle_linear": {"active_ptrs": xs[lin], "gain": ys[lin], "k": None if lin == 0 else curve[lin - 1]["k"]},
            "kneedle_log10": {"active_ptrs": xs[lg], "gain": ys[lg], "k": None if lg == 0 else curve[lg - 1]["k"]},
        }
    marginal = []
    for i in range(1, len(xs)):
        dx = xs[i] - xs[i - 1]
        marginal.append(
            {
                "k": curve[i - 1]["k"],
                "from_active": xs[i - 1],
                "to_active": xs[i],
                "gain_all_per_ptr": None if dx <= 0 else (y_all[i] - y_all[i - 1]) / dx,
                "gain_copies_per_ptr": None if dx <= 0 else (y_copy[i] - y_copy[i - 1]) / dx,
            }
        )
    rules = {}
    for key in ("gain_all_per_ptr", "gain_copies_per_ptr"):
        for thr in (1.0, 0.5):
            hit = next(
                (m for m in marginal if m[key] is not None and m[key] < thr), None
            )
            rules[f"{key}<{thr}"] = hit and {
                "segment_k": hit["k"],
                "from_active": hit["from_active"],
                "to_active": hit["to_active"],
                "value": hit[key],
            }
    # Sustained rule: first segment from which every later segment is below.
    for key in ("gain_all_per_ptr", "gain_copies_per_ptr"):
        for thr in (1.0, 0.5):
            index = next(
                i for i in range(len(marginal) + 1)
                if all(m[key] < thr for m in marginal[i:])
            )
            rules[f"{key}<{thr} from here on"] = (
                None if index == len(marginal) else {
                    "segment_k": marginal[index]["k"],
                    "from_active": marginal[index]["from_active"],
                    "to_active": marginal[index]["to_active"],
                }
            )
    onset = {}
    for arm in ("protocol", "bundle"):
        first = next(
            (r for r in table if r["arm"] == arm and r["energy_cycle"] == "yes"), None
        )
        onset[arm] = first and {
            "k": first["k"],
            "metabolites": first["cycle_metabolites"],
            "compartments": first["cycle_compartments"],
            "rejected_by_gate": first["gate_rejected"],
        }
    all_add = next(r for r in table if r["arm"] == "all-addable")
    # Recommendation: largest budget whose segments so far all keep >= 1
    # recovered reaction per active PTR and whose selection has no new cycle.
    rec = None
    for m, r in zip(marginal, curve, strict=True):
        if m["gain_all_per_ptr"] < 1 or r["energy_cycle"] == "yes":
            break
        rec = r
    summary = {
        "inputs": prep["inputs"],
        "baseline": {
            "blocked": len(blocked),
            "flux_capable_copies": base["copy"],
            "flux_capable_all": base_all,
        },
        "targets": len(prep["targets"]),
        "sink_only": len(prep["sink_only"]),
        "candidates": prep["candidates"],
        "addable": prep["addable"],
        "protocol_pool": selections["protocol"]["all"]["pool"],
        "protocol_coverable_targets": selections["protocol"]["all"]["coverable"],
        "protocol_check": selections["protocol_check"],
        "bundle_pool": selections["bundle"]["all"]["pool"],
        "bundle_coverable_targets": selections["bundle"]["all"]["coverable"],
        "bundle_all_selected": len(selections["bundle"]["all"]["selected"]),
        "ceiling_all_addable": {
            k: all_add[k]
            for k in (
                "active_ptrs",
                "flux_capable_copies",
                "unblocked_all",
                "energy_cycle",
                "cycle_metabolites",
                "gate_rejected",
            )
        },
        "knees_bundle_arm": knees,
        "marginal_bundle_arm": marginal,
        "marginal_rules": rules,
        "energy_cycle_onset": onset,
        "recommendation": {
            k: rec[k]
            for k in ("k", "active_ptrs", "flux_capable_copies", "flux_capable_copies_pct",
                      "unblocked_all", "unblocked_copy", "unblocked_native",
                      "unblocked_humandb", "unblocked_rhea")
        },
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ("knees_bundle_arm", "marginal_rules", "energy_cycle_onset", "ceiling_all_addable", "recommendation")}, indent=1))
    figure(table, base, base_all, knees, onset, all_add, xs, y_all, y_copy, rec)


def figure(table, base, base_all, knees, onset, all_add, xs, y_all, y_copy, rec):
    """Three panels, one y-axis each; x is the budget k on a log scale."""
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "font.family": ["Liberation Sans", "DejaVu Sans", "sans-serif"],
            "font.size": 9,
            "axes.edgecolor": MUTED,
            "axes.labelcolor": INK,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "text.color": INK,
        }
    )
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.0), constrained_layout=True)
    series = [
        ("bundle", TEAL, "o", "No-sink bundle MILP, full pool"),
        ("protocol", BLUE, "s", "Stage 6 MILP, sink coverage (+34 connectors)"),
    ]
    knee_k = int(knees["all"]["kneedle_linear"]["k"])
    onset_k = int(onset["bundle"]["k"])
    rec_k = int(rec["k"])
    ceiling_x = all_add["k_numeric"]
    panels = (
        (axes[0], "flux_capable_copies", base["copy"],
         "A  Flux-capable compartment copies (of 4,314)"),
        (axes[1], "flux_capable_all", base_all,
         "B  Flux-capable reactions, all origins (no PTRs)"),
    )
    for ax, metric, base_value, title in panels:
        for arm, color, marker, label in series:
            pts = sorted((r["k_numeric"], r[metric]) for r in table if r["arm"] == arm)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, lw=2,
                    marker=marker, ms=5, label=label, zorder=3,
                    markeredgecolor="white", markeredgewidth=1)
        ax.scatter([ceiling_x], [all_add[metric]], marker="D", s=40, color=GOLD,
                   edgecolor="white", zorder=4,
                   label=f"All {ceiling_x:,} addable candidates (gated)")
        ax.axhline(base_value, color=MUTED, lw=1, ls=":", zorder=1)
        ax.annotate("before gap filling", (4500, base_value), xytext=(0, -3),
                    textcoords="offset points", fontsize=8, color=MUTED,
                    ha="right", va="top")
        span = all_add[metric] - base_value
        ax.set_ylim(base_value - 0.08 * span, None)
        ax.set_xscale("log")
        ax.set_xlim(4, 5000)
        ax.set_xlabel("PTR budget k (MILP selections)")
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.grid(axis="y", color=RULE, lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        blend = ax.get_xaxis_transform()
        ax.axvspan(rec_k * 0.93, rec_k * 1.07, color=MINT, zorder=0)
        ax.axvline(onset_k, color=RUST, lw=1.2, zorder=2)
        ax.axvline(knee_k, color=INK, lw=1, ls="--", zorder=2)
        ax.text(rec_k * 0.9, 0.98, f"recommended\nk={rec_k}", ha="right", va="top",
                fontsize=8, color=TEAL, transform=blend)
        ax.text(onset_k * 1.08, 0.98, f"energy cycle\nfrom k={onset_k}", ha="left",
                va="top", fontsize=8, color=RUST, transform=blend)
        ax.text(knee_k * 1.08, 0.30, f"Kneedle\nk={knee_k}", ha="left", va="top",
                fontsize=8, color=INK, transform=blend)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, 0.86))
    ax = axes[2]
    mids, gains_all, gains_copy = [], [], []
    for i in range(1, len(xs)):
        mids.append(xs[i])
        dx = xs[i] - xs[i - 1]
        gains_all.append((y_all[i] - y_all[i - 1]) / dx)
        gains_copy.append((y_copy[i] - y_copy[i - 1]) / dx)
    ax.step(mids, gains_all, where="pre", color=TEAL, lw=2, label="all reactions")
    ax.step(mids, gains_copy, where="pre", color=GOLD, lw=2, label="copies only")
    ax.axhline(1, color=MUTED, lw=1, ls=":")
    ax.annotate("1 reaction per PTR", (4.2, 1), xytext=(0, 3),
                textcoords="offset points", fontsize=8, color=MUTED)
    ax.axvline(onset_k, color=RUST, lw=1.2)
    ax.axvline(knee_k, color=INK, lw=1, ls="--")
    ax.axvspan(rec["active_ptrs"] * 0.93, rec["active_ptrs"] * 1.07, color=MINT,
               zorder=0)
    ax.set_xscale("log")
    ax.set_xlim(4, 5000)
    ax.set_ylim(0, None)
    ax.set_xlabel("Active PTRs after verification (bundle arm)")
    ax.set_ylabel("Reactions recovered per added active PTR")
    ax.set_title("C  Marginal gain per PTR", loc="left", fontsize=10, color=INK)
    ax.grid(axis="y", color=RULE, lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    for target in (HERE / "ptr-sweep.svg", HERE / "ptr-sweep.pdf"):
        fig.savefig(target)
    if os.environ.get("PTR_SWEEP_PNG"):
        fig.savefig(os.environ["PTR_SWEEP_PNG"], dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
