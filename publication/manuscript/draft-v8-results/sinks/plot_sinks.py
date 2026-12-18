"""Figure: sink analysis of the v8 reference (SVG and PDF).

A: share of compartment reaction copies that are flux-capable before sinks,
   with sinks on singleton metabolites, on all dead-end metabolites, and on
   every metabolite of the compartment (ceiling). The number right of each row
   is the minimum sink count that reaches the ceiling.
B: cell membrane: targets unblocked against the number of sinks (best k sinks
   from the budget MILP, validated), with the cofactor, singleton, dead-end and
   minimum sets marked.

Usage: python publication/manuscript/draft-v8-results/sinks/plot_sinks.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RAMP = {"base": "#b6d5f8", "singletons": "#6aabf1", "dead_ends": "#2370cd",
        "ceiling": "#0e3d7e"}
LABEL = {"base": "No sinks", "singletons": "Singleton sinks",
         "dead_ends": "Dead-end sinks", "ceiling": "Sink on every metabolite"}
INK, INK2 = "#191919", "#666666"
ORDER = ["a", "v", "i", "n", "l", "g", "c", "m", "e", "r", "x"]


def main():
    plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans",
                         "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "xtick.color": INK2, "ytick.color": INK2,
                         "svg.fonttype": "none", "pdf.fonttype": 42})
    rows = {c: json.loads((HERE / f"part-b/{c}.json").read_text()) for c in ORDER}
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.2, 3.4),
                                 gridspec_kw={"width_ratios": [1.15, 1]})
    for i, c in enumerate(ORDER):
        r = rows[c]
        y = len(ORDER) - 1 - i
        vals = [100 * r["variants"][k]["copies"]["flux_capable"]
                / r["variants"][k]["copies"]["total"] for k in RAMP]
        ax.plot([min(vals), max(vals)], [y, y], color="#dddddd", lw=2, zorder=1)
        for k, v in zip(RAMP, vals):
            ax.scatter(v, y, s=34, color=RAMP[k], edgecolor="white", linewidth=1.5,
                       zorder=3, label=LABEL[k] if i == 0 else None)
        ax.text(104, y, f"{r['minimum']['n_chosen']}", va="center", ha="left",
                color=INK, fontsize=7.5)
    ax.text(104, len(ORDER) - 0.55, "min.\nsinks", va="bottom", ha="left",
            color=INK2, fontsize=7, linespacing=0.9)
    ax.set_yticks(range(len(ORDER)))
    ax.set_yticklabels([f"{rows[c]['name']} ({rows[c]['variants']['base']['copies']['total']})"
                        for c in reversed(ORDER)])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Flux-capable reaction copies (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#eeeeee", lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.17), ncol=2, frameon=False,
              fontsize=7, handletextpad=0.2, columnspacing=0.8)
    ax.set_title("A  Sinks within each compartment", loc="left", color=INK,
                 fontsize=9, fontweight="bold", pad=16)

    part_a = json.loads((HERE / "part-a.json").read_text())
    pareto = json.loads((HERE / "pareto-a.json").read_text())
    base = part_a["variants"]["base"]["all_total"]["flux_capable"]
    pts = sorted((b["budget"], b["validated"]) for b in pareto["budgets"])
    pts = [(0, 0)] + pts + [(part_a["minimum"]["ceiling"]["n_chosen"],
                             part_a["ceiling_targets"])]
    bx.plot([p[0] for p in pts], [p[1] for p in pts], color="#257de0", lw=2,
            marker="o", ms=4, mec="white", mew=1, zorder=3,
            label="Best k sinks (MILP)")
    marks = [("cofactors_12", "12 cofactors"), ("singletons", "Singletons"),
             ("dead_ends", "Dead ends"), ("minimum_set", "Minimum set")]
    for key, text in marks:
        v = part_a["variants"][key]
        x, y = v["sinks"], v["all_total"]["flux_capable"] - base
        bx.scatter(x, y, s=36, color="#f47230" if key != "minimum_set" else "#0e3d7e",
                   edgecolor="white", linewidth=1.2, zorder=4)
        dx, ha = (8, "left") if key != "minimum_set" else (-8, "right")
        dy = {"dead_ends": -12, "minimum_set": -14}.get(key, -3)
        bx.annotate(f"{text} ({x}, {y})", (x, y), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, fontsize=7, color=INK)
    bx.axhline(part_a["ceiling_targets"], color=INK2, lw=0.8, ls=(0, (3, 2)))
    bx.text(10, part_a["ceiling_targets"] + 12, f"all {part_a['ceiling_targets']} blocked "
            "membrane reactions", fontsize=7, color=INK2)
    bx.set_xlim(0, 900)
    bx.set_ylim(0, 840)
    bx.set_xlabel("Sinks on cell-membrane metabolites")
    bx.set_ylabel("Membrane reactions unblocked")
    bx.spines[["top", "right"]].set_visible(False)
    bx.grid(color="#eeeeee", lw=0.6)
    bx.set_axisbelow(True)
    bx.legend(loc="center right", bbox_to_anchor=(1.0, 0.55), frameon=False, fontsize=7)
    bx.set_title("B  Cell membrane", loc="left", color=INK, fontsize=9,
                 fontweight="bold", pad=16)
    fig.tight_layout()
    for ext in ("svg", "pdf"):
        fig.savefig(HERE / f"sinks-figure.{ext}")


if __name__ == "__main__":
    main()
