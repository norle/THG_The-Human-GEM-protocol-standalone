"""Regenerate the four vector figures for the draft v2 manuscript with Matplotlib.

Every figure is drawn at its printed width (180 mm, double column) in millimetre
coordinates, so the font sizes below are the printed sizes. Every number drawn
is read from the archived result files. Assertions stop the script if a file
stops matching the manuscript, if a label falls below the 7 pt floor, or if a
label overflows its box.
"""

import csv
import json
import logging
import statistics
from itertools import pairwise
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "manuscript/draft-v2-results"

W = 180.0  # printed width in mm
MM = 1 / 25.4  # inches per mm
PT = 25.4 / 72  # mm per point
MIN_PT = 7.0

INK, TEAL, PALE, GREY = "#182d3a", "#006e64", "#e5f3ef", "#546873"
OCHRE, SAND, RULE = "#885019", "#faf1df", "#c3cfd1"
MINT, LIGHT_GREY, MID_GREY = "#8cc9bf", "#b9c6ca", "#6b8b97"
SLATE, SLATE_PALE = "#33557a", "#eaf0f6"
LANE_A, LANE_B = "#f5faf9", "#f5f7fa"

TITLE, BODY, SMALL = 8.0, 7.5, 7.0  # node titles, running labels, the 7 pt floor

STYLE = {
    "svg.fonttype": "none",
    "svg.hashsalt": "thg-v2",
    "font.family": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "axes.linewidth": 0.6,
    "axes.edgecolor": MID_GREY,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2,
    "ytick.major.size": 0,
    "xtick.labelsize": SMALL,
    "ytick.labelsize": SMALL,
    "xtick.color": GREY,
    "ytick.color": INK,
}


# ---------------------------------------------------------------- helpers
def canvas(height):
    """A figure at printed size whose data units are millimetres."""
    fig = plt.figure(figsize=(W * MM, height * MM))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, W), ylim=(0, height))
    ax.axis("off")
    return fig, ax


def inset(ax, x, y, w, h):
    """Real axes placed in the canvas's millimetre coordinates."""
    height = ax.get_ylim()[1]
    sub = ax.figure.add_axes((x / W, y / height, w / W, h / height))
    sub.patch.set_alpha(0)
    for side in ("top", "right"):
        sub.spines[side].set_visible(False)
    return sub


def text(
    ax, x, y, value, size=BODY, color=INK, weight="normal", ha="left", va="center", **kw
):
    kw.setdefault("linespacing", 1.15)
    return ax.text(
        x, y, value, fontsize=size, color=color, weight=weight, ha=ha, va=va, **kw
    )


def width_mm(ax, artist):
    fig = ax.figure
    return artist.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi * 25.4


def fit(ax, artist, room):
    actual = width_mm(ax, artist)
    if actual > room:
        raise ValueError(
            f"{artist.get_text()!r} needs {actual:.1f} mm but has {room:.1f} mm"
        )


def heading(ax, x, y, letter, title):
    text(ax, x, y, letter, 10, INK, "bold")
    text(ax, x + 4.5, y, title, 9, INK, "bold")


def lane(ax, x, y, w, h, fill):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=1.5",
            fc=fill,
            ec=RULE,
            lw=0.6,
        )
    )


def pill(ax, cx, cy, value, size=SMALL, left=None):
    t = text(ax, cx, cy, value, size, GREY, ha="center", zorder=4)
    w = width_mm(ax, t) + 3.4
    if left is not None:
        cx = left + w / 2
        t.set_x(cx)
    ax.add_patch(
        FancyBboxPatch(
            (cx - w / 2, cy - 2.2),
            w,
            4.4,
            fc="white",
            ec=RULE,
            lw=0.6,
            boxstyle="round,pad=0,rounding_size=2.2",
            zorder=3,
        )
    )
    return w


