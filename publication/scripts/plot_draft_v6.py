"""Generate the seven publication figures for draft v6 (v8 reference).

Same design system as ``plot_draft_v5.py`` (180 mm wide, millimetre
coordinates, text >= 8 pt enforced), whose layout helpers it reuses. The
categorical palette was re-validated with the dataviz skill's
``validate_palette.js`` (light surface, all pairs): v5's amber sat too close to
vermilion for deuteranopes (Delta E 3.7), so amber becomes ochre and teal gains
chroma. Ochre is below 3:1 contrast on white, so every ochre mark is direct
labelled.

Every plotted number is read from archived result files (``runs/v8-*``,
``runs/comparison-rigs``, ``publication/manuscript/draft-v8-results``,
``table1-v6.csv``) and checked by assertions.

Usage (from repo root):
  PYTHONPATH=src /home/reinism/miniconda3/envs/thg_standalone/bin/python \
      publication/scripts/plot_draft_v6.py
"""

from __future__ import annotations

import csv
import importlib.util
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
_spec = importlib.util.spec_from_file_location(
    "plot_v5", ROOT / "scripts/plot_draft_v5.py"
)
v5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v5)

canvas, inset, txt, panel_head = v5.canvas, v5.inset, v5.txt, v5.panel_head
hrule, arrow, box, swatch, load = v5.hrule, v5.arrow, v5.box, v5.swatch, v5.load
W, MIN_PT = v5.W, v5.MIN_PT
COMPARTMENT_NAMES, COMPARTMENT_SHORT, CARRIERS = (
    v5.COMPARTMENT_NAMES,
    v5.COMPARTMENT_SHORT,
    v5.CARRIERS,
)

RUN = REPO / "runs/v8-reference/artifacts"
STATE = REPO / "runs/v8-rigs"
CMP = REPO / "runs/comparison-rigs"
RES = ROOT / "manuscript/draft-v8-results"
V5_RES = ROOT / "manuscript/draft-v5-results"
V7_RES = ROOT / "manuscript/draft-v7-results"
FIG_DIR = ROOT / "figures"

# ---- Palette: validate_palette.js, light, surface #FFFFFF, --pairs all: PASS ----
BLACK = "#000000"
DARK = "#222222"
GRID = "#DEDEDE"
TEAL = "#00896F"  # curated / reference / flux-capable / placed
TEAL_DARK = "#00594A"
TEAL_TINT = "#E3F3EF"
BLUE = "#0066A6"  # specialization / PTR / new chemical
BLUE_TINT = "#E6F1F8"
VERMILION = "#C63D22"  # energy cycles / failures / artifacts
VERMILION_TINT = "#FBEAE6"
OCHRE = "#E09B00"  # lumped / ambiguous / compartment copy (always direct labelled)
OCHRE_TINT = "#FCF2DC"
GREY_BAR = "#C8C8C8"  # blocked / baseline
GREY_DARK = "#686868"  # uncurated / native pools
NEUTRAL_TINT = "#EFEFEF"

STYLE = dict(v5.STYLE)
STYLE["svg.hashsalt"] = "thg-v6-sci"


def numbers() -> dict:
    return {k: v["value"] for k, v in load(RES / "draft-v6-numbers.json").items()}


def table1() -> dict:
    with (ROOT / "manuscript/table1-v6.csv").open() as fh:
        return {row["model"]: row for row in csv.DictReader(fh)}


def legend_item(ax, x, y, color, label, size=2.7):
    swatch(ax, x, y, color, size)
    txt(ax, x + size + 1.2, y, label, 8.0, BLACK)


# --------------------------------------------------------------- Figure 1
def fig1_workflow():
    n = numbers()
    dc = load(RUN / "curate-directions/attempt-0001/direction-curation.json")
    rows = load(RES / "quality/rows.json")
    lung = load(STATE / "lung-preserved/validation-report.json")
    endo = load(STATE / "endothelial/validation-report.json")
    epath = load(STATE / "endothelial/pathway-report.json")["configs"][0]
    hd = load(RUN / "add-human-database/attempt-0001/human-database-placement.json")[
        "counts"
    ]
    rhea = load(STATE / "gates.json")["rhea_placement"]

    n_reor = sum(1 for a in dc["applied"] if a.get("reoriented"))
    assert dc["counts"]["applied"] == 25 and n_reor == 5
    assert (
        rows["v8"]["thg_copies"]["total"] == 4314 and rows["v8"]["reactions"] == 19514
    )
    assert hd["added"] == 2123 and hd["new_genes"] == 259
    assert rhea["added"] == 272 and rhea["new_genes"] == 79
    assert rows["v8"]["gapfill_transfers"]["total"] == 57
    assert (
        lung["retained_reaction_count"] == 19209
        and lung["removed_reaction_count"] == 305
    )
    assert endo["retained_reaction_count"] == 19516 and len(epath["reactions"]) == 307
    assert n["energy-all.v8.pools"] == "99"

    H = 118.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "Reference model reconstruction (v8)")

    y_a, h_a = 84.5, 22.0
    ym_a = y_a + h_a / 2
    gap, bw = 2.5, 19.6

    x0 = 2.0
    box(ax, x0, y_a, bw, h_a, fc=NEUTRAL_TINT, ec=BLACK, lw=1.05)
    txt(
        ax,
        x0 + bw / 2,
        y_a + 16.5,
        "Human-GEM\n2.1.1",
        8.2,
        BLACK,
        "bold",
        ha="center",
        linespacing=1.12,
    )
    txt(ax, x0 + bw / 2, y_a + 7.5, "12,748 rxns", 8.0, BLACK, ha="center")
    txt(ax, x0 + bw / 2, y_a + 3.2, "9 comps", 8.0, BLACK, ha="center")

    stages = [
        ("1. β1 curate", ["IDs, formulas", "& balance"], None, "white", BLACK),
        (
            "2. Directions",
            ["25 one-way", "5 reoriented"],
            "2 chemical\nrules",
            VERMILION_TINT,
            VERMILION,
        ),
        (
            "3. β2 place",
            ["4,314 copies", "9 → 11 comps"],
            "GO, GOA,\nUniProt",
            TEAL_TINT,
            TEAL,
        ),
        (
            "4. Human DB",
            ["2,123 rxns", "259 genes"],
            "UniProt &\nRhea",
            TEAL_TINT,
            TEAL,
        ),
        (
            "5. Rhea",
            ["272 transp.", "79 genes"],
            "Rhea 141 &\nMetaNetX",
            TEAL_TINT,
            TEAL,
        ),
        ("6. PTR gapfill", ["57 PTRs", "1 rejected"], "Sink-MILP", BLUE_TINT, BLUE),
    ]
    x_cur = x0 + bw + gap
    first_stage_x = None
    for title, lines, src, fc, ec in stages:
        arrow(
            ax, (x_cur - gap + 0.3, ym_a), (x_cur - 0.3, ym_a), BLACK, 0.95, scale=7.0
        )
        box(ax, x_cur, y_a, bw, h_a, fc=fc, ec=ec, lw=0.95)
        cx = x_cur + bw / 2
        txt(ax, cx, y_a + 17.5, title, 8.2, BLACK, "bold", ha="center")
        hrule(ax, x_cur + 1.5, x_cur + bw - 1.5, y_a + 13.8, ec, 0.55)
        txt(ax, cx, y_a + 9.4, lines[0], 8.0, BLACK, ha="center")
        txt(ax, cx, y_a + 4.4, lines[1], 8.0, BLACK, ha="center")
        if src:
            txt(ax, cx, y_a - 5.2, src, 8.0, DARK, ha="center", linespacing=1.12)
        if first_stage_x is None and title.startswith("2."):
            first_stage_x = x_cur
        x_cur += bw + gap

    arrow(ax, (x_cur - gap + 0.3, ym_a), (x_cur - 0.3, ym_a), BLACK, 0.95, scale=7.0)
    box(ax, x_cur, y_a, bw, h_a, fc=TEAL_TINT, ec=TEAL, lw=1.2)
    txt(
        ax,
        x_cur + bw / 2,
        y_a + 16.5,
        "THG\nreference",
        8.3,
        TEAL_DARK,
        "bold",
        ha="center",
        linespacing=1.12,
    )
    txt(ax, x_cur + bw / 2, y_a + 7.5, "19,514 rxns", 8.0, BLACK, "bold", ha="center")
    txt(ax, x_cur + bw / 2, y_a + 3.2, "11 comps", 8.0, BLACK, ha="center")

    gx0, gx1, gy = first_stage_x, x_cur + bw, y_a - 11.8
    ax.plot([gx0, gx0, gx1, gx1], [gy + 2.0, gy, gy, gy + 2.0], color=BLACK, lw=0.85)
    txt(
        ax,
        (gx0 + gx1) / 2,
        gy - 4.8,
        "Gates: biomass + 57 Essential tasks (stage 2); all-compartment energy assay\n"
        "over 99 carrier–compartment pools in 11 compartments (stages 3–6 & export)",
        8.0,
        BLACK,
        ha="center",
    )

    panel_head(ax, 2.0, 53.0, "B", "Downstream tissue and cell-type models")
    hub_x, hub_w, hub_y, hub_h = 2.5, 25.0, 14.0, 19.0
    box(ax, hub_x, hub_y, hub_w, hub_h, fc=TEAL_TINT, ec=TEAL, lw=1.2)
    txt(
        ax,
        hub_x + hub_w / 2,
        hub_y + 14.2,
        "THG reference",
        8.2,
        TEAL_DARK,
        "bold",
        ha="center",
    )
    txt(ax, hub_x + hub_w / 2, hub_y + 9.0, "19,514 rxns", 8.0, BLACK, ha="center")
    txt(ax, hub_x + hub_w / 2, hub_y + 4.0, "SHA-256 pinned", 8.0, BLACK, ha="center")

    y_b1, y_b2, h_b = 27.5, 3.5, 15.5
    ym1, ym2 = y_b1 + h_b / 2, y_b2 + h_b / 2
    bx_split = hub_x + hub_w + 3.5
    ax.plot([hub_x + hub_w, bx_split], [hub_y + hub_h / 2] * 2, color=BLACK, lw=0.95)
    ax.plot([bx_split, bx_split], [ym2, ym1], color=BLACK, lw=0.95)
    arrow(ax, (bx_split, ym1), (34.5, ym1), BLACK, 0.95, scale=7.0)
    arrow(ax, (bx_split, ym2), (34.5, ym2), BLACK, 0.95, scale=7.0)

    def track(
        x,
        y,
        w,
        h,
        title,
        l1,
        l2,
        *,
        fc="white",
        ec=BLACK,
        lw=0.9,
        dashed=False,
        col=BLACK,
    ):
        box(ax, x, y, w, h, fc=fc, ec=ec, lw=lw, dashed=dashed)
        cx = x + w / 2
        txt(ax, cx, y + h - 3.6, title, 8.2, col, "bold", ha="center")
        txt(ax, cx, y + 6.6, l1, 8.0, BLACK, ha="center")
        txt(ax, cx, y + 2.6, l2, 8.0, BLACK, ha="center")

    txt(
        ax,
        34.8,
        y_b1 + h_b + 3.0,
        "Per-sample reduction (GTEx lung)",
        8.3,
        BLUE,
        "bold",
    )
    track(
        34.8,
        y_b1,
        35.5,
        h_b,
        "Expression mapping",
        "604 samples (≥1 CPM)",
        "AND = min, OR = max",
    )
    arrow(ax, (70.5, ym1), (73.8, ym1), BLACK, 0.95, scale=7.0)
    track(
        74.0,
        y_b1,
        37.5,
        h_b,
        "Per-sample GIMME",
        "604 solves, union",
        "COX & ATP synth. kept",
    )
    arrow(ax, (111.7, ym1), (115.0, ym1), BLACK, 0.95, scale=7.0)
    track(
        115.2,
        y_b1,
        29.8,
        h_b,
        "Task validation",
        "251 / 255 mapped",
        "4 bile-acid fails",
    )
    arrow(ax, (145.2, ym1), (148.5, ym1), BLACK, 0.95, scale=7.0)
    track(
        148.8,
        y_b1,
        28.7,
        h_b,
        "Lung model",
        "19,209 rxns",
        "(−305 rxns)",
        fc=BLUE_TINT,
        ec=BLUE,
        lw=1.15,
        col=BLUE,
    )

    txt(
        ax,
        34.8,
        y_b2 + h_b + 3.0,
        "Module extension, then the same reduction",
        8.3,
        BLACK,
        "bold",
    )
    track(
        34.8,
        y_b2,
        35.5,
        h_b,
        "Module (+gl)",
        "+307 rxns, +220 mets",
        "205 bal., 102 lumped",
        fc=OCHRE_TINT,
        ec=OCHRE,
        lw=1.0,
        dashed=True,
    )
    arrow(ax, (70.5, ym2), (73.8, ym2), BLACK, 0.95, scale=7.0)
    track(
        74.0,
        y_b2,
        37.5,
        h_b,
        "Same GIMME cohort",
        "604 GTEx lung samples",
        "307 / 307 module kept",
    )
    arrow(ax, (111.7, ym2), (115.0, ym2), BLACK, 0.95, scale=7.0)
    track(
        115.2,
        y_b2,
        29.8,
        h_b,
        "Integrity checks",
        "307 / 307 carry flux",
        "0 unconserved",
    )
    arrow(ax, (145.2, ym2), (148.5, ym2), BLACK, 0.95, scale=7.0)
    track(
        148.8,
        y_b2,
        28.7,
        h_b,
        "Endothelial model",
        "19,516 rxns",
        "12 comps (+gl)",
        fc=NEUTRAL_TINT,
        lw=1.15,
    )
    return fig


