"""Supplementary figure: blocked reactions across the Table 1 models.

Reads ``blocked-comparison.json`` (from ``blocked_comparison.py summarize``) and
writes ``supplementary-blocked-reactions.svg`` and ``.pdf`` next to this file.

A: blocked reactions per model under default bounds and with all boundary
reactions opened. B: percentage blocked per compartment class under default
bounds (cell text: percentage and, below it, blocked / total reactions); a grey
cell means the model has no reaction in that class. Panel B is drawn for the
open condition too when its blocked sets differ from the default ones; in the
2026-12-16 run they are identical for every model, so one panel is drawn.

Run from the repo root:
    python publication/manuscript/draft-v8-results/blocked-comparison/plot_blocked.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

HERE = Path(__file__).resolve().parent
# Palette of publication/scripts/plot_draft_v6.py.
INK, MUTED, RULE = "#15344A", "#466075", "#CEDDE4"
BLUE, GOLD, PALE, WHITE = "#27649A", "#D78835", "#E8EEF2", "#FFFFFF"
SHORT = {
    "THG-2023": "THG-2023",
    "Human1 2022-06-21": "Human1\n2022-06-21",
    "Patched Human-GEM 2.1.1": "Patched\nHuman-GEM\n2.1.1",
    "Recon3D (BiGG)": "Recon3D\n(BiGG)",
    "Earlier THG build, uncurated directions": "Earlier THG\nbuild\n(uncurated)",
    "THG reference (updated)": "THG\nreference\n(updated)",
    "Lung (THG)": "Lung\n(THG)",
    "Lung + endothelial module (THG)": "Lung +\nendothelial\nmodule",
}
ROWS = [
    "Cytosol",
    "Extracellular",
    "Mitochondria",
    "Inner mitochondria",
    "Endoplasmic reticulum",
    "Peroxisome",
    "Lysosome",
    "Golgi",
    "Nucleus",
    "Cell membrane",
    "Vesicle",
    "Glycocalyx",
    "Transport (multi-compartment)",
    "Boundary (exchange/demand/sink)",
]
ROW_LABEL = {
    "Boundary (exchange/demand/sink)": "Boundary reactions",
    "Transport (multi-compartment)": "Transport (multi-comp.)",
}
CONDITION = {
    "default": "Default bounds (Table 1)",
    "open": "All boundary reactions open [-1000, 1000]",
}


def overall(ax, models):
    labels = list(models)
    x = np.arange(len(labels))
    width = 0.38
    for offset, condition, color in ((-0.2, "default", BLUE), (0.2, "open", GOLD)):
        values = [models[m][condition]["blocked"] for m in labels]
        ax.bar(
            x + offset,
            values,
            width,
            color=color,
            label=CONDITION[condition],
            edgecolor=WHITE,
            linewidth=1,
        )
    for i, m in enumerate(labels):
        pair = {models[m][c]["blocked"] for c in CONDITION}
        text = " / ".join(
            f"{v:,}"
            for v in (models[m]["default"]["blocked"], models[m]["open"]["blocked"])
        )
        ax.text(
            i,
            max(pair) + 90,
            f"{min(pair):,}" if len(pair) == 1 else text,
            ha="center",
            va="bottom",
            fontsize=6.5,
            color=INK,
        )
    ax.set_xticks(x, [SHORT[m] for m in labels], fontsize=6.5, color=INK)
    ax.set_ylabel("Blocked reactions", fontsize=8, color=INK)
    top = max(models[m][c]["blocked"] for m in labels for c in CONDITION)
    ax.set_ylim(0, top * 1.38)
    ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(axis="y", labelsize=7, colors=MUTED)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=RULE, lw=0.5)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(RULE)
    ax.legend(frameon=False, fontsize=7, loc="upper left", ncol=2, labelcolor=INK)
    ax.set_title(
        "A  Blocked reactions per model",
        loc="left",
        fontsize=9,
        color=INK,
        fontweight="bold",
    )


def heatmap(ax, models, condition, cmap, letter, title):
    labels = list(models)
    rows = [
        r
        for r in ROWS
        if any(r in models[m][condition]["by_compartment"] for m in labels)
    ]
    grid = np.full((len(rows), len(labels)), np.nan)
    for j, m in enumerate(labels):
        per = models[m][condition]["by_compartment"]
        for i, r in enumerate(rows):
            if r in per:
                grid[i, j] = per[r]["percent_blocked"]
    ax.imshow(
        np.zeros_like(grid), cmap=mpl.colors.ListedColormap([PALE]), aspect="auto"
    )
    image = ax.imshow(
        np.ma.masked_invalid(grid), cmap=cmap, vmin=0, vmax=100, aspect="auto"
    )
    for j, m in enumerate(labels):
        per = models[m][condition]["by_compartment"]
        for i, r in enumerate(rows):
            if r not in per:
                continue
            value = per[r]["percent_blocked"]
            color = WHITE if value > 55 else INK
            ax.text(
                j,
                i - 0.13,
                f"{value:.0f}%",
                ha="center",
                va="center",
                fontsize=6.5,
                color=color,
                fontweight="bold",
            )
            ax.text(
                j,
                i + 0.22,
                f"{per[r]['blocked']:,}/{per[r]['reactions']:,}",
                ha="center",
                va="center",
                fontsize=4.6,
                color=color,
            )
    ax.set_xticks(
        range(len(labels)), [SHORT[m] for m in labels], fontsize=6.5, color=INK
    )
    ax.set_yticks(
        range(len(rows)), [ROW_LABEL.get(r, r) for r in rows], fontsize=7, color=INK
    )
    ax.tick_params(length=0)
    ax.set_xticks(np.arange(len(labels) + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(len(rows) + 1) - 0.5, minor=True)
    ax.grid(which="minor", color=WHITE, lw=1.5)
    ax.tick_params(which="minor", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(
        f"{letter}  Blocked share per compartment, {title}",
        loc="left",
        fontsize=9,
        color=INK,
        fontweight="bold",
    )
    return image


def main():
    models = json.loads((HERE / "blocked-comparison.json").read_text())["models"]
    mpl.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    cmap = LinearSegmentedColormap.from_list("blue", [WHITE, "#BBD4EA", BLUE, INK])
    same = all(
        m["unblocked_by_opening"] == m["blocked_only_when_open"] == 0
        for m in models.values()
    )
    panels = [
        (
            "default",
            "default bounds\n(identical with all boundary reactions open)"
            if same
            else CONDITION["default"].lower(),
        )
    ]
    if not same:
        panels.append(("open", CONDITION["open"].lower()))
    height = 75 + 105 * len(panels)
    fig = plt.figure(figsize=(180 / 25.4, height / 25.4))
    grid = fig.add_gridspec(
        1 + len(panels),
        2,
        height_ratios=[0.8] + [2] * len(panels),
        width_ratios=[40, 1],
        hspace=0.38,
        wspace=0.03,
        left=0.22,
        right=0.93,
        top=0.96,
        bottom=0.07,
    )
    overall(fig.add_subplot(grid[0, 0]), models)
    for row, (condition, title) in enumerate(panels, start=1):
        image = heatmap(
            fig.add_subplot(grid[row, 0]), models, condition, cmap, "BC"[row - 1], title
        )
        bar = fig.colorbar(image, cax=fig.add_subplot(grid[row, 1]))
        bar.set_label("% of reactions blocked", fontsize=7, color=INK)
        bar.ax.tick_params(labelsize=6, colors=MUTED)
        bar.outline.set_visible(False)
    for suffix in ("svg", "pdf"):
        fig.savefig(HERE / f"supplementary-blocked-reactions.{suffix}")
    print("wrote supplementary-blocked-reactions.svg/.pdf")


if __name__ == "__main__":
    main()