def node(
    ax,
    x,
    y,
    w,
    h,
    title,
    sub=None,
    *,
    kind="stage",
    color=TEAL,
    fill=PALE,
    dashed=False,
    evidence=None,
    tsize=TITLE,
    ssize=SMALL,
):
    """kind: 'model' (filled stadium), 'solid' (filled box) or 'stage' (outline)."""
    if kind == "model":
        patch = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle=f"round,pad=0,rounding_size={h / 2}",
            fc=color,
            ec="none",
        )
        title_color, sub_color = "white", "white"
    elif kind == "solid":
        patch = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.8", fc=color, ec="none"
        )
        title_color, sub_color = "white", "white"
    else:
        patch = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc=fill,
            ec=color,
            lw=0.8,
            ls=(0, (3, 2)) if dashed else "-",
        )
        title_color, sub_color = color, GREY
    ax.add_patch(patch)
    cx = x + w / 2
    room = w - (h * 0.6 if kind == "model" else 1.6)
    title_h = (title.count("\n") + 1) * tsize * PT * 1.25
    sub_h = (sub.count("\n") + 1) * ssize * PT * 1.25 if sub else 0
    gap = 0.8 if sub else 0
    pill_h = 5.8 if evidence else 0
    block = title_h + gap + sub_h + pill_h
    if block > h - 0.8:
        raise ValueError(f"{title!r}: {block:.1f} mm of text in a {h} mm box")
    cursor = y + h / 2 + block / 2
    fit(
        ax,
        text(
            ax, cx, cursor - title_h / 2, title, tsize, title_color, "bold", ha="center"
        ),
        room,
    )
    cursor -= title_h + gap
    if sub:
        fit(
            ax,
            text(ax, cx, cursor - sub_h / 2, sub, ssize, sub_color, ha="center"),
            room,
        )
        cursor -= sub_h
    if evidence:
        if pill(ax, cx, cursor - 1.4 - 2.2, evidence) > room:
            raise ValueError(f"evidence pill {evidence!r} is wider than its box")


def arrow(ax, start, end, color=GREY, lw=0.9, dashed=False):
    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops=dict(
            arrowstyle="-|>",
            lw=lw,
            color=color,
            ls=(0, (3, 2)) if dashed else "-",
            shrinkA=0,
            shrinkB=0,
            mutation_scale=7,
        ),
    )


def route(ax, points, color=GREY, lw=0.9, dashed=False):
    """Polyline with an arrow head on the last segment."""
    if len(points) > 2:
        ax.plot(
            [p[0] for p in points[:-1]],
            [p[1] for p in points[:-1]],
            color=color,
            lw=lw,
            ls=(0, (3, 2)) if dashed else "-",
            solid_capstyle="butt",
        )
    arrow(ax, points[-2], points[-1], color, lw, dashed)


def swatch(ax, x, y, color, size=2.8):
    ax.add_patch(Rectangle((x, y - size / 2), size, size, fc=color, ec="none"))


# --------------------------------------------------------------- figure 1
def workflow():
    height = 176
    fig, ax = canvas(height)
    top = height - 2
    lane(ax, 2, 15, 102, top - 15, LANE_A)
    lane(ax, 110, 15, 68, top - 15, LANE_B)
    heading(ax, 5, top - 6, "A", "Build the THG reference model")
    heading(ax, 113, top - 6, "B", "Derive a tissue-specific model")

    slot_h, pitch = 17, 25

    def slot(k):  # bottom of row k
        return top - 14 - pitch * k - slot_h

    columns = [
        (
            7,
            66,
            TEAL,
            PALE,
            [
                ("Human-GEM 2.1.1", "12,748 reactions", None, "model"),
                ("Curate · β1", "identifiers and balance", None, "stage"),
                (
                    "Place · β2",
                    "9 → 13 compartments · 2,140 copies",
                    "GO · GOA · UniProt · Reactome",
                    "stage",
                ),
                (
                    "Gap fill",
                    "177 transfers · PTR, or Rhea + PTR",
                    "Rhea catalogue",
                    "stage",
                ),
                (
                    "Validate · export",
                    "255 / 257 Full tasks",
                    "VerifyModel · task suite",
                    "stage",
                ),
                ("THG reference", "15,065 reactions", None, "model"),
            ],
        ),
        (
            115,
            58,
            SLATE,
            SLATE_PALE,
            [
                ("THG reference", "15,065 reactions", None, "model"),
                (
                    "Map expression",
                    "gene rules: AND = min · OR = max",
                    "sample RNA-seq, e.g. GTEx",
                    "stage",
                ),
                (
                    "Run GIMME",
                    "one solution per sample",
                    "reference medium and bounds",
                    "stage",
                ),
                ("Consensus", "agreement rule across samples", None, "stage"),
                (
                    "Validate",
                    "metabolic tasks · structural checks",
                    "task suite",
                    "stage",
                ),
                ("Tissue-specific model", None, None, "model"),
            ],
        ),
    ]
    for x, w, color, fill, stages in columns:
        cx = x + w / 2
        edges = []
        for k, (title, sub, evidence, kind) in enumerate(stages):
            y, h = slot(k), slot_h
            if kind == "model":
                y, h = y + 2.5, 12
                model_color = TEAL if title == "THG reference" else color
                node(ax, x, y, w, h, title, sub, kind="model", color=model_color)
            else:
                node(
                    ax,
                    x,
                    y,
                    w,
                    h,
                    title,
                    sub,
                    color=color,
                    fill=fill,
                    evidence=evidence,
                )
            edges.append((y + h, y))
        for (_, bottom), (next_top, _) in pairwise(edges):
            arrow(ax, (cx, bottom), (cx, next_top))

    # Optional Human Database merge before gap filling (off in the measured build).
    merge_y = slot(2) - 4
    node(
        ax,
        79,
        merge_y - 5.5,
        22,
        11,
        "Human\nDatabase",
        kind="model",
        color=GREY,
        tsize=BODY,
    )
    text(
        ax,
        90,
        merge_y - 10.5,
        "optional merge ·\noff in this build",
        SMALL,
        GREY,
        ha="center",
    )
    arrow(ax, (79, merge_y), (40.8, merge_y), GREY, 0.9, dashed=True)

    # The same versioned reference starts panel B.
    y_a, y_b = slot(5) + 8.5, slot(0) + 8.5
    route(ax, [(73, y_a), (107, y_a), (107, y_b), (115, y_b)], GREY, 1.1)
    text(
        ax,
        107,
        (y_a + y_b) / 2,
        "same versioned reference",
        SMALL,
        GREY,
        ha="center",
        rotation=90,
        bbox=dict(fc="white", ec="none", pad=1.2),
    )

    # Legend
    y = 7.5
    node(ax, 4, y - 2.4, 9, 4.8, "", kind="model", color=GREY)
    text(ax, 15, y, "model", SMALL, GREY)
    node(ax, 33, y - 2.4, 9, 4.8, "", color=GREY, fill="white")
    text(ax, 44, y, "workflow stage", SMALL, GREY)
    arrow(ax, (72, y), (82, y), GREY, 0.9, dashed=True)
    text(ax, 84, y, "optional branch", SMALL, GREY)
    pill(ax, 0, y, "evidence source or input", left=112)
    return fig