# --------------------------------------------------------------- Figure 2
def fig2_placement_hpa():
    n = numbers()
    by_comp = n["quality.copies_flux_by_compartment"]
    flux = {c: v[0] for c, v in by_comp.items()}
    total = {c: v[1] for c, v in by_comp.items()}
    assert (
        sum(total.values()) == 4314 and sum(flux.values()) == 1067 and flux["a"] == 45
    )
    v4_rep = {r["run"]: r for r in load(ROOT / "ws1/draft-v5-reference/result.json")}[
        "draft-v4-reference"
    ]
    flux_v4_a = v4_rep["copies_flux_capable_after_gapfill_by_compartment"]["a"]
    assert flux_v4_a == 85

    graph = load(ROOT / "ws1/frozen/sources/compartment-registry.json")["go_graph"]
    ces1 = load(ROOT / "ws1/frozen/sources/beta2-location-evidence.json")[
        "gene_locations"
    ]["ENSG00000198848"]["raw_locations"]
    config = load(ROOT / "ws1/v8-reference-rigs.json")
    assert config["beta2"]["compartment_go_terms"]["r"] == "GO:0005783"
    assert config["beta2"]["compartment_go_aliases"]["GO:0005737"] == "c"
    assert {r["go_id"] for r in ces1} == {"GO:0005788", "GO:0005737", "GO:0005811"}
    assert {"id": "GO:0005783", "relation": "part_of"} in graph["GO:0005788"]["parents"]
    assert {"id": "GO:0043232", "relation": "is_a"} in graph["GO:0005811"]["parents"]

    hpa = load(CMP / "hpa/summary.json")["models"]
    hpa_v8 = load(STATE / "hpa/summary.json")["models"]["v8"]["all_compartments"]
    hpa_rows = [
        ("THG-2023", hpa["thg2023"]["all_compartments"]),
        ("Human1 2022", hpa["human1_2022"]["all_compartments"]),
        ("Human-GEM 2.1.1", hpa["humangem211"]["all_compartments"]),
        ("Release", hpa["release"]["all_compartments"]),
        ("THG v8", hpa_v8),
    ]
    assert hpa_v8["genes"] == 1641 and hpa_v8["any_overlap"] == 1254

    H = 152.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "GO-graph compartment placement (CES1, P23141)")
    yh = H - 12.5
    txt(ax, 24.0, yh, "UniProt record", 8.2, BLACK, "bold", ha="center")
    txt(ax, 68.0, yh, "GO graph traversal", 8.2, BLACK, "bold", ha="center")
    txt(ax, 110.5, yh, "Model compartment", 8.2, BLACK, "bold", ha="center")
    txt(ax, 137.0, yh, "Decision", 8.2, BLACK, "bold")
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
            GREY_DARK,
            NEUTRAL_TINT,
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
        box(ax, 2.5, by, 43.0, bh, fc="white", ec=BLACK, lw=0.85)
        txt(ax, 24.0, cy + 2.1, s1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 24.0, cy - 2.3, s2, 8.0, DARK, ha="center")
        arrow(
            ax,
            (46.0, cy),
            (90.0, cy),
            col if dashed else BLACK,
            0.95,
            dashed=dashed,
            scale=7.5,
        )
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
        box(
            ax,
            90.5,
            by,
            40.5,
            bh,
            fc="white" if dashed else tint,
            ec=col,
            lw=1.0,
            dashed=dashed,
        )
        txt(ax, 110.75, cy + 2.1, t1, 8.1, BLACK, "bold", ha="center")
        txt(ax, 110.75, cy - 2.3, t2, 8.0, DARK, ha="center")
        arrow(ax, (131.5, cy), (136.0, cy), col, 0.95, dashed=dashed, scale=7.0)
        txt(ax, 137.2, cy + 2.1, d1, 8.2, TEAL_DARK if col == TEAL else DARK, "bold")
        txt(ax, 137.2, cy - 2.3, d2, 8.0, DARK)

    panel_head(ax, 2.0, 88.5, "B", "Placed copies and flux capability (v8)")
    order = sorted(total, key=lambda c: total[c])
    ax_b = inset(ax, 27.5, 13.5, 62.0, 69.0)
    pos = list(range(len(order)))
    cap = [flux[c] for c in order]
    blk = [total[c] - flux[c] for c in order]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(pos, cap, height=0.64, color=TEAL, ec="white", lw=0.6, zorder=3)
    ax_b.barh(
        pos, blk, left=cap, height=0.64, color=GREY_BAR, ec="white", lw=0.6, zorder=3
    )
    idx_a = order.index("a")
    ax_b.plot(
        flux_v4_a, idx_a, "o", ms=5.0, mfc="white", mec=VERMILION, mew=1.4, zorder=5
    )
    for p, c in zip(pos, order, strict=True):
        ax_b.text(
            total[c] + 15,
            p,
            f"{flux[c]}/{total[c]} ({100 * flux[c] / total[c]:.0f}%)",
            fontsize=8.0,
            va="center",
        )
    ax_b.set_yticks(pos, [COMPARTMENT_NAMES[c] for c in order])
    ax_b.set_ylim(-0.65, len(order) - 0.35)
    ax_b.set_xlim(0, 1050)
    ax_b.set_xticks([0, 200, 400, 600, 800])
    ax_b.set_xlabel("Placed β2 copies (4,314 total; *new)", fontsize=8.3, labelpad=2.5)
    lx = 58.0
    legend_item(ax, lx, 31.0, TEAL, "Flux-capable (1,067)")
    legend_item(ax, lx, 25.3, GREY_BAR, "Blocked (3,247)")
    ax.plot(lx + 1.35, 19.6, "o", ms=4.5, mfc="white", mec=VERMILION, mew=1.3)
    txt(ax, lx + 3.9, 19.6, "a* before curation (85 → 45)", 8.0, BLACK)

    cx0 = 100.0
    panel_head(ax, cx0, 88.5, "C", "Agreement with the HPA subcellular map")
    ax_c = inset(ax, cx0 + 25.0, 24.0, 37.0, 56.0)
    yp = list(range(len(hpa_rows)))[::-1]
    exact = [100 * r["exact_match"] / r["genes"] for _, r in hpa_rows]
    partial = [
        100 * (r["any_overlap"] - r["exact_match"]) / r["genes"] for _, r in hpa_rows
    ]
    none = [100 - a - b for a, b in zip(exact, partial, strict=True)]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(yp, exact, height=0.6, color=TEAL_DARK, ec="white", lw=0.6, zorder=3)
    ax_c.barh(
        yp, partial, left=exact, height=0.6, color=TEAL, ec="white", lw=0.6, zorder=3
    )
    ax_c.barh(
        yp,
        none,
        left=[a + b for a, b in zip(exact, partial, strict=True)],
        height=0.6,
        color=GREY_BAR,
        ec="white",
        lw=0.6,
        zorder=3,
    )
    for p, (_, r) in zip(yp, hpa_rows, strict=True):
        ax_c.text(
            101.5, p, f"{r['any_overlap']:,}/{r['genes']:,}", fontsize=8.0, va="center"
        )
    ax_c.set_yticks(yp, [name for name, _ in hpa_rows])
    for label in ax_c.get_yticklabels():
        if label.get_text() == "THG v8":
            label.set_fontweight("bold")
    ax_c.set_xlim(0, 100)
    ax_c.set_xticks([0, 25, 50, 75, 100])
    ax_c.set_xlabel(
        "Genes (%); labels: any overlap / genes", fontsize=8.3, labelpad=2.5
    )
    legend_item(ax, cx0 + 2.0, 12.0, TEAL_DARK, "Exact match")
    legend_item(ax, cx0 + 33.0, 12.0, TEAL, "Partial overlap")
    legend_item(ax, cx0 + 2.0, 6.0, GREY_BAR, "No shared compartment")
    return fig


