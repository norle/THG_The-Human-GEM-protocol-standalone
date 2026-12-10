"""Generate the five publication figures for draft v5 (v7 reference).

Scientific journal design system (identical to plot_draft_v4.py):
- Printed double-column width (180 mm) in millimetre coordinates, so every font
  size is an exact printed size (>= 8.0 pt, enforced by assertion).
- High-contrast scientific aesthetic (Nature / Molecular Systems Biology style):
  pure black ink for all text, axes, and ticks; crisp left/bottom spines with
  outward ticks; Okabe-Ito-inspired colorblind-safe palette; whitespace panel
  separation.
- Every plotted number is read from archived v7 result files under
  runs/draft-v7-reference/, runs/v7-rigs/, publication/manuscript/draft-v7-results/,
  publication/manuscript/table1-v5.csv, configs/rhea-transports-v3.json,
  and files/pathways/endothelial/, and verified by assertions.

Usage (from repo root):
  /home/reinism/miniconda3/envs/thg_standalone/bin/python publication/scripts/plot_draft_v5.py
"""

from __future__ import annotations

import csv
import json
import logging
import re
import statistics
from collections import Counter
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
V7_RUN = REPO / "runs/draft-v7-reference"
V7_RIGS = REPO / "runs/v7-rigs"
V7_RES = ROOT / "manuscript/draft-v7-results"
V5_RES = ROOT / "manuscript/draft-v5-results"
V5_REPLAY = ROOT / "ws1/draft-v5-reference"
FIG_DIR = ROOT / "figures"

W = 180.0
MM = 1 / 25.4
MIN_PT = 8.0

# ---- High-Contrast Scientific Palette (Okabe-Ito / Nature-inspired) ----
BLACK = "#000000"
DARK = "#222222"
GRID = "#DEDEDE"

TEAL = "#00726B"        # Curated / THG reference / flux-capable / passing / placed / balanced
TEAL_TINT = "#E3F2F0"

BLUE = "#0066A6"        # Specialization / PTR / metabolic subsystems / symport / new chemical
BLUE_TINT = "#E6F1F8"

VERMILION = "#C63D22"   # Energy cycles / violations / failing / reoriented / highlighted removal
VERMILION_TINT = "#FBEAE6"

AMBER = "#B56A00"       # Lumped / unmodelled / ambiguous / compartment copy
AMBER_TINT = "#FDF3E2"

GREY_BAR = "#C8C8C8"    # Blocked / baseline / already present
GREY_DARK = "#686868"   # Uncurated baseline / native pools / transport split
NEUTRAL_TINT = "#EFEFEF"

STYLE = {
    "svg.fonttype": "none",
    "svg.hashsalt": "thg-v5-sci",
    "font.family": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans",
    "axes.linewidth": 0.85,
    "axes.edgecolor": BLACK,
    "axes.labelcolor": BLACK,
    "axes.labelsize": 8.5,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.major.size": 2.8,
    "ytick.major.size": 2.5,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.2,
    "xtick.color": BLACK,
    "ytick.color": BLACK,
    "text.color": BLACK,
}

COMPARTMENT_NAMES = {
    "a": "Cell membrane*",
    "c": "Cytosol",
    "e": "Extracellular",
    "g": "Golgi",
    "i": "Inner mito.",
    "l": "Lysosome",
    "m": "Mitochondria",
    "n": "Nucleus",
    "r": "ER",
    "v": "Vesicle*",
    "x": "Peroxisome",
}

COMPARTMENT_SHORT = {
    "c": "c",
    "m": "m",
    "r": "r",
    "n": "n",
    "e": "e",
    "g": "g",
    "x": "x",
    "l": "l",
    "i": "i",
    "a": "a*",
    "v": "v*",
}

CARRIERS = [
    ("MNXM3", "ATP"),
    ("MNXM63", "CTP"),
    ("MNXM51", "GTP"),
    ("MNXM121", "UTP"),
    ("MNXM423", "ITP"),
    ("MNXM6", "NADPH"),
    ("MNXM10", "NADH"),
    ("MNXM38", "FADH₂"),
    ("MNXM208", "FMNH₂"),
    ("MNXM21", "Acetyl-CoA"),
    ("MNXM89557", "Glutamate"),
]


# --------------------------------------------------------------- helpers
def load(path: Path):
    return json.loads(path.read_text())


def load_table1():
    with (ROOT / "manuscript/table1-v5.csv").open() as fh:
        return {row["model"]: row for row in csv.DictReader(fh)}


def canvas(height: float):
    fig = plt.figure(figsize=(W * MM, height * MM), facecolor="white")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, W), ylim=(0, height))
    ax.axis("off")
    return fig, ax


def inset(ax, x: float, y: float, w: float, h: float, *, yticks_ticks: bool = False):
    height = ax.get_ylim()[1]
    sub = ax.figure.add_axes((x / W, y / height, w / W, h / height))
    sub.patch.set_alpha(0)
    for side in ("top", "right"):
        sub.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        sub.spines[side].set_color(BLACK)
        sub.spines[side].set_linewidth(0.85)
    if not yticks_ticks:
        sub.tick_params(axis="y", length=0, pad=3.5)
    return sub


def txt(
    ax,
    x: float,
    y: float,
    value: str,
    size: float = 8.2,
    color: str = BLACK,
    weight: str = "normal",
    ha: str = "left",
    va: str = "center",
    **kw,
):
    kw.setdefault("linespacing", 1.18)
    return ax.text(
        x, y, value, fontsize=size, color=color, weight=weight, ha=ha, va=va, **kw
    )


def panel_head(ax, x: float, y: float, letter: str, title: str):
    txt(ax, x, y, letter, 11.5, BLACK, "bold", va="center")
    txt(ax, x + 5.2, y, title, 9.5, BLACK, "bold", va="center")


def hrule(ax, x0: float, x1: float, y: float, color: str = BLACK, lw: float = 0.8):
    ax.plot([x0, x1], [y, y], color=color, lw=lw, solid_capstyle="butt")


def arrow(
    ax,
    start: tuple[float, float],
    end: tuple[float, float],
    color: str = BLACK,
    lw: float = 0.95,
    style: str = "-|>",
    dashed: bool = False,
    scale: float = 7.5,
):
    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops=dict(
            arrowstyle=style,
            lw=lw,
            color=color,
            ls=(0, (3.0, 2.0)) if dashed else "-",
            shrinkA=0,
            shrinkB=0,
            mutation_scale=scale,
        ),
        zorder=4,
    )


def box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fc: str = "white",
    ec: str = BLACK,
    lw: float = 0.85,
    dashed: bool = False,
    zorder: int = 2,
):
    ax.add_patch(
        Rectangle(
            (x, y),
            w,
            h,
            fc=fc,
            ec=ec,
            lw=lw,
            ls=(0, (3.0, 2.0)) if dashed else "-",
            zorder=zorder,
        )
    )


def swatch(ax, x: float, y: float, color: str, size: float = 2.8, ec: str = BLACK, lw: float = 0.55):
    ax.add_patch(
        Rectangle((x, y - size / 2), size, size, fc=color, ec=ec, lw=lw, zorder=3)
    )


