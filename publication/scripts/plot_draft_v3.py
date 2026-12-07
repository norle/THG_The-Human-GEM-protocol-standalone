"""Regenerate the four vector figures for the draft v3 manuscript (v5 reference).

Every figure is drawn at its printed width (180 mm, double column) in millimetre
coordinates, so the font sizes below are the printed sizes. Every number drawn
is read from the archived result files. Assertions stop the script if a file
stops matching the manuscript, if a label falls below the 7 pt floor, or if a
label overflows its box.

The three identity colours (teal, ochre, slate) pass the dataviz palette
validator in light mode (lightness band, chroma floor, CVD and normal-vision
separation, contrast); teal is 4.5:1 against white as text.

Usage, from the repo root: python publication/scripts/plot_draft_v3.py
"""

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
RESULTS = ROOT / "manuscript/draft-v5-results"
REPLAY = ROOT / "ws1/draft-v5-reference"

W = 180.0  # printed width in mm
MM = 1 / 25.4  # inches per mm
PT = 25.4 / 72  # mm per point
MIN_PT = 7.0

INK, TEAL, PALE, GREY = "#182d3a", "#008675", "#e5f3ef", "#546873"
OCHRE, SAND, RULE = "#8f4f0e", "#faf1df", "#c3cfd1"
MINT, LIGHT_GREY, MID_GREY = "#8cc9bf", "#b9c6ca", "#6b8b97"
SLATE, SLATE_PALE = "#2860a0", "#eaf0f6"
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


# --------------------------------------------------------------- inputs
def load(path):
    return json.loads(Path(path).read_text())


def replay():
    """The v4 and v5 rows of the reference-replay summary."""
    rows = {row["run"]: row for row in load(REPLAY / "result.json")}
    return rows["draft-v4-reference"], rows["draft-v5-reference"]


def quality(label, check):
    return load(RESULTS / "quality/version-comparison.json")[label]["checks"][check][
        "count"
    ]


