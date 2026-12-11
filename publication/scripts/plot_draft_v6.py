"""Figures for draft v6 (v8 reference): the panels that are new in v6.

Reuses the palette, sizes and helpers of ``plot_draft_v5.py`` (180 mm width,
millimetre coordinates, nothing below 8 pt). Panels drawn here:

- Fig 2C  HPA agreement of each model (exact / partial / no overlap).
- Fig 3A  Energy cycles in every compartment of v8 and the comparison models.
- Fig 5   Human Database: catalogue funnel, placement outcomes, additions per
          compartment (flux classes once ``hd-flux.json`` exists).
- Fig 6A  Graph connectivity of the comparison models and v8.

The v5-era panels (workflow, CES1, Rhea transports, tissue) are ported in
Task 11 once the v8 analyses exist.

Colour rule (validated with the dataviz validator): teal, vermilion, blue and
amber pass as neighbours, but amber and vermilion are never used in the same
panel (ΔE 10 normal vision, 3.7 deutan).

Usage (repo root):
  $PY publication/scripts/plot_draft_v6.py            # v8 inputs -> publication/figures
  $PY publication/scripts/plot_draft_v6.py --preview OUT_DIR
      # release reference + Human Database dry run, for layout checks only
"""

from __future__ import annotations

import argparse
import importlib.util
import logging
from collections import Counter
from pathlib import Path

from matplotlib.patches import Rectangle

_spec = importlib.util.spec_from_file_location(
    "plot_draft_v5", Path(__file__).with_name("plot_draft_v5.py")
)
v5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v5)

ROOT, REPO = v5.ROOT, v5.REPO
BLACK, GREY_BAR, GREY_DARK = v5.BLACK, v5.GREY_BAR, v5.GREY_DARK
TEAL, BLUE, VERMILION, AMBER = v5.TEAL, v5.BLUE, v5.VERMILION, v5.AMBER
VERMILION_TINT, NEUTRAL_TINT = v5.VERMILION_TINT, v5.NEUTRAL_TINT
txt, panel_head, canvas, inset, swatch = (
    v5.txt,
    v5.panel_head,
    v5.canvas,
    v5.inset,
    v5.swatch,
)
load = v5.load

COMPARISON = REPO / "runs/comparison-rigs"
V8_RIGS = REPO / "runs/v8-rigs"
V8_RUN = REPO / "runs/v8-reference"
HD_DRY = ROOT / "manuscript/draft-v8-results/human-database"
CATALOGUE = REPO / "configs/rhea-enzymes-v1.json"

MODEL_LABELS = {
    "humangem211": "Human-GEM 2.1.1",
    "human1_2022": "Human1 2022",
    "recon3d": "Recon3D",
    "thg2023": "THG-2023",
    "legacy2025": "2025 build",
    "legacy2025ptr": "2025 build + PTRs",
    "release": "Release",
    "v8": "THG v8",
}
COMPARISON_ORDER = [
    "humangem211",
    "human1_2022",
    "recon3d",
    "thg2023",
    "legacy2025",
    "legacy2025ptr",
]
COMPARTMENTS = ["c", "m", "i", "r", "g", "l", "x", "n", "e", "a", "v", "ci"]
GAP = "white"  # 2-px-equivalent surface gap between adjacent fills


def gather(preview: bool) -> dict:
    """Collect every input; ``new`` is the THG column (v8, or release in preview)."""
    energy = {row["label"]: row for row in load(COMPARISON / "energy/summary.json")}
    conn = load(COMPARISON / "connectivity.json")
    hpa = load(COMPARISON / "hpa/summary.json")["models"]
    if preview:
        new = "release"
        hd = load(HD_DRY / "dry-run-enzymes-report.json")
        flux = None
    else:
        new = "v8"
        energy["v8"] = {
            row["label"]: row for row in load(V8_RIGS / "energy-all/summary.json")
        }["v8"]
        conn["v8"] = load(V8_RIGS / "connectivity.json")["v8"]
        hpa["v8"] = load(V8_RIGS / "hpa/summary.json")["models"]["v8"]
        hd = load(
            V8_RUN
            / "artifacts/add-human-database/attempt-0001/human-database-placement.json"
        )
        flux = load(V8_RIGS / "hd-flux.json")
    funnel = load(CATALOGUE)["funnel"]
    return {
        "new": new,
        "energy": energy,
        "conn": conn,
        "hpa": hpa,
        "hd": hd,
        "flux": flux,
        "funnel": funnel,
    }


def label(key: str, new: str) -> str:
    return (
        "Release (preview)"
        if key == "release" and new == "release"
        else MODEL_LABELS[key]
    )


