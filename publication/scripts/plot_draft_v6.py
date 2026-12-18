"""Render the five manuscript figures from archived results and GO evidence.

Run python publication/scripts/plot_draft_v6.py from the repository root.
Coordinates are in millimetres from the upper left of a 180 mm printed figure.
"""

from __future__ import annotations

import csv
import json
import re
import statistics
from collections import Counter
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import (
    Circle,
    FancyArrowPatch,
    FancyBboxPatch,
    PathPatch,
    Rectangle,
)
from matplotlib.path import Path as Curve
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "manuscript"
RESULTS = MANUSCRIPT / "draft-v8-results"
SOURCES = ROOT / "ws1/frozen/sources"
INK, MUTED, RULE = "#15344A", "#466075", "#CEDDE4"
TEAL, MINT = "#006D65", "#D7F2ED"
BLUE, SKY = "#27649A", "#E1EFFA"
RUST, GOLD = "#BD4528", "#D78835"
WHITE = "#FFFFFF"
WIDTH = 180
PALE = "#E8EEF2"
NAMES = {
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
    "gl": "Glycocalyx",
}


def load(path):
    return json.loads(path.read_text())


def canvas(height):
    fig = plt.figure(figsize=(WIDTH / 25.4, height / 25.4))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, WIDTH), ylim=(height, 0))
    ax.set_axis_off()
    return fig, ax


def label(ax, x, y, text, size=9, color=INK, bold=False, align="center"):
    ax.text(
        x,
        y,
        text,
        ha=align,
        va="center",
        color=color,
        fontsize=size,
        fontweight="bold" if bold else "normal",
        linespacing=1.12,
        zorder=10,
    )


def line(ax, points, color=INK, width=1, **kwargs):
    ax.plot(
        *zip(*points, strict=True),
        color=color,
        lw=width,
        solid_capstyle="round",
        solid_joinstyle="round",
        zorder=2,
        **kwargs,
    )


def curve(ax, points, color, width=1, fill="none", **kwargs):
    path = Curve(points, [Curve.MOVETO] + [Curve.CURVE4] * (len(points) - 1))
    ax.add_patch(
        PathPatch(
            path,
            ec=color,
            fc=fill,
            lw=width,
            capstyle="round",
            joinstyle="round",
            zorder=2,
            **kwargs,
        )
    )


def dot(ax, x, y, r, color, edge="none", width=1):
    ax.add_patch(Circle((x, y), r, fc=color, ec=edge, lw=width, zorder=3))


def arrow(ax, start, end, color=INK, width=1.2, scale=8):
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=scale,
            color=color,
            lw=width,
            zorder=3,
            shrinkA=0,
            shrinkB=0,
        )
    )


def panel(ax, x, y, letter, title):
    label(ax, x, y, letter, 13, INK, True, "left")
    label(ax, x + 8, y, title, 10.8, INK, True, "left")


def bar(ax, x, y, width, height, color):
    ax.add_patch(
        Rectangle((x, y - height / 2), width, height, fc=color, ec="none", zorder=3)
    )


def legend(ax, x, y, color, text):
    bar(ax, x, y, 3.3, 3.3, color)
    label(ax, x + 5, y, text, 8.5, MUTED, False, "left")


def node(ax, x, y, w, h, title, model=False, detail="", tint=SKY, edge=BLUE):
    radius = h / 2 if model else 0
    ax.add_patch(
        FancyBboxPatch(
            (x - w / 2, y - h / 2),
            w,
            h,
            boxstyle=f"round,pad=0,rounding_size={radius}",
            facecolor=tint,
            edgecolor=edge,
            linewidth=1,
            zorder=3,
        )
    )
    label(ax, x, y - 2.25 if detail else y, title, 9.3, edge if model else INK, True)
    if detail:
        label(ax, x, y + 2.55, detail, 8.5, MUTED)