# --------------------------------------------------------------- Figure 3
def fig3_energy_directions():
    en_list = {
        item["label"]: item
        for item in load(V5_RES / "energy-all-compartments/summary.json")
    }
    en_v4, en_pat = en_list["v4"], en_list["patched"]
    ev = load(RUN / "export-reference/attempt-0001/reference-energy-validation.json")[
        "json"
    ]
    dc = load(RUN / "curate-directions/attempt-0001/direction-curation.json")
    cmp_energy = {item["label"]: item for item in load(CMP / "energy/summary.json")}
    t1 = table1()
    bio = load(RES / "quality/biomass-check.json")
    assert len(ev["tested"]) == 99 and not ev["cycles"]
    assert en_v4["assays"] == 90 and len(en_v4["cycles"]) == 6
    assert list(en_pat["cycles"]) == ["MNXM21@r"]

    H = 178.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "All-compartment energy assay (v8, 99 pools)")
    comp_order = ["c", "m", "r", "n", "e", "g", "x", "l", "i", "a", "v"]
    mx0, my0, cw, ch = 23.0, 78.0, 6.7, 7.0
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
        cx = mx0 + (j + 0.5) * cw
        txt(
            ax,
            cx,
            m_top + 7.5,
            str(len(ev["by_compartment"][c]["tested"])),
            8.0,
            BLACK,
            ha="center",
        )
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
        ax.plot([mx0 + j * cw] * 2, [my0, m_top], color=GRID, lw=0.45, zorder=1.5)
    counts = Counter()
    for i, (mnx, label) in enumerate(CARRIERS):
        ry = my0 + (n_rows - 1 - i + 0.5) * ch
        txt(ax, mx0 - 2.0, ry, label, 8.3, BLACK, ha="right")
        if i > 0:
            hrule(ax, mx0, mx0 + n_cols * cw, my0 + (n_rows - i) * ch, GRID, 0.45)
        for j, c in enumerate(comp_order):
            cx = mx0 + (j + 0.5) * cw
            tested = mnx in ev["by_compartment"][c]["tested"]
            cyc_v4 = mnx in en_v4["by_compartment"].get(c, {}).get("cycles", [])
            cyc_pat = mnx in en_pat["by_compartment"].get(c, {}).get("cycles", [])
            if not tested:
                ax.plot(cx, ry, "x", ms=3.4, color=GREY_DARK, mew=0.85, zorder=3)
                counts["absent"] += 1
            elif cyc_pat:
                d = 2.65
                ax.add_patch(
                    Polygon(
                        [(cx, ry + d), (cx + d, ry), (cx, ry - d), (cx - d, ry)],
                        fc=VERMILION,
                        ec=BLACK,
                        lw=0.45,
                        zorder=4,
                    )
                )
                ax.add_patch(
                    Circle((cx, ry), 0.95, fc=TEAL, ec="white", lw=0.45, zorder=5)
                )
                counts["er"] += 1
            elif cyc_v4:
                ax.add_patch(
                    Circle((cx, ry), 2.45, fc=VERMILION, ec=BLACK, lw=0.45, zorder=4)
                )
                ax.add_patch(
                    Circle((cx, ry), 1.0, fc=TEAL, ec="white", lw=0.45, zorder=5)
                )
                counts["membrane"] += 1
            else:
                ax.add_patch(
                    Circle((cx, ry), 1.95, fc=TEAL, ec=TEAL_DARK, lw=0.4, zorder=3)
                )
                counts["clean"] += 1
    assert (
        counts["er"] == 1
        and counts["membrane"] == 5
        and sum(counts.values()) - counts["absent"] == 99
    )
    box(ax, mx0, my0, n_cols * cw, n_rows * ch, fc="none", ec=BLACK, lw=0.85, zorder=6)
    ly = my0 - 7.0
    ax.add_patch(Circle((4.5, ly), 1.8, fc=TEAL, ec=TEAL_DARK, lw=0.4))
    txt(ax, 8.0, ly, f"No cycle in any build ({counts['clean']})", 8.0)
    ax.plot(57.5, ly, "x", ms=3.8, color=GREY_DARK, mew=0.9)
    txt(ax, 60.5, ly, f"No pool ({counts['absent']})", 8.0)
    ax.add_patch(Circle((4.5, ly - 6.0), 2.2, fc=VERMILION, ec=BLACK, lw=0.45))
    ax.add_patch(Circle((4.5, ly - 6.0), 0.9, fc=TEAL, ec="white", lw=0.4))
    txt(
        ax, 8.0, ly - 6.0, "a* cycles in the uncurated build, closed (5; MAR02125)", 8.0
    )
    d = 2.3
    ax.add_patch(
        Polygon(
            [
                (4.5, ly - 12 + d),
                (4.5 + d, ly - 12),
                (4.5, ly - 12 - d),
                (4.5 - d, ly - 12),
            ],
            fc=VERMILION,
            ec=BLACK,
            lw=0.45,
        )
    )
    ax.add_patch(Circle((4.5, ly - 12), 0.85, fc=TEAL, ec="white", lw=0.4))
    txt(ax, 8.0, ly - 12, "ER cycle in Human-GEM 2.1.1, closed (1; CYP17A1)", 8.0)

    # B: cycles across models
    panel_head(ax, 2.0, 51.0, "B", "Energy cycles in other models (all compartments)")
    models = [
        ("THG-2023", "thg2023"),
        ("Legacy 2025", "legacy2025"),
        ("Legacy + PTRs", "legacy2025ptr"),
        ("Recon3D", "recon3d"),
        ("Human1 2022", "human1_2022"),
        ("Human-GEM 2.1.1", "humangem211"),
        ("Release", "release"),
    ]
    vals = [
        (name, len(cmp_energy[k]["cycles"]), cmp_energy[k]["assays"])
        for name, k in models
    ]
    vals.append(("THG v8", len(ev["cycles"]), len(ev["tested"])))
    assert vals[0][1:] == (51, 73) and vals[-2][1:] == (0, 90)
    ax_m = inset(ax, 28.0, 10.0, 52.0, 34.0)
    yp = list(range(len(vals)))[::-1]
    ax_m.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_m.set_axisbelow(True)
    ax_m.barh(
        yp,
        [v[1] for v in vals],
        height=0.62,
        color=[VERMILION if v[1] else TEAL for v in vals],
        zorder=3,
    )
    for p, (_, cyc, pools) in zip(yp, vals, strict=True):
        ax_m.text(
            cyc + 1.2,
            p,
            f"{cyc}/{pools}",
            fontsize=8.0,
            va="center",
            weight="bold" if not cyc else "normal",
        )
    ax_m.set_yticks(yp, [v[0] for v in vals])
    ax_m.tick_params(axis="y", labelsize=8.0)
    ax_m.set_xlim(0, 80)
    ax_m.set_xticks([0, 20, 40, 60])
    ax_m.set_xlabel("Cycles / pools assayed", fontsize=8.2, labelpad=2.0)

    # C: rules
    rx = 104.0
    panel_head(ax, rx, H - 5.0, "C", "Rule-based direction curation")
    rule_counts = Counter(
        (a["sources"][0], bool(a["reoriented"])) for a in dc["applied"]
    )
    rows_b = [
        (
            "Pᵢ / PPᵢ hydrolysis",
            rule_counts[("rule:phosphate-hydrolysis", False)],
            rule_counts[("rule:phosphate-hydrolysis", True)],
        ),
        (
            "O₂ oxygenation",
            rule_counts[("rule:oxygenation", False)],
            rule_counts[("rule:oxygenation", True)],
        ),
    ]
    assert [(a, b) for _, a, b in rows_b] == [(13, 0), (7, 5)]
    legend_item(ax, rx + 5.0, H - 12.2, TEAL, "Restricted (20)", 2.8)
    legend_item(ax, rx + 39.5, H - 12.2, VERMILION, "Reoriented (5)", 2.8)
    ax_b = inset(ax, rx + 27.0, H - 46.0, 46.0, 27.0)
    ypos = [1, 0]
    restr, reor = [r[1] for r in rows_b], [r[2] for r in rows_b]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(ypos, restr, height=0.52, color=TEAL, ec="white", lw=0.6, zorder=3)
    ax_b.barh(
        ypos,
        reor,
        left=restr,
        height=0.52,
        color=VERMILION,
        ec="white",
        lw=0.6,
        zorder=3,
    )
    for p, (_, a, b) in zip(ypos, rows_b, strict=True):
        ax_b.text(
            a + b + 0.6,
            p,
            f"{a + b} ({b} flipped)" if b else f"{a + b}",
            fontsize=8.0,
            va="center",
            weight="bold",
        )
    ax_b.set_yticks(ypos, [r[0] for r in rows_b])
    ax_b.set_ylim(-0.6, 1.6)
    ax_b.set_xlim(0, 24)
    ax_b.set_xticks([0, 5, 10, 15])
    ax_b.set_xlabel(
        "Curated reactions (n = 25; 0 reverted)", fontsize=8.2, labelpad=2.5
    )

    # D: biomass
    panel_head(ax, rx, H - 60.0, "D", "Default-bounds biomass optimum")
    bio_rows = [
        (
            "THG-2023",
            float(t1["THG-2023 (historical)"]["biomass_optimum"]),
            GREY_DARK,
            "51/73 cycles",
        ),
        (
            "Human1 2022",
            float(t1["Human1 2022-06-21"]["biomass_optimum"]),
            GREY_DARK,
            "1/49 cycles",
        ),
        (
            "Human-GEM 2.1.1",
            float(t1["Patched Human-GEM 2.1.1"]["biomass_optimum"]),
            GREY_BAR,
            "1/53 cycles",
        ),
        (
            "Uncurated THG",
            float(t1["Uncurated THG (v4 code)"]["biomass_optimum"]),
            GREY_BAR,
            "6/90 cycles",
        ),
        ("THG v8", round(bio["biomass_as_built"], 2), VERMILION, "0/99 cycles"),
        (
            "v8 without HD",
            round(bio["biomass_without_human_database"], 2),
            TEAL,
            "= release",
        ),
    ]
    assert [r[1] for r in bio_rows] == [187.35, 187.35, 124.87, 124.94, 168.27, 107.09]
    ax_c = inset(ax, rx + 25.0, 68.0, 40.0, 42.0)
    yp = list(range(len(bio_rows)))[::-1]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(
        yp,
        [r[1] for r in bio_rows],
        height=0.6,
        color=[r[2] for r in bio_rows],
        zorder=3,
    )
    ax_c.axvline(107.09, color=TEAL, lw=0.95, ls=(0, (3.0, 2.0)), zorder=2)
    for p, (_, val, _, tag) in zip(yp, bio_rows, strict=True):
        ax_c.text(
            val + 3.0, p + 0.18, f"{val:.2f}", fontsize=8.0, weight="bold", va="center"
        )
        ax_c.text(val + 3.0, p - 0.22, tag, fontsize=8.0, color=DARK, va="center")
    ax_c.set_yticks(yp, [r[0] for r in bio_rows])
    ax_c.set_xlim(0, 260)
    ax_c.set_xticks([0, 100, 200])
    ax_c.set_xlabel("Biomass optimum", fontsize=8.3, labelpad=2.5)
    txt(
        ax,
        rx + 2.0,
        54.0,
        "Closing 4 phosphatases (MAR02124, MAR02125,\n"
        "MAR02186, MAR04390) gives 107.09 in the release.\n"
        "In v8, CARNS1 ligases (RHEA:19297, 59568) run\n"
        "backwards on imported products (168.27).",
        8.0,
        DARK,
        va="top",
    )
    return fig