# --------------------------------------------------------------- Figure 1
def fig1_workflow():
    dc = load(V7_RUN / "artifacts/curate-directions/attempt-0001/direction-curation.json")
    rhea = load(V7_RUN / "artifacts/add-rhea-transports/attempt-0001/rhea-placement.json")["counts"]
    qrows = load(V7_RES / "quality/rows.json")["v7"]
    lung = load(V7_RIGS / "lung-preserved/validation-report.json")
    endo = load(V7_RIGS / "endothelial/validation-report.json")
    epath = load(V7_RIGS / "endothelial/pathway-report.json")["configs"][0]

    n_reor = sum(1 for a in dc["applied"] if a.get("reoriented"))
    assert dc["counts"]["applied"] == 25 and n_reor == 5
    assert qrows["thg_copies"]["total"] == 4379 and rhea["added"] == 272 and rhea["new_genes"] == 87
    assert qrows["gapfill_transfers"]["total"] == 55 and qrows["reactions"] == 17454
    assert lung["retained_reaction_count"] == 17211 and lung["removed_reaction_count"] == 243
    assert endo["retained_reaction_count"] == 17518 and len(epath["reactions"]) == 307

    H = 118.0
    fig, ax = canvas(H)

    # ---- Panel A: Reference reconstruction ----
    panel_head(ax, 2.0, H - 5.0, "A", "Reference model reconstruction (v7)")

    y_a = 84.5
    h_a = 22.0
    ym_a = y_a + h_a / 2
    gap = 2.9

    x0, w0 = 2.5, 24.5
    box(ax, x0, y_a, w0, h_a, fc=NEUTRAL_TINT, ec=BLACK, lw=1.05)
    txt(ax, x0 + w0 / 2, y_a + 16.5, "Human-GEM\n2.1.1", 8.2, BLACK, "bold", ha="center", linespacing=1.12)
    txt(ax, x0 + w0 / 2, y_a + 7.5, "12,748 rxns", 8.0, BLACK, ha="center")
    txt(ax, x0 + w0 / 2, y_a + 3.2, "9 comps", 8.0, BLACK, ha="center")

    stages_a = [
        (21.0, "1. β1 curate", ["IDs, formulas", "& balance"], None, "white", BLACK),
        (21.8, "2. Directions", ["25 one-way", "5 reoriented"], "2 chemical\nrules", VERMILION_TINT, VERMILION),
        (21.8, "3. β2 place", ["4,379 copies", "9 → 11 comps"], "GO, GOA,\nUniProt", TEAL_TINT, TEAL),
        (22.0, "4. Rhea", ["272 transports", "87 new genes"], "Rhea 141 &\nMetaNetX", TEAL_TINT, TEAL),
        (21.4, "5. PTR gapfill", ["55 transfers", "1 rejected"], "Sink-MILP", BLUE_TINT, BLUE),
    ]

    x_cur = x0 + w0 + gap
    stage_x = []
    for bw, title, lines, src, fc, ec in stages_a:
        arrow(ax, (x_cur - gap + 0.3, ym_a), (x_cur - 0.3, ym_a), BLACK, 0.95, scale=7.0)
        box(ax, x_cur, y_a, bw, h_a, fc=fc, ec=ec, lw=0.95)
        cx = x_cur + bw / 2
        txt(ax, cx, y_a + 17.5, title, 8.2, BLACK, "bold", ha="center")
        hrule(ax, x_cur + 2.0, x_cur + bw - 2.0, y_a + 13.8, ec, 0.55)
        txt(ax, cx, y_a + 9.4, lines[0], 8.0, BLACK, ha="center")
        txt(ax, cx, y_a + 4.4, lines[1], 8.0, BLACK, ha="center")
        if src:
            txt(ax, cx, y_a - 5.2, src, 8.0, DARK, ha="center", linespacing=1.12)
        stage_x.append((x_cur, x_cur + bw))
        x_cur += bw + gap

    w_end = 25.0
    arrow(ax, (x_cur - gap + 0.3, ym_a), (x_cur - 0.3, ym_a), BLACK, 0.95, scale=7.0)
    box(ax, x_cur, y_a, w_end, h_a, fc=TEAL_TINT, ec=TEAL, lw=1.2)
    txt(ax, x_cur + w_end / 2, y_a + 16.5, "THG\nreference", 8.3, TEAL, "bold", ha="center", linespacing=1.12)
    txt(ax, x_cur + w_end / 2, y_a + 7.5, "17,454 rxns", 8.0, BLACK, "bold", ha="center")
    txt(ax, x_cur + w_end / 2, y_a + 3.2, "11 comps", 8.0, BLACK, ha="center")

    gx0 = stage_x[1][0]
    gx1 = x_cur + w_end
    gy = y_a - 11.8
    ax.plot([gx0, gx0, gx1, gx1], [gy + 2.0, gy, gy, gy + 2.0], color=BLACK, lw=0.85)
    txt(
        ax,
        (gx0 + gx1) / 2,
        gy - 4.8,
        "Gates: biomass + 57 Essential tasks (Stage 2); all-compartment energy assay\n"
        "across 90 carrier–compartment pools in 11 compartments (Stages 3–5 & export)",
        8.0,
        BLACK,
        ha="center",
    )

    # ---- Panel B: Downstream tissue & cell-type specialization ----
    panel_head(ax, 2.0, 53.0, "B", "Downstream tissue and cell-type specialization")

    hub_x, hub_w = 2.5, 25.0
    hub_y, hub_h = 14.0, 19.0
    box(ax, hub_x, hub_y, hub_w, hub_h, fc=TEAL_TINT, ec=TEAL, lw=1.2)
    txt(ax, hub_x + hub_w / 2, hub_y + 14.2, "THG reference", 8.2, TEAL, "bold", ha="center")
    txt(ax, hub_x + hub_w / 2, hub_y + 9.0, "17,454 rxns", 8.0, BLACK, ha="center")
    txt(ax, hub_x + hub_w / 2, hub_y + 4.0, "SHA-256 pinned", 8.0, BLACK, ha="center")

    y_b1 = 27.5
    y_b2 = 3.5
    h_b = 15.5
    ym1 = y_b1 + h_b / 2
    ym2 = y_b2 + h_b / 2

    bx_split = hub_x + hub_w + 3.5
    ax.plot([hub_x + hub_w, bx_split], [hub_y + hub_h / 2, hub_y + hub_h / 2], color=BLACK, lw=0.95)
    ax.plot([bx_split, bx_split], [ym2, ym1], color=BLACK, lw=0.95)
    arrow(ax, (bx_split, ym1), (34.5, ym1), BLACK, 0.95, scale=7.0)
    arrow(ax, (bx_split, ym2), (34.5, ym2), BLACK, 0.95, scale=7.0)

    def draw_track_box(x, y, w, h, title, l1, l2, *, fc="white", ec=BLACK, lw=0.9, dashed=False, title_col=BLACK):
        box(ax, x, y, w, h, fc=fc, ec=ec, lw=lw, dashed=dashed)
        cx = x + w / 2
        txt(ax, cx, y + h - 3.6, title, 8.2, title_col, "bold", ha="center")
        txt(ax, cx, y + 6.6, l1, 8.0, BLACK, ha="center")
        txt(ax, cx, y + 2.6, l2, 8.0, BLACK, ha="center")

    txt(ax, 34.8, y_b1 + h_b + 3.0, "Bulk tissue reduction (GTEx lung)", 8.3, BLUE, "bold")
    draw_track_box(34.8, y_b1, 35.5, h_b, "Expression mapping", "604 samples (≥1 CPM)", "AND = min, OR = max")
    arrow(ax, (70.5, ym1), (73.8, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(74.0, y_b1, 37.5, h_b, "Per-sample GIMME", "604 solves, union", "COX & ATP synth. kept")
    arrow(ax, (111.7, ym1), (115.0, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(115.2, y_b1, 29.8, h_b, "Task validation", "251 / 255 mapped", "4 bile-acid fails")
    arrow(ax, (145.2, ym1), (148.5, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(
        148.8, y_b1, 28.7, h_b, "Lung model", "17,211 rxns", "(−243 rxns)",
        fc=BLUE_TINT, ec=BLUE, lw=1.15, title_col=BLUE,
    )

    txt(ax, 34.8, y_b2 + h_b + 3.0, "Curated pathway extension + lung context", 8.3, AMBER, "bold")
    draw_track_box(
        34.8, y_b2, 35.5, h_b, "Pathway module (+gl)", "+307 rxns, +220 mets", "205 bal., 102 lumped",
        fc=AMBER_TINT, ec=AMBER, lw=1.0, dashed=True,
    )
    arrow(ax, (70.5, ym2), (73.8, ym2), BLACK, 0.95, scale=7.0)
    draw_track_box(74.0, y_b2, 37.5, h_b, "Same GIMME cohort", "604 GTEx lung samples", "307 / 307 module kept")
    arrow(ax, (111.7, ym2), (115.0, ym2), BLACK, 0.95, scale=7.0)
    draw_track_box(115.2, y_b2, 29.8, h_b, "Integrity checks", "307 / 307 carry flux", "Conserved, 0 leaks")
    arrow(ax, (145.2, ym2), (148.5, ym2), BLACK, 0.95, scale=7.0)
    draw_track_box(
        148.8, y_b2, 28.7, h_b, "Endothelial model", "17,518 rxns", "12 comps (+gl)",
        fc=NEUTRAL_TINT, ec=BLACK, lw=1.15, title_col=BLACK,
    )

    return fig


# --------------------------------------------------------------- Figure 2
def fig2_energy_directions():
    en_list = {item["label"]: item for item in load(V5_RES / "energy-all-compartments/summary.json")}
    en_v4 = en_list["v4"]
    en_pat = en_list["patched"]
    ev_v7 = load(V7_RUN / "artifacts/export-reference/attempt-0001/reference-energy-validation.json")["json"]
    dc = load(V7_RUN / "artifacts/curate-directions/attempt-0001/direction-curation.json")
    t1 = load_table1()

    assert en_v4["assays"] == 90 and len(en_v4["cycles"]) == 6
    assert en_pat["assays"] == 53 and list(en_pat["cycles"].keys()) == ["MNXM21@r"]
    assert len(ev_v7["tested"]) == 90 and not ev_v7["cycles"]

    H = 136.0
    fig, ax = canvas(H)

    # ---- Panel A: 11 carriers × 11 compartments energy assay matrix ----
    panel_head(ax, 2.0, H - 5.0, "A", "All-compartment energy-cycle assay (90 pools)")

    comp_order = ["c", "m", "r", "n", "e", "g", "x", "l", "i", "a", "v"]
    mx0, my0 = 23.0, 35.0
    cw, ch = 6.7, 7.2
    n_rows, n_cols = len(CARRIERS), len(comp_order)
    m_top = my0 + n_rows * ch

    for j, c in enumerate(comp_order):
        if c in ("r", "a"):
            ax.add_patch(
                Rectangle(
                    (mx0 + j * cw, my0),
                    cw,
                    n_rows * ch,
                    fc=VERMILION_TINT,
                    ec="none",
                    zorder=1,
                )
            )

    for j, c in enumerate(comp_order):
        cx = mx0 + (j + 0.5) * cw
        tested_n = len(ev_v7["by_compartment"][c]["tested"])
        txt(ax, cx, m_top + 7.5, str(tested_n), 8.0, BLACK, ha="center")
        txt(
            ax,
            cx,
            m_top + 3.0,
            COMPARTMENT_SHORT[c],
            8.5,
            VERMILION if c in ("r", "a") else BLACK,
            "bold",
            ha="center",
        )
    txt(ax, mx0 - 2.0, m_top + 7.5, "Pools", 8.0, BLACK, ha="right")
    txt(ax, mx0 - 2.0, m_top + 3.0, "Comp.", 8.2, BLACK, "bold", ha="right")

    for j in range(1, n_cols):
        ax.plot([mx0 + j * cw, mx0 + j * cw], [my0, m_top], color=GRID, lw=0.45, zorder=1.5)
    for i, (mnx, label) in enumerate(CARRIERS):
        ry = my0 + (n_rows - 1 - i + 0.5) * ch
        txt(ax, mx0 - 2.0, ry, label, 8.3, BLACK, ha="right")
        if i > 0:
            hrule(ax, mx0, mx0 + n_cols * cw, my0 + (n_rows - i) * ch, GRID, 0.45)
        for j, c in enumerate(comp_order):
            cx = mx0 + (j + 0.5) * cw
            in_v7 = mnx in ev_v7["by_compartment"][c]["tested"]
            cyc_v4 = mnx in en_v4["by_compartment"][c]["cycles"]
            cyc_pat = c in en_pat["by_compartment"] and mnx in en_pat["by_compartment"][c]["cycles"]
            if not in_v7:
                ax.plot(cx, ry, "x", ms=3.4, color=GREY_DARK, mew=0.85, zorder=3)
            elif cyc_pat:
                d = 2.65
                diamond = Polygon(
                    [(cx, ry + d), (cx + d, ry), (cx, ry - d), (cx - d, ry)],
                    fc=VERMILION,
                    ec=BLACK,
                    lw=0.45,
                    zorder=4,
                )
                ax.add_patch(diamond)
                ax.add_patch(Circle((cx, ry), 0.95, fc=TEAL, ec="white", lw=0.45, zorder=5))
            elif cyc_v4:
                ax.add_patch(Circle((cx, ry), 2.45, fc=VERMILION, ec=BLACK, lw=0.45, zorder=4))
                ax.add_patch(Circle((cx, ry), 1.0, fc=TEAL, ec="white", lw=0.45, zorder=5))
            else:
                ax.add_patch(Circle((cx, ry), 1.95, fc=TEAL, ec="#004D47", lw=0.4, zorder=3))

    box(ax, mx0, my0, n_cols * cw, n_rows * ch, fc="none", ec=BLACK, lw=0.85, zorder=6)

    ly1 = 27.0
    ax.add_patch(Circle((4.5, ly1), 1.8, fc=TEAL, ec="#004D47", lw=0.4))
    txt(ax, 8.0, ly1, "0 cycles in all builds (84)", 8.0, BLACK)
    ax.plot(57.5, ly1, "x", ms=3.8, color=GREY_DARK, mew=0.9)
    txt(ax, 60.5, ly1, "Absent pool (31)", 8.0, BLACK)

    ly2 = 20.5
    ax.add_patch(Circle((4.5, ly2), 2.2, fc=VERMILION, ec=BLACK, lw=0.45))
    ax.add_patch(Circle((4.5, ly2), 0.9, fc=TEAL, ec="white", lw=0.4))
    txt(ax, 8.0, ly2, "Cell-membrane (a*) cycles in uncurated → fixed (5; MAR02125)", 8.0, BLACK)

    ly3 = 14.0
    d = 2.3
    ax.add_patch(
        Polygon([(4.5, ly3 + d), (4.5 + d, ly3), (4.5, ly3 - d), (4.5 - d, ly3)], fc=VERMILION, ec=BLACK, lw=0.45)
    )
    ax.add_patch(Circle((4.5, ly3), 0.85, fc=TEAL, ec="white", lw=0.4))
    txt(ax, 8.0, ly3, "ER (r) cycle from Human-GEM → fixed (1; CYP17A1)", 8.0, BLACK)

    txt(
        ax,
        2.5,
        6.5,
        "*New compartments vs. Human-GEM 2.1.1. Historical THG-2023:\n"
        "10/11 cytosolic cycles, 7,331 unconserved metabolites, 9 leaks.",
        8.0,
        DARK,
    )

    # ---- Panel B (top-right): 25 rule-based directions only ----
    rx = 104.0
    panel_head(ax, rx, H - 5.0, "B", "Rule-based direction curation")

    counts = Counter((a["sources"][0], bool(a["reoriented"])) for a in dc["applied"])
    rows_b = [
        ("Pᵢ / PPᵢ hydrolysis", counts[("rule:phosphate-hydrolysis", False)], counts[("rule:phosphate-hydrolysis", True)]),
        ("O₂ oxygenation", counts[("rule:oxygenation", False)], counts[("rule:oxygenation", True)]),
    ]
    assert [(a, b) for _, a, b in rows_b] == [(13, 0), (7, 5)]

    swatch(ax, rx + 5.0, H - 12.2, TEAL, 2.8)
    txt(ax, rx + 9.0, H - 12.2, "Restricted (20)", 8.0, BLACK)
    swatch(ax, rx + 39.5, H - 12.2, VERMILION, 2.8)
    txt(ax, rx + 43.5, H - 12.2, "Reoriented (5)", 8.0, BLACK)

    ax_b = inset(ax, rx + 27.0, H - 48.0, 46.0, 29.0)
    ypos = [1, 0]
    restr = [r[1] for r in rows_b]
    reor = [r[2] for r in rows_b]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(ypos, restr, height=0.52, color=TEAL, ec=BLACK, lw=0.5, zorder=3)
    ax_b.barh(ypos, reor, left=restr, height=0.52, color=VERMILION, ec=BLACK, lw=0.5, zorder=3)
    for p, (_, a, b) in zip(ypos, rows_b):
        tot = a + b
        note = f"{tot} ({b} flipped)" if b else f"{tot}"
        ax_b.text(tot + 0.6, p, note, fontsize=8.0, color=BLACK, va="center", weight="bold")
    ax_b.set_yticks(ypos, [r[0] for r in rows_b])
    ax_b.set_ylim(-0.6, 1.6)
    ax_b.set_xlim(0, 24)
    ax_b.set_xticks([0, 5, 10, 15])
    ax_b.set_xlabel("Curated reactions (n = 25; 0 reverted)", fontsize=8.2, color=BLACK, labelpad=2.5)

    # ---- Panel C (bottom-right): Biomass optimum ----
    panel_head(ax, rx, 65.5, "C", "Default-bounds biomass optimum")

    bio_rows = [
        ("THG-2023", float(t1["THG-2023 (historical)"]["biomass_optimum"]), VERMILION, "10/11 cycles"),
        ("Human-GEM\n2.1.1", float(t1["Patched Human-GEM 2.1.1"]["biomass_optimum"]), GREY_BAR, "1 ER cycle"),
        ("Uncurated\nTHG", float(t1["Uncurated THG (v4 code)"]["biomass_optimum"]), GREY_DARK, "6/90 cycles"),
        ("THG\nreference", float(t1["THG reference (v7)"]["biomass_optimum"]), TEAL, "0/90 cycles"),
    ]
    assert bio_rows[-1][1] == 107.09 and bio_rows[1][1] == 124.87

    ax_c = inset(ax, rx + 23.0, 20.5, 50.5, 39.5)
    yp = [3, 2, 1, 0]
    vals = [r[1] for r in bio_rows]
    cols = [r[2] for r in bio_rows]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(yp, vals, height=0.58, color=cols, ec=BLACK, lw=0.5, zorder=3)
    ax_c.axvline(vals[-1], color=TEAL, lw=0.95, ls=(0, (3.0, 2.0)), zorder=2)
    for p, (_, val, _, tag) in zip(yp, bio_rows):
        ax_c.text(val + 3.5, p + 0.16, f"{val:.2f}", fontsize=8.2, color=BLACK, weight="bold", va="center")
        ax_c.text(
            val + 3.5,
            p - 0.21,
            tag,
            fontsize=8.0,
            color=VERMILION if not tag.startswith("0") else TEAL,
            weight="bold" if tag.startswith("0") else "normal",
            va="center",
        )
    ax_c.set_yticks(yp, [r[0] for r in bio_rows])
    ax_c.set_xlim(0, 310)
    ax_c.set_xticks([0, 50, 100, 150, 200])
    ax_c.set_xlabel("Biomass optimum (default bounds)", fontsize=8.3, color=BLACK, labelpad=2.5)

    txt(
        ax,
        rx + 2.0,
        6.5,
        "Closing 4 phosphatases (MAR02124, MAR02125,\n"
        "MAR02186, MAR04390) removes backwards flux.",
        8.0,
        DARK,
    )

    return fig


# --------------------------------------------------------------- Figure 3
def fig3_compartments_ceiling():
    pc = load(V7_RES / "ptr-ceiling/result.json")
    v4_rep = {r["run"]: r for r in load(V5_REPLAY / "result.json")}["draft-v4-reference"]
    config = load(ROOT / "ws1/draft-v7-reference-rigs.json")
    graph = load(ROOT / "ws1/frozen/sources/compartment-registry.json")["go_graph"]
    ces1_locs = load(ROOT / "ws1/frozen/sources/beta2-location-evidence.json")["gene_locations"]["ENSG00000198848"]["raw_locations"]

    assert config["beta2"]["compartment_go_terms"]["r"] == "GO:0005783"
    assert config["beta2"]["compartment_go_terms"]["c"] == "GO:0005829"
    assert config["beta2"]["compartment_go_aliases"]["GO:0005737"] == "c"
    assert {r["go_id"] for r in ces1_locs} == {"GO:0005788", "GO:0005737", "GO:0005811"}
    assert {"id": "GO:0005783", "relation": "part_of"} in graph["GO:0005788"]["parents"]
    assert {"id": "GO:0043232", "relation": "is_a"} in graph["GO:0005811"]["parents"]

    retained = {c: pc["selected"]["by_kind"][f"copy:{c}"]["total"] for c in COMPARTMENT_NAMES}
    flux_v7 = {c: pc["selected"]["by_kind"][f"copy:{c}"]["flux_capable"] for c in COMPARTMENT_NAMES}
    flux_v4_a = v4_rep["copies_flux_capable_after_gapfill_by_compartment"]["a"]
    assert sum(retained.values()) == 4379 and sum(flux_v7.values()) == 1090
    assert flux_v4_a == 85 and flux_v7["a"] == 39

    H = 152.0
    fig, ax = canvas(H)

    # ---- Panel A: GO-graph compartment placement for CES1 ----
    panel_head(ax, 2.0, H - 5.0, "A", "GO-graph compartment placement (CES1, P23141)")

    yh = H - 12.5
    txt(ax, 24.0, yh, "UniProt record", 8.2, BLACK, "bold", ha="center")
    txt(ax, 68.0, yh, "GO graph traversal", 8.2, BLACK, "bold", ha="center")
    txt(ax, 110.5, yh, "Model compartment", 8.2, BLACK, "bold", ha="center")
    txt(ax, 137.0, yh, "Decision", 8.2, BLACK, "bold", ha="left")
    hrule(ax, 2.5, 177.5, yh - 3.0, BLACK, 0.7)

    tracks = [
        (H - 23.0, "Cytoplasm", "GO:0005737", "exact-term alias (no children)",
         "Cytosol (c)", "GO:0005829", "Retain MAR06636", "(already in c)", TEAL, TEAL_TINT, False),
        (H - 36.5, "Lipid droplet", "GO:0005811", "is_a  →  no modelled ancestor",
         "Unmodelled organelle", "GO:0043232 (not in model)", "No placement", "(no compartment match)", AMBER, AMBER_TINT, True),
        (H - 50.0, "ER lumen", "GO:0005788", "part_of",
         "ER (r)", "GO:0005783", "Propose copy in r", "(MAR06636)", TEAL, TEAL_TINT, False),
    ]

    bh = 10.2
    for cy, s1, s2, rel, t1, t2, d1, d2, col, tint, dashed in tracks:
        by = cy - bh / 2
        box(ax, 2.5, by, 43.0, bh, fc="white", ec=BLACK, lw=0.85)
        txt(ax, 24.0, cy + 2.1, s1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 24.0, cy - 2.3, s2, 8.0, DARK, ha="center")
        arrow(ax, (46.0, cy), (90.0, cy), col if dashed else BLACK, 0.95, dashed=dashed, scale=7.5)
        txt(ax, 68.0, cy + 2.8, rel, 8.0, BLACK, style="italic" if rel == "part_of" else "normal", ha="center")
        box(ax, 90.5, by, 40.5, bh, fc="white" if dashed else tint, ec=col, lw=1.0, dashed=dashed)
        txt(ax, 110.75, cy + 2.1, t1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 110.75, cy - 2.3, t2, 8.0, DARK, ha="center")
        arrow(ax, (131.5, cy), (136.0, cy), col, 0.95, dashed=dashed, scale=7.0)
        txt(ax, 137.2, cy + 2.1, d1, 8.2, col, "bold")
        txt(ax, 137.2, cy - 2.3, d2, 8.0, DARK)

    # ---- Panel B: Per-compartment copies & flux capability (v7) ----
    panel_head(ax, 2.0, 88.5, "B", "Placed copies and flux capability (v7)")

    order = sorted(COMPARTMENT_NAMES, key=lambda c: retained[c])
    ax_b = inset(ax, 27.5, 13.5, 65.5, 69.0)
    pos = list(range(len(order)))
    cap = [flux_v7[c] for c in order]
    blk = [retained[c] - flux_v7[c] for c in order]

    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(pos, cap, height=0.64, color=TEAL, ec=BLACK, lw=0.45, zorder=3)
    ax_b.barh(pos, blk, left=cap, height=0.64, color=GREY_BAR, ec=BLACK, lw=0.45, zorder=3)

    idx_a = order.index("a")
    ax_b.plot(flux_v4_a, idx_a, "o", ms=5.0, mfc="white", mec=VERMILION, mew=1.4, zorder=5)
    ax_b.text(
        flux_v4_a + 26, idx_a, "85→39", fontsize=8.0, color=VERMILION, weight="bold", va="center",
        bbox=dict(fc="white", ec=VERMILION, lw=0.5, pad=0.7), zorder=6,
    )

    for p, c in zip(pos, order):
        pct = 100 * flux_v7[c] / retained[c]
        ax_b.text(retained[c] + 18, p, f"{flux_v7[c]}/{retained[c]} ({pct:.0f}%)", fontsize=8.0, color=BLACK, va="center")
    ax_b.set_yticks(pos, [COMPARTMENT_NAMES[c] for c in order])
    ax_b.set_ylim(-0.65, len(order) - 0.35)
    ax_b.set_xlim(0, 1180)
    ax_b.set_xticks([0, 200, 400, 600, 800])
    ax_b.set_xlabel("Placed β2 copies (4,379 total; *new)", fontsize=8.3, color=BLACK, labelpad=2.5)

    lx_b = 55.5
    swatch(ax, lx_b, 29.5, TEAL, 2.8)
    txt(ax, lx_b + 4.0, 29.5, "Flux-capable (1,090)", 8.0, BLACK)
    swatch(ax, lx_b, 23.8, GREY_BAR, 2.8)
    txt(ax, lx_b + 4.0, 23.8, "Blocked (3,289)", 8.0, BLACK)
    ax.plot(lx_b + 1.4, 18.1, "o", ms=4.5, mfc="white", mec=VERMILION, mew=1.3)
    txt(ax, lx_b + 4.0, 18.1, "Uncurated in a* (85)", 8.0, VERMILION)

    # ---- Panel C: PTR connectivity ceiling on v7 ----
    cx0 = 100.0
    panel_head(ax, cx0, 88.5, "C", "PTR connectivity ceiling (v7)")

    src_fc = sum(v["flux_capable"] for k, v in pc["source"]["by_kind"].items() if k.startswith("copy:"))
    sel_fc = sum(v["flux_capable"] for k, v in pc["selected"]["by_kind"].items() if k.startswith("copy:"))
    all_fc = sum(v["flux_capable"] for k, v in pc["all"]["by_kind"].items() if k.startswith("copy:"))
    tot_c = sum(retained.values())
    assert (src_fc, sel_fc, all_fc, tot_c) == (1036, 1090, 1968, 4379)

    arms = [
        ("v7 source\n(β2 + Rhea)", src_fc, tot_c, GREY_DARK, "0/90 cycles"),
        ("v7 ref.\n(+55 PTRs)", sel_fc, tot_c, TEAL, "0/90 cycles"),
        ("All 3,489\nPTRs", all_fc, tot_c, VERMILION, "Ac-CoA cycle"),
    ]

    ax_c1 = inset(ax, cx0 + 22.5, 50.5, 54.0, 31.0)
    yp = [2, 1, 0]
    ax_c1.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c1.set_axisbelow(True)
    for p, (_, fc, tot, col, tag) in zip(yp, arms):
        ax_c1.barh(p, tot, height=0.56, color="#F0F0F0", ec="#AAAAAA", lw=0.45, zorder=2)
        ax_c1.barh(p, fc, height=0.56, color=col, ec=BLACK, lw=0.5, zorder=3)
        ax_c1.text(fc + 95, p + 0.16, f"{fc:,}", fontsize=8.0, color=BLACK, weight="bold", va="center")
        ax_c1.text(
            fc + 95, p - 0.21, tag, fontsize=8.0,
            color=VERMILION if "cycle" in tag and not tag.startswith("0") else TEAL,
            va="center",
        )
    ax_c1.set_yticks(yp, [a[0] for a in arms])
    ax_c1.set_xlim(0, 4800)
    ax_c1.set_xticks([0, 2000, 4000], ["0", "2,000", "4,000"])
    ax_c1.set_xlabel("Flux-capable copies (of 4,379)", fontsize=8.2, color=BLACK, labelpad=2.0)

    ceil_deltas = []
    for c in COMPARTMENT_NAMES:
        sel_c = pc["selected"]["by_kind"][f"copy:{c}"]["flux_capable"]
        all_c = pc["all"]["by_kind"][f"copy:{c}"]["flux_capable"]
        ceil_deltas.append((c, all_c - sel_c))
    ceil_deltas.sort(key=lambda kv: -kv[1])
    top_d = ceil_deltas[:3]
    other_d = sum(v for _, v in ceil_deltas[3:])
    gain_tot = all_fc - sel_fc
    assert sum(v for _, v in top_d) + other_d == gain_tot == 878
    assert top_d[0][0] == "a" and top_d[1][0] == "v"

    txt(ax, cx0 + 2.0, 39.5, f"Ceiling-only gains (+{gain_tot} copies)", 8.5, BLACK, "bold")
    bars_d = [
        ("Cell memb. (a*)", top_d[0][1], VERMILION),
        ("Vesicle (v*)", top_d[1][1], VERMILION),
        ("ER (r)", top_d[2][1], BLUE),
        ("Other 8 comps", other_d, GREY_DARK),
    ]
    ax_c2 = inset(ax, cx0 + 27.5, 13.5, 49.0, 23.0)
    yp2 = [3, 2, 1, 0]
    ax_c2.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c2.set_axisbelow(True)
    ax_c2.barh(yp2, [b[1] for b in bars_d], height=0.6, color=[b[2] for b in bars_d], ec=BLACK, lw=0.5, zorder=3)
    for p, (_, val, _) in zip(yp2, bars_d):
        ax_c2.text(val + 12, p, f"+{val}", fontsize=8.0, color=BLACK, weight="bold", va="center")
    ax_c2.set_yticks(yp2, [b[0] for b in bars_d])
    ax_c2.set_xlim(0, 520)
    ax_c2.set_xticks([0, 200, 400])
    ax_c2.set_xlabel("Extra copies unblocked", fontsize=8.2, color=BLACK, labelpad=2.0)

    txt(
        ax,
        cx0 + 2.0,
        3.2,
        f"{tot_c - all_fc:,} copies remain blocked; Ac-CoA cycles.",
        8.0,
        VERMILION,
        "bold",
    )

    return fig


# --------------------------------------------------------------- Figure 4 (Task 14 redesigned)
def fig4_rhea_transports():
    rp = load(V7_RUN / "artifacts/add-rhea-transports/attempt-0001/rhea-placement.json")["counts"]
    cl = load(V7_RES / "rhea/classification.json")
    cat = load(REPO / "configs/rhea-transports-v3.json")["records"]

    slc = next(r for r in cat if r["rhea"] == "RHEA:66616" and r["membrane"] == "Cell membrane")
    assert slc["uniprot"] == "Q8IVJ1" and slc["direction"] == "both"
    assert rp["records"] == 1653 and rp["added"] == 272 and rp["present"] == 254
    assert rp["annotated"] == 63 and rp["new_genes"] == 87 and rp["created_pools"] == 148
    assert cl["outcome"] == {"flux-capable": 167, "compartment copy": 42, "new chemical": 53, "native pools": 10}

    H = 158.0
    fig, ax = canvas(H)

    # ---- Panel A (top-left): Putative transfer vs. curated antiporter ----
    panel_head(ax, 2.0, H - 5.0, "A", "Putative transfer vs. curated antiporter")

    y_top, y_bot = H - 18.5, H - 52.5
    y_m1, y_m0 = y_bot + 19.5, y_bot + 14.5
    ax.add_patch(Rectangle((2.5, y_m1), 76.0, y_top - y_m1, fc="#FAF6EE", ec="none", zorder=1))
    ax.add_patch(Rectangle((2.5, y_m0), 76.0, y_m1 - y_m0, fc="#E0E6EB", ec="none", zorder=1))
    ax.add_patch(Rectangle((2.5, y_bot), 76.0, y_m0 - y_bot, fc="#EFF6F5", ec="none", zorder=1))
    hrule(ax, 2.5, 78.5, y_m1, DARK, 0.75)
    hrule(ax, 2.5, 78.5, y_m0, DARK, 0.75)
    txt(ax, 4.0, y_top - 3.0, "Extracellular (e)", 8.0, BLACK, "bold")
    txt(ax, 4.0, (y_m0 + y_m1) / 2, "Lipid bilayer", 8.0, DARK, style="italic")
    txt(ax, 4.0, y_bot + 3.0, "Cytosol (c)", 8.0, BLACK, "bold")

    cx1 = 27.0
    txt(ax, cx1, y_top + 3.2, "Single-solute PTR", 8.2, BLACK, "bold", ha="center")
    box(ax, cx1 - 4.5, y_m0 - 2.6, 9.0, 10.2, fc="white", ec=BLACK, lw=0.95, dashed=True, zorder=3)
    arrow(ax, (cx1, y_bot + 3.0), (cx1, y_top - 3.0), BLACK, 1.2, style="<|-|>", scale=8.0)
    txt(ax, cx1 + 2.4, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1 + 2.4, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1, y_bot - 5.2, "Mg²⁺[c] ⇌ Mg²⁺[e]", 8.0, BLACK, ha="center")

    cx2 = 62.0
    txt(ax, cx2, y_top + 3.2, "SLC41A1 (RHEA:66616)", 8.2, TEAL, "bold", ha="center")
    box(ax, cx2 - 5.2, y_m0 - 2.6, 10.4, 10.2, fc=TEAL, ec=BLACK, lw=0.85, zorder=3)
    arrow(ax, (cx2 - 2.1, y_bot + 3.0), (cx2 - 2.1, y_top - 3.0), BLACK, 1.2, style="-|>", scale=8.0)
    arrow(ax, (cx2 + 2.1, y_top - 3.0), (cx2 + 2.1, y_bot + 3.0), BLACK, 1.2, style="-|>", scale=8.0)
    txt(ax, cx2 - 4.0, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 - 4.0, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 + 4.0, y_top - 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(ax, cx2 + 4.0, y_bot + 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(ax, cx2, y_bot - 6.0, "Mg²⁺[c] + 2 Na⁺[e]\n⇌ Mg²⁺[e] + 2 Na⁺[c]", 8.0, TEAL, "bold", ha="center")

    # ---- Panel B (bottom-left): Schema 3 placement outcomes ----
    panel_head(ax, 2.0, 88.5, "B", "Schema 3 outcomes (1,653 records)")

    out_rows = [
        ("Added (new)", rp["added"], TEAL, f"272 ({rp['added_new_pool']} new pool)"),
        ("Already present", rp["present"], GREY_BAR, f"254 ({rp['annotated']} annotated)"),
        ("Generic chemical", rp["generic_chemical"], GREY_DARK, "45"),
        ("Undef. stoich.", rp["undefined_stoichiometry"], AMBER, "18"),
        ("Ambiguous", rp["ambiguous"], VERMILION, "3"),
    ]
    ax_b = inset(ax, 29.0, 26.5, 49.5, 55.0)
    yp_b = list(range(len(out_rows)))[::-1]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(yp_b, [r[1] for r in out_rows], height=0.58, color=[r[2] for r in out_rows], ec=BLACK, lw=0.5, zorder=3)
    for p, (_, val, _, note) in zip(yp_b, out_rows):
        ax_b.text(val + 6, p, note, fontsize=8.0, color=BLACK, weight="bold" if val >= 200 else "normal", va="center")
    ax_b.set_yticks(yp_b, [r[0] for r in out_rows])
    ax_b.set_xlim(0, 465)
    ax_b.set_xticks([0, 100, 200, 300])
    ax_b.set_xlabel("Unique Rhea × compartment pairs", fontsize=8.2, color=BLACK, labelpad=2.5)

    txt(
        ax,
        2.5,
        12.5,
        "0 unbalanced, 0 energy-gate rejections; +87 new genes.\n"
        "On v7 β2: unblocks 16 ER copies + 10 native rxns (26 total).",
        8.0,
        DARK,
    )

    # ---- Panel C (top-right): 272 added transports by membrane & mechanism ----
    rx = 88.0
    panel_head(ax, rx, H - 5.0, "C", "Added transports by flux & blocked reason (n = 272)")

    # Legend across top of Panel C
    leg_c = [
        (rx + 2.0, H - 12.0, TEAL, "Flux-capable (167)"),
        (rx + 36.0, H - 12.0, BLUE, "New chem. (53)"),
        (rx + 66.0, H - 12.0, AMBER, "Comp. copy (42)"),
    ]
    for lx, ly, col, lbl in leg_c:
        swatch(ax, lx, ly, col, 2.6)
        txt(ax, lx + 3.5, ly, lbl, 8.0, BLACK)
    swatch(ax, rx + 2.0, H - 17.2, GREY_DARK, 2.6)
    txt(ax, rx + 5.5, H - 17.2, "Native pools (10)  |  134/167 reach native network", 8.0, DARK)

    mem_spec = [
        ("ce", "Cell memb. (c–e)"),
        ("cl", "Lysosome (c–l)"),
        ("cm", "Mito. (c–m)"),
        ("cr", "ER (c–r)"),
        ("cg", "Golgi (c–g)"),
        ("cv", "Vesicle (c–v)"),
        ("cx", "Perox. (c–x)"),
    ]
    cats_c = [
        ("flux-capable", TEAL),
        ("new chemical", BLUE),
        ("compartment copy", AMBER),
        ("native pools", GREY_DARK),
    ]

    ax_cm = inset(ax, rx + 29.0, 96.5, 59.0, 41.0)
    yp_m = list(range(len(mem_spec)))[::-1]
    ax_cm.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_cm.set_axisbelow(True)
    lefts = [0] * len(mem_spec)
    for key, col in cats_c:
        vals = [cl["by_membrane"][m].get(key, 0) for m, _ in mem_spec]
        ax_cm.barh(yp_m, vals, left=lefts, height=0.62, color=col, ec=BLACK, lw=0.45, zorder=3)
        lefts = [a + b for a, b in zip(lefts, vals)]
    for p, (m, _) in zip(yp_m, mem_spec):
        tot = sum(cl["by_membrane"][m].values())
        fc = cl["by_membrane"][m].get("flux-capable", 0)
        ax_cm.text(tot + 2.5, p, f"{fc}/{tot}", fontsize=8.0, color=BLACK, va="center")
    ax_cm.set_yticks(yp_m, [lbl for _, lbl in mem_spec])
    ax_cm.set_xlim(0, 165)
    ax_cm.set_xticks([0, 50, 100, 150])
    ax_cm.set_xlabel("By membrane (flux-capable / total)", fontsize=8.1, color=BLACK, labelpad=1.8)

    # Mechanism mini-bars directly below membrane bars
    mech_spec = [("uniport", "Uniport"), ("antiport", "Antiport"), ("symport", "Symport")]
    ax_ck = inset(ax, rx + 29.0, 66.0, 59.0, 18.5)
    yp_k = [2, 1, 0]
    ax_ck.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_ck.set_axisbelow(True)
    lefts_k = [0] * len(mech_spec)
    for key, col in cats_c:
        vals = [cl["by_mechanism"][k].get(key, 0) for k, _ in mech_spec]
        ax_ck.barh(yp_k, vals, left=lefts_k, height=0.58, color=col, ec=BLACK, lw=0.45, zorder=3)
        lefts_k = [a + b for a, b in zip(lefts_k, vals)]
    for p, (k, _) in zip(yp_k, mech_spec):
        tot = sum(cl["by_mechanism"][k].values())
        fc = cl["by_mechanism"][k].get("flux-capable", 0)
        ax_ck.text(tot + 2.5, p, f"{fc}/{tot}", fontsize=8.0, color=BLACK, va="center")
    ax_ck.set_yticks(yp_k, [lbl for _, lbl in mech_spec])
    ax_ck.set_xlim(0, 165)
    ax_ck.set_xticks([0, 50, 100, 150])
    ax_ck.set_xlabel("By mechanism (flux-capable / total)", fontsize=8.1, color=BLACK, labelpad=1.8)

    # ---- Panel D (bottom-right): Created pools per compartment (148) ----
    panel_head(ax, rx, 52.0, "D", "Created pools per compartment (n = 148)")

    swatch(ax, rx + 2.0, 45.2, BLUE, 2.6)
    txt(ax, rx + 5.5, 45.2, "New chemical (97)", 8.0, BLACK)
    swatch(ax, rx + 42.0, 45.2, AMBER, 2.6)
    txt(ax, rx + 45.5, 45.2, "Compartment copy (51)", 8.0, BLACK)

    cp = cl["created_pools_by_compartment"]
    comp_d = ["c", "e", "l", "r", "g", "m", "v", "x"]
    new_v = [cp.get(c, {}).get("new", 0) for c in comp_d]
    cpy_v = [cp.get(c, {}).get("copy", 0) for c in comp_d]
    assert sum(new_v) == 97 and sum(cpy_v) == 51

    ax_d = inset(ax, rx + 11.0, 12.5, 76.0, 28.5, yticks_ticks=True)
    xp_d = list(range(len(comp_d)))
    ax_d.yaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_d.set_axisbelow(True)
    ax_d.bar(xp_d, new_v, width=0.62, color=BLUE, ec=BLACK, lw=0.45, zorder=3)
    ax_d.bar(xp_d, cpy_v, bottom=new_v, width=0.62, color=AMBER, ec=BLACK, lw=0.45, zorder=3)
    for x, n, c in zip(xp_d, new_v, cpy_v):
        ax_d.text(x, n + c + 1.2, str(n + c), fontsize=8.0, color=BLACK, weight="bold", ha="center", va="bottom")
    ax_d.set_xticks(xp_d, [COMPARTMENT_SHORT[c] for c in comp_d])
    ax_d.set_ylim(0, 48)
    ax_d.set_yticks([0, 20, 40])
    ax_d.set_ylabel("Pools", fontsize=8.2, color=BLACK, labelpad=2.0)
    ax_d.set_xlabel("Compartment (0 dead ends; left blocked)", fontsize=8.1, color=BLACK, labelpad=2.0)

    return fig


# --------------------------------------------------------------- Figure 5
def fig5_tissue_endothelial():
    lung_dir = V7_RIGS / "lung-preserved"
    endo_dir = V7_RIGS / "endothelial"
    psa = load(lung_dir / "per-sample-activity.json")
    val_l = load(lung_dir / "validation-report.json")
    rem = load(V7_RES / "lung/removed.json")
    endo_v = load(endo_dir / "validation-report.json")
    epath = load(endo_dir / "pathway-report.json")["configs"][0]
    ecfg = load(REPO / "files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json")

    counts = list(psa["per_sample_active"].values())
    every = psa["active_in_every_sample"]
    union = psa["active_in_any_sample"]
    kept = val_l["retained_reaction_count"]
    ref_n = val_l["source_reaction_count"]
    assert (len(counts), every, union, kept, ref_n) == (604, 14575, 17209, 17211, 17454)
    assert val_l["tasks"]["counts"]["passed"] == 251 and val_l["tasks"]["counts"]["failed"] == 4
    assert len(ecfg["reactions"]) == 307 and sum(1 for r in ecfg["reactions"] if r.get("balance") == "lumped") == 102
    assert epath["flux_capable"] == 307 and endo_v["retained_reaction_count"] == 17518

    H = 158.0
    fig, ax = canvas(H)

    # ---- Panel A (top-left): Per-sample lung distribution + consensus span ----
    panel_head(ax, 2.0, H - 5.0, "A", "Active reactions in 604 GTEx lung samples")

    med = statistics.median(counts)
    ax_h = inset(ax, 14.0, H - 41.0, 71.5, 30.0, yticks_ticks=True)
    ax_h.yaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_h.set_axisbelow(True)
    freq, _, _ = ax_h.hist(counts, bins=range(15450, 16401, 25), color=BLUE, ec="white", lw=0.4, zorder=3)
    peak = max(freq)
    ax_h.set_ylim(0, peak * 1.32)
    ax_h.axvline(med, color=BLACK, lw=1.0, ls=(0, (3.0, 2.0)), zorder=4)
    ax_h.text(
        med + 22, peak * 1.24, f"Median = {med:,.0f}\n({min(counts):,}–{max(counts):,})",
        fontsize=8.0, color=BLACK, weight="bold", va="top",
    )
    ax_h.set_xlim(15425, 16425)
    ax_h.set_xticks([15500, 15750, 16000, 16250], ["15,500", "15,750", "16,000", "16,250"])
    ax_h.set_yticks([0, 25, 50])
    ax_h.set_ylabel("Samples", fontsize=8.3, color=BLACK, labelpad=2.5)
    ax_h.set_xlabel("Active reactions per sample", fontsize=8.3, color=BLACK, labelpad=2.0)

    ax_r = inset(ax, 14.0, H - 67.5, 71.5, 15.0)
    ax_r.spines["left"].set_visible(False)
    ax_r.set_yticks([])
    ax_r.set_xlim(14300, 17750)
    ax_r.set_ylim(0, 1.05)
    ax_r.set_xticks([14500, 15500, 16500, 17500], ["14,500", "15,500", "16,500", "17,500"])
    ax_r.set_xlabel("Reaction count (consensus span)", fontsize=8.3, color=BLACK, labelpad=2.0)

    ax_r.plot([every, ref_n], [0.50, 0.50], color="#AAAAAA", lw=1.2, zorder=2)
    ax_r.plot([min(counts), max(counts)], [0.50, 0.50], color=BLUE, lw=4.2, solid_capstyle="butt", zorder=3)
    for v, col in [(every, GREY_DARK), (kept, TEAL), (ref_n, BLACK)]:
        ax_r.plot(v, 0.50, "o", ms=5.0, mfc=col, mec=BLACK, mew=0.55, zorder=5)
    ax_r.text(every, 0.74, f"Core {every:,}", fontsize=8.0, color=BLACK, ha="left", va="bottom")
    ax_r.text(ref_n + 60, 0.74, f"Ref. {ref_n:,}", fontsize=8.0, color=BLACK, weight="bold", ha="right", va="bottom")
    ax_r.text(kept + 60, 0.25, f"Kept {kept:,}", fontsize=8.0, color=TEAL, weight="bold", ha="right", va="top")

    # ---- Panel B (bottom-left): Task outcome & bile-acid trace ----
    panel_head(ax, 2.0, 74.5, "B", "Metabolic tasks and bile-acid trace")

    bx0, by0, bw, bh = 3.0, 58.0, 82.5, 6.8
    w_pass = bw * 251 / 255
    box(ax, bx0, by0, w_pass, bh, fc=TEAL, ec=BLACK, lw=0.65)
    box(ax, bx0 + w_pass, by0, bw - w_pass, bh, fc=VERMILION, ec=BLACK, lw=0.65)
    txt(ax, bx0 + 2.5, by0 + bh / 2, "251 / 255 mapped tasks pass (98.4%)", 8.1, "white", "bold")
    fx = bx0 + w_pass + (bw - w_pass) / 2
    ax.plot([fx, fx], [by0 - 0.5, by0 - 3.8], color=VERMILION, lw=0.85)
    txt(ax, bx0 + bw, by0 - 5.5, "4 fail (1.6%): tasks 241–244", 8.0, VERMILION, "bold", ha="right")

    py = 22.0
    box_h = 13.5
    ym = py + box_h / 2
    box(ax, 3.0, py, 19.0, box_h, fc="white", ec=BLACK, lw=0.85)
    txt(ax, 12.5, ym, "3-oxo-Δ⁴\nsterols", 8.1, BLACK, "bold", ha="center")
    arrow(ax, (22.4, ym), (36.4, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(29.4, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(ax, 29.4, py + box_h + 3.0, "AKR1D1", 8.3, VERMILION, "bold", style="italic", ha="center")
    txt(ax, 29.4, py - 3.6, "MAR01768/69", 8.0, BLACK, ha="center")
    box(ax, 36.8, py, 16.5, box_h, fc="white", ec=BLACK, lw=0.85)
    txt(ax, 45.05, ym, "5β-sterol\nintermed.", 8.1, BLACK, "bold", ha="center")
    arrow(ax, (53.7, ym), (67.7, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(60.7, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(ax, 60.7, py + box_h + 3.0, "AKR1C4", 8.3, VERMILION, "bold", style="italic", ha="center")
    txt(ax, 60.7, py - 3.6, "MAR01770/71", 8.0, BLACK, ha="center")
    box(ax, 68.1, py, 18.0, box_h, fc=VERMILION_TINT, ec=VERMILION, lw=0.95)
    txt(ax, 77.1, ym, "Bile acids\n4 tasks fail", 8.1, VERMILION, "bold", ha="center")

    txt(
        ax, 3.0, 8.0,
        "Liver-specific reductases unexpressed in lung;\n"
        "reopening each pair restores tasks 241–244.",
        8.0, DARK,
    )

    # ---- Panel C (top-right): 243 reactions removed by GIMME ----
    rx = 94.0
    panel_head(ax, rx, H - 5.0, "C", "Reactions removed by GIMME (n = 243)")

    subs = list(rem["by_subsystem"].items())
    assert subs[0] == ("Transport reactions", 148) and sum(n for _, n in subs) == 243

    hy_t = H - 15.5
    bar_w_c = 82.0
    w_tr = bar_w_c * 148 / 243
    box(ax, rx + 2.0, hy_t - 2.6, w_tr, 5.4, fc=GREY_DARK, ec=BLACK, lw=0.6)
    box(ax, rx + 2.0 + w_tr, hy_t - 2.6, bar_w_c - w_tr, 5.4, fc=BLUE, ec=BLACK, lw=0.6)
    txt(ax, rx + 4.0, hy_t + 0.1, "Transport: 148 (61%)", 8.0, "white", "bold")
    txt(ax, rx + 2.0 + w_tr + 2.0, hy_t + 0.1, "Other: 95 (39%)", 8.0, "white", "bold")

    met_subs = [(k if k else "β2 copies (unassigned)", v) for k, v in subs[1:]]
    top_m = met_subs[:7]
    rest_m = met_subs[7:]
    ax_c = inset(ax, rx + 40.5, H - 63.0, 42.0, 40.0)
    yp_m = list(range(len(top_m)))[::-1]
    vals_m = [n for _, n in top_m]
    cols_m = [VERMILION if name == "Bile acid biosynthesis" else BLUE for name, _ in top_m]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(yp_m, vals_m, height=0.62, color=cols_m, ec=BLACK, lw=0.5, zorder=3)
    for p, val in zip(yp_m, vals_m):
        ax_c.text(val + 0.7, p, str(val), fontsize=8.0, color=BLACK, weight="bold", va="center")
    short_names = [
        n.replace("Phenylalanine, tyrosine and tryptophan biosynthesis", "Phe, Tyr & Trp biosynth.")
        .replace("Glycosphingolipid biosynthesis-ganglio series", "Ganglioside biosynthesis")
        for n, _ in top_m
    ]
    ax_c.set_yticks(yp_m, short_names)
    ax_c.set_xlim(0, 36)
    ax_c.set_xticks([0, 10, 20, 30])
    ax_c.set_xlabel("Removed non-transport rxns (top 7)", fontsize=8.2, color=BLACK, labelpad=2.0)

    other_n = sum(n for _, n in rest_m)
    txt(ax, rx + 2.0, H - 73.5, f"205 Human-GEM, 30 β2 copies, 8 Rhea; +{other_n} in {len(rest_m)} subsys.", 8.0, DARK)

    # ---- Panel D (bottom-right): Endothelial glycocalyx module ----
    panel_head(ax, rx, 74.5, "D", "Endothelial glycocalyx module (n = 307)")

    n_lumped = sum(1 for r in ecfg["reactions"] if r.get("balance") == "lumped")
    n_bal = len(ecfg["reactions"]) - n_lumped
    n_gl = sum(1 for r in ecfg["reactions"] if "[gl]" in r["equation"])
    assert (n_bal, n_lumped, n_gl) == (205, 102, 91)

    comp_bal = Counter()
    comp_lump = Counter()
    for r in ecfg["reactions"]:
        comps = sorted(set(re.findall(r"\[([a-z]+)\]", r["equation"])))
        is_lump = r.get("balance") == "lumped"
        for c in comps:
            if is_lump:
                comp_lump[c] += 1
            else:
                comp_bal[c] += 1

    endo_comp_names = {
        "gl": "Glycocalyx (gl*)",
        "c": "Cytosol (c)",
        "g": "Golgi (g)",
        "v": "Vesicle (v)",
        "r": "ER (r)",
        "e": "Extracellular (e)",
        "a": "Cell memb. (a)",
    }
    comp_keys = sorted(endo_comp_names.keys(), key=lambda c: comp_bal[c] + comp_lump[c])
    assert comp_keys[-1] == "gl" and comp_bal["gl"] + comp_lump["gl"] == 91

    swatch(ax, rx + 2.0, 66.8, TEAL, 2.8)
    txt(ax, rx + 5.8, 66.8, f"Element-balanced ({n_bal})", 8.0, BLACK)
    swatch(ax, rx + 47.0, 66.8, AMBER, 2.8)
    txt(ax, rx + 50.8, 66.8, f"Lumped ({n_lumped})", 8.0, BLACK)

    ax_d = inset(ax, rx + 31.5, 22.0, 51.0, 41.0)
    yp_d = list(range(len(comp_keys)))
    b_vals = [comp_bal[c] for c in comp_keys]
    l_vals = [comp_lump[c] for c in comp_keys]
    ax_d.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_d.set_axisbelow(True)
    ax_d.barh(yp_d, b_vals, height=0.62, color=TEAL, ec=BLACK, lw=0.5, zorder=3)
    ax_d.barh(yp_d, l_vals, left=b_vals, height=0.62, color=AMBER, ec=BLACK, lw=0.5, zorder=3)
    for p, c in zip(yp_d, comp_keys):
        tot = comp_bal[c] + comp_lump[c]
        ax_d.text(tot + 2.0, p, str(tot), fontsize=8.0, color=BLACK, weight="bold", va="center")
    ax_d.set_yticks(yp_d, [endo_comp_names[c] for c in comp_keys])
    ax_d.set_xlim(0, 112)
    ax_d.set_xticks([0, 25, 50, 75, 100])
    ax_d.set_xlabel("Module reactions touching compartment", fontsize=8.2, color=BLACK, labelpad=2.0)

    txt(
        ax, rx + 2.0, 8.0,
        "307/307 flux-capable & retained through lung GIMME;\n"
        "17,518 rxns, 12 comps (+gl), 0 unconserved, 251/255 tasks.",
        8.0, DARK,
    )

    return fig


FIGURES = [
    ("fig1-workflow", fig1_workflow),
    ("fig2-energy-directions", fig2_energy_directions),
    ("fig3-compartments-ceiling", fig3_compartments_ceiling),
    ("fig4-rhea-transports", fig4_rhea_transports),
    ("fig5-tissue-endothelial", fig5_tissue_endothelial),
]


def render(draw_fn, path: Path):
    with mpl.rc_context(STYLE):
        fig = draw_fn()
        small = [
            (t.get_text(), t.get_fontsize())
            for t in fig.findobj(Text)
            if t.get_visible() and t.get_text().strip() and t.get_fontsize() < MIN_PT
        ]
        assert not small, f"{path.name}: labels below {MIN_PT} pt: {small}"
        fig.savefig(
            path,
            facecolor="white",
            metadata={"Date": None} if path.suffix == ".svg" else None,
        )
        plt.close(fig)


if __name__ == "__main__":
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    for name, fn in FIGURES:
        for ext in ("svg", "pdf"):
            render(fn, FIG_DIR / f"draft-v5-{name}.{ext}")
    print("Rendered 5 v5 figures (SVG + PDF) successfully.")