def workflow():
    fig, ax = canvas(159)
    counts = load(RESULTS / "quality/rows.json")["v8"]
    data = load(RESULTS / "figure-data.json")
    pools = load(RESULTS / "quality/energy-pools.json")
    cycle_count = f"{len(pools['cycles'])} of {len(pools['tested'])} pools cycling"
    changed = sum(sum(row.values()) for row in data["directions"].values())
    stages = [
        ("Standardize reactions  (β1)", "Identifiers and formulas", ""),
        ("Curate reaction directions", "Chemical rules", f"{changed} corrections"),
        (
            "Expand compartments  (β2)",
            "GO and protein locations",
            f"{counts['thg_copies']['total']:,} copies",
        ),
        (
            "Integrate Human Database",
            "UniProt and Rhea enzymes",
            f"{counts['human_database']['total']:,} reactions",
        ),
        (
            "Add experimental transports",
            "Rhea transporters",
            f"{counts['rhea_transports']['total']} transports",
        ),
        (
            "Fill transport gaps",
            "Candidate transfers",
            f"{counts['gapfill_transfers']['total']} transfers",
        ),
        ("Validate reference", "Energy and task assays", cycle_count),
    ]
    label(ax, 3, 5, "Reference reconstruction", 11, INK, True, "left")
    line(ax, [(53, 5), (177, 5)], RULE, 0.8)
    with (MANUSCRIPT / "table1-v6.csv").open() as stream:
        source = next(
            r for r in csv.DictReader(stream) if r["model"] == "Patched Human-GEM 2.1.1"
        )
    node(
        ax,
        90,
        16,
        63,
        12,
        "Human-GEM 2.1.1",
        True,
        f"{int(source['reactions']):,} reactions",
        MINT,
        TEAL,
    )
    for i, (name, source, n) in enumerate(stages):
        y = 31 + 13 * i
        arrow(ax, (90, y - 9 if not i else y - 8.5), (90, y - 4.6), INK, 0.9, 6)
        node(ax, 90, y, 63, 9, name)
        label(ax, 46, y, source, 8.9, MUTED, False, "right")
        arrow(ax, (49, y), (58, y), MUTED, 0.85, 6)
        if n:
            line(ax, [(122, y), (129, y)], RULE, 1)
            label(ax, 132, y, n, 9, TEAL, True, "left")
    arrow(ax, (90, 113.5), (90, 118), INK, 0.9, 6)
    node(
        ax,
        90,
        124,
        63,
        12,
        "THG reference",
        True,
        f"{counts['reactions']:,} reactions",
        MINT,
        TEAL,
    )
    label(ax, 3, 135, "Downstream specialization", 11, INK, True, "left")
    line(ax, [(55, 135), (84, 135)], RULE, 0.8)
    line(ax, [(96, 135), (177, 135)], RULE, 0.8)
    arrow(ax, (90, 130), (90, 142), INK, 0.9, 6)
    node(ax, 90, 149, 51, 14, "Specialize and validate")
    label(ax, 53, 149, "GTEx lung expression", 9, MUTED, False, "right")
    arrow(ax, (56, 149), (64, 149), MUTED, 0.85, 6)
    arrow(ax, (116, 149), (124, 149), INK, 0.9, 6)
    node(
        ax,
        151,
        149,
        53,
        14,
        "Endothelial model",
        True,
        f"{data['endothelial']['retained']:,} reactions",
        MINT,
        TEAL,
    )
    return fig