def tidy(sub, *, xgrid: bool = True):
    sub.spines["left"].set_visible(False)
    sub.tick_params(axis="y", length=0)
    if xgrid:
        sub.xaxis.grid(True, color=v5.GRID, lw=0.5)
        sub.set_axisbelow(True)


# ------------------------------------------------------------ Fig 3A energy
def fig3a_energy(data: dict):
    new = data["new"]
    rows = COMPARISON_ORDER + [new]
    cols = [
        c
        for c in COMPARTMENTS
        if any(c in data["energy"][r]["by_compartment"] for r in rows)
    ]
    cell_w, cell_h, x0, top = 10.2, 6.4, 34.0, 15.0
    height = top + cell_h * len(rows) + 14.0
    fig, ax = canvas(height)
    y_head = height - 5.0
    panel_head(ax, 2.0, y_head, "A", "Energy-generating cycles in every compartment")
    y_cols = y_head - 7.0
    for j, comp in enumerate(cols):
        txt(
            ax,
            x0 + (j + 0.5) * cell_w,
            y_cols,
            v5.COMPARTMENT_SHORT.get(comp, comp),
            8.2,
            ha="center",
        )
    txt(ax, x0 + len(cols) * cell_w + 2.0, y_cols, "Cycles / pools", 8.2)
    for i, key in enumerate(rows):
        row = data["energy"][key]
        assert row["all_assays_solved"], key
        y = y_cols - 4.0 - (i + 1) * cell_h
        txt(
            ax,
            x0 - 2.0,
            y + cell_h / 2,
            label(key, new),
            8.2,
            ha="right",
            weight="bold" if key == new else "normal",
        )
        total_cycles = 0
        for j, comp in enumerate(cols):
            x = x0 + j * cell_w
            info = row["by_compartment"].get(comp)
            tested = len(info["tested"]) if info else 0
            cycles = len(info["cycles"]) if info else 0
            total_cycles += cycles
            if tested == 0:
                txt(
                    ax, x + cell_w / 2, y + cell_h / 2, "·", 8.2, GREY_DARK, ha="center"
                )
                continue
            fc = VERMILION_TINT if cycles else NEUTRAL_TINT
            ec = VERMILION if cycles else GAP
            ax.add_patch(
                Rectangle(
                    (x + 0.4, y + 0.4), cell_w - 0.8, cell_h - 0.8, fc=fc, ec=ec, lw=0.8
                )
            )
            txt(
                ax,
                x + cell_w / 2,
                y + cell_h / 2,
                f"{cycles}/{tested}",
                8.0,
                ha="center",
                weight="bold" if cycles else "normal",
            )
        assert total_cycles == len(row["cycles"]), key
        txt(
            ax,
            x0 + len(cols) * cell_w + 2.0,
            y + cell_h / 2,
            f"{len(row['cycles'])} / {row['assays']}",
            8.2,
            weight="bold" if row["cycles"] else "normal",
        )
    y_leg = 4.0
    swatch(ax, x0, y_leg, VERMILION_TINT, ec=VERMILION)
    txt(ax, x0 + 4.0, y_leg, "cycle found (cycles / carrier pools tested)", 8.0)
    swatch(ax, x0 + 70.0, y_leg, NEUTRAL_TINT, ec=GREY_BAR)
    txt(ax, x0 + 74.0, y_leg, "no cycle", 8.0)
    txt(ax, x0 + 92.0, y_leg, "·  no carrier pool", 8.0, GREY_DARK)
    return fig


# ------------------------------------------------------------ Fig 6A connectivity
def fig6a_connectivity(data: dict):
    new = data["new"]
    rows = COMPARISON_ORDER + [new]
    fig, ax = canvas(70.0)
    panel_head(ax, 2.0, 65.0, "A", "Graph connectivity (currency metabolites removed)")
    labels = [label(k, new) for k in rows][::-1]
    colours = [TEAL if k == new else GREY_BAR for k in rows][::-1]
    panels = [
        (
            "Connected components",
            [data["conn"][k]["components"] for k in rows][::-1],
            "{:,}",
        ),
        (
            "Reactions in largest component",
            [data["conn"][k]["largest_component_fraction"] for k in rows][::-1],
            "{:.1%}",
        ),
    ]
    for p, (title, values, fmt) in enumerate(panels):
        sub = inset(ax, 36.0 + p * 76.0, 8.0, 58.0, 50.0)
        sub.barh(
            range(len(values)),
            values,
            color=colours,
            height=0.62,
            edgecolor=GAP,
            lw=0.6,
        )
        sub.set_yticks(range(len(values)), labels if p == 0 else [""] * len(values))
        sub.set_title(title, fontsize=8.5, loc="left", pad=4)
        top = max(values)
        sub.set_xlim(0, top * 1.22)
        for i, value in enumerate(values):
            sub.text(
                value + top * 0.02, i, fmt.format(value), va="center", fontsize=8.0
            )
        if p == 1:
            sub.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
            sub.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        tidy(sub)
    return fig