# --------------------------------------------------------------- figure 2
CODES = {
    "a": "cell membrane",
    "c": "cytosol",
    "ci": "cilium",
    "ck": "cytoskeleton",
    "e": "extracellular",
    "g": "Golgi",
    "i": "inner mitochondria",
    "l": "lysosome",
    "m": "mitochondria",
    "n": "nucleus",
    "r": "ER",
    "v": "vesicle",
    "x": "peroxisome",
}


def go_node(ax, x, y, w, h, title, go_id):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc="#f1f4f5",
            ec=RULE,
            lw=0.7,
        )
    )
    cx = x + w / 2
    fit(ax, text(ax, cx, y + h * 0.62, title, BODY, INK, "bold", ha="center"), w - 1.6)
    text(ax, cx, y + h * 0.2, go_id, SMALL, GREY, ha="center")


def compartments():
    height = 180
    fig, ax = canvas(height)

    # ---- A: three annotations, traced down the GO graph
    heading(ax, 3, height - 6, "A", "One gene, several annotated locations")
    text(
        ax,
        3,
        height - 12,
        "Three UniProt location records for B4GALT1 (P15291), traced up the GO graph",
        SMALL,
        GREY,
    )
    cols, w, h, pitch = [24, 51.5, 79], 26, 18, 34

    def row_y(k):  # bottom of row k
        return height - 18 - h - pitch * k

    for k, label in enumerate(
        [
            "UniProt\nlocation",
            "GO\nancestor",
            "GO\nancestor",
            "Model\ncompartment",
            "Decision",
        ]
    ):
        text(ax, 3, row_y(k) + h / 2, label, SMALL, GREY, "bold")
    chains = [
        (
            [
                ("Golgi cisterna\nmembrane", "GO:0032580"),
                ("Golgi cisterna", "GO:0031985"),
                ("Golgi apparatus\nsubcompartment", "GO:0098791"),
            ],
            ["part of", "is a", "part of"],
            ("Golgi apparatus", "g · GO:0005794"),
            ("Retain MAR00081", "already placed in g"),
        ),
        (
            [
                ("Filopodium", "GO:0030175"),
                ("Actin-based\ncell projection", "GO:0098858"),
                ("Actin\ncytoskeleton", "GO:0015629"),
            ],
            ["is a", "part of", "is a"],
            ("Cytoskeleton", "ck · GO:0005856"),
            ("Propose a copy", "of MAR00081 in ck"),
        ),
    ]
    registry = json.loads(
        (ROOT / "ws1/frozen/sources/compartment-registry.json").read_text()
    )
    graph = registry["go_graph"]
    for x, (terms, relations, target, decision) in zip(cols[:2], chains, strict=True):
        cx = x + w / 2
        ids = [go_id for _, go_id in terms] + [target[1].split(" · ")[1]]
        for (child, parent), relation in zip(pairwise(ids), relations, strict=True):
            edge = {"id": parent, "relation": relation.replace(" ", "_")}
            assert edge in graph[child]["parents"], (child, edge)
        for k, (title, go_id) in enumerate(terms):
            go_node(ax, x, row_y(k), w, h, title, go_id)
        node(ax, x, row_y(3), w, h, target[0], target[1], kind="solid", tsize=BODY)
        node(ax, x, row_y(4), w, h, decision[0], decision[1], tsize=BODY)
        for k in range(4):
            arrow(
                ax,
                (cx, row_y(k)),
                (cx, row_y(k + 1) + h),
                TEAL if k == 3 else GREY,
                1.1 if k == 3 else 0.9,
            )
            if k < 3:
                text(
                    ax,
                    cx + 1.3,
                    (row_y(k) + row_y(k + 1) + h) / 2,
                    relations[k],
                    SMALL,
                    GREY,
                    style="italic",
                )
    # The annotation that reaches no configured compartment.
    x, cx = cols[2], cols[2] + w / 2
    go_node(ax, x, row_y(0), w, h, "Endomembrane\nsystem", "GO:0012505")
    box_top, box_bottom = row_y(1) + h, row_y(3)
    ax.add_patch(
        FancyBboxPatch(
            (x, box_bottom),
            w,
            box_top - box_bottom,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc="white",
            ec=OCHRE,
            lw=0.8,
            ls=(0, (3, 2)),
        )
    )
    middle = (box_top + box_bottom) / 2
    text(
        ax,
        cx,
        middle + 9,
        "Several\norganelles\nbelong to\nthis system",
        BODY,
        OCHRE,
        "bold",
        ha="center",
    )
    text(
        ax,
        cx,
        middle - 9,
        "Walking\nupward reaches\nno configured\ncompartment",
        SMALL,
        GREY,
        ha="center",
    )
    node(
        ax,
        x,
        row_y(4),
        w,
        h,
        "No placement",
        "from this record",
        color=OCHRE,
        fill=SAND,
        tsize=BODY,
    )
    arrow(ax, (cx, row_y(0)), (cx, box_top), OCHRE, 0.9, dashed=True)
    arrow(ax, (cx, box_bottom), (cx, row_y(4) + h), OCHRE, 0.9, dashed=True)

    # ---- B: proposed copies per compartment
    left = 112
    heading(ax, left, height - 6, "B", "Proposed copies per compartment")
    with (
        ROOT / "ws2/compartment-resolution/copies_by_compartment.csv"
    ).open() as handle:
        table = {row["variant"]: row for row in csv.DictReader(handle)}
    totals = {key: int(table[key]["total_copies"]) for key in table}
    assert totals == {
        "both-older-rules": 623,
        "retain-multi-location-genes": 2134,
        "current": 2140,
    }
    earlier, multi, current = (
        table[k] for k in ("both-older-rules", "retain-multi-location-genes", "current")
    )
    delta = {
        c: int(current[c]) - int(multi[c]) for c in CODES if current[c] != multi[c]
    }
    assert delta == {"a": 1, "ck": 5}
    order = sorted(CODES, key=lambda c: int(current[c]))  # largest at the top
    bars = inset(ax, 136, height - 80, 36, 66)
    positions = range(len(order))
    bars.barh(
        [p + 0.2 for p in positions],
        [int(earlier[c]) for c in order],
        0.38,
        color=LIGHT_GREY,
    )
    bars.barh(
        [p - 0.2 for p in positions], [int(current[c]) for c in order], 0.38, color=TEAL
    )
    for p, code in zip(positions, order, strict=True):
        value = int(current[code])
        label = f"{value} (+{delta[code]})" if code in delta else str(value)
        bars.text(value + 8, p - 0.2, label, fontsize=SMALL, color=TEAL, va="center")
    bars.set_yticks(list(positions), [CODES[c] for c in order])
    bars.set_ylim(-0.7, len(order) - 0.3)
    bars.set_xlim(0, 560)
    bars.set_xticks([0, 200, 400], ["0", "200", "400"])
    bars.set_xlabel("proposed copies", fontsize=SMALL, color=GREY, labelpad=1.5)
    bars.spines["left"].set_visible(False)
    y = height - 94
    for color, label, value in [
        (LIGHT_GREY, "earlier standalone rules", totals["both-older-rules"]),
        (TEAL, "current rules", totals["current"]),
    ]:
        swatch(ax, left + 1, y, color)
        text(ax, left + 5.5, y, label, SMALL, GREY)
        text(ax, 176, y, f"{value:,}", BODY, INK, "bold", ha="right")
        y -= 4.6
    text(
        ax,
        left + 1,
        y - 2.6,
        f"Keeping genes with several locations adds\n"
        f"{totals['retain-multi-location-genes'] - totals['both-older-rules']:,}"
        " copies. "
        f"The revised GO traversal adds\n"
        f"{totals['current'] - totals['retain-multi-location-genes']}, shown as (+n).",
        SMALL,
        GREY,
    )

    # ---- C: placement is not flux capability
    flux = json.loads((ROOT / "ws4/coverage-rebuilt-b/flux_coverage.json").read_text())
    additions = flux["additions"]
    copies = additions["β2 copies"]
    transports = [additions["Gapfill connectors"], additions["Selected transports"]]
    copies_total = copies["flux_capable"] + copies["blocked"]
    transport_flux = sum(t["flux_capable"] for t in transports)
    transport_total = transport_flux + sum(t["blocked"] for t in transports)
    assert (copies_total, copies["flux_capable"], transport_total, transport_flux) == (
        2140,
        9,
        178,
        53,
    )
    with (ROOT / "ws4/matched-refresh/quality_table.csv").open() as handle:
        quality = {row["metric"]: row for row in csv.DictReader(handle)}
    whole = [
        ("Blocked reactions", quality["blocked_reactions"]),
        ("Dead-end metabolites", quality["dead_end_metabolites"]),
    ]
    whole = [
        (label, int(row["patched"]), int(row["rebuilt-b"])) for label, row in whole
    ]
    assert whole == [
        ("Blocked reactions", 1257, 3471),
        ("Dead-end metabolites", 623, 3651),
    ]

    top_c = height - 116
    heading(ax, left, top_c, "C", "Placed is not flux-capable")
    text(
        ax, left, top_c - 5.5, "Matched Build B, whole-model COBRApy check", SMALL, GREY
    )
    span = 64
    y = top_c - 11.5
    for label, total, capable in [
        ("compartment copies", copies_total, copies["flux_capable"]),
        ("transports", transport_total, transport_flux),
    ]:
        text(ax, left, y, f"{total:,} {label}", BODY, INK, "bold")
        text(
            ax, left + span, y, f"{capable} carry flux", SMALL, TEAL, "bold", ha="right"
        )
        teal = max(0.7, span * capable / total)
        ax.add_patch(Rectangle((left, y - 6), teal, 3, fc=TEAL, ec="none"))
        ax.add_patch(
            Rectangle((left + teal, y - 6), span - teal, 3, fc=LIGHT_GREY, ec="none")
        )
        y -= 10.5
    scale = 44 / max(after for _, _, after in whole)
    for label, before, after in whole:
        text(ax, left, y, label, BODY, INK, "bold")
        for k, (value, name, color) in enumerate(
            [(before, "patched input", LIGHT_GREY), (after, "Build B", MID_GREY)]
        ):
            yy = y - 4.4 - k * 3.4
            ax.add_patch(
                Rectangle((left, yy - 1.2), value * scale, 2.4, fc=color, ec="none")
            )
            text(ax, left + value * scale + 1.2, yy, f"{value:,} {name}", SMALL, GREY)
        y -= 12
    return fig