def energy():
    archive = load(MANUSCRIPT / "draft-v5-results/energy-all-compartments/summary.json")
    uncurated = next(row for row in archive if row["label"] == "v4")
    reference = load(RESULTS / "quality/energy-pools.json")
    data = load(RESULTS / "figure-data.json")
    carriers = [
        ("MNXM3", "ATP"),
        ("MNXM63", "CTP"),
        ("MNXM51", "GTP"),
        ("MNXM121", "UTP"),
        ("MNXM423", "ITP"),
        ("MNXM21", "Acetyl-CoA"),
        ("MNXM6", "NADPH"),
        ("MNXM10", "NADH"),
        ("MNXM38", "FADH₂"),
        ("MNXM208", "FMNH₂"),
        ("MNXM89557", "Glutamate"),
    ]
    fig, ax = canvas(161)
    panel(ax, 3, 5, "A", "Energy cycles in uncurated THG")
    legend(ax, 92, 5, RUST, "Cycle")
    legend(ax, 111, 5, "#A6D5D0", "No cycle")
    legend(ax, 138, 5, PALE, "Pool absent")
    comps = ["r", "a", "c", "m", "i", "n", "x", "g", "l", "v", "e"]
    # Reserve extra space for acetyl-CoA and glutamate.
    edges = [41, 51, 61, 71, 81, 91, 109, 122, 134, 147, 160, 178]
    for j, (_, name) in enumerate(carriers):
        label(ax, (edges[j] + edges[j + 1]) / 2, 15, name, 8.1, INK, True)
    tested = positive = 0
    for i, comp in enumerate(comps):
        y = 22 + i * 5.45
        row = uncurated["by_compartment"][comp]
        label(ax, 38, y, NAMES[comp], 8.4, INK, bool(row["cycles"]), "right")
        for j, (key, _) in enumerate(carriers):
            left = edges[j] + 0.3
            width = edges[j + 1] - edges[j] - 0.6
            if key in row["cycles"]:
                bar(ax, left, y, width, 4.85, RUST)
                label(ax, left + width / 2, y, "+", 10, WHITE, True)
                positive += 1
            else:
                bar(
                    ax,
                    left,
                    y,
                    width,
                    4.85,
                    "#A6D5D0" if key in row["tested"] else PALE,
                )
            tested += key in row["tested"]
    assert (
        (positive, tested) == (len(uncurated["cycles"]), uncurated["assays"]) == (6, 90)
    )
    panel(ax, 3, 89, "B", "Pools with cycles by model")
    panel(ax, 111, 89, "C", "Direction corrections")
    labels = [
        "Human1 (2022)",
        "Human-GEM 2.1.1",
        "Recon3D",
        "THG-2023",
        "Uncurated THG",
        "Updated THG",
    ]
    rows = [
        data["energy"][k] for k in ("human1_2022", "humangem211", "recon3d", "thg2023")
    ]
    rows.extend(
        [(positive, tested), (len(reference["cycles"]), len(reference["tested"]))]
    )
    for j in (0, 25, 50, 75):
        x = 37 + j * 0.49
        label(ax, x, 99, f"{j}%", 8, MUTED)
        line(ax, [(x, 103), (x, 157)], RULE, 0.55)
    label(ax, 91, 99, "Cycling / tested", 8, MUTED)
    for i, (name, (n, total)) in enumerate(zip(labels, rows, strict=True)):
        y = 108 + i * 9
        label(ax, 3, y, name, 8.7, INK, i == 5, "left")
        bar(ax, 37, y, 49 * n / total, 4.7, RUST)
        if n == 0:
            dot(ax, 37, y, 1.2, WHITE, TEAL)
        label(
            ax,
            103,
            y,
            f"{n} / {total}  ({100 * n / total:.1f}%)",
            8.3,
            INK if n else TEAL,
            i == 5,
            "right",
        )
    line(ax, [(107, 88), (107, 157)], RULE, 0.65)
    legend(ax, 112, 99, TEAL, "Restricted")
    legend(ax, 143, 99, BLUE, "Reoriented")
    for i, (rule, name) in enumerate(
        [
            ("oxygenation", "Oxygenation"),
            ("phosphate-hydrolysis", "Phosphate or pyrophosphate hydrolysis"),
        ]
    ):
        y = 119 + 25 * i
        row = data["directions"]["rule:" + rule]
        label(ax, 112, y - 8, name, 9, INK, True, "left")
        left = 112
        for key, color in (("restricted", TEAL), ("reoriented", BLUE)):
            n = row[key]
            if n:
                bar(ax, left, y, n * 4.8, 9, color)
                label(ax, left + n * 2.4, y, str(n), 9.5, WHITE, True)
                left += n * 4.8
    return fig