# ------------------------------------------------------------ Fig 2C HPA
def fig2c_hpa(data: dict):
    new = data["new"]
    rows = [
        k for k in ["humangem211", "human1_2022", "thg2023", new] if k in data["hpa"]
    ]
    fig, ax = canvas(52.0)
    panel_head(ax, 2.0, 47.0, "C", "Agreement with the Human Protein Atlas")
    sub = inset(ax, 36.0, 8.0, 120.0, 30.0)
    parts = [
        ("exact match", TEAL),
        ("partial overlap", BLUE),
        ("no shared compartment", GREY_BAR),
    ]
    for i, key in enumerate(rows[::-1]):
        stats = data["hpa"][key]["all_compartments"]
        n = stats["genes"]
        values = [
            stats["exact_match"],
            stats["any_overlap"] - stats["exact_match"],
            n - stats["any_overlap"],
        ]
        left = 0.0
        for (_name, colour), value in zip(parts, values, strict=True):
            sub.barh(
                i,
                value / n,
                left=left,
                color=colour,
                height=0.62,
                edgecolor=GAP,
                lw=0.8,
            )
            if value / n > 0.09:
                sub.text(
                    left + value / n / 2,
                    i,
                    f"{value:,}",
                    ha="center",
                    va="center",
                    fontsize=8.0,
                    color="white" if colour != GREY_BAR else BLACK,
                )
            left += value / n
        sub.text(1.01, i, f"n = {n:,}", va="center", fontsize=8.0)
    sub.set_yticks(range(len(rows)), [label(k, new) for k in rows[::-1]])
    sub.set_xlim(0, 1)
    sub.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    tidy(sub, xgrid=False)
    for j, (name, colour) in enumerate(parts):
        swatch(
            ax,
            36.0 + j * 42.0,
            41.0,
            colour,
            ec=GAP if colour != GREY_BAR else GREY_DARK,
        )
        txt(ax, 40.0 + j * 42.0, 41.0, name, 8.0)
    return fig