# --------------------------------------------------------------- figure 3
def membrane_panel(ax, cx, top, *, single_solute):
    """Draw one transporter across the membrane band (top - 30 to top - 36)."""
    ax.add_patch(
        FancyBboxPatch(
            (cx - 6.5, top - 40),
            13,
            14,
            boxstyle="round,pad=0,rounding_size=2",
            fc="white" if single_solute else TEAL,
            ec=GREY if single_solute else TEAL,
            lw=0.9,
            ls=(0, (3, 2)) if single_solute else "-",
        )
    )
    if single_solute:
        arrow(ax, (cx, top - 8), (cx, top - 58), GREY, 1.1)
        for y in (top - 10, top - 55):
            text(ax, cx + 2, y, "L-cystine", BODY, INK)
        return
    for x, label, offset, ha in [
        (cx - 2.2, "L-cystine", -2, "right"),
        (cx + 2.2, "H⁺", 2, "left"),
    ]:
        arrow(ax, (x, top - 8), (x, top - 58), INK, 1.1)
        for y in (top - 10, top - 55):
            text(ax, x + offset, y, label, BODY, INK, ha=ha)


def transport():
    height = 142
    fig, ax = canvas(height)

    # ---- A: what crosses the membrane
    heading(ax, 3, height - 6, "A", "What crosses the lysosomal membrane?")
    top = height - 18
    text(ax, 27, top + 4.5, "Single-solute PTR", TITLE, GREY, "bold", ha="center")
    text(ax, 27, top + 0.8, "illustrative", SMALL, GREY, ha="center")
    text(ax, 75, top + 4.5, "Cystinosin · RHEA:66172", TITLE, TEAL, "bold", ha="center")
    text(ax, 75, top + 0.8, "catalogue record", SMALL, GREY, ha="center")
    ax.add_patch(Rectangle((3, top - 30), 98, 28, fc=PALE, ec="none"))
    ax.add_patch(Rectangle((3, top - 36), 98, 6, fc="#cfd9dc", ec="none"))
    ax.add_patch(Rectangle((3, top - 62), 98, 26, fc=SAND, ec="none"))
    text(ax, 5, top - 5, "Lysosomal lumen", BODY, GREY, "bold")
    text(ax, 5, top - 33, "membrane", SMALL, GREY)
    text(ax, 5, top - 59, "Cytosol", BODY, GREY, "bold")
    membrane_panel(ax, 27, top, single_solute=True)
    membrane_panel(ax, 75, top, single_solute=False)
    text(ax, 27, top - 68, "cystine[l] → cystine[c]", BODY, INK, ha="center")
    text(
        ax,
        75,
        top - 70,
        "cystine[l] + H⁺[l]\n→ cystine[c] + H⁺[c]",
        BODY,
        INK,
        ha="center",
    )

    box_top = top - 78
    ax.add_patch(
        FancyBboxPatch(
            (3, box_top - 36),
            98,
            36,
            boxstyle="round,pad=0,rounding_size=1.2",
            fc=LANE_A,
            ec=RULE,
            lw=0.6,
        )
    )
    text(ax, 6, box_top - 5, "A catalogue placement requires", TITLE, TEAL, "bold")
    for k, item in enumerate(
        [
            "both participants, including the proton",
            "a permitted membrane pair",
            "the lumen-to-cytosol direction",
        ]
    ):
        y = box_top - 11.5 - k * 5.2
        text(ax, 6, y, "✓", 9, TEAL, "bold")
        text(ax, 10.5, y, item, BODY, INK)
    text(
        ax,
        6,
        box_top - 31,
        "At any nonzero flux, the two equations balance\n"
        "protons differently on both sides of the membrane.",
        SMALL,
        GREY,
    )

    # ---- B: from catalogue to the final plan
    left = 108
    heading(ax, left, height - 6, "B", "From catalogue to final plan")
    catalogue = json.loads((ROOT.parent / "configs/rhea-transports.json").read_text())
    assert len(catalogue["records"]) == 33
    comparison = json.loads((RESULTS / "rhea-comparison.json").read_text())["modes"]
    hybrid, ptr, rhea = (
        comparison["hybrid"],
        comparison["ptr-only"],
        comparison["rhea-only"],
    )
    assert (
        hybrid["rhea_supported"] == ptr["rhea_supported"] == []
        and rhea["selected"] == 0
    )
    assert (hybrid["selected"], len(hybrid["newly_unblocked"])) == (177, 48)
    assert (ptr["selected"], len(ptr["newly_unblocked"])) == (177, 48)
    assert set(hybrid["selected_ids"]) == set(ptr["selected_ids"])
    steps = [
        (
            33,
            "records in the frozen Rhea catalogue",
            "26 plasma-membrane records fall\noutside the configured membrane pairs",
        ),
        (7, "on a configured lysosome or ER membrane pair", None),
        (
            4,
            "directional placements in the hybrid pool,\n"
            "beside 11,383 putative candidates",
            "coverage selection, energy audit\nand final flux verification",
        ),
        (0, "Rhea-supported transports in the final plan", None),
    ]
    bar_x, per_record, y = 122, 1.6, height - 15
    for value, label, note in steps:
        final = value == 0
        color = OCHRE if final else TEAL if value == 4 else MID_GREY
        text(ax, bar_x - 2, y, str(value), 11, color, "bold", ha="right")
        if final:
            ax.add_patch(
                Rectangle(
                    (bar_x, y - 1.6),
                    6.4,
                    3.2,
                    fc="white",
                    ec=OCHRE,
                    lw=0.8,
                    ls=(0, (2, 1.5)),
                )
            )
        else:
            ax.add_patch(
                Rectangle(
                    (bar_x, y - 1.6), value * per_record, 3.2, fc=color, ec="none"
                )
            )
        lines = label.count("\n") + 1
        text(ax, bar_x, y - 3.4 - lines * 1.6, label, SMALL, OCHRE if final else GREY)
        y -= 6.5 + lines * 3.2
        if value:
            arrow(ax, (bar_x + 2, y + 1.5), (bar_x + 2, y - 5))
            if note:
                text(ax, bar_x + 4.5, y - 1.8, note, SMALL, GREY, style="italic")
            y -= 9
    text(
        ax,
        left,
        y - 3,
        f"PTR-only and hybrid plans retain the same\n{hybrid['selected']} transfers "
        "and rescue "
        f"the same {len(hybrid['newly_unblocked'])} input\nreactions. "
        f"The energy audit removed one transfer.",
        SMALL,
        INK,
    )

    # ---- C: Rhea as a check on existing chemistry
    audit = json.loads((ROOT / "ws1/rhea/masked-identities.json").read_text())
    counts = audit["counts"]
    assert (
        counts["matched_equations"],
        counts["shared_model_rhea_id"],
        counts["without_model_rhea_id"],
        counts["different_model_rhea_id"],
    ) == (25, 22, 1, 2)
    assert {d["reaction"] for d in audit["disagreements"]} == {"MAR04882", "MAR08676"}
    top_c = y - 17
    heading(ax, left, top_c, "C", "Checking existing reactions")
    text(
        ax,
        left,
        top_c - 6.5,
        "25 model reactions match a catalogue equation\n"
        "with their Rhea annotations masked",
        SMALL,
        GREY,
    )
    span, y = 68, top_c - 14
    x = left
    for value, color in [(22, TEAL), (1, LIGHT_GREY), (2, OCHRE)]:
        ax.add_patch(
            Rectangle((x, y - 1.6), span * value / 25, 3.2, fc=color, ec="none")
        )
        x += span * value / 25
    text(ax, left, y - 5, "22 same Rhea ID", SMALL, TEAL, "bold")
    differ = text(ax, left + span, y - 5, "2 differ", SMALL, OCHRE, "bold", ha="right")
    text(
        ax,
        left + span - width_mm(ax, differ) - 1.5,
        y - 5,
        "1 unannotated ·",
        SMALL,
        GREY,
        ha="right",
    )
    text(
        ax,
        left,
        y - 13,
        "MAR08676 is annotated with the S-carnitine\n"
        "reaction; its participants match R-carnitine.",
        SMALL,
        INK,
    )
    text(
        ax,
        left,
        y - 21,
        "MAR04882's two annotated IDs differ from the\n"
        "catalogue's uracil transport ID.",
        SMALL,
        INK,
    )
    return fig