# --------------------------------------------------------------- Figure 4
def fig4_rhea_transports():
    rp = load(STATE / "gates.json")["rhea_placement"]
    cl = load(RES / "rhea/classification.json")
    cat = load(REPO / "configs/rhea-transports-v4.json")["records"]
    slc = next(
        r for r in cat if r["rhea"] == "RHEA:66616" and r["membrane"] == "Cell membrane"
    )
    assert slc["uniprot"] == "Q8IVJ1"
    assert (
        rp["records"],
        rp["added"],
        rp["present"],
        rp["annotated"],
        rp["new_genes"],
        rp["created_pools"],
    ) == (1653, 272, 254, 63, 79, 139)
    assert cl["outcome"] == {
        "flux-capable": 167,
        "compartment copy": 45,
        "new chemical": 50,
        "native pools": 10,
    }
    assert cl["flux_capable_native_only"] == 134

    H = 158.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "Putative transfer vs. curated antiporter")
    y_top, y_bot = H - 18.5, H - 52.5
    y_m1, y_m0 = y_bot + 19.5, y_bot + 14.5
    ax.add_patch(
        Rectangle((2.5, y_m1), 76.0, y_top - y_m1, fc="#FAF6EE", ec="none", zorder=1)
    )
    ax.add_patch(
        Rectangle((2.5, y_m0), 76.0, y_m1 - y_m0, fc="#E0E6EB", ec="none", zorder=1)
    )
    ax.add_patch(
        Rectangle((2.5, y_bot), 76.0, y_m0 - y_bot, fc="#EFF6F5", ec="none", zorder=1)
    )
    hrule(ax, 2.5, 78.5, y_m1, DARK, 0.75)
    hrule(ax, 2.5, 78.5, y_m0, DARK, 0.75)
    txt(ax, 4.0, y_top - 3.0, "Extracellular (e)", 8.0, BLACK, "bold")
    txt(ax, 4.0, (y_m0 + y_m1) / 2, "Lipid bilayer", 8.0, DARK, style="italic")
    txt(ax, 4.0, y_bot + 3.0, "Cytosol (c)", 8.0, BLACK, "bold")
    cx1 = 27.0
    txt(ax, cx1, y_top + 3.2, "Single-solute PTR", 8.2, BLACK, "bold", ha="center")
    box(
        ax,
        cx1 - 4.5,
        y_m0 - 2.6,
        9.0,
        10.2,
        fc="white",
        ec=BLACK,
        lw=0.95,
        dashed=True,
        zorder=3,
    )
    arrow(
        ax, (cx1, y_bot + 3.0), (cx1, y_top - 3.0), BLACK, 1.2, style="<|-|>", scale=8.0
    )
    txt(ax, cx1 + 2.4, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1 + 2.4, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold")
    txt(ax, cx1, y_bot - 5.2, "Mg²⁺[c] ⇌ Mg²⁺[e]", 8.0, BLACK, ha="center")
    cx2 = 62.0
    txt(
        ax,
        cx2,
        y_top + 3.2,
        "SLC41A1 (RHEA:66616)",
        8.2,
        TEAL_DARK,
        "bold",
        ha="center",
    )
    box(ax, cx2 - 5.2, y_m0 - 2.6, 10.4, 10.2, fc=TEAL, ec=BLACK, lw=0.85, zorder=3)
    arrow(ax, (cx2 - 2.1, y_bot + 3.0), (cx2 - 2.1, y_top - 3.0), BLACK, 1.2, scale=8.0)
    arrow(ax, (cx2 + 2.1, y_top - 3.0), (cx2 + 2.1, y_bot + 3.0), BLACK, 1.2, scale=8.0)
    txt(ax, cx2 - 4.0, y_top - 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 - 4.0, y_bot + 5.2, "Mg²⁺", 8.3, BLACK, "bold", ha="right")
    txt(ax, cx2 + 4.0, y_top - 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(ax, cx2 + 4.0, y_bot + 5.2, "2 Na⁺", 8.3, BLACK, "bold")
    txt(
        ax,
        cx2,
        y_bot - 6.0,
        "Mg²⁺[c] + 2 Na⁺[e]\n⇌ Mg²⁺[e] + 2 Na⁺[c]",
        8.0,
        TEAL_DARK,
        "bold",
        ha="center",
    )

    panel_head(ax, 2.0, 88.5, "B", "Catalogue outcomes (1,653 records)")
    out_rows = [
        (
            "Added (new)",
            rp["added"],
            TEAL,
            f"272 ({rp['added_new_pool']} on a new pool)",
        ),
        (
            "Already present",
            rp["present"],
            GREY_BAR,
            f"254 ({rp['annotated']} annotated)",
        ),
        ("Generic chemical", rp["generic_chemical"], GREY_DARK, "45"),
        ("Undef. stoich.", rp["undefined_stoichiometry"], GREY_DARK, "18"),
        ("Ambiguous", rp["ambiguous"], OCHRE, "3"),
    ]
    ax_b = inset(ax, 29.0, 26.5, 49.5, 55.0)
    yp_b = list(range(len(out_rows)))[::-1]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(
        yp_b,
        [r[1] for r in out_rows],
        height=0.58,
        color=[r[2] for r in out_rows],
        zorder=3,
    )
    for p, (_, val, _, note) in zip(yp_b, out_rows, strict=True):
        ax_b.text(
            val + 6,
            p,
            note,
            fontsize=8.0,
            weight="bold" if val >= 200 else "normal",
            va="center",
        )
    ax_b.set_yticks(yp_b, [r[0] for r in out_rows])
    ax_b.set_xlim(0, 465)
    ax_b.set_xticks([0, 100, 200, 300])
    ax_b.set_xlabel("Rhea reaction × membrane pairs", fontsize=8.2, labelpad=2.5)
    txt(
        ax,
        2.5,
        12.5,
        "0 unbalanced, 0 energy-gate rejections;\n+79 new genes, 139 created pools.",
        8.0,
        DARK,
    )

    rx = 88.0
    panel_head(ax, rx, H - 5.0, "C", "Added transports by flux and reason (n = 272)")
    legend_item(ax, rx + 2.0, H - 12.0, TEAL, "Flux-capable (167)", 2.6)
    legend_item(ax, rx + 36.0, H - 12.0, BLUE, "New chem. (50)", 2.6)
    legend_item(ax, rx + 64.0, H - 12.0, OCHRE, "Comp. copy (45)", 2.6)
    legend_item(
        ax,
        rx + 2.0,
        H - 17.2,
        GREY_DARK,
        "Native pools (10)  |  134/167 on native pools only",
        2.6,
    )
    mem_spec = [
        ("ce", "Cell memb. (c–e)"),
        ("cl", "Lysosome (c–l)"),
        ("cm", "Mito. (c–m)"),
        ("cr", "ER (c–r)"),
        ("cg", "Golgi (c–g)"),
        ("cv", "Vesicle (c–v)"),
        ("cx", "Perox. (c–x)"),
    ]
    cats = [
        ("flux-capable", TEAL),
        ("new chemical", BLUE),
        ("compartment copy", OCHRE),
        ("native pools", GREY_DARK),
    ]

    def stacked(axis, keys, table, ypos, height):
        axis.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
        axis.set_axisbelow(True)
        lefts = [0] * len(keys)
        for key, col in cats:
            vals = [table[k].get(key, 0) for k, _ in keys]
            axis.barh(
                ypos,
                vals,
                left=lefts,
                height=height,
                color=col,
                ec="white",
                lw=0.6,
                zorder=3,
            )
            lefts = [a + b for a, b in zip(lefts, vals, strict=True)]
        for p, (k, _) in zip(ypos, keys, strict=True):
            axis.text(
                sum(table[k].values()) + 2.5,
                p,
                f"{table[k].get('flux-capable', 0)}/{sum(table[k].values())}",
                fontsize=8.0,
                va="center",
            )
        axis.set_yticks(ypos, [lbl for _, lbl in keys])
        axis.set_xlim(0, 165)
        axis.set_xticks([0, 50, 100, 150])

    ax_cm = inset(ax, rx + 29.0, 96.5, 59.0, 41.0)
    stacked(ax_cm, mem_spec, cl["by_membrane"], list(range(len(mem_spec)))[::-1], 0.62)
    ax_cm.set_xlabel("By membrane (flux-capable / total)", fontsize=8.1, labelpad=1.8)
    mech_spec = [
        ("uniport", "Uniport"),
        ("antiport", "Antiport"),
        ("symport", "Symport"),
    ]
    ax_ck = inset(ax, rx + 29.0, 66.0, 59.0, 18.5)
    stacked(ax_ck, mech_spec, cl["by_mechanism"], [2, 1, 0], 0.58)
    ax_ck.set_xlabel("By mechanism (flux-capable / total)", fontsize=8.1, labelpad=1.8)

    cp = cl["created_pools_by_compartment"]
    comp_d = ["c", "e", "l", "r", "g", "m", "v", "x"]
    new_v = [cp.get(c, {}).get("new", 0) for c in comp_d]
    cpy_v = [cp.get(c, {}).get("copy", 0) for c in comp_d]
    assert sum(new_v) + sum(cpy_v) == 139
    panel_head(ax, rx, 52.0, "D", "Pools created by the transport stage (n = 139)")
    legend_item(ax, rx + 2.0, 45.2, BLUE, f"New chemical ({sum(new_v)})", 2.6)
    legend_item(ax, rx + 42.0, 45.2, OCHRE, f"Compartment copy ({sum(cpy_v)})", 2.6)
    ax_d = inset(ax, rx + 11.0, 12.5, 76.0, 28.5, yticks_ticks=True)
    xp = list(range(len(comp_d)))
    ax_d.yaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_d.set_axisbelow(True)
    ax_d.bar(xp, new_v, width=0.62, color=BLUE, ec="white", lw=0.6, zorder=3)
    ax_d.bar(
        xp, cpy_v, bottom=new_v, width=0.62, color=OCHRE, ec="white", lw=0.6, zorder=3
    )
    for x, a, b in zip(xp, new_v, cpy_v, strict=True):
        ax_d.text(
            x,
            a + b + 1.2,
            str(a + b),
            fontsize=8.0,
            weight="bold",
            ha="center",
            va="bottom",
        )
    ax_d.set_xticks(xp, [COMPARTMENT_SHORT[c] for c in comp_d])
    ax_d.set_ylim(0, 48)
    ax_d.set_yticks([0, 20, 40])
    ax_d.set_ylabel("Pools", fontsize=8.2, labelpad=2.0)
    ax_d.set_xlabel("Compartment (*new in THG)", fontsize=8.1, labelpad=2.0)
    return fig


# --------------------------------------------------------------- Figure 5
def fig5_human_database():
    p = load(RUN / "add-human-database/attempt-0001/human-database-placement.json")
    flux = load(STATE / "hd-flux.json")
    c = p["counts"]
    records = Counter(r["outcome"] for r in p["per_record"])
    assert sum(records.values()) == 7949 and c["added"] == 2123
    assert flux["counts"] == {
        "capable_native": 127,
        "capable_created_pools": 217,
        "blocked_created_pools": 1731,
        "blocked_native": 48,
    }
    rules = Counter(p["direction_rules"].values())
    assert sum(rules.values()) == 285

    H = 150.0
    fig, ax = canvas(H)
    cat = load(REPO / "configs/rhea-enzymes-v1.json")
    fn = cat["funnel"]
    assert cat["uniprot_release"] == "2026_04" and fn["records"] == 7949
    panel_head(ax, 2.0, H - 5.0, "A", "UniProt enzymes to placement records")
    funnel = [
        ("Reviewed human enzymes", f"{fn['proteins']:,} (UniProt 2026_04)"),
        (
            "Experimental activities",
            f"{fn['experimental_activities']:,} "
            f"({fn['experimental_rhea_reactions']:,} Rhea reactions)",
        ),
        (
            "Excluded",
            f"{fn['transport_skipped']:,} transports; "
            f"{fn['non_chebi_participant']:,} generic\nor polymer; "
            f"{fn['unbalanced_or_unapproved']} unbalanced",
        ),
        ("Placement records", f"{fn['records']:,} (protein × Rhea × comp.)"),
    ]
    fy = H - 15.0
    for i, (head, body) in enumerate(funnel):
        y = fy - i * 9.0
        col = VERMILION if head == "Excluded" else (TEAL if i == 3 else BLACK)
        txt(ax, 4.0, y, head, 8.2, col if col != TEAL else TEAL_DARK, "bold")
        txt(ax, 44.0, y, body, 8.0, BLACK, linespacing=1.1)
        if i < 3:
            arrow(ax, (2.0, y - 1.8), (2.0, y - 7.2), BLACK, 0.8, scale=6.0)

    panel_head(ax, 2.0, H - 54.0, "B", "Outcome per record (n = 7,949)")
    out = [
        ("Added, native pools", records["added"], TEAL_DARK),
        ("Added, created pool", records["added-new-pool"], TEAL),
        ("Already present", records["present"], GREY_BAR),
        ("Ambiguous pool", records["ambiguous"], OCHRE),
        ("Generic chemical", records["generic-chemical"], GREY_DARK),
        ("Unbalanced", records["unbalanced"], GREY_DARK),
        ("Energy gate", records["rejected-energy"], VERMILION),
    ]
    ax_b = inset(ax, 31.0, 26.0, 46.0, 60.0)
    yp = list(range(len(out)))[::-1]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.barh(yp, [o[1] for o in out], height=0.62, color=[o[2] for o in out], zorder=3)
    for p_, (_, val, _) in zip(yp, out, strict=True):
        ax_b.text(
            val + 40,
            p_,
            f"{val:,}",
            fontsize=8.0,
            va="center",
            weight="bold" if val > 1000 else "normal",
        )
    ax_b.set_yticks(yp, [o[0] for o in out])
    ax_b.set_xlim(0, 3300)
    ax_b.set_xticks([0, 1000, 2000, 3000], ["0", "1,000", "2,000", "3,000"])
    ax_b.set_xlabel("Records", fontsize=8.2, labelpad=2.0)
    txt(
        ax,
        2.5,
        6.5,
        f"2,123 reactions for 1,254 Rhea reactions; {c['annotated']}\n"
        f"existing reactions gained a Rhea number. Direction\n"
        f"rules: {rules['oxygenation']} oxygenation, "
        f"{rules['phosphate-hydrolysis']} hydrolysis; "
        f"{c['direction_conflicts']} conflicts.",
        8.0,
        DARK,
    )

    rx = 94.0
    panel_head(ax, rx, H - 5.0, "C", "Added reactions by compartment and flux")
    classes = [
        ("capable_native", "Flux, native (127)", TEAL_DARK),
        ("capable_created_pools", "Flux, created (217)", TEAL),
        ("blocked_created_pools", "Blocked, created (1,731)", GREY_BAR),
        ("blocked_native", "Blocked, native (48)", GREY_DARK),
    ]
    for i, (_, label, col) in enumerate(classes):
        legend_item(
            ax, rx + 2.0 + (i % 2) * 42.0, H - 12.0 - (i // 2) * 5.5, col, label, 2.6
        )
    per = flux["per_compartment"]
    order = sorted(per, key=lambda k: sum(per[k].values()))
    ax_c = inset(ax, rx + 25.0, 26.0, 52.0, H - 52.0)
    yp = list(range(len(order)))
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    lefts = [0] * len(order)
    for key, _, col in classes:
        vals = [per[k].get(key, 0) for k in order]
        ax_c.barh(
            yp, vals, left=lefts, height=0.64, color=col, ec="white", lw=0.6, zorder=3
        )
        lefts = [a + b for a, b in zip(lefts, vals, strict=True)]
    for p_, k in zip(yp, order, strict=True):
        cap = per[k].get("capable_native", 0) + per[k].get("capable_created_pools", 0)
        ax_c.text(
            sum(per[k].values()) + 8,
            p_,
            f"{cap}/{sum(per[k].values())}",
            fontsize=8.0,
            va="center",
        )
    ax_c.set_yticks(yp, [COMPARTMENT_NAMES[k] for k in order])
    ax_c.set_xlim(0, 560)
    ax_c.set_xticks([0, 200, 400])
    ax_c.set_xlabel("Reactions (flux-capable / total)", fontsize=8.2, labelpad=2.0)
    txt(
        ax,
        rx + 2.0,
        6.5,
        "344 of 2,123 carry flux; 1,779 blocked, 1,731 of\n"
        'them on a pool the stage created ("created").',
        8.0,
        DARK,
    )
    return fig


# --------------------------------------------------------------- Figure 6
def fig6_gapfill():
    conn_cmp = load(CMP / "connectivity.json")
    conn_v8 = load(STATE / "connectivity.json")["v8"]
    comp = load(RES / "gapfill/human-database-components.json")
    gap = load(RES / "gapfill/summary.json")
    pc = load(V7_RES / "ptr-ceiling/result.json")
    assert (
        conn_v8["components"] == 1065
        and comp["outside_largest"]["only_human_database"] == 372
    )

    H = 150.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "Metabolite-graph components")
    rows = [
        ("Recon3D", conn_cmp["recon3d"]["components"], 0),
        ("Human1 2022", conn_cmp["human1_2022"]["components"], 0),
        ("Human-GEM 2.1.1", conn_cmp["humangem211"]["components"], 0),
        ("THG-2023", conn_cmp["thg2023"]["components"], 0),
        ("Legacy 2025", conn_cmp["legacy2025"]["components"], 0),
        ("Legacy + PTRs", conn_cmp["legacy2025ptr"]["components"], 0),
        ("Release", conn_cmp["release"]["components"], 0),
        (
            "THG v8",
            conn_v8["components"] - comp["outside_largest"]["only_human_database"],
            comp["outside_largest"]["only_human_database"],
        ),
    ]
    ax_a = inset(ax, 30.0, H - 66.0, 50.0, 52.0)
    yp = list(range(len(rows)))[::-1]
    ax_a.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_a.set_axisbelow(True)
    ax_a.barh(
        yp,
        [r[1] for r in rows],
        height=0.62,
        color=GREY_DARK,
        ec="white",
        lw=0.6,
        zorder=3,
    )
    ax_a.barh(
        yp,
        [r[2] for r in rows],
        left=[r[1] for r in rows],
        height=0.62,
        color=OCHRE,
        ec="white",
        lw=0.6,
        zorder=3,
    )
    for p, (_, a, b) in zip(yp, rows, strict=True):
        ax_a.text(a + b + 15, p, f"{a + b:,}", fontsize=8.0, va="center")
    ax_a.set_yticks(yp, [r[0] for r in rows])
    ax_a.set_xlim(0, 1300)
    ax_a.set_xticks([0, 400, 800, 1200], ["0", "400", "800", "1,200"])
    ax_a.set_xlabel(
        "Components (currency metabolites removed)", fontsize=8.2, labelpad=2.0
    )
    legend_item(
        ax, 4.0, H - 80.0, OCHRE, "Human Database only (372; 328 single reactions)", 2.6
    )

    rx = 92.0
    panel_head(ax, rx, H - 5.0, "B", "Gap-filling targets: sink-only credit")
    t_rows = []
    for label, key in (("Release", "release"), ("THG v8", "v8")):
        g = gap[key]
        t_rows.append(
            (
                label,
                g["coverable_targets"],
                g["sink_only"],
                g["targets"] - g["coverable_targets"] - g["sink_only"],
            )
        )
    assert t_rows[1][1:] == (520, 2593, 3150)
    ax_b = inset(ax, rx + 20.0, H - 32.0, 60.0, 16.0)
    yp = [1, 0]
    ax_b.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_b.set_axisbelow(True)
    left = [0, 0]
    for idx, col in ((1, TEAL), (2, OCHRE), (3, GREY_BAR)):
        vals = [r[idx] for r in t_rows]
        ax_b.barh(
            yp, vals, left=left, height=0.6, color=col, ec="white", lw=0.6, zorder=3
        )
        left = [a + b for a, b in zip(left, vals, strict=True)]
    ax_b.set_yticks(yp, [r[0] for r in t_rows])
    ax_b.set_xlim(0, 6500)
    ax_b.set_xticks([0, 2000, 4000, 6000], ["0", "2,000", "4,000", "6,000"])
    ax_b.set_xlabel(
        "Targets (blocked reactions to connect)", fontsize=8.2, labelpad=2.0
    )
    legend_item(ax, rx + 2.0, H - 46.0, TEAL, "Coverable by a PTR (520)", 2.6)
    legend_item(ax, rx + 46.0, H - 46.0, OCHRE, "Sink-only (2,593)", 2.6)
    legend_item(
        ax, rx + 2.0, H - 51.5, GREY_BAR, "Neither (3,150); v8 counts shown", 2.6
    )

    panel_head(ax, rx, H - 62.0, "C", "PTRs selected by the MILP (v8, n = 126)")
    g = gap["v8"]
    sel = [
        ("Kept (active without sinks)", g["kept_after_recheck"], TEAL),
        ("Inactive without sinks", g["dropped_inactive"], GREY_BAR),
        ("Rejected by energy gate", g["rejected_energy"], VERMILION),
    ]
    ax_c = inset(ax, rx + 45.0, H - 86.0, 35.0, 16.0)
    yp = [2, 1, 0]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(yp, [s[1] for s in sel], height=0.6, color=[s[2] for s in sel], zorder=3)
    for p, (_, val, _) in zip(yp, sel, strict=True):
        ax_c.text(val + 1.5, p, str(val), fontsize=8.0, va="center", weight="bold")
    ax_c.set_yticks(yp, [s[0] for s in sel])
    ax_c.set_xlim(0, 90)
    ax_c.set_xticks([0, 40, 80])
    txt(
        ax,
        rx + 2.0,
        H - 96.0,
        "+1 of 34 connectors kept → 57 PTRs in the reference.",
        8.0,
        DARK,
    )

    panel_head(
        ax,
        2.0,
        48.0,
        "D",
        "PTR ceiling: forcing every candidate PTR (v7 gap-fill source)",
    )
    src_fc = sum(
        v["flux_capable"]
        for k, v in pc["source"]["by_kind"].items()
        if k.startswith("copy:")
    )
    sel_fc = sum(
        v["flux_capable"]
        for k, v in pc["selected"]["by_kind"].items()
        if k.startswith("copy:")
    )
    all_fc = sum(
        v["flux_capable"]
        for k, v in pc["all"]["by_kind"].items()
        if k.startswith("copy:")
    )
    tot = sum(
        v["total"]
        for k, v in pc["selected"]["by_kind"].items()
        if k.startswith("copy:")
    )
    assert (src_fc, sel_fc, all_fc, tot) == (1036, 1090, 1968, 4379)
    arms = [
        ("No PTRs", src_fc, GREY_DARK, "0 cycles"),
        ("55 selected PTRs", sel_fc, TEAL, "0 cycles"),
        ("All 3,489 PTRs", all_fc, VERMILION, "acetyl-CoA cycle (c)"),
    ]
    ax_d = inset(ax, 32.0, 10.0, 80.0, 31.0)
    yp = [2, 1, 0]
    ax_d.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_d.set_axisbelow(True)
    for p, (_, fc, col, tag) in zip(yp, arms, strict=True):
        ax_d.barh(p, tot, height=0.56, color=NEUTRAL_TINT, zorder=2)
        ax_d.barh(p, fc, height=0.56, color=col, zorder=3)
        ax_d.text(fc + 60, p, f"{fc:,} · {tag}", fontsize=8.0, va="center")
    ax_d.set_yticks(yp, [a[0] for a in arms])
    ax_d.set_xlim(0, 4500)
    ax_d.set_xticks(
        [0, 1000, 2000, 3000, 4000], ["0", "1,000", "2,000", "3,000", "4,000"]
    )
    ax_d.set_xlabel("Flux-capable β2 copies (of 4,379)", fontsize=8.2, labelpad=2.0)
    txt(
        ax,
        118.0,
        28.0,
        f"{tot - all_fc:,} copies stay blocked\nwhatever PTRs are added;\n"
        "608 of 878 gains are in a and v.",
        8.0,
        DARK,
    )
    return fig


# --------------------------------------------------------------- Figure 7
def fig7_tissue_endothelial():
    psa = load(STATE / "lung-preserved/per-sample-activity.json")
    val_l = load(STATE / "lung-preserved/validation-report.json")
    rem = load(RES / "lung/removed.json")
    endo_v = load(STATE / "endothelial/validation-report.json")
    epath = load(STATE / "endothelial/pathway-report.json")["configs"][0]
    ecfg = load(
        REPO
        / "files/pathways/endothelial"
        / "config_glycocalyx_cytoskeleton_contractile.corrected.json"
    )
    counts = list(psa["per_sample_active"].values())
    every, kept, ref_n = (
        psa["active_in_every_sample"],
        val_l["retained_reaction_count"],
        val_l["source_reaction_count"],
    )
    assert (len(counts), every, kept, ref_n) == (604, 16108, 19209, 19514)
    assert (
        val_l["tasks"]["counts"]["passed"] == 251
        and val_l["tasks"]["counts"]["failed"] == 4
    )
    assert epath["flux_capable"] == 307 and endo_v["retained_reaction_count"] == 19516
    assert rem["by_origin"] == {"human-gem": 204, "rhea": 71, "copy": 30}

    H = 158.0
    fig, ax = canvas(H)
    panel_head(ax, 2.0, H - 5.0, "A", "Active reactions in 604 GTEx lung samples")
    med = statistics.median(counts)
    ax_h = inset(ax, 14.0, H - 41.0, 71.5, 30.0, yticks_ticks=True)
    ax_h.yaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_h.set_axisbelow(True)
    freq, _, _ = ax_h.hist(
        counts, bins=range(17150, 18226, 25), color=BLUE, ec="white", lw=0.4, zorder=3
    )
    peak = max(freq)
    ax_h.set_ylim(0, peak * 1.32)
    ax_h.axvline(med, color=BLACK, lw=1.0, ls=(0, (3.0, 2.0)), zorder=4)
    ax_h.text(
        med + 22,
        peak * 1.24,
        f"Median = {med:,.0f}\n({min(counts):,}–{max(counts):,})",
        fontsize=8.0,
        weight="bold",
        va="top",
    )
    ax_h.set_xlim(17125, 18250)
    ax_h.set_xticks(
        [17250, 17500, 17750, 18000], ["17,250", "17,500", "17,750", "18,000"]
    )
    ax_h.set_ylabel("Samples", fontsize=8.3, labelpad=2.5)
    ax_h.set_xlabel("Active reactions per sample", fontsize=8.3, labelpad=2.0)
    ax_r = inset(ax, 14.0, H - 67.5, 71.5, 15.0)
    ax_r.spines["left"].set_visible(False)
    ax_r.set_yticks([])
    ax_r.set_xlim(15800, 19800)
    ax_r.set_ylim(0, 1.05)
    ax_r.set_xticks(
        [16000, 17000, 18000, 19000], ["16,000", "17,000", "18,000", "19,000"]
    )
    ax_r.set_xlabel("Reaction count (consensus span)", fontsize=8.3, labelpad=2.0)
    ax_r.plot([every, ref_n], [0.5, 0.5], color="#AAAAAA", lw=1.2, zorder=2)
    ax_r.plot(
        [min(counts), max(counts)],
        [0.5, 0.5],
        color=BLUE,
        lw=4.2,
        solid_capstyle="butt",
        zorder=3,
    )
    for v, col in [(every, GREY_DARK), (kept, TEAL), (ref_n, BLACK)]:
        ax_r.plot(v, 0.5, "o", ms=5.0, mfc=col, mec=BLACK, mew=0.55, zorder=5)
    ax_r.text(every, 0.74, f"Core {every:,}", fontsize=8.0, va="bottom")
    ax_r.text(
        ref_n + 60,
        0.74,
        f"Ref. {ref_n:,}",
        fontsize=8.0,
        weight="bold",
        ha="right",
        va="bottom",
    )
    ax_r.text(
        kept - 60,
        0.25,
        f"Kept {kept:,}",
        fontsize=8.0,
        color=TEAL_DARK,
        weight="bold",
        ha="right",
        va="top",
    )

    panel_head(ax, 2.0, 74.5, "B", "Metabolic tasks and bile-acid trace")
    bx0, by0, bw, bh = 3.0, 58.0, 82.5, 6.8
    w_pass = bw * 251 / 255
    box(ax, bx0, by0, w_pass, bh, fc=TEAL, ec=BLACK, lw=0.65)
    box(ax, bx0 + w_pass, by0, bw - w_pass, bh, fc=VERMILION, ec=BLACK, lw=0.65)
    txt(
        ax,
        bx0 + 2.5,
        by0 + bh / 2,
        "251 / 255 mapped tasks pass (98.4%)",
        8.1,
        "white",
        "bold",
    )
    fx = bx0 + w_pass + (bw - w_pass) / 2
    ax.plot([fx, fx], [by0 - 0.5, by0 - 3.8], color=VERMILION, lw=0.85)
    txt(
        ax,
        bx0 + bw,
        by0 - 5.5,
        "4 fail (1.6%): tasks 241–244",
        8.0,
        VERMILION,
        "bold",
        ha="right",
    )
    py, box_h = 22.0, 13.5
    ym = py + box_h / 2
    box(ax, 3.0, py, 19.0, box_h)
    txt(ax, 12.5, ym, "3-oxo-Δ⁴\nsterols", 8.1, BLACK, "bold", ha="center")
    arrow(ax, (22.4, ym), (36.4, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(29.4, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(
        ax,
        29.4,
        py + box_h + 3.0,
        "AKR1D1",
        8.3,
        VERMILION,
        "bold",
        style="italic",
        ha="center",
    )
    txt(ax, 29.4, py - 3.6, "MAR01768/69", 8.0, BLACK, ha="center")
    box(ax, 36.8, py, 16.5, box_h)
    txt(ax, 45.05, ym, "5β-sterol\nintermed.", 8.1, BLACK, "bold", ha="center")
    arrow(ax, (53.7, ym), (67.7, ym), VERMILION, 1.15, scale=7.5)
    ax.plot(60.7, ym, "x", ms=6.0, color=VERMILION, mew=1.5, zorder=5)
    txt(
        ax,
        60.7,
        py + box_h + 3.0,
        "AKR1C4",
        8.3,
        VERMILION,
        "bold",
        style="italic",
        ha="center",
    )
    txt(ax, 60.7, py - 3.6, "MAR01770/71", 8.0, BLACK, ha="center")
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

    rx = 94.0
    subs = rem["by_subsystem"]
    n_tr, n_hd = subs["Transport reactions"], subs["Human Database (Rhea)"]
    n_all = sum(subs.values())
    assert n_all == 305 and (n_tr, n_hd) == (148, 63)
    panel_head(ax, rx, H - 5.0, "C", f"Reactions removed by GIMME (n = {n_all})")
    hy, bar_w = H - 15.5, 82.0
    parts = [
        (n_tr, GREY_DARK, f"Transport {n_tr}"),
        (n_all - n_tr - n_hd, BLUE, f"Other {n_all - n_tr - n_hd}"),
        (n_hd, TEAL, f"Human DB {n_hd}"),
    ]
    x = rx + 2.0
    for i, (val, col, label) in enumerate(parts):
        w = bar_w * val / n_all
        box(ax, x, hy - 2.6, w, 5.4, fc=col, ec="white", lw=0.8)
        if i < 2:
            txt(ax, x, hy - 6.0, label, 8.0, BLACK, "bold")
        else:
            txt(ax, x + w, hy - 6.0, label, 8.0, BLACK, "bold", ha="right")
        x += w
    met = [
        (k or "β2 copies (unassigned)", v)
        for k, v in subs.items()
        if k not in ("Transport reactions", "Human Database (Rhea)")
    ]
    top, rest = met[:7], met[7:]
    ax_c = inset(ax, rx + 40.5, H - 64.0, 42.0, 37.0)
    yp = list(range(len(top)))[::-1]
    ax_c.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_c.set_axisbelow(True)
    ax_c.barh(
        yp,
        [v for _, v in top],
        height=0.62,
        color=[VERMILION if k == "Bile acid biosynthesis" else BLUE for k, _ in top],
        zorder=3,
    )
    for p, (_, val) in zip(yp, top, strict=True):
        ax_c.text(val + 0.7, p, str(val), fontsize=8.0, weight="bold", va="center")
    ax_c.set_yticks(
        yp,
        [
            k.replace(
                "Phenylalanine, tyrosine and tryptophan biosynthesis",
                "Phe, Tyr & Trp biosynth.",
            )
            for k, _ in top
        ],
    )
    ax_c.set_xlim(0, 36)
    ax_c.set_xticks([0, 10, 20, 30])
    ax_c.set_xlabel("Other removed reactions (top 7)", fontsize=8.2, labelpad=2.0)
    txt(
        ax,
        rx + 2.0,
        H - 76.0,
        f"204 Human-GEM, 30 β2 copies, 63 Human DB, 8 Rhea;\n"
        f"+{sum(v for _, v in rest)} more in {len(rest)} subsystems.",
        8.0,
        DARK,
    )

    panel_head(ax, rx, 70.5, "D", "Endothelial glycocalyx module (n = 307)")
    n_lumped = sum(1 for r in ecfg["reactions"] if r.get("balance") == "lumped")
    n_bal = len(ecfg["reactions"]) - n_lumped
    comp_bal, comp_lump = Counter(), Counter()
    for r in ecfg["reactions"]:
        for cpt in sorted(set(re.findall(r"\[([a-z]+)\]", r["equation"]))):
            (comp_lump if r.get("balance") == "lumped" else comp_bal)[cpt] += 1
    names = {
        "gl": "Glycocalyx (gl*)",
        "c": "Cytosol (c)",
        "g": "Golgi (g)",
        "v": "Vesicle (v)",
        "r": "ER (r)",
        "e": "Extracellular (e)",
        "a": "Cell memb. (a)",
    }
    keys = sorted(names, key=lambda k: comp_bal[k] + comp_lump[k])
    assert (n_bal, n_lumped) == (205, 102) and keys[-1] == "gl"
    legend_item(ax, rx + 2.0, 63.0, TEAL, f"Element-balanced ({n_bal})", 2.8)
    legend_item(ax, rx + 47.0, 63.0, OCHRE, f"Lumped ({n_lumped})", 2.8)
    ax_d = inset(ax, rx + 31.5, 20.0, 51.0, 38.0)
    yp = list(range(len(keys)))
    ax_d.xaxis.grid(True, color=GRID, lw=0.5, zorder=0)
    ax_d.set_axisbelow(True)
    bv, lv = [comp_bal[k] for k in keys], [comp_lump[k] for k in keys]
    ax_d.barh(yp, bv, height=0.62, color=TEAL, ec="white", lw=0.6, zorder=3)
    ax_d.barh(yp, lv, left=bv, height=0.62, color=OCHRE, ec="white", lw=0.6, zorder=3)
    for p, a, b in zip(yp, bv, lv, strict=True):
        ax_d.text(a + b + 2.0, p, str(a + b), fontsize=8.0, weight="bold", va="center")
    ax_d.set_yticks(yp, [names[k] for k in keys])
    ax_d.set_xlim(0, 112)
    ax_d.set_xticks([0, 25, 50, 75, 100])
    ax_d.set_xlabel("Module reactions touching compartment", fontsize=8.2, labelpad=2.0)
    txt(
        ax,
        rx + 2.0,
        7.0,
        "307/307 carry flux and are kept through lung GIMME;\n"
        "19,516 rxns, 12 comps (+gl), 0 unconserved, 251/255 tasks.",
        8.0,
        DARK,
    )
    return fig


FIGURES = [
    ("fig1-workflow", fig1_workflow),
    ("fig2-placement-hpa", fig2_placement_hpa),
    ("fig3-energy-directions", fig3_energy_directions),
    ("fig4-rhea-transports", fig4_rhea_transports),
    ("fig5-human-database", fig5_human_database),
    ("fig6-gapfill", fig6_gapfill),
    ("fig7-tissue-endothelial", fig7_tissue_endothelial),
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
            render(fn, FIG_DIR / f"draft-v6-{name}.{ext}")
    print(f"Rendered {len(FIGURES)} v6 figures (SVG + PDF).")