# ------------------------------------------------------------ Fig 5 Human Database
def fig5_human_database(data: dict):
    funnel, hd, flux = data["funnel"], data["hd"], data["flux"]
    fig, ax = canvas(170.0)

    # A: catalogue funnel, in protein–reaction activities
    panel_head(
        ax,
        2.0,
        165.0,
        "A",
        "Catalogue: reviewed human UniProt activities with Rhea reactions",
    )
    kept = (
        funnel["experimental_activities"]
        - funnel["transport_skipped"]
        - funnel["non_chebi_participant"]
        - funnel["unbalanced_or_unapproved"]
    )
    steps = [
        ("All activities", funnel["activities"], GREY_BAR),
        (
            "Experimental (ECO:0000269 + PubMed)",
            funnel["experimental_activities"],
            GREY_DARK,
        ),
        ("− transport (placed with transports)", funnel["transport_skipped"], AMBER),
        ("− generic or polymer participant", funnel["non_chebi_participant"], AMBER),
        ("− unbalanced or not approved", funnel["unbalanced_or_unapproved"], AMBER),
        ("Kept for placement", kept, TEAL),
    ]
    sub = inset(ax, 70.0, 120.0, 90.0, 38.0)
    for i, (_name, value, colour) in enumerate(steps[::-1]):
        sub.barh(i, value, color=colour, height=0.62, edgecolor=GAP, lw=0.6)
        sub.text(value + 150, i, f"{value:,}", va="center", fontsize=8.0)
    sub.set_yticks(range(len(steps)), [s[0] for s in steps[::-1]])
    sub.set_xlim(0, funnel["activities"] * 1.15)
    sub.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    tidy(sub)
    txt(
        ax,
        22.0,
        108.0,
        f"{kept:,} activities become {funnel['records']:,} records (one per protein, "
        f"Rhea reaction and compartment); {funnel['default_cytosol']:,} records\n"
        "have no location that maps and default to the cytosol.",
        8.0,
    )

    # B: placement outcome per record (one unit: records, sums to the catalogue)
    panel_head(ax, 2.0, 99.0, "B", "Placement of the records")
    outcome = Counter(row["outcome"] for row in hd["per_record"])
    assert sum(outcome.values()) == funnel["records"]
    order = [
        ("added", "added, native pools only", TEAL),
        ("added-new-pool", "added, with a created pool", BLUE),
        ("present", "already present (same stoichiometry)", GREY_DARK),
        ("ambiguous", "skipped: matches several pools", GREY_BAR),
        ("generic-chemical", "skipped: generic chemical", GREY_BAR),
        ("unbalanced", "skipped: unbalanced on model species", GREY_BAR),
        ("rejected-energy", "rejected by the energy gate", VERMILION),
    ]
    assert set(outcome) <= {o[0] for o in order}, set(outcome)
    sub = inset(ax, 70.0, 56.0, 90.0, 36.0)
    for i, (key, _name, colour) in enumerate(order[::-1]):
        sub.barh(i, outcome[key], color=colour, height=0.62, edgecolor=GAP, lw=0.6)
        sub.text(outcome[key] + 30, i, f"{outcome[key]:,}", va="center", fontsize=8.0)
    sub.set_yticks(range(len(order)), [o[1] for o in order[::-1]])
    sub.set_xlim(0, max(outcome.values()) * 1.18)
    sub.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    tidy(sub)
    counts = hd["counts"]
    txt(
        ax,
        22.0,
        44.0,
        f"Bars count records. Reactions added: {counts['added']:,}; existing reactions "
        f"given a Rhea number: {counts['annotated']:,};\n"
        "reversible additions made one-way by a direction rule: "
        f"{counts['direction_rules']:,}.",
        8.0,
    )

    # C: added reactions per compartment
    sub = inset(ax, 22.0, 7.0, 138.0, 18.0)
    if flux:
        panel_head(
            ax,
            2.0,
            34.0,
            "C",
            "Human Database reactions per compartment, by flux class",
        )
        classes = [
            ("capable_native", "flux, native network", TEAL),
            ("capable_created_pools", "flux, created pools only", BLUE),
            ("blocked_created_pools", "blocked on a created pool", AMBER),
            ("blocked_native", "blocked, native pools", GREY_BAR),
        ]
        per = {c: flux["per_compartment"].get(c, {}) for c in v5.COMPARTMENT_NAMES}
    else:
        panel_head(
            ax,
            2.0,
            34.0,
            "C",
            "Added reactions per compartment (preview: flux classes come from v8)",
        )
        need = {
            f"THG_RHEA_{rid.split(':')[1]}_{pool['compartment']}"
            for pool in hd["created_pools"].values()
            for rid in pool["rhea"]
        }
        classes = [
            ("native", "native pools only", TEAL),
            ("created", "uses a created pool", BLUE),
        ]
        per = {c: Counter() for c in v5.COMPARTMENT_NAMES}
        for rid in hd["added"]:
            per[rid.rsplit("_", 1)[1]]["created" if rid in need else "native"] += 1
    comps = list(v5.COMPARTMENT_NAMES)
    bottom = [0] * len(comps)
    for key, name, colour in classes:
        values = [per[c].get(key, 0) for c in comps]
        sub.bar(
            range(len(comps)),
            values,
            bottom=bottom,
            color=colour,
            width=0.66,
            edgecolor=GAP,
            lw=0.6,
            label=name,
        )
        bottom = [b + v for b, v in zip(bottom, values, strict=True)]
    for i, total in enumerate(bottom):
        sub.text(i, total + max(bottom) * 0.03, f"{total:,}", ha="center", fontsize=8.0)
    sub.set_xticks(range(len(comps)), [v5.COMPARTMENT_SHORT[c] for c in comps])
    sub.set_ylim(0, max(bottom) * 1.18)
    sub.spines["left"].set_visible(False)
    sub.set_yticks([])
    for j, (_key, name, colour) in enumerate(classes):
        swatch(
            ax,
            22.0 + j * 40.0,
            29.0,
            colour,
            ec=GAP if colour != GREY_BAR else GREY_DARK,
        )
        txt(ax, 26.0 + j * 40.0, 29.0, name, 8.0)
    return fig


FIGURES = [
    ("fig2c-hpa", fig2c_hpa),
    ("fig3a-energy-models", fig3a_energy),
    ("fig5-human-database", fig5_human_database),
    ("fig6a-connectivity", fig6a_connectivity),
]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--preview",
        type=Path,
        metavar="OUT_DIR",
        help="draw from the release reference and the dry run into OUT_DIR",
    )
    args = parser.parse_args(argv)
    data = gather(preview=args.preview is not None)
    out = args.preview or v5.FIG_DIR
    out.mkdir(parents=True, exist_ok=True)
    suffix = "-preview" if args.preview else ""
    for name, fn in FIGURES:
        for ext in ("svg", "pdf", "png") if args.preview else ("svg", "pdf"):
            v5.render(lambda fn=fn: fn(data), out / f"draft-v6-{name}{suffix}.{ext}")
    print(f"Rendered {len(FIGURES)} v6 panels into {out}")


if __name__ == "__main__":
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    main()