def placement():
    # Selected edges from the frozen GO graph. Only the three terminal annotations
    # are CES1 evidence. The cytoplasm alias applies to that exact term alone.
    graph = load(SOURCES / "compartment-registry.json")["go_graph"]
    records = load(SOURCES / "beta2-location-evidence.json")["gene_locations"]
    ces1 = records["ENSG00000198848"]["raw_locations"]
    assert {r["go_id"] for r in ces1} == {"GO:0005788", "GO:0005737", "GO:0005811"}
    config = load(ROOT / "ws1/v8-reference-rigs.json")["beta2"]
    assert config["compartment_go_terms"]["r"] == "GO:0005783"
    assert config["compartment_go_aliases"]["GO:0005737"] == "c"
    fig, ax = canvas(219)
    panel(ax, 3, 5, "A", "Mapping CES1 annotations to model compartments")
    nodes = {
        "GO:0005622": (67, 9, "Intracellular anatomical structure"),
        "GO:0043229": (102, 22, "Intracellular organelle"),
        "GO:0043231": (58, 33, "Membrane-bounded\norganelle"),
        "GO:0070013": (103, 41, "Organelle lumen"),
        "GO:0043232": (151, 41, "Membraneless\norganelle"),
        "GO:0005783": (58, 47, "Endoplasmic\nreticulum"),
        "GO:0005737": (23, 63, "Cytoplasm"),
        "GO:0005788": (87, 63, "ER lumen"),
        "GO:0005811": (151, 63, "Lipid droplet"),
    }
    nodes = {key: (x, y + 11, name) for key, (x, y, name) in nodes.items()}
    observed = {r["go_id"] for r in ces1}

    def branch(child, parent, relation, color=MUTED):
        assert {"id": parent, "relation": relation} in graph[child]["parents"]
        x, y, _ = nodes[child]
        px, py, _ = nodes[parent]
        mid = 27 if child == "GO:0005737" else (y + py) / 2
        curve(
            ax,
            [(x, y), (x, mid), (px, mid), (px, py)],
            color,
            1.9 if color == TEAL else 1.05,
            linestyle="solid" if relation == "is_a" else (0, (3, 2)),
        )

    branch("GO:0005737", "GO:0005622", "part_of")
    branch("GO:0043229", "GO:0005622", "part_of")
    branch("GO:0043231", "GO:0043229", "is_a")
    branch("GO:0043232", "GO:0043229", "is_a")
    branch("GO:0070013", "GO:0043229", "part_of")
    branch("GO:0005783", "GO:0043231", "is_a")
    branch("GO:0005788", "GO:0070013", "is_a")
    branch("GO:0005788", "GO:0005783", "part_of", TEAL)
    branch("GO:0005811", "GO:0043232", "is_a")
    for key, (x, y, name) in nodes.items():
        if key in observed:
            dot(ax, x, y, 4.2, MINT)
            dot(ax, x, y, 2.5, TEAL)
            label(ax, x, y + 9, name, 10.5, INK, True)
        else:
            dot(ax, x, y, 1.65, WHITE, MUTED, 1.15)
            if key == "GO:0005622":
                label(ax, x, y - 5.7, name, 9.5, INK, True)
            elif key == "GO:0005783":
                label(ax, x - 4, y, name, 8.8, MUTED, False, "right")
            elif key == "GO:0043229":
                label(ax, x + 4, y - 1, name, 9, INK, True, "left")
            else:
                label(ax, x + 4, y + 1.5, name, 8.8, MUTED, False, "left")
    for x, result in [
        (23, "Keep cytosolic reaction"),
        (87, "Add ER copy"),
        (151, "No model compartment"),
    ]:
        label(ax, x, 89, result, 9.4, TEAL if x != 151 else MUTED)
    dot(ax, 42, 100, 1.9, TEAL)
    label(ax, 47, 100, "CES1 annotation", 9, MUTED, False, "left")
    for x, text, style in [(86, "Is a", "solid"), (114, "Part of", (0, (3, 2)))]:
        line(ax, [(x, 100), (x + 10, 100)], MUTED, 1.1, linestyle=style)
        label(ax, x + 13, 100, text, 9, MUTED, False, "left")
    panel(ax, 3, 111, "B", "Copies added by compartment")
    legend(ax, 101, 111, TEAL, "Flux-capable")
    legend(ax, 138, 111, RULE, "Blocked")
    by_comp = load(RESULTS / "draft-v6-numbers.json")[
        "quality.copies_flux_by_compartment"
    ]["value"]
    rows = sorted(by_comp.items(), key=lambda item: -item[1][1])
    assert sum(row[1] for _, row in rows) == 4314
    for tick in range(0, 801, 200):
        x = 44 + 0.102 * tick
        label(ax, x, 121, str(tick), 8.4, MUTED)
        line(ax, [(x, 125), (x, 216)], RULE, 0.55)
    label(ax, 155, 121, "Capable / added", 8.2, MUTED, False, "right")
    label(ax, 177, 121, "Capable", 8.2, MUTED, False, "right")
    for i, (comp, (active, total, pct)) in enumerate(rows):
        y = 129 + 8.25 * i
        label(ax, 3, y, NAMES[comp], 9, INK, False, "left")
        bar(ax, 44, y, 0.102 * total, 5.25, RULE)
        bar(ax, 44, y, 0.102 * active, 5.25, TEAL)
        label(ax, 155, y, f"{active} / {total}", 8.8, INK, False, "right")
        label(ax, 177, y, f"{pct:.1f}%", 9, TEAL, True, "right")
    return fig


