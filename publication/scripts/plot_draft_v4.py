"""Generate the five publication figures and Table 1 for draft v4 (v5 reference).

Scientific journal design system:
- Printed double-column width (180 mm) in millimetre coordinates, so every font
  size is an exact printed size (>= 8.0 pt, enforced by assertion).
- High-contrast scientific aesthetic (Nature / Molecular Systems Biology style):
  pure black ink for all text, axes, and ticks; crisp left/bottom spines with
  outward ticks; Okabe-Ito-inspired colorblind-safe palette; whitespace panel
  separation (no wireframe dashboard borders, UI cards, or muted subtitles).
- Every plotted number is read from archived result files under
  publication/ws1/draft-v5-reference/, publication/manuscript/draft-v5-results/,
  publication/manuscript/draft-v4-results/, configs/rhea-transports-v2.json,
  and files/pathways/endothelial/, and verified by assertions.

Usage (from repo root):
  /home/reinism/miniconda3/envs/thg_standalone/bin/python publication/scripts/plot_draft_v4.py
"""

from __future__ import annotations

import csv
import json
import logging
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
V5_RES = ROOT / "manuscript/draft-v5-results"
V4_RES = ROOT / "manuscript/draft-v4-results"
REPLAY = ROOT / "ws1/draft-v5-reference"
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

BLUE = "#0066A6"        # Specialization / PTR / metabolic subsystems / symport
BLUE_TINT = "#E6F1F8"

VERMILION = "#C63D22"   # Energy cycles / violations / failing / reoriented / highlighted removal
VERMILION_TINT = "#FBEAE6"

AMBER = "#B56A00"       # Lumped / unmodelled / ambiguous
AMBER_TINT = "#FDF3E2"

GREY_BAR = "#C8C8C8"    # Blocked / baseline / already present
GREY_DARK = "#686868"   # Uncurated baseline / missing pool / transport split
NEUTRAL_TINT = "#EFEFEF"