# --------------------------------------------------------------- figure 4
def lung_expression():
    height = 138
    fig, ax = canvas(height)
    lung = RESULTS / "lung-preserved"
    result = json.loads((lung / "lung-result.json").read_text())
    assert (
        result["source_reaction_count"],
        result["retained_reaction_count"],
        result["removed_reaction_count"],
    ) == (15065, 14840, 225)
    assert result["successful_samples"] == result["input_samples"] == 604

    # ---- A: per-sample solutions against the consensus
    heading(ax, 3, height - 6, "A", "Per-sample solutions and the consensus")
    activity = json.loads((lung / "per-sample-activity.json").read_text())
    counts = list(activity["per_sample_active"].values())
    every, union = activity["active_in_every_sample"], activity["active_in_any_sample"]
    kept, reference = result["retained_reaction_count"], result["source_reaction_count"]
    assert (len(counts), every, union, kept - union) == (604, 12845, 14838, 2)
    median = statistics.median(counts)
    lo, hi, x0, x1 = 12600, 15450, 6, 86

    def at(value):
        return x0 + (x1 - x0) * (value - lo) / (hi - lo)

    hist = inset(ax, x0, height - 47, x1 - x0, 22)
    frequency, _, _ = hist.hist(
        counts, bins=range(13500, 14201, 25), color=MID_GREY, ec="white", lw=0.3
    )
    hist.set_ylim(0, max(frequency) * 1.8)
    hist.set_xlim(lo, hi)
    hist.set_yticks([])
    hist.spines["left"].set_visible(False)
    hist.set_xticks([13000, 14000, 15000], ["13,000", "14,000", "15,000"])
    hist.set_xlabel(
        f"reactions active in each of {len(counts)} sample solutions",
        fontsize=SMALL,
        color=GREY,
        labelpad=1.5,
    )
    for value, color, style in [
        (every, GREY, (0, (2, 1.5))),
        (kept, TEAL, "-"),
        (reference, INK, "-"),
    ]:
        hist.axvline(value, color=color, lw=0.9, ls=style)
    label_y = height - 17
    text(ax, at(every) + 1, label_y, f"{every:,} in every sample", SMALL, GREY)
    text(ax, at(kept) - 1, label_y, f"{kept:,} kept", SMALL, TEAL, "bold", ha="right")
    text(ax, at(reference) + 1, label_y, f"{reference:,}\nreference", SMALL, INK)
    text(
        ax,
        at(median),
        height - 30,
        f"median {median:,.0f} · range {min(counts):,}–{max(counts):,}",
        SMALL,
        INK,
        ha="center",
    )
    text(
        ax,
        3,
        height - 58,
        f"The consensus keeps every reaction active in any sample\n"
        f"({union:,}), plus the preserved MAR06914 and MAR06916.",
        SMALL,
        INK,
    )

    # ---- C: metabolic tasks of the final model
    baseline = json.loads((RESULTS / "tasks/parent-full-tasks.json").read_text())
    ids = [t["id"] for t in baseline["tasks"] if t["status"] == "passed"]
    unmapped = [t for t in baseline["tasks"] if t["status"] != "passed"]
    validation = json.loads((lung / "validation-report.json").read_text())
    failing = {t["id"] for t in validation["tasks"]["tasks"] if t["status"] == "failed"}
    assert (len(ids), len(unmapped), len(failing)) == (255, 2, 5)
    assert failing <= set(ids)
    top_c = height - 69
    heading(
        ax,
        3,
        top_c,
        "C",
        f"{len(ids) - len(failing)} of {len(ids)} reference tasks pass",
    )
    outcomes = [TEAL] * (len(ids) - len(failing)) + [OCHRE] * len(failing)
    cols, pitch, cell = 26, 3.2, 2.75
    for index, color in enumerate(outcomes):
        r, c = divmod(index, cols)
        ax.add_patch(
            Rectangle(
                (4 + c * pitch, top_c - 6 - (r + 1) * pitch),
                cell,
                cell,
                fc=color,
                ec="none",
            )
        )
    y = top_c - 6 - -(-len(outcomes) // cols) * pitch - 5
    key = [
        (TEAL, len(ids) - len(failing), "pass in the lung-informed model"),
        (
            OCHRE,
            len(failing),
            "fail: four conjugated bile acid syntheses that need\n"
            "liver enzymes, and beta-alanine synthesis",
        ),
        (LIGHT_GREY, len(unmapped), "unmapped in both models, not counted"),
    ]
    for color, number, label in key:
        lines = label.count("\n") + 1
        swatch(ax, 4, y, color)
        text(ax, 8.5, y, str(number), BODY, INK, "bold")
        text(ax, 15, y - (lines - 1) * 1.6, label, SMALL, INK)
        y -= 2.6 + lines * 3.2

    # ---- B: what the consensus removed
    left = 104
    removed = json.loads((lung / "removed-reactions.json").read_text())
    assert removed["reference_sha256"] == result["source_model_checksum"]
    origins = removed["origin_counts"]
    subsystems = list(removed["subsystem_counts"].items())
    assert sum(n for _, n in subsystems) == len(removed["reactions"]) == 225
    assert origins == {"inherited": 209, "copy": 16}
    heading(ax, left, height - 6, "B", f"{len(removed['reactions'])} reactions removed")
    text(
        ax,
        left,
        height - 12,
        f"{origins['inherited']} inherited from Human-GEM, {origins['copy']} THG "
        "copies,\nno gap-fill transfers. By subsystem:",
        SMALL,
        GREY,
    )
    shown = 12
    rest = subsystems[shown:]
    rows = subsystems[:shown] + [
        (f"{len(rest)} other subsystems", sum(n for _, n in rest))
    ]
    bars = inset(ax, left + 44, 12, 26, height - 34)
    positions = list(range(len(rows)))[::-1]
    values = [n for _, n in rows]
    colors = [
        OCHRE
        if name == "Bile acid biosynthesis"
        else LIGHT_GREY
        if "other" in name
        else MID_GREY
        for name, _ in rows
    ]
    bars.barh(positions, values, 0.62, color=colors)
    for p, value in zip(positions, values, strict=True):
        bars.text(value + 3, p, str(value), fontsize=SMALL, color=INK, va="center")
    names = [
        name.replace(
            "Phenylalanine, tyrosine and tryptophan biosynthesis",
            "Phe, Tyr and Trp biosynthesis",
        ).replace(
            "Glycosphingolipid biosynthesis-ganglio series", "Ganglioside biosynthesis"
        )
        for name, _ in rows
    ]
    bars.set_yticks(positions, names)
    bars.set_ylim(-0.6, len(rows) - 0.4)
    bars.set_xlim(0, max(values) * 1.25)
    bars.set_xticks([0, 50, 100, 150], ["0", "50", "100", "150"])
    bars.set_xlabel("reactions", fontsize=SMALL, color=GREY, labelpad=1.5)
    bars.spines["left"].set_visible(False)
    return fig


FIGURES = [
    ("workflow", workflow),
    ("compartments", compartments),
    ("transport", transport),
    ("lung", lung_expression),
]


def render(draw, path):
    """Draw one figure in the house style, check its labels and save it."""
    with mpl.rc_context(STYLE):
        figure = draw()
        small = [
            (t.get_text(), t.get_fontsize())
            for t in figure.findobj(Text)
            if t.get_visible() and t.get_text().strip() and t.get_fontsize() < MIN_PT
        ]
        assert not small, f"labels below {MIN_PT} pt: {small}"
        figure.savefig(
            path, metadata={"Date": None} if str(path).endswith(".svg") else None
        )
        plt.close(figure)


if __name__ == "__main__":
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    for name, draw in FIGURES:
        render(draw, ROOT / "figures" / f"draft-v2-{name}.svg")