def flux():
    fig, ax = canvas(176)
    panel(ax, 3, 5, "A", "Two routes from experimental evidence to reaction placement")
    node(
        ax,
        90,
        18,
        95,
        13,
        "Reviewed human UniProt entries and Rhea",
        True,
        "Direct experimental evidence for activity",
        MINT,
        TEAL,
    )
    line(ax, [(45, 30), (135, 30)], MUTED, 0.85)
    line(ax, [(90, 24.5), (90, 30)], MUTED, 0.85)
    for x, file, title, description in [
        (
            45,
            "enzymes-v1",
            "Human Database enzymes",
            "Map enzyme locations to compartments",
        ),
        (
            135,
            "transports-v4",
            "Rhea transports",
            "Require experimental membrane localization",
        ),
    ]:
        records = load(ROOT.parent / f"configs/rhea-{file}.json")["records"]
        distinct = len({r["rhea"] for r in records})
        arrow(ax, (x, 30), (x, 35), MUTED, 0.85, 6)
        node(ax, x, 42, 80, 14, title, detail=description)
        label(
            ax,
            x,
            55,
            f"{distinct:,} Rhea reactions  ·  {len(records):,} records",
            9,
            BLUE,
            True,
        )

    panel(ax, 3, 68, "B", "Flux capability of newly added reactions")
    legend(ax, 109, 68, TEAL, "Flux-capable")
    legend(ax, 146, 68, RULE, "Blocked")
    reference = load(RESULTS / "quality/rows.json")["v8"]
    for i, (key, name) in enumerate(
        [("human_database", "Human Database"), ("rhea_transports", "Rhea transports")]
    ):
        y = 82 + i * 13
        row = reference[key]
        active, total = row["flux_capable"], row["total"]
        label(ax, 3, y, name, 9.3, INK, True, "left")
        bar(ax, 39, y, 80, 7.4, RULE)
        bar(ax, 39, y, 80 * active / total, 7.4, TEAL)
        label(ax, 126, y, f"{active:,} of {total:,}", 9, INK, False, "left")
        label(ax, 177, y, f"{100 * active / total:.1f}%", 10, TEAL, True, "right")

    panel(ax, 3, 112, "C", "Effect of gap filling on compartment copies")
    with (MANUSCRIPT / "supplementary-data-s12.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["Compartment"] == "All"]
    assert (
        len(rows) == 3
        and int(rows[1]["Flux-capable copies"])
        == reference["thg_copies"]["flux_capable"]
    )
    for x, title in [
        (16, "Selection"),
        (46, "Transfers\nadded"),
        (91, "Flux-capable copies"),
        (153, "Cytosolic cycle"),
    ]:
        label(ax, x, 125, title, 8.8, MUTED, True)
    for i, row in enumerate(rows):
        y = 137 + i * 14
        label(ax, 3, y, row["Condition"], 9.2, INK, True, "left")
        label(ax, 46, y, f"{int(row['Putative transports added']):,}", 9.5, INK, True)
        fraction = int(row["Flux-capable copies"]) / int(row["Reaction copies"])
        bar(ax, 61, y, 61, 7.4, RULE)
        bar(ax, 61, y, 61 * fraction, 7.4, TEAL)
        label(ax, 119, y, f"{fraction:.1%}", 9.3, INK, True, "right")
        outcome = row["Cytosolic cycle detected"]
        label(ax, 153, y, outcome, 9.5, RUST if outcome != "None" else TEAL, True)
    return fig


def specialization():
    fig, ax = canvas(192)
    data = load(RESULTS / "figure-data.json")
    lung, endo = data["lung"], data["endothelial"]
    assert len(lung["active_counts"]) == len(endo["active_counts"]) == 604
    config = load(
        ROOT.parent
        / "files/pathways/endothelial"
        / "config_glycocalyx_cytoskeleton_contractile.corrected.json"
    )
    reactions = config["reactions"]
    panel(ax, 3, 5, "A", "Endothelial model construction")
    count = load(RESULTS / "quality/rows.json")["v8"]["reactions"]
    node(ax, 27, 19, 48, 13, "THG reference", True, f"{count:,} reactions", MINT, TEAL)
    node(ax, 27, 38, 48, 13, "Endothelial module", detail=f"{len(reactions)} reactions")
    line(ax, [(51, 19), (56, 19), (56, 38), (51, 38)], MUTED, 0.9)
    arrow(ax, (56, 28.5), (62, 28.5), MUTED, 0.9, 6)
    node(ax, 90, 28.5, 56, 14, "GIMME per sample", detail="Union and preservation")
    label(ax, 90, 13, "604 GTEx lung samples", 9, BLUE, True)
    arrow(ax, (90, 16), (90, 21.5), BLUE, 0.85, 6)
    arrow(ax, (118, 28.5), (126, 28.5), MUTED, 0.9, 6)
    node(
        ax,
        152,
        28.5,
        51,
        14,
        "Endothelial model",
        True,
        f"{endo['retained']:,} reactions",
        MINT,
        TEAL,
    )

    panel(ax, 3, 55, "B", "Active reactions across the same 604 lung transcriptomes")

    def x(n):
        return 47 + (n - 16000) * 0.034

    for i, (name, model, color) in enumerate(
        [("Lung", lung, BLUE), ("Endothelial model", endo, TEAL)]
    ):
        values = model["active_counts"]
        y = 84 + i * 31
        label(ax, 3, y - 17, name, 9.1, color, True, "left")
        label(
            ax,
            3,
            y - 10,
            f"Median {statistics.median(values):,.0f}",
            8.7,
            INK,
            False,
            "left",
        )
        # Identical bin boundaries and axis scales in both histograms.
        bins = Counter(n // 100 * 100 for n in values)
        for start, count in bins.items():
            bar(ax, x(start) + 0.12, y - 0.058 * count, 3.16, 0.116 * count, color)
        for count in (0, 100, 200):
            label(ax, 45, y - 0.116 * count, str(count), 8, MUTED, False, "right")
            line(ax, [(47, y - 0.116 * count), (171, y - 0.116 * count)], RULE, 0.55)
        for key, text, align, offset in [
            ("core", "Core", "left", 1.7),
            ("union", "Union", "right", -1.7),
        ]:
            pos = x(model[key])
            line(ax, [(pos, y), (pos, y - 20)], color, 1, linestyle=(0, (3, 2)))
            label(
                ax,
                pos + offset,
                y - 18,
                f"{text} {model[key]:,}",
                8.5,
                color,
                True,
                align,
            )
    ax.text(
        36,
        88,
        "Samples",
        rotation=90,
        ha="center",
        va="center",
        fontsize=8.5,
        color=MUTED,
    )
    for tick in range(16000, 19501, 500):
        label(ax, x(tick), 120, f"{tick:,}", 8.2, MUTED)
    label(ax, 109, 127, "Active reactions per sample", 8.8, INK)
    panel(ax, 3, 138, "C", "Endothelial module by compartment")
    by_comp = Counter()
    lumped = Counter()
    for r in reactions:
        compartments = set(re.findall(r"\[([a-z]+)\]", r["equation"]))
        assert compartments
        by_comp.update(compartments)
        if r.get("balance") == "lumped":
            lumped.update(compartments)
    legend(ax, 94, 138, TEAL, "Element-balanced")
    legend(ax, 144, 138, GOLD, "Lumped")
    for i, (comp, total) in enumerate(by_comp.most_common()):
        y = 148 + i * 6.4
        label(ax, 3, y, NAMES[comp], 8.6, INK, False, "left")
        bar(ax, 42, y, total * 0.86, 4.2, GOLD)
        bar(ax, 42, y, (total - lumped[comp]) * 0.86, 4.2, TEAL)
        label(ax, 45 + total * 0.86, y, str(total), 8.5, INK, True, "left")
    numbers = load(RESULTS / "draft-v6-numbers.json")
    for i, (key, title) in enumerate(
        [("flux", "Flux-capable"), ("kept", "Preserved by design")]
    ):
        n = int(numbers[f"endothelial.module_{key}"]["value"])
        label(ax, 155, 155 + i * 20, f"{n} / {len(reactions)}", 12, TEAL, True)
        label(ax, 155, 162 + i * 20, title, 9, INK)
    return fig


FIGURES = [
    ("fig1-workflow", workflow),
    ("fig2-energy", energy),
    ("fig3-placement", placement),
    ("fig4-flux", flux),
    ("fig5-specialization", specialization),
]


def render():
    with mpl.rc_context(
        {
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "svg.hashsalt": "thg",
            "font.family": ["Liberation Sans", "DejaVu Sans", "sans-serif"],
        }
    ):
        for name, draw in FIGURES:
            fig = draw()
            fig.canvas.draw()
            for item in fig.findobj(Text):
                if not item.get_visible() or not item.get_text().strip():
                    continue
                assert item.get_fontsize() >= 8
                assert all(
                    fig.bbox.contains(*p) for p in item.get_window_extent().get_points()
                ), item.get_text()
            path = ROOT / "figures" / f"draft-v6-{name}"
            svg = path.with_suffix(".svg")
            fig.savefig(svg, metadata={"Date": None})
            # Matplotlib leaves trailing spaces in multiline SVG paths.
            svg.write_text(
                "".join(line.rstrip() + "\n" for line in svg.read_text().splitlines())
            )
            fig.savefig(path.with_suffix(".pdf"), metadata={"CreationDate": None})
            plt.close(fig)


if __name__ == "__main__":
    render()