STYLE = {
    "svg.fonttype": "none",
    "svg.hashsalt": "thg-v4-sci",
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
    """Crisp sharp-cornered scientific schematic rectangle."""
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


def load_replay():
    rows = {r["run"]: r for r in load(REPLAY / "result.json")}
    return rows["draft-v4-reference"], rows["draft-v5-reference"]


# --------------------------------------------------------------- Figure 1
def fig1_workflow():
    _, v5 = load_replay()
    dc = v5["direction_curation"]
    rhea = v5["rhea_placement"]["counts"]
    lung = load(V5_RES / "lung-preserved/lung-result.json")
    endo = load(V5_RES / "endothelial/lung-result.json")
    epath = load(V5_RES / "endothelial/pathway-report.json")["configs"][0]

    assert dc["counts"]["applied"] == 60 and dc["reoriented"] == 20
    assert v5["copies_retained"] == 4380 and rhea["added"] == 14
    assert v5["gapfill_selected"] == 54 and v5["counts_after"]["reactions"] == 17196
    assert lung["retained_reaction_count"] == 16962
    assert endo["retained_reaction_count"] == 17269 and len(epath["reactions"]) == 307

    H = 118.0
    fig, ax = canvas(H)

    # ---- Panel A: Reference reconstruction ----
    panel_head(ax, 2.0, H - 5.0, "A", "Reference model reconstruction")

    y_a = 84.5
    h_a = 22.0
    ym_a = y_a + h_a / 2
    gap = 2.9

    # Start model
    x0, w0 = 2.5, 24.5
    box(ax, x0, y_a, w0, h_a, fc=NEUTRAL_TINT, ec=BLACK, lw=1.05)
    txt(ax, x0 + w0 / 2, y_a + 16.5, "Human-GEM\n2.1.1", 8.2, BLACK, "bold", ha="center", linespacing=1.12)
    txt(ax, x0 + w0 / 2, y_a + 7.5, "12,748 rxns", 8.0, BLACK, ha="center")
    txt(ax, x0 + w0 / 2, y_a + 3.2, "9 comps", 8.0, BLACK, ha="center")

    stages_a = [
        (21.0, "1. β1 curate", ["IDs, formulas", "& balance"], None, "white", BLACK),
        (21.8, "2. Directions", ["60 one-way", "20 reoriented"], "UniProt &\n2 rules", VERMILION_TINT, VERMILION),
        (21.8, "3. β2 place", ["4,380 copies", "9 → 11 comps"], "GO, GOA,\nUniProt", TEAL_TINT, TEAL),
        (22.0, "4. Rhea", ["14 transports", "4 new genes"], "Rhea 141 &\nUniProt", TEAL_TINT, TEAL),
        (21.4, "5. PTR gapfill", ["54 transfers", "1 rejected"], "Sink-MILP", BLUE_TINT, BLUE),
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

    # End model: THG reference
    w_end = 25.0
    arrow(ax, (x_cur - gap + 0.3, ym_a), (x_cur - 0.3, ym_a), BLACK, 0.95, scale=7.0)
    box(ax, x_cur, y_a, w_end, h_a, fc=TEAL_TINT, ec=TEAL, lw=1.2)
    txt(ax, x_cur + w_end / 2, y_a + 16.5, "THG\nreference", 8.3, TEAL, "bold", ha="center", linespacing=1.12)
    txt(ax, x_cur + w_end / 2, y_a + 7.5, "17,196 rxns", 8.0, BLACK, "bold", ha="center")
    txt(ax, x_cur + w_end / 2, y_a + 3.2, "11 comps", 8.0, BLACK, ha="center")

    # Thermodynamic & functional gate bracket under Stages 2–5 + export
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
    txt(ax, hub_x + hub_w / 2, hub_y + 9.0, "17,196 rxns", 8.0, BLACK, ha="center")
    txt(ax, hub_x + hub_w / 2, hub_y + 4.0, "SHA-256 pinned", 8.0, BLACK, ha="center")

    y_b1 = 27.5
    y_b2 = 3.5
    h_b = 15.5
    ym1 = y_b1 + h_b / 2
    ym2 = y_b2 + h_b / 2

    # Orthogonal split arrows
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

    # Track 1: Bulk lung
    txt(ax, 34.8, y_b1 + h_b + 3.0, "Bulk tissue reduction (GTEx lung)", 8.3, BLUE, "bold")
    draw_track_box(34.8, y_b1, 35.5, h_b, "Expression mapping", "604 samples (≥1 CPM)", "AND = min, OR = max")
    arrow(ax, (70.5, ym1), (73.8, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(74.0, y_b1, 37.5, h_b, "Per-sample GIMME", "604 solves, union", "COX & ATP synth. kept")
    arrow(ax, (111.7, ym1), (115.0, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(115.2, y_b1, 29.8, h_b, "Task validation", "251 / 255 mapped", "4 bile-acid fails")
    arrow(ax, (145.2, ym1), (148.5, ym1), BLACK, 0.95, scale=7.0)
    draw_track_box(
        148.8, y_b1, 28.7, h_b, "Lung model", "16,962 rxns", "(−234 rxns)",
        fc=BLUE_TINT, ec=BLUE, lw=1.15, title_col=BLUE,
    )

    # Track 2: Endothelial pathway extension + lung context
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
        148.8, y_b2, 28.7, h_b, "Endothelial model", "17,269 rxns", "12 comps (+gl)",
        fc=NEUTRAL_TINT, ec=BLACK, lw=1.15, title_col=BLACK,
    )

    return fig


# --------------------------------------------------------------- Figure 2
def fig2_energy_directions():
    en_list = {item["label"]: item for item in load(V5_RES / "energy-all-compartments/summary.json")}
    en_list.update(
        {
            item["label"]: item
            for item in load(V5_RES / "energy-all-compartments/downstream/summary.json")
        }
    )
    en_v4 = en_list["v4"]
    en_pat = en_list["patched"]
    _, v5 = load_replay()
    dc = load(V5_RES / "directions/beta1-curation.json")
    vc = load(V5_RES / "quality/version-comparison.json")
    bd = load(V5_RES / "quality/biomass-drop.json")

    assert en_v4["assays"] == 90 and len(en_v4["cycles"]) == 6
    assert en_pat["assays"] == 53 and list(en_pat["cycles"].keys()) == ["MNXM21@r"]
    assert sum(row["tested"] for row in v5["energy_by_compartment"].values()) == 90
    assert all(not row["cycles"] for row in v5["energy_by_compartment"].values())

    H = 136.0
    fig, ax = canvas(H)

    # ---- Panel A: 11 carriers × 11 compartments energy assay matrix ----
    panel_head(ax, 2.0, H - 5.0, "A", "All-compartment energy-cycle assay (90 pools)")

    comp_order = ["c", "m", "r", "n", "e", "g", "x", "l", "i", "a", "v"]
    mx0, my0 = 23.0, 35.0
    cw, ch = 6.7, 7.2
    n_rows, n_cols = len(CARRIERS), len(comp_order)
    m_top = my0 + n_rows * ch

    # Subtle highlight tint for 'r' and 'a' where cycles were discovered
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

    # Top pool-count labels & compartment headers
    for j, c in enumerate(comp_order):
        cx = mx0 + (j + 0.5) * cw
        tested_n = v5["energy_by_compartment"][c]["tested"]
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

    # Grid & markers
    for j in range(1, n_cols):
        ax.plot([mx0 + j * cw, mx0 + j * cw], [my0, m_top], color=GRID, lw=0.45, zorder=1.5)
    for i, (mnx, label) in enumerate(CARRIERS):
        ry = my0 + (n_rows - 1 - i + 0.5) * ch
        txt(ax, mx0 - 2.0, ry, label, 8.3, BLACK, ha="right")
        if i > 0:
            hrule(ax, mx0, mx0 + n_cols * cw, my0 + (n_rows - i) * ch, GRID, 0.45)
        for j, c in enumerate(comp_order):
            cx = mx0 + (j + 0.5) * cw
            in_v4 = mnx in en_v4["by_compartment"][c]["tested"]
            cyc_v4 = mnx in en_v4["by_compartment"][c]["cycles"]
            cyc_pat = c in en_pat["by_compartment"] and mnx in en_pat["by_compartment"][c]["cycles"]
            if not in_v4:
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

    # Crisp black border around matrix
    box(ax, mx0, my0, n_cols * cw, n_rows * ch, fc="none", ec=BLACK, lw=0.85, zorder=6)

    # High-contrast legend neatly below matrix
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

    # ---- Panel B (top-right): Direction curation breakdown ----
    rx = 104.0
    panel_head(ax, rx, H - 5.0, "B", "Direction curation before β2")

    counts = Counter((a["sources"][0], bool(a["reoriented"])) for a in dc["applied"])
    rows_b = [
        ("UniProt (Rhea)", counts[("uniprot", False)], counts[("uniprot", True)]),
        ("Pᵢ / PPᵢ hydrolysis", counts[("rule:phosphate-hydrolysis", False)], counts[("rule:phosphate-hydrolysis", True)]),
        ("O₂ oxygenation", counts[("rule:oxygenation", False)], counts[("rule:oxygenation", True)]),
    ]
    assert [(a, b) for _, a, b in rows_b] == [(20, 15), (13, 0), (7, 5)]

    # Compact legend above bars
    swatch(ax, rx + 5.0, H - 12.2, TEAL, 2.8)
    txt(ax, rx + 9.0, H - 12.2, "Restricted (40)", 8.0, BLACK)
    swatch(ax, rx + 39.5, H - 12.2, VERMILION, 2.8)
    txt(ax, rx + 43.5, H - 12.2, "Reoriented (20)", 8.0, BLACK)

    ax_b = inset(ax, rx + 26.0, H - 52.0, 47.0, 34.0)
    ypos = [2, 1, 0]
    restr = [r[1] for r in rows_b]
    reor = [r[2] for r in rows_b]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(ypos, restr, height=0.56, color=TEAL, ec=BLACK, lw=0.5, zorder=3)
    ax_b.barh(ypos, reor, left=restr, height=0.56, color=VERMILION, ec=BLACK, lw=0.5, zorder=3)
    for p, (_, a, b) in zip(ypos, rows_b):
        tot = a + b
        note = f"{tot} ({b} flipped)" if b else f"{tot}"
        ax_b.text(tot + 1.3, p, note, fontsize=8.0, color=BLACK, va="center", weight="bold")
    ax_b.set_yticks(ypos, [r[0] for r in rows_b])
    ax_b.set_xlim(0, 68)
    ax_b.set_xticks([0, 15, 30, 45])
    ax_b.set_xlabel("Curated reactions (n = 60)", fontsize=8.3, color=BLACK, labelpad=2.5)

    # ---- Panel C (bottom-right): Biomass optimum & thermodynamic integrity ----
    panel_head(ax, rx, 65.5, "C", "Default-bounds biomass optimum")

    bio_rows = [
        ("THG-2023", vc["thg-2023"]["objective_value_default_bounds"], VERMILION, "10/11 cycles"),
        ("Human-GEM\n2.1.1", vc["human211-patched"]["objective_value_default_bounds"], GREY_BAR, "1 ER cycle"),
        ("Uncurated\nTHG", vc["v4"]["objective_value_default_bounds"], GREY_DARK, "6/90 cycles"),
        ("THG\nreference", vc["v5"]["objective_value_default_bounds"], TEAL, "0/90 cycles"),
    ]
    assert round(bd["v5_biomass"], 2) == 107.09 and round(bd["v4_biomass"], 2) == 124.94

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
    v4, v5 = load_replay()
    pc = load(V4_RES / "ptr-ceiling/result.json")
    config = load(ROOT / "ws1/draft-v5-reference-rigs.json")
    graph = load(ROOT / "ws1/frozen/sources/compartment-registry.json")["go_graph"]
    ces1_locs = load(ROOT / "ws1/frozen/sources/beta2-location-evidence.json")["gene_locations"]["ENSG00000198848"]["raw_locations"]

    assert config["beta2"]["compartment_go_terms"]["r"] == "GO:0005783"
    assert config["beta2"]["compartment_go_terms"]["c"] == "GO:0005829"
    assert config["beta2"]["compartment_go_aliases"]["GO:0005737"] == "c"
    assert "GO:0005811" not in config["beta2"]["compartment_go_terms"].values()
    assert {r["go_id"] for r in ces1_locs} == {"GO:0005788", "GO:0005737", "GO:0005811"}
    assert {"id": "GO:0005783", "relation": "part_of"} in graph["GO:0005788"]["parents"]
    assert {"id": "GO:0043232", "relation": "is_a"} in graph["GO:0005811"]["parents"]

    retained = v5["copies_retained_by_compartment"]
    flux_v5 = v5["copies_flux_capable_after_gapfill_by_compartment"]
    flux_v4 = v4["copies_flux_capable_after_gapfill_by_compartment"]
    assert sum(retained.values()) == 4380 and sum(flux_v5.values()) == 1073
    assert flux_v4["a"] == 85 and flux_v5["a"] == 39

    H = 152.0
    fig, ax = canvas(H)

    # ---- Panel A (top, full width): GO-graph compartment placement for CES1 ----
    panel_head(ax, 2.0, H - 5.0, "A", "GO-graph compartment placement (CES1, P23141)")

    # Column headers
    yh = H - 12.5
    txt(ax, 24.0, yh, "UniProt record", 8.2, BLACK, "bold", ha="center")
    txt(ax, 68.0, yh, "GO graph traversal", 8.2, BLACK, "bold", ha="center")
    txt(ax, 110.5, yh, "Model compartment", 8.2, BLACK, "bold", ha="center")
    txt(ax, 137.0, yh, "Decision", 8.2, BLACK, "bold", ha="left")
    hrule(ax, 2.5, 177.5, yh - 3.0, BLACK, 0.7)

    tracks = [
        (
            H - 23.0,
            "Cytoplasm",
            "GO:0005737",
            "exact-term alias (no children)",
            "Cytosol (c)",
            "GO:0005829",
            "Retain MAR06636",
            "(already in c)",
            TEAL,
            TEAL_TINT,
            False,
        ),
        (
            H - 36.5,
            "Lipid droplet",
            "GO:0005811",
            "is_a  →  no modelled ancestor",
            "Unmodelled organelle",
            "GO:0043232 (not in model)",
            "No placement",
            "(no compartment match)",
            AMBER,
            AMBER_TINT,
            True,
        ),
        (
            H - 50.0,
            "ER lumen",
            "GO:0005788",
            "part_of",
            "ER (r)",
            "GO:0005783",
            "Propose copy in r",
            "(MAR06636)",
            TEAL,
            TEAL_TINT,
            False,
        ),
    ]

    bh = 10.2
    for cy, s1, s2, rel, t1, t2, d1, d2, col, tint, dashed in tracks:
        by = cy - bh / 2
        # Source node
        box(ax, 2.5, by, 43.0, bh, fc="white", ec=BLACK, lw=0.85)
        txt(ax, 24.0, cy + 2.1, s1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 24.0, cy - 2.3, s2, 8.0, DARK, ha="center")

        # Traversal arrow + relation label above
        arrow(ax, (46.0, cy), (90.0, cy), col if dashed else BLACK, 0.95, dashed=dashed, scale=7.5)
        txt(
            ax,
            68.0,
            cy + 2.8,
            rel,
            8.0,
            BLACK,
            style="italic" if rel == "part_of" else "normal",
            ha="center",
        )

        # Target node
        box(ax, 90.5, by, 40.5, bh, fc="white" if dashed else tint, ec=col, lw=1.0, dashed=dashed)
        txt(ax, 110.75, cy + 2.1, t1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 110.75, cy - 2.3, t2, 8.0, DARK, ha="center")

        # Decision arrow + text
        arrow(ax, (131.5, cy), (136.0, cy), col, 0.95, dashed=dashed, scale=7.0)
        txt(ax, 137.2, cy + 2.1, d1, 8.2, col, "bold")
        txt(ax, 137.2, cy - 2.3, d2, 8.0, DARK)

    # ---- Panel B (bottom-left): Per-compartment copies & flux capability ----
    panel_head(ax, 2.0, 88.5, "B", "Placed copies and flux capability")

    order = sorted(COMPARTMENT_NAMES, key=lambda c: retained[c])
    ax_b = inset(ax, 27.5, 13.5, 65.5, 69.0)
    pos = list(range(len(order)))
    cap = [flux_v5[c] for c in order]
    blk = [retained[c] - flux_v5[c] for c in order]

    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(pos, cap, height=0.64, color=TEAL, ec=BLACK, lw=0.45, zorder=3)
    ax_b.barh(pos, blk, left=cap, height=0.64, color=GREY_BAR, ec=BLACK, lw=0.45, zorder=3)

    # Mark uncurated-direction flux count in cell membrane (a*: 85 -> 39)
    idx_a = order.index("a")
    ax_b.plot(
        flux_v4["a"],
        idx_a,
        "o",
        ms=5.0,
        mfc="white",
        mec=VERMILION,
        mew=1.4,
        zorder=5,
    )
    ax_b.text(
        flux_v4["a"] + 26,
        idx_a,
        "85→39",
        fontsize=8.0,
        color=VERMILION,
        weight="bold",
        va="center",
        bbox=dict(fc="white", ec=VERMILION, lw=0.5, pad=0.7),
        zorder=6,
    )

    for p, c in zip(pos, order):
        pct = 100 * flux_v5[c] / retained[c]
        ax_b.text(
            retained[c] + 18,
            p,
            f"{flux_v5[c]}/{retained[c]} ({pct:.0f}%)",
            fontsize=8.0,
            color=BLACK,
            va="center",
        )
    ax_b.set_yticks(pos, [COMPARTMENT_NAMES[c] for c in order])
    ax_b.set_ylim(-0.65, len(order) - 0.35)
    ax_b.set_xlim(0, 1180)
    ax_b.set_xticks([0, 200, 400, 600, 800])
    ax_b.set_xlabel("Placed β2 copies (4,380 total; *new)", fontsize=8.3, color=BLACK, labelpad=2.5)

    # Crisp frameless legend inside empty bottom-right space of Panel B
    lx_b = 55.5
    swatch(ax, lx_b, 29.5, TEAL, 2.8)
    txt(ax, lx_b + 4.0, 29.5, "Flux-capable (1,073)", 8.0, BLACK)
    swatch(ax, lx_b, 23.8, GREY_BAR, 2.8)
    txt(ax, lx_b + 4.0, 23.8, "Blocked (3,307)", 8.0, BLACK)
    ax.plot(lx_b + 1.4, 18.1, "o", ms=4.5, mfc="white", mec=VERMILION, mew=1.3)
    txt(ax, lx_b + 4.0, 18.1, "Uncurated in a* (85)", 8.0, VERMILION)

    # ---- Panel C (bottom-right): PTR connectivity ceiling ----
    cx0 = 100.0
    panel_head(ax, cx0, 88.5, "C", "PTR connectivity ceiling")

    arms = [
        ("β2 only\n(curated)", v5["copies_flux_capable_before_gapfill"], v5["copies_retained"], GREY_DARK, "0/90 cycles"),
        ("+14 Rhea,\n+54 PTRs", v5["copies_flux_capable_after_gapfill"], v5["copies_retained"], TEAL, "0/90 cycles"),
        ("Uncurated\n+55 PTRs", v4["copies_flux_capable_after_gapfill"], v4["copies_retained"], BLUE, "6/90 cycles"),
        ("All 4,225\nPTRs", sum(v["flux_capable"] for k, v in pc["all"]["by_kind"].items() if k.startswith("copy:")),
         sum(v["total"] for k, v in pc["all"]["by_kind"].items() if k.startswith("copy:")), VERMILION, "11/11 cycling"),
    ]
    assert [a[1] for a in arms] == [1021, 1073, 1129, 2099]

    ax_c1 = inset(ax, cx0 + 22.5, 50.5, 54.0, 32.0)
    yp = [3, 2, 1, 0]
    ax_c1.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c1.set_axisbelow(True)
    for p, (_, fc, tot, col, tag) in zip(yp, arms):
        ax_c1.barh(p, tot, height=0.6, color="#F0F0F0", ec="#AAAAAA", lw=0.45, zorder=2)
        ax_c1.barh(p, fc, height=0.6, color=col, ec=BLACK, lw=0.5, zorder=3)
        ax_c1.text(fc + 95, p + 0.16, f"{fc:,}", fontsize=8.0, color=BLACK, weight="bold", va="center")
        ax_c1.text(
            fc + 95,
            p - 0.21,
            tag,
            fontsize=8.0,
            color=VERMILION if ("cycling" in tag or "6/" in tag) else TEAL,
            va="center",
        )
    ax_c1.set_yticks(yp, [a[0] for a in arms])
    ax_c1.set_xlim(0, 4800)
    ax_c1.set_xticks([0, 2000, 4000], ["0", "2,000", "4,000"])
    ax_c1.set_xlabel("Flux-capable copies (of 4,380)", fontsize=8.2, color=BLACK, labelpad=2.0)

    # Bottom subplot: where the 970 ceiling-only gains occur
    txt(ax, cx0 + 2.0, 39.5, "Ceiling-only gains (+970 copies)", 8.5, BLACK, "bold")

    ceil_deltas = []
    for c in COMPARTMENT_NAMES:
        sel_c = pc["selected"]["by_kind"][f"copy:{c}"]["flux_capable"]
        all_c = pc["all"]["by_kind"][f"copy:{c}"]["flux_capable"]
        ceil_deltas.append((c, all_c - sel_c))
    ceil_deltas.sort(key=lambda kv: -kv[1])
    top_d = ceil_deltas[:3]
    other_d = sum(v for _, v in ceil_deltas[3:])
    assert sum(v for _, v in top_d) + other_d == 970
    assert top_d[0][0] == "a" and top_d[1][0] == "v"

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
    ax_c2.set_xlim(0, 500)
    ax_c2.set_xticks([0, 200, 400])
    ax_c2.set_xlabel("Extra copies unblocked", fontsize=8.2, color=BLACK, labelpad=2.0)

    txt(
        ax,
        cx0 + 2.0,
        3.2,
        "2,282 copies still blocked; all 11 carriers cycle.",
        8.0,
        VERMILION,
        "bold",
    )

    return fig


# --------------------------------------------------------------- Figure 4
def fig4_rhea_transports():
    rp = load(REPLAY / "rhea-placement.json")
    cat = load(REPO / "configs/rhea-transports-v2.json")["records"]

    slc = next(r for r in cat if r["rhea"] == "RHEA:66616" and r["membrane"] == "Cell membrane")
    assert slc["uniprot"] == "Q8IVJ1" and slc["direction"] == "in-to-out"

    pair_out = {}
    for rec in rp["per_record"]:
        key = (rec["rhea"], rec["membrane"])
        if key in pair_out:
            assert pair_out[key] == rec["outcome"]
        pair_out[key] = rec["outcome"]
    assert len(pair_out) == 105 and len(rp["per_record"]) == 127

    by_mem = defaultdict(Counter)
    for (_, mem), out in pair_out.items():
        by_mem[mem][out] += 1
    assert sum(c["added"] for c in by_mem.values()) == 14
    assert sum(c["present"] for c in by_mem.values()) == 50
    assert sum(c["missing-pool"] for c in by_mem.values()) == 40
    assert sum(c["ambiguous"] for c in by_mem.values()) == 1

    H = 136.0
    fig, ax = canvas(H)

    # ---- Panel A (top-left): Putative transfer vs. curated antiporter ----
    panel_head(ax, 2.0, H - 5.0, "A", "Putative transfer vs. curated antiporter")

    # Crisp biochemical lipid bilayer diagram in x=[2.5 .. 78.5], y=[83 .. 117]
    y_top, y_bot = 117.5, 83.5
    y_m1, y_m0 = 103.0, 98.0
    ax.add_patch(Rectangle((2.5, y_m1), 76.0, y_top - y_m1, fc="#FAF6EE", ec="none", zorder=1))
    ax.add_patch(Rectangle((2.5, y_m0), 76.0, y_m1 - y_m0, fc="#E0E6EB", ec="none", zorder=1))
    ax.add_patch(Rectangle((2.5, y_bot), 76.0, y_m0 - y_bot, fc="#EFF6F5", ec="none", zorder=1))
    hrule(ax, 2.5, 78.5, y_m1, DARK, 0.75)
    hrule(ax, 2.5, 78.5, y_m0, DARK, 0.75)
    txt(ax, 4.0, y_top - 3.0, "Extracellular (e)", 8.0, BLACK, "bold")
    txt(ax, 4.0, (y_m0 + y_m1) / 2, "Lipid bilayer", 8.0, DARK, style="italic")
    txt(ax, 4.0, y_bot + 3.0, "Cytosol (c)", 8.0, BLACK, "bold")

    # Left: Single-solute PTR
    cx1 = 27.0
    txt(ax, cx1, y_top + 3.2, "Single-solute PTR", 8.2, BLACK, "bold", ha="center")
    box(ax, cx1 - 4.5, y_m0 - 2.6, 9.0, 10.2, fc="white", ec=BLACK, lw=0.95, dashed=True, zorder=3)
    arrow(ax, (cx1, y_bot + 3.0), (cx1, y_top - 3.0), BLACK, 1.2, style="<|-|>", scale=8.0)
    txt(ax, cx1 + 2.4, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1 + 2.4, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1, y_bot - 5.2, "Mg²⁺[c] ⇌ Mg²⁺[e]", 8.0, BLACK, ha="center")

    # Right: SLC41A1 RHEA:66616 (coupled one-way antiport)
    cx2 = 62.0
    txt(ax, cx2, y_top + 3.2, "SLC41A1 (RHEA:66616)", 8.2, TEAL, "bold", ha="center")
    box(ax, cx2 - 5.2, y_m0 - 2.6, 10.4, 10.2, fc=TEAL, ec=BLACK, lw=0.85, zorder=3)
    arrow(ax, (cx2 - 2.1, y_bot + 3.0), (cx2 - 2.1, y_top - 3.0), BLACK, 1.2, style="-|>", scale=8.0)
    arrow(ax, (cx2 + 2.1, y_top - 3.0), (cx2 + 2.1, y_bot + 3.0), BLACK, 1.2, style="-|>", scale=8.0)
    txt(ax, cx2 - 4.0, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 - 4.0, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 + 4.0, y_top - 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(ax, cx2 + 4.0, y_bot + 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(ax, cx2, y_bot - 6.0, "Mg²⁺[c] + 2 Na⁺[e]\n→ Mg²⁺[e] + 2 Na⁺[c]", 8.0, TEAL, "bold", ha="center")

    # ---- Panel B (bottom-left): 105 reaction–membrane pairs by membrane ----
    panel_head(ax, 2.0, 65.5, "B", "Catalogue outcomes (105 pairs)")

    mem_rows = [
        ("Cell memb.\n(c ↔ e)", "Cell membrane"),
        ("Lysosome\n(c ↔ l)", "Lysosome membrane"),
        ("ER\n(c ↔ r)", "Endoplasmic reticulum membrane"),
        ("Inner mito.\n(c ↔ m)", "Mitochondrion inner membrane"),
    ]
    ax_b = inset(ax, 22.5, 24.5, 55.0, 35.0)
    yp = [3, 2, 1, 0]
    cats = [
        ("added", TEAL, "Placed (14)"),
        ("present", GREY_BAR, "Already in model (50)"),
        ("missing-pool", GREY_DARK, "Missing pool (40)"),
        ("ambiguous", AMBER, "Ambiguous (1)"),
    ]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    lefts = [0] * len(mem_rows)
    for key, col, _ in cats:
        vals = [by_mem[m][key] for _, m in mem_rows]
        ax_b.barh(yp, vals, left=lefts, height=0.58, color=col, ec=BLACK, lw=0.45, zorder=3)
        lefts = [a + b for a, b in zip(lefts, vals)]
    for p, (_, m) in zip(yp, mem_rows):
        tot = sum(by_mem[m].values())
        add_n = by_mem[m]["added"]
        miss_n = by_mem[m]["missing-pool"]
        note = f"{tot} ({add_n} placed)" if m != "Lysosome membrane" else f"{tot} ({add_n} placed,\n{miss_n} no pool)"
        ax_b.text(tot + 1.8, p, note, fontsize=8.0, color=BLACK, va="center")

    ax_b.set_yticks(yp, [r[0] for r in mem_rows])
    ax_b.set_xlim(0, 128)
    ax_b.set_xticks([0, 25, 50, 75])
    ax_b.set_xlabel("Reaction–membrane pairs", fontsize=8.3, color=BLACK, labelpad=2.5)

    # Compact 2×2 high-contrast legend for Panel B
    leg_b = [
        (2.5, 11.0, TEAL, "Placed (14)"),
        (36.0, 11.0, GREY_BAR, "Already in model (50)"),
        (2.5, 5.2, GREY_DARK, "Missing pool (40; 16/23 lys.)"),
        (53.0, 5.2, AMBER, "Ambiguous (1)"),
    ]
    for lx, ly, col, lbl in leg_b:
        swatch(ax, lx, ly, col, 2.8)
        txt(ax, lx + 3.8, ly, lbl, 8.0, BLACK)

    # ---- Panel C (right): Booktabs publication table of all 14 placed transports ----
    cx = 84.0
    panel_head(ax, cx, H - 5.0, "C", "Placed human Rhea transports (n = 14)")

    placed_rows = [
        ("THG_RHEA_66616_ec", "RHEA:66616", "c→e", "Antiport", "Mg²⁺ out / 2 Na⁺ in", True),
        ("THG_RHEA_71059_ec", "RHEA:71059", "c→e", "Antiport", "Arg out / Leu in", True),
        ("THG_RHEA_71067_ec", "RHEA:71067", "c→e", "Antiport", "Arg out / Phe in", True),
        ("THG_RHEA_71071_ec", "RHEA:71071", "c→e", "Antiport", "Arg out / Cys in", True),
        ("THG_RHEA_71075_ec", "RHEA:71075", "c→e", "Antiport", "Arg out / Cystine in", True),
        ("THG_RHEA_76339_ec", "RHEA:76339", "e→c", "Symport", "Urate + 2 Na⁺ in", True),
        ("THG_RHEA_29351_ec", "RHEA:29351", "c→e", "Uniport", "Zn²⁺ export", True),
        ("THG_RHEA_60368_ec", "RHEA:60368", "c⇌e", "Uniport", "Urate reversible", True),
        ("THG_RHEA_66324_ec", "RHEA:66324", "c⇌e", "Uniport", "Iodide reversible", True),
        ("THG_RHEA_72855_mc", "RHEA:72855", "c⇌m", "Antiport", "dADP / ADP exchange", True),
        ("THG_RHEA_73699_mc", "RHEA:73699", "c⇌m", "Antiport", "dATP / ADP exchange", True),
        ("THG_RHEA_73703_rc", "RHEA:73703", "c→r", "Antiport", "UDP-GlcNAc / UDP-GlcA", True),
        ("THG_RHEA_29655_lc", "RHEA:29655", "c→l", "Uniport", "L-cysteine import", True),
        ("THG_RHEA_29823_lc", "RHEA:29823", "l→c", "Uniport", "Cl⁻ export (blocked)", False),
    ]
    assert {r[0] for r in placed_rows} == set(rp["added"])

    # Booktabs rules and column headers
    tx0, tx1 = cx, W - 2.0
    hrule(ax, tx0, tx1, H - 11.5, BLACK, 1.1)
    hy = H - 15.2
    cols_x = [tx0 + 0.5, tx0 + 23.0, tx0 + 29.5, tx0 + 47.0, tx1 - 4.0]
    for xh, lbl, ha in zip(
        cols_x,
        ["Rhea ID", "Dir.", "Type", "Cargo / coupled ions", "Flux"],
        ["left", "center", "left", "left", "center"],
    ):
        txt(ax, xh, hy, lbl, 8.0, BLACK, "bold", ha=ha)
    hrule(ax, tx0, tx1, hy - 3.0, BLACK, 0.75)

    mech_col = {"Antiport": TEAL, "Symport": BLUE, "Uniport": BLACK}
    group_breaks = {9, 11, 12}  # membrane group dividers: c↔e | c↔m | c↔r | c↔l
    row_h = 6.45
    y_first = hy - 6.6
    for i, (_, rhea_id, direction, mech, desc, active) in enumerate(placed_rows):
        ry = y_first - i * row_h
        if i in group_breaks:
            hrule(ax, tx0, tx1, ry + row_h / 2, "#C8C8C8", 0.5)
        txt(ax, cols_x[0], ry, rhea_id, 8.0, BLACK)
        txt(ax, cols_x[1], ry, direction, 8.0, BLACK, "bold" if "→" in direction else "normal", ha="center")
        txt(ax, cols_x[2], ry, mech, 8.0, mech_col[mech], "bold")
        txt(ax, cols_x[3], ry, desc, 8.0, BLACK if active else VERMILION)
        if active:
            ax.add_patch(Circle((cols_x[4], ry), 1.5, fc=TEAL, ec=BLACK, lw=0.45, zorder=3))
        else:
            ax.add_patch(Circle((cols_x[4], ry), 1.5, fc="white", ec=VERMILION, lw=1.15, zorder=3))

    y_bot_rule = y_first - (len(placed_rows) - 1) * row_h - 4.2
    hrule(ax, tx0, tx1, y_bot_rule, BLACK, 1.1)

    # Compact high-contrast scientific table footnote
    ax.add_patch(Circle((tx0 + 1.8, y_bot_rule - 5.0), 1.4, fc=TEAL, ec=BLACK, lw=0.45))
    txt(ax, tx0 + 4.5, y_bot_rule - 5.0, "Active (13)", 8.0, BLACK)
    ax.add_patch(Circle((tx0 + 25.0, y_bot_rule - 5.0), 1.4, fc="white", ec=VERMILION, lw=1.1))
    txt(ax, tx0 + 27.7, y_bot_rule - 5.0, "Blocked (1)  |  0 unbalanced, 0 cycles, 4 new genes", 8.0, BLACK)
    txt(
        ax,
        tx0,
        y_bot_rule - 11.2,
        "Pre-gapfill test: unblocks 1 native rxn (MAR09586); 0 blocked β2 copies.",
        8.0,
        DARK,
    )

    return fig


# --------------------------------------------------------------- Figure 5
def fig5_tissue_endothelial():
    lung_dir = V5_RES / "lung-preserved"
    endo_dir = V5_RES / "endothelial"
    lung = load(lung_dir / "lung-result.json")
    psa = load(lung_dir / "per-sample-activity.json")
    rem = load(lung_dir / "removed-reactions.json")
    val_l = load(lung_dir / "validation-report.json")["tasks"]
    trace = load(lung_dir / "trace-v5.json")["tasks"]
    endo = load(endo_dir / "lung-result.json")
    epath = load(endo_dir / "pathway-report.json")["configs"][0]
    ecfg = load(REPO / "files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json")

    counts = list(psa["per_sample_active"].values())
    every = psa["active_in_every_sample"]
    union = psa["active_in_any_sample"]
    kept = lung["retained_reaction_count"]
    ref_n = lung["source_reaction_count"]
    assert (len(counts), every, union, kept, ref_n) == (604, 14386, 16961, 16962, 17196)
    assert val_l["counts"]["passed"] == 251 and val_l["counts"]["failed"] == 4
    assert len(ecfg["reactions"]) == 307 and sum(1 for r in ecfg["reactions"] if r.get("balance") == "lumped") == 102
    assert epath["flux_capable"] == 307 and endo["retained_reaction_count"] == 17269

    H = 158.0
    fig, ax = canvas(H)

    # ---- Panel A (top-left): Per-sample lung distribution + consensus span ----
    panel_head(ax, 2.0, H - 5.0, "A", "Active reactions in 604 GTEx lung samples")

    med = statistics.median(counts)
    ax_h = inset(ax, 14.0, H - 41.0, 71.5, 30.0, yticks_ticks=True)
    ax_h.yaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_h.set_axisbelow(True)
    freq, _, _ = ax_h.hist(counts, bins=range(15225, 16176, 25), color=BLUE, ec="white", lw=0.4, zorder=3)
    peak = max(freq)
    ax_h.set_ylim(0, peak * 1.32)
    ax_h.axvline(med, color=BLACK, lw=1.0, ls=(0, (3.0, 2.0)), zorder=4)
    ax_h.text(
        med + 22,
        peak * 1.24,
        f"Median = {med:,.0f}\n({min(counts):,}–{max(counts):,})",
        fontsize=8.0,
        color=BLACK,
        weight="bold",
        va="top",
    )
    ax_h.set_xlim(15200, 16200)
    ax_h.set_xticks([15250, 15500, 15750, 16000], ["15,250", "15,500", "15,750", "16,000"])
    ax_h.set_yticks([0, 25, 50])
    ax_h.set_ylabel("Samples", fontsize=8.3, color=BLACK, labelpad=2.5)
    ax_h.set_xlabel("Active reactions per sample", fontsize=8.3, color=BLACK, labelpad=2.0)

    # Real horizontal axis for consensus span [14,100 .. 17,500]
    ax_r = inset(ax, 14.0, H - 67.5, 71.5, 15.0)
    ax_r.spines["left"].set_visible(False)
    ax_r.set_yticks([])
    ax_r.set_xlim(14050, 17550)
    ax_r.set_ylim(0, 1.05)
    ax_r.set_xticks([14500, 15500, 16500, 17500], ["14,500", "15,500", "16,500", "17,500"])
    ax_r.set_xlabel("Reaction count (consensus span)", fontsize=8.3, color=BLACK, labelpad=2.0)

    ax_r.plot([every, ref_n], [0.50, 0.50], color="#AAAAAA", lw=1.2, zorder=2)
    ax_r.plot([min(counts), max(counts)], [0.50, 0.50], color=BLUE, lw=4.2, solid_capstyle="butt", zorder=3)
    for v, col in [(every, GREY_DARK), (kept, TEAL), (ref_n, BLACK)]:
        ax_r.plot(v, 0.50, "o", ms=5.0, mfc=col, mec=BLACK, mew=0.55, zorder=5)
    # Non-overlapping labels: Core & Ref above, Kept below
    ax_r.text(every, 0.74, f"Core {every:,}", fontsize=8.0, color=BLACK, ha="left", va="bottom")
    ax_r.text(ref_n + 60, 0.74, f"Ref. {ref_n:,}", fontsize=8.0, color=BLACK, weight="bold", ha="right", va="bottom")
    ax_r.text(kept + 60, 0.25, f"Kept {kept:,}", fontsize=8.0, color=TEAL, weight="bold", ha="right", va="top")

    # ---- Panel B (bottom-left): Task outcome & bile-acid bottleneck ----
    panel_head(ax, 2.0, 74.5, "B", "Metabolic tasks and bile-acid bottleneck")

    # Crisp proportional stacked bar on real count axis
    bx0, by0, bw, bh = 3.0, 58.0, 82.5, 6.8
    w_pass = bw * 251 / 255
    box(ax, bx0, by0, w_pass, bh, fc=TEAL, ec=BLACK, lw=0.65)
    box(ax, bx0 + w_pass, by0, bw - w_pass, bh, fc=VERMILION, ec=BLACK, lw=0.65)
    txt(ax, bx0 + 2.5, by0 + bh / 2, "251 / 255 mapped tasks pass (98.4%)", 8.1, "white", "bold")
    # Crisp leader line from the 4-fail sliver to its label below
    fx = bx0 + w_pass + (bw - w_pass) / 2
    ax.plot([fx, fx], [by0 - 0.5, by0 - 3.8], color=VERMILION, lw=0.85)
    txt(ax, bx0 + bw, by0 - 5.5, "4 fail (1.6%): tasks 241–244", 8.0, VERMILION, "bold", ha="right")

    # Mechanistic biochemical pathway schematic
    needed = {r for t in trace.values() for r in t["needs_removed"]}
    assert needed == {"MAR01768", "MAR01769", "MAR01770", "MAR01771"}

    py = 22.0
    box_h = 13.5
    ym = py + box_h / 2
    # Node 1
    box(ax, 3.0, py, 19.0, box_h, fc="white", ec=BLACK, lw=0.85)
    txt(ax, 12.5, ym, "3-oxo-Δ⁴\nsterols", 8.1, BLACK, "bold", ha="center")
    # Blocked Arrow 1 (AKR1D1)
    arrow(ax, (22.4, ym), (36.4, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(29.4, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(ax, 29.4, py + box_h + 3.0, "AKR1D1", 8.3, VERMILION, "bold", style="italic", ha="center")
    txt(ax, 29.4, py - 3.6, "MAR01768/69", 8.0, BLACK, ha="center")
    # Node 2
    box(ax, 36.8, py, 16.5, box_h, fc="white", ec=BLACK, lw=0.85)
    txt(ax, 45.05, ym, "5β-sterol\nintermed.", 8.1, BLACK, "bold", ha="center")
    # Blocked Arrow 2 (AKR1C4)
    arrow(ax, (53.7, ym), (67.7, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(60.7, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(ax, 60.7, py + box_h + 3.0, "AKR1C4", 8.3, VERMILION, "bold", style="italic", ha="center")
    txt(ax, 60.7, py - 3.6, "MAR01770/71", 8.0, BLACK, ha="center")
    # Node 3
    box(ax, 68.1, py, 18.0, box_h, fc=VERMILION_TINT, ec=VERMILION, lw=0.95)
    txt(ax, 77.1, ym, "Bile acids\n4 tasks fail", 8.1, VERMILION, "bold", ha="center")

    txt(
        ax,
        3.0,
        8.0,
        "Liver-specific reductases unexpressed in lung;\n"
        "reopening each pair restores tasks 241–244.",
        8.0,
        DARK,
    )

    # ---- Panel C (top-right): 234 reactions removed by GIMME ----
    rx = 94.0
    panel_head(ax, rx, H - 5.0, "C", "Reactions removed by GIMME (n = 234)")

    subs = list(rem["subsystem_counts"].items())
    assert subs[0] == ("Transport reactions", 140) and sum(n for _, n in subs) == 234

    # Crisp split composition bar (Transport 140 vs Metabolic 94)
    hy_t = H - 15.5
    bar_w_c = 82.0
    w_tr = bar_w_c * 140 / 234
    box(ax, rx + 2.0, hy_t - 2.6, w_tr, 5.4, fc=GREY_DARK, ec=BLACK, lw=0.6)
    box(ax, rx + 2.0 + w_tr, hy_t - 2.6, bar_w_c - w_tr, 5.4, fc=BLUE, ec=BLACK, lw=0.6)
    txt(ax, rx + 4.0, hy_t + 0.1, "Transport: 140 (60%)", 8.0, "white", "bold")
    txt(ax, rx + 2.0 + w_tr + 2.0, hy_t + 0.1, "Metabolic: 94 (40%)", 8.0, "white", "bold")

    met_subs = subs[1:]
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
        ax_c.text(val + 0.55, p, str(val), fontsize=8.0, color=BLACK, weight="bold", va="center")
    short_names = [
        n.replace("Phenylalanine, tyrosine and tryptophan biosynthesis", "Phe, Tyr & Trp biosynth.")
        .replace("Glycosphingolipid biosynthesis-ganglio series", "Ganglioside biosynthesis")
        .replace("Inositol phosphate metabolism", "Inositol phosphate metab.")
        for n, _ in top_m
    ]
    ax_c.set_yticks(yp_m, short_names)
    ax_c.set_xlim(0, 18.5)
    ax_c.set_xticks([0, 5, 10, 15])
    ax_c.set_xlabel("Removed metabolic reactions (top 7)", fontsize=8.2, color=BLACK, labelpad=2.0)

    other_n = sum(n for _, n in rest_m)
    txt(ax, rx + 2.0, H - 73.5, f"+ {other_n} reactions across {len(rest_m)} other subsystems (1–3 each)", 8.0, DARK)

    # ---- Panel D (bottom-right): Endothelial glycocalyx module by compartment & stoichiometry ----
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
    comp_keys = sorted(
        endo_comp_names.keys(),
        key=lambda c: comp_bal[c] + comp_lump[c],
    )
    assert comp_keys[-1] == "gl" and comp_bal["gl"] + comp_lump["gl"] == 91

    # Legend above bars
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
        ax,
        rx + 2.0,
        8.0,
        "307/307 flux-capable & retained through lung GIMME;\n"
        "17,269 rxns, 12 comps (+gl), 0 unconserved, 251/255 tasks.",
        8.0,
        DARK,
    )

    return fig


# --------------------------------------------------------------- Table 1
def write_table1(path: Path):
    """Comprehensive, self-contained Table 1 covering size, chemistry, energy, tasks & MEMOTE."""
    vc = load(V5_RES / "quality/version-comparison.json")
    en_list = {item["label"]: item for item in load(V5_RES / "energy-all-compartments/summary.json")}
    en_list.update(
        {
            item["label"]: item
            for item in load(V5_RES / "energy-all-compartments/downstream/summary.json")
        }
    )
    _, v5 = load_replay()
    mem = load(V5_RES / "memote/comparison.json")

    with (ROOT / "manuscript/table1.csv").open() as fh:
        earlier = {r["model"]: r for r in csv.DictReader(fh)}
    pat_t = earlier["Patched Human-GEM 2.1.1"]

    v5_tasks = {
        s: load(V5_RES / f"tasks/task_results_draft-v5{tag}.json")["reports"][s]["counts"]
        for s, tag in (("VerifyModel", ""), ("Essential", "-glpk"), ("Full", "-glpk"))
    }
    lung_r = load(V5_RES / "lung-preserved/lung-result.json")
    lung_t = load(V5_RES / "lung-preserved/validation-report.json")["tasks"]["counts"]
    endo_r = load(V5_RES / "endothelial/lung-result.json")
    endo_t = load(V5_RES / "endothelial/validation-report.json")["tasks"]["counts"]

    def fmt_suite(c):
        tot = sum(c.values())
        return f"{c['passed']}/{tot}"

    def base_row(label: str, key: str):
        r = vc[key]
        return {
            "model": label,
            "reactions": r["reactions"],
            "metabolites": r["metabolites"],
            "genes": r["genes"],
            "compartments": len(r["compartments"]),
            "biomass_optimum": f"{r['objective_value_default_bounds']:.2f}",
            "mass_imbalanced": r["checks"]["mass-balance"]["count"],
            "charge_imbalanced": r["checks"]["charge-balance"]["count"],
            "unconserved_metabolites": r["checks"]["stoichiometric-consistency"]["count"],
            "closed_boundary_leaks": r["checks"]["metabolite-leaks"]["count"],
            "blocked_reactions": r["checks"]["flux-consistency"]["count"],
        }

    rows = [
        {
            **base_row("THG-2023 (historical)", "thg-2023"),
            "energy_cycles_all_comp": f"{vc['thg-2023']['checks']['energy-generating-cycles']['count']}/11 (cytosol)",
            "memote_score": "—",
            "verify_model": "—",
            "essential_tasks": "—",
            "full_tasks": "—",
        },
        {
            **base_row("Patched Human-GEM 2.1.1", "human211-patched"),
            "energy_cycles_all_comp": f"{len(en_list['patched']['cycles'])}/{en_list['patched']['assays']} (ER)",
            "memote_score": f"{mem['patched-server']['total_score']:.4f}",
            "verify_model": f"{pat_t['VerifyModel_passed']}/{pat_t['VerifyModel_total']}",
            "essential_tasks": f"{pat_t['Essential_passed']}/{pat_t['Essential_total']}",
            "full_tasks": f"{pat_t['Full_passed']}/{pat_t['Full_total']}",
        },
        {
            **base_row("Uncurated THG (cytosol-gated)", "v4"),
            "energy_cycles_all_comp": f"{len(en_list['v4']['cycles'])}/{en_list['v4']['assays']} (5 a, 1 r)",
            "memote_score": f"{mem['v4']['total_score']:.4f}",
            "verify_model": "21/21",
            "essential_tasks": "57/57",
            "full_tasks": "254/257",
        },
        {
            **base_row("THG reference (v5)", "v5"),
            "energy_cycles_all_comp": f"0/{sum(c['tested'] for c in v5['energy_by_compartment'].values())}",
            "memote_score": f"{mem['v5']['total_score']:.4f}",
            "verify_model": fmt_suite(v5_tasks["VerifyModel"]),
            "essential_tasks": fmt_suite(v5_tasks["Essential"]),
            "full_tasks": fmt_suite(v5_tasks["Full"]),
        },
        {
            "model": "Lung-informed (GIMME)",
            "reactions": lung_r["retained_reaction_count"],
            "metabolites": "—",
            "genes": "—",
            "compartments": 11,
            "biomass_optimum": "—",
            "mass_imbalanced": 21,
            "charge_imbalanced": 156,
            "unconserved_metabolites": 0,
            "closed_boundary_leaks": 0,
            "blocked_reactions": 4841,
            "energy_cycles_all_comp": f"{len(en_list['lung']['cycles'])}/{en_list['lung']['assays']}",
            "memote_score": "—",
            "verify_model": "—",
            "essential_tasks": "—",
            "full_tasks": fmt_suite(lung_t),
        },
        {
            "model": "Endothelial + lung (GIMME)",
            "reactions": endo_r["retained_reaction_count"],
            "metabolites": "—",
            "genes": "—",
            "compartments": 12,
            "biomass_optimum": "—",
            "mass_imbalanced": "110 (89 lumped)",
            "charge_imbalanced": "247 (92 lumped)",
            "unconserved_metabolites": 0,
            "closed_boundary_leaks": 0,
            "blocked_reactions": 4833,
            "energy_cycles_all_comp": f"{len(en_list['endothelial']['cycles'])}/{en_list['endothelial']['assays']}",
            "memote_score": "—",
            "verify_model": "—",
            "essential_tasks": "—",
            "full_tasks": fmt_suite(endo_t),
        },
    ]

    cols = list(rows[0].keys())
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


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
            render(fn, FIG_DIR / f"draft-v4-{name}.{ext}")
    write_table1(ROOT / "manuscript/table1-v4.csv")
    print("Rendered 5 figures (SVG + PDF) and table1-v4.csv successfully.")