# --------------------------------------------------------------- figure 1
def workflow():
    height = 196
    _, v5 = replay()
    config = load(ROOT / "ws1/draft-v5-reference-rigs.json")
    n_compartments = len(config["beta2"]["compartments"])
    directions = v5["direction_curation"]["counts"]
    rhea = v5["rhea_placement"]["counts"]
    reactions = v5["counts_after"]["reactions"]
    energy = v5["energy_by_compartment"]
    tasks = v5["tasks"]
    assert (n_compartments, v5["copies_retained"], v5["gapfill_selected"]) == (
        11,
        4380,
        54,
    )
    assert (directions["applied"], directions["reverted"], rhea["added"]) == (60, 0, 14)
    assert reactions == 17196 and len(energy) == 11 and tasks["passed"]
    assert all(not row["cycles"] for row in energy.values())
    pathways = load(RESULTS / "endothelial/pathway-report.json")["configs"][0]
    assert (len(pathways["reactions"]), pathways["compartments"]) == (307, ["gl"])

    fig, ax = canvas(height)
    top = height - 2
    lane(ax, 2, 15, 102, top - 15, LANE_A)
    lane(ax, 110, 15, 68, top - 15, LANE_B)
    heading(ax, 5, top - 6, "A", "Build the THG reference model")
    heading(ax, 113, top - 6, "B", "Derive a tissue-specific model")

    slot_h, pitch = 15.5, 21.5

    def slot(k):  # bottom of row k
        return top - 13 - pitch * k - slot_h

    columns = [
        (
            7,
            66,
            TEAL,
            PALE,
            [
                ("Human-GEM 2.1.1", "12,748 reactions", None, "model", False),
                ("Curate · β1", "identifiers and balance", None, "stage", False),
                (
                    "Curate directions",
                    f"{directions['applied']} reactions made one-way",
                    "UniProt · Rhea · two rules",
                    "stage",
                    False,
                ),
                (
                    "Place · β2",
                    f"9 → {n_compartments} compartments · "
                    f"{v5['copies_retained']:,} copies",
                    "GO · GOA · UniProt · Reactome",
                    "stage",
                    False,
                ),
                (
                    "Add Rhea transports",
                    f"{rhea['added']} human transports",
                    "Rhea · UniProt",
                    "stage",
                    False,
                ),
                (
                    "Gap fill · PTR",
                    f"{v5['gapfill_selected']} transfers · energy gate",
                    None,
                    "stage",
                    False,
                ),
                (
                    "Validate · export",
                    f"{tasks['n_tasks']} Essential tasks · energy in "
                    f"{len(energy)} compartments",
                    None,
                    "stage",
                    False,
                ),
                ("THG reference", f"{reactions:,} reactions", None, "model", False),
            ],
        ),
        (
            115,
            58,
            SLATE,
            SLATE_PALE,
            [
                ("THG reference", f"{reactions:,} reactions", None, "model", False),
                (
                    "Add pathways",
                    f"endothelial: glycocalyx · {len(pathways['reactions'])}",
                    "curated config",
                    "stage",
                    True,
                ),
                (
                    "Map expression",
                    "AND = min · OR = max",
                    "sample RNA-seq, e.g. GTEx",
                    "stage",
                    False,
                ),
                ("Run GIMME", "one solution per sample", None, "stage", False),
                ("Consensus", "union of sample activity", None, "stage", False),
                ("Validate", "metabolic tasks · checks", "task suite", "stage", False),
                ("Tissue-specific model", None, None, "model", False),
            ],
        ),
    ]
    for x, w, color, fill, stages in columns:
        cx = x + w / 2
        edges = []
        for k, (title, sub, evidence, kind, dashed) in enumerate(stages):
            y, h = slot(k), slot_h
            if kind == "model":
                y, h = y + 2, 11.5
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
                    fill="white" if dashed else fill,
                    dashed=dashed,
                    evidence=evidence,
                )
            edges.append((y + h, y))
        for (_, bottom), (next_top, _) in pairwise(edges):
            arrow(ax, (cx, bottom), (cx, next_top))

    # The same versioned reference starts panel B.
    last = len(columns[0][4]) - 1
    y_a, y_b = slot(last) + 7.75, slot(0) + 7.75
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
    node(ax, 30, y - 2.4, 9, 4.8, "", color=GREY, fill="white")
    text(ax, 41, y, "workflow stage", SMALL, GREY)
    node(ax, 66, y - 2.4, 9, 4.8, "", color=GREY, fill="white", dashed=True)
    text(ax, 77, y, "optional stage", SMALL, GREY)
    pill(ax, 0, y, "evidence source or input", left=112)
    return fig


# --------------------------------------------------------------- figure 2
CODES = {
    "a": "cell membrane",
    "c": "cytosol",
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

    # ---- A: three annotations, traced up the GO graph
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
    config = load(ROOT / "ws1/draft-v5-reference-rigs.json")
    terms_of = config["beta2"]["compartment_go_terms"]
    aliases = config["beta2"]["compartment_go_aliases"]
    graph = load(ROOT / "ws1/frozen/sources/compartment-registry.json")["go_graph"]
    # GO:0005856 (cytoskeleton) is not a configured compartment term since v4.
    assert "GO:0005856" not in terms_of.values() and "GO:0005856" not in aliases
    assert terms_of["g"] == "GO:0005794"
    assert aliases["GO:0005576"] == "e" and terms_of["e"] == "GO:0005615"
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
            True,
        ),
        (
            [
                ("Filopodium", "GO:0030175"),
                ("Actin-based\ncell projection", "GO:0098858"),
                ("Actin\ncytoskeleton", "GO:0015629"),
            ],
            ["is a", "part of", "is a"],
            ("Cytoskeleton\nnot modelled", "GO:0005856"),
            ("No placement", "from this record"),
            False,
        ),
    ]
    for x, (terms, relations, target, decision, placed) in zip(
        cols[:2], chains, strict=True
    ):
        cx = x + w / 2
        ids = [go_id for _, go_id in terms] + [target[1].split(" · ")[-1]]
        for (child, parent), relation in zip(pairwise(ids), relations, strict=True):
            edge = {"id": parent, "relation": relation.replace(" ", "_")}
            assert edge in graph[child]["parents"], (child, edge)
        for k, (title, go_id) in enumerate(terms):
            go_node(ax, x, row_y(k), w, h, title, go_id)
        if placed:
            node(ax, x, row_y(3), w, h, *target, kind="solid", tsize=BODY)
            node(ax, x, row_y(4), w, h, *decision, tsize=BODY)
        else:
            node(
                ax,
                x,
                row_y(3),
                w,
                h,
                *target,
                color=OCHRE,
                fill="white",
                dashed=True,
                tsize=BODY,
            )
            node(ax, x, row_y(4), w, h, *decision, color=OCHRE, fill=SAND, tsize=BODY)
        last = TEAL if placed else OCHRE
        for k in range(4):
            arrow(
                ax,
                (cx, row_y(k)),
                (cx, row_y(k + 1) + h),
                last if k == 3 else GREY,
                1.1 if k == 3 else 0.9,
                dashed=k == 3 and not placed,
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
    # The annotation whose exact GO term is aliased to a compartment.
    x, cx = cols[2], cols[2] + w / 2
    go_node(ax, x, row_y(0), w, h, "Secreted", "GO:0005576")
    box_top, box_bottom = row_y(1) + h, row_y(2)
    ax.add_patch(
        FancyBboxPatch(
            (x, box_bottom),
            w,
            box_top - box_bottom,
            boxstyle="round,pad=0,rounding_size=0.8",
            fc="white",
            ec=TEAL,
            lw=0.8,
            ls=(0, (3, 2)),
        )
    )
    middle = (box_top + box_bottom) / 2
    text(ax, cx, middle + 6, "Exact-term\nalias", BODY, TEAL, "bold", ha="center")
    text(
        ax,
        cx,
        middle - 7,
        "Only this term\nmaps to e;\nits children\ndo not",
        SMALL,
        GREY,
        ha="center",
    )
    node(
        ax,
        x,
        row_y(3),
        w,
        h,
        "Extracellular",
        "e · GO:0005615",
        kind="solid",
        tsize=BODY,
    )
    node(ax, x, row_y(4), w, h, "Propose a copy", "of MAR00081 in e", tsize=BODY)
    arrow(ax, (cx, row_y(0)), (cx, box_top), GREY, 0.9)
    arrow(ax, (cx, box_bottom), (cx, row_y(3) + h), GREY, 0.9)
    arrow(ax, (cx, row_y(3)), (cx, row_y(4) + h), TEAL, 1.1)

    # ---- B: copies per compartment, and how many carry flux
    _, v5 = replay()
    retained = v5["copies_retained_by_compartment"]
    flux = v5["copies_flux_capable_after_gapfill_by_compartment"]
    assert set(retained) == set(CODES) and sum(retained.values()) == 4380
    assert sum(flux.values()) == v5["copies_flux_capable_after_gapfill"] == 1073
    left = 112
    heading(ax, left, height - 6, "B", "Placed copies per compartment")
    text(
        ax,
        left,
        height - 12,
        "v5 reference; teal part carries flux",
        SMALL,
        GREY,
    )
    order = sorted(CODES, key=lambda c: retained[c])
    bars = inset(ax, 136, height - 86, 34, 70)
    positions = range(len(order))
    capable = [flux[c] for c in order]
    blocked = [retained[c] - flux[c] for c in order]
    bars.barh(list(positions), capable, 0.62, color=TEAL, ec="white", lw=0.4)
    bars.barh(
        list(positions),
        blocked,
        0.62,
        left=capable,
        color=LIGHT_GREY,
        ec="white",
        lw=0.4,
    )
    for p, code in zip(positions, order, strict=True):
        bars.text(
            retained[code] + 14,
            p,
            f"{flux[code]} / {retained[code]}",
            fontsize=SMALL,
            color=INK,
            va="center",
        )
    bars.set_yticks(list(positions), [CODES[c] for c in order])
    bars.set_ylim(-0.6, len(order) - 0.4)
    bars.set_xlim(0, 1000)
    bars.set_xticks([0, 400, 800], ["0", "400", "800"])
    bars.set_xlabel("copies", fontsize=SMALL, color=GREY, labelpad=1.5)
    bars.spines["left"].set_visible(False)
    y = height - 99
    for color, label in [(TEAL, "carries flux"), (LIGHT_GREY, "blocked")]:
        swatch(ax, left + 1, y, color)
        text(ax, left + 5.5, y, label, SMALL, GREY)
        y -= 4.6

    # ---- C: placement is not flux capability
    v5_rhea = load(RESULTS / "transport-arms/result.json")["rhea_first_v5"]["by_kind"][
        "rhea"
    ]
    transports = [
        ("compartment copies", v5["copies_retained"], 1073),
        (
            "PTR transfers",
            v5["gapfill_selected"],
            v5["gapfill_selected"] - v5["gapfill_selected_blocked"],
        ),
        ("Rhea transports", v5_rhea["total"], v5_rhea["flux_capable"]),
    ]
    assert [(t, c) for _, t, c in transports] == [(4380, 1073), (54, 54), (14, 13)]
    whole = [
        (
            "Blocked reactions",
            quality("human211-patched", "flux-consistency"),
            quality("v5", "flux-consistency"),
        ),
        (
            "Dead-end metabolites",
            quality("human211-patched", "dead-end-topology"),
            quality("v5", "dead-end-topology"),
        ),
    ]
    assert [(a, b) for _, a, b in whole] == [(1257, 4448), (623, 3890)]

    top_c = height - 113
    heading(ax, left, top_c, "C", "Placed is not flux-capable")
    text(ax, left, top_c - 5.5, "v5 reference, whole-model check", SMALL, GREY)
    span = 64
    y = top_c - 11.5
    for label, total, capable in transports:
        text(ax, left, y, f"{total:,} {label}", BODY, INK, "bold")
        text(
            ax,
            left + span,
            y,
            f"{capable:,} carry flux",
            SMALL,
            TEAL,
            "bold",
            ha="right",
        )
        teal = max(0.7, span * capable / total)
        ax.add_patch(Rectangle((left, y - 5.4), teal, 2.6, fc=TEAL, ec="none"))
        if teal < span:
            ax.add_patch(
                Rectangle(
                    (left + teal + 0.3, y - 5.4),
                    span - teal - 0.3,
                    2.6,
                    fc=LIGHT_GREY,
                    ec="none",
                )
            )
        y -= 9.2
    scale = 44 / max(after for _, _, after in whole)
    for label, before, after in whole:
        text(ax, left, y, label, BODY, INK, "bold")
        for k, (value, name, color) in enumerate(
            [(before, "Human-GEM input", LIGHT_GREY), (after, "v5", MID_GREY)]
        ):
            yy = y - 4.4 - k * 3.4
            ax.add_patch(
                Rectangle((left, yy - 1.2), value * scale, 2.4, fc=color, ec="none")
            )
            text(ax, left + value * scale + 1.2, yy, f"{value:,} {name}", SMALL, GREY)
        y -= 12
    return fig


# --------------------------------------------------------------- figure 3
def membrane_panel(ax, cx, top, *, coupled):
    """One transporter across the membrane band (top - 30 to top - 36).

    The extracellular side is on top, the cytosol below. Mg2+ leaves the cell;
    in the coupled record two Na+ enter at the same time.
    """
    ax.add_patch(
        FancyBboxPatch(
            (cx - 6.5, top - 40),
            13,
            14,
            boxstyle="round,pad=0,rounding_size=2",
            fc=TEAL if coupled else "white",
            ec=TEAL if coupled else GREY,
            lw=0.9,
            ls="-" if coupled else (0, (3, 2)),
        )
    )
    if not coupled:
        arrow(ax, (cx, top - 58), (cx, top - 8), GREY, 1.1)
        for y in (top - 10, top - 55):
            text(ax, cx + 2, y, "Mg²⁺", BODY, INK)
        return
    arrow(ax, (cx - 2.2, top - 58), (cx - 2.2, top - 8), INK, 1.1)
    arrow(ax, (cx + 2.2, top - 8), (cx + 2.2, top - 58), INK, 1.1)
    for y in (top - 10, top - 55):
        text(ax, cx - 4.2, y, "Mg²⁺", BODY, INK, ha="right")
        text(ax, cx + 4.2, y, "2 Na⁺", BODY, INK)


def transport():
    height = 142
    fig, ax = canvas(height)

    # ---- A: what crosses the membrane
    catalogue = load(ROOT.parent / "configs/rhea-transports-v2.json")["records"]
    record = next(
        r
        for r in catalogue
        if r["rhea"] == "RHEA:66616" and r["membrane"] == "Cell membrane"
    )
    assert record["uniprot"] == "Q8IVJ1" and record["direction"] == "in-to-out"
    assert sorted(map(tuple, record["terms"])) == sorted(
        [
            ("CHEBI:18420", "c", -1),
            ("CHEBI:29101", "e", -2),
            ("CHEBI:18420", "e", 1),
            ("CHEBI:29101", "c", 2),
        ]
    )
    heading(ax, 3, height - 6, "A", "What crosses the cell membrane?")
    top = height - 18
    text(ax, 27, top + 4.5, "Single-solute PTR", TITLE, GREY, "bold", ha="center")
    text(ax, 27, top + 0.8, "illustrative", SMALL, GREY, ha="center")
    text(ax, 75, top + 4.5, "SLC41A1 · RHEA:66616", TITLE, TEAL, "bold", ha="center")
    text(ax, 75, top + 0.8, "placed in v5", SMALL, GREY, ha="center")
    ax.add_patch(Rectangle((3, top - 30), 98, 28, fc=SAND, ec="none"))
    ax.add_patch(Rectangle((3, top - 36), 98, 6, fc="#cfd9dc", ec="none"))
    ax.add_patch(Rectangle((3, top - 62), 98, 26, fc=PALE, ec="none"))
    text(ax, 5, top - 5, "Extracellular", BODY, GREY, "bold")
    text(ax, 5, top - 33, "membrane", SMALL, GREY)
    text(ax, 5, top - 59, "Cytosol", BODY, GREY, "bold")
    membrane_panel(ax, 27, top, coupled=False)
    membrane_panel(ax, 75, top, coupled=True)
    text(ax, 27, top - 68, "Mg²⁺[c] ⇌ Mg²⁺[e]", BODY, INK, ha="center")
    text(
        ax,
        75,
        top - 70,
        "Mg²⁺[c] + 2 Na⁺[e]\n→ Mg²⁺[e] + 2 Na⁺[c]",
        BODY,
        INK,
        ha="center",
    )

    box_top = top - 78
    ax.add_patch(
        FancyBboxPatch(
            (3, box_top - 41),
            98,
            41,
            boxstyle="round,pad=0,rounding_size=1.2",
            fc=LANE_A,
            ec=RULE,
            lw=0.6,
        )
    )
    text(ax, 6, box_top - 5, "A catalogue placement requires", TITLE, TEAL, "bold")
    for k, item in enumerate(
        [
            "a reviewed human protein with experimental activity",
            "an experimental location on a modelled membrane",
            "a physiological direction from UniProt",
            "every participant, including coupled ions",
        ]
    ):
        y = box_top - 11.5 - k * 5.2
        text(ax, 6, y, "✓", 9, TEAL, "bold")
        text(ax, 10.5, y, item, BODY, INK)
    text(
        ax,
        6,
        box_top - 36,
        "The PTR moves Mg²⁺ alone, either way. The antiporter only\n"
        "exports Mg²⁺, in exchange for two entering Na⁺.",
        SMALL,
        GREY,
    )

    # ---- B: from catalogue to placements
    left = 108
    heading(ax, left, height - 6, "B", "From catalogue to placement")
    placement = load(REPLAY / "rhea-placement.json")
    counts = {
        key: len(placement[key])
        for key in ("added", "present", "missing_pool", "ambiguous", "unbalanced")
    }
    records = len(placement["per_record"])
    groups = sum(counts.values())
    assert (records, groups, len(catalogue)) == (127, 100, 127)
    assert counts == {
        "added": 14,
        "present": 49,
        "missing_pool": 36,
        "ambiguous": 1,
        "unbalanced": 0,
    }
    assert not placement["rejected_energy"]
    text(
        ax,
        left,
        height - 13,
        f"{records} human transport records with experimental\n"
        f"evidence describe {groups} Rhea reactions per\n"
        "compartment pair. Each pair has one outcome:",
        SMALL,
        GREY,
    )
    span, y = 68, height - 27
    segments = [
        (counts["present"], LIGHT_GREY, "already in the model"),
        (counts["missing_pool"], MID_GREY, "a participant has no pool"),
        (counts["ambiguous"], OCHRE, "ambiguous pool"),
        (counts["added"], TEAL, "placed"),
    ]
    x = left
    for value, color, _ in segments:
        width = span * value / groups
        ax.add_patch(
            Rectangle((x, y - 2), max(width - 0.4, 0.5), 4, fc=color, ec="none")
        )
        x += width
    y -= 7
    for value, color, label in segments:
        swatch(ax, left + 1, y, color)
        text(ax, left + 5.5, y, str(value), BODY, INK, "bold")
        text(ax, left + 12, y, label, SMALL, INK)
        y -= 4.6
    text(
        ax,
        left,
        y - 2.5,
        "No placement was unbalanced or closed\nan energy cycle in any compartment.",
        SMALL,
        GREY,
    )

    # ---- C: the clean comparison on one β2 export
    clean = load(RESULTS / "rhea-first/result.json")
    before, after = clean["beta2"], clean["rhea"]
    unblocked = after["unblocked_vs_beta2"]
    assert (before["blocked"], after["blocked"]) == (4456, 4456)
    assert (before["copies_flux_capable"], after["copies_flux_capable"]) == (1075, 1075)
    assert unblocked["native_ids"] == ["MAR09586"] and unblocked["total"] == 1
    top_c = y - 15
    heading(ax, left, top_c, "C", "What the placements connect")
    text(
        ax,
        left,
        top_c - 6,
        "Same β2 export, before gap filling",
        SMALL,
        GREY,
    )
    rows = [
        ("Blocked reactions", before["blocked"], after["blocked"]),
        ("Copies that carry flux", 1075, 1075),
    ]
    y = top_c - 13
    scale = 40 / max(b for _, b, _ in rows)
    for label, without, with_rhea in rows:
        text(ax, left, y, label, BODY, INK, "bold")
        for k, (value, name, color) in enumerate(
            [(without, "without Rhea", LIGHT_GREY), (with_rhea, "with Rhea", TEAL)]
        ):
            yy = y - 4.4 - k * 3.4
            ax.add_patch(
                Rectangle((left, yy - 1.2), value * scale, 2.4, fc=color, ec="none")
            )
            text(ax, left + value * scale + 1.2, yy, f"{value:,} {name}", SMALL, GREY)
        y -= 12.5
    text(
        ax,
        left,
        y - 4.5,
        "The 14 placements carry flux (13) but open no\n"
        "blocked copy; one native reaction, MAR09586,\n"
        "is unblocked.",
        SMALL,
        INK,
    )
    return fig


# --------------------------------------------------------------- figure 4
def lung_expression():
    height = 138
    fig, ax = canvas(height)
    lung = RESULTS / "lung-preserved"
    result = load(lung / "lung-result.json")
    assert (
        result["source_reaction_count"],
        result["retained_reaction_count"],
        result["removed_reaction_count"],
    ) == (17196, 16962, 234)
    assert result["successful_samples"] == result["input_samples"] == 604

    # ---- A: per-sample solutions against the consensus
    heading(ax, 3, height - 6, "A", "Reactions retained per lung sample")
    activity = load(lung / "per-sample-activity.json")
    counts = list(activity["per_sample_active"].values())
    every, union = activity["active_in_every_sample"], activity["active_in_any_sample"]
    kept, reference = result["retained_reaction_count"], result["source_reaction_count"]
    assert (len(counts), every, union, kept - union) == (604, 14386, 16961, 1)
    median = statistics.median(counts)
    lo, hi, x0, x1 = 14100, 17500, 10, 86

    def at(value):
        return x0 + (x1 - x0) * (value - lo) / (hi - lo)

    hist = inset(ax, x0, height - 48, x1 - x0, 23)
    frequency, _, _ = hist.hist(
        counts, bins=range(15200, 16201, 25), color=MID_GREY, ec="white", lw=0.3
    )
    peak = max(frequency)
    hist.set_ylim(0, peak * 1.8)
    hist.set_xlim(lo, hi)
    hist.spines["left"].set_visible(True)
    hist.set_yticks([0, 20, 40] if peak > 40 else [0, 20])
    hist.tick_params(axis="y", labelsize=SMALL, colors=GREY, length=2, width=0.6)
    hist.set_ylabel("samples", fontsize=SMALL, color=GREY, labelpad=1.5)
    hist.set_xticks([15000, 16000, 17000], ["15,000", "16,000", "17,000"])
    hist.set_xlabel(
        f"reactions retained in each of {len(counts)} sample solutions",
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
    text(ax, at(every) + 1, label_y, f"{every:,} in every\nsample", SMALL, GREY)
    text(ax, at(kept) - 1, label_y, f"{kept:,}\nkept", SMALL, TEAL, "bold", ha="right")
    text(ax, at(reference) + 1, label_y, f"{reference:,}\nreference", SMALL, INK)
    text(
        ax,
        at(median),
        height - 31,
        f"median {median:,.0f} · range {min(counts):,}–{max(counts):,}",
        SMALL,
        INK,
        ha="center",
    )
    text(
        ax,
        3,
        height - 59,
        f"The consensus keeps every reaction active in any sample\n"
        f"({union:,}) and the preserved cytochrome c oxidase.",
        SMALL,
        INK,
    )

    # ---- C: metabolic tasks of the final model
    reference_tasks = load(RESULTS / "tasks/task_results_draft-v5-glpk.json")[
        "reports"
    ]["Full"]["tasks"]
    validation = load(lung / "validation-report.json")["tasks"]["tasks"]
    status = {t["id"]: t["status"] for t in validation}
    unmapped = [i for i, s in status.items() if s == "invalid"]
    failing = [i for i, s in status.items() if s == "failed"]
    mapped = [i for i, s in status.items() if s != "invalid"]
    assert (len(status), len(mapped), len(unmapped)) == (257, 255, 2)
    assert failing == ["241", "242", "243", "244"]
    assert {t["id"] for t in reference_tasks if t["status"] == "invalid"} == set(
        unmapped
    )
    trace = load(lung / "trace-v5.json")["tasks"]
    needed = {r for task in trace.values() for r in task["needs_removed"]}
    assert needed == {"MAR01768", "MAR01769", "MAR01770", "MAR01771"}
    assert all(
        t["passes_on_reference"] and not t["passes_with_removed_closed"]
        for t in trace.values()
    )
    top_c = height - 70
    heading(
        ax,
        3,
        top_c,
        "C",
        f"{len(mapped) - len(failing)} of {len(mapped)} mapped tasks pass",
    )
    outcomes = [TEAL] * (len(mapped) - len(failing)) + [OCHRE] * len(failing)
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
        (TEAL, len(mapped) - len(failing), "pass in the lung-informed model"),
        (
            OCHRE,
            len(failing),
            "fail: conjugated bile acid synthesis needs reactions of\n"
            "the liver enzymes AKR1D1 and AKR1C4, which GIMME removed",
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
    removed = load(lung / "removed-reactions.json")
    assert removed["reference_sha256"] == result["source_model_checksum"]
    origins = removed["origin_counts"]
    subsystems = list(removed["subsystem_counts"].items())
    assert sum(n for _, n in subsystems) == len(removed["reactions"]) == 234
    assert origins == {"inherited": 204, "copy": 30}
    assert not [
        r for r in removed["reactions"] if r["id"].startswith(("GAPFILL", "THG_RHEA"))
    ]
    heading(ax, left, height - 6, "B", f"{len(removed['reactions'])} reactions removed")
    text(
        ax,
        left,
        height - 12,
        f"{origins['inherited']} inherited from Human-GEM, {origins['copy']} THG "
        "copies,\nno gap-fill or Rhea transports. By subsystem:",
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


# ---------------------------------------------------------------- table 1
def table1(path):
    """Model size, biomass and task outcomes for the draft v3 Table 1."""
    import csv

    compare = load(RESULTS / "quality/version-comparison.json")
    with (ROOT / "manuscript/table1.csv").open() as handle:
        earlier = {row["model"]: row for row in csv.DictReader(handle)}
    patched_tasks = earlier["Patched Human-GEM 2.1.1"]
    reports = {
        suite: load(RESULTS / f"tasks/task_results_draft-v5{tag}.json")["reports"][
            suite
        ]["counts"]
        for suite, tag in (
            ("VerifyModel", ""),
            ("Essential", "-glpk"),
            ("Full", "-glpk"),
        )
    }
    assert (
        reports["VerifyModel"]["passed"] == 21 and reports["Essential"]["passed"] == 57
    )

    def size(label):
        row = compare[label]
        return {
            "reactions": row["reactions"],
            "metabolites": row["metabolites"],
            "genes": row["genes"],
            "compartments": len(row["compartments"]),
            "biomass_optimum": round(row["objective_value_default_bounds"], 2),
            "blocked_reactions": row["checks"]["flux-consistency"]["count"],
        }

    def suite(name, counts):
        return {
            f"{name}_passed": counts["passed"],
            f"{name}_total": sum(counts.values()),
            f"{name}_failed": counts.get("failed", 0),
            f"{name}_invalid": counts["invalid"],
            f"{name}_error": counts["error"],
        }

    scores = load(RESULTS / "memote/comparison.json")

    def memote(label):
        return f"{scores[label]['total_score']:.4f}"

    rows = [
        {"model": "THG-2023 (historical)", **size("thg-2023")},
        {
            "model": "Patched Human-GEM 2.1.1",
            **size("human211-patched"),
            "memote_total_score": memote("patched-server"),
            **{
                f"{name}_{k}": patched_tasks[f"{name}_{k}"]
                for name in ("VerifyModel", "Essential", "Full")
                for k in ("passed", "total", "invalid", "error")
            },
            **{f"{name}_failed": 0 for name in ("VerifyModel", "Essential", "Full")},
        },
        {
            "model": "THG v5 reference",
            **size("v5"),
            "memote_total_score": memote("v5"),
            **suite("VerifyModel", reports["VerifyModel"]),
            **suite("Essential", reports["Essential"]),
            **suite("Full", reports["Full"]),
        },
    ]
    for label, folder in (
        ("v5 lung", "lung-preserved"),
        ("v5 endothelial", "endothelial"),
    ):
        result = load(RESULTS / folder / "lung-result.json")
        counts = load(RESULTS / folder / "validation-report.json")["tasks"]["counts"]
        rows.append(
            {
                "model": label,
                "reactions": result["retained_reaction_count"],
                **suite("Full", counts),
            }
        )
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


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
        for suffix in ("svg", "pdf"):
            render(draw, ROOT / "figures" / f"draft-v3-{name}.{suffix}")
    table1(ROOT / "manuscript/table1-v3.csv")
