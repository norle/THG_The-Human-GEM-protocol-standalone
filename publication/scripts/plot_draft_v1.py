"""Draw the two standalone manuscript v1 figures from the publication archive."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
INK, TEAL, PALE, GREY = "#182d3a", "#006e64", "#e5f3ef", "#546873"


def canvas(height):
    fig, ax = plt.subplots(figsize=(10, height))
    fig.subplots_adjust(left=0.03, right=0.99, top=0.97, bottom=0.03)
    ax.set(xlim=(0, 100), ylim=(0, 100))
    ax.axis("off")
    return fig, ax


def label(ax, x, y, value, size=12, color=INK, weight="normal"):
    ax.text(x, y, value, fontsize=size, color=color, weight=weight, va="center")


def arrow(ax, start, end):
    ax.annotate("", xy=end, xytext=start,
                arrowprops=dict(arrowstyle="-|>", lw=1.4, color=GREY))


def workflow():
    fig, ax = canvas(4.1)
    label(ax, 1, 94, "Reference reconstruction", 17, weight="bold")
    label(ax, 1, 83, "Patched Human-GEM 2.1.1   +   frozen evidence   +   run configuration")
    stages = [
        ("Curate", "Identity and balance\nproposals"),
        ("Expand", "Compartment evidence\nand expansion plan"),
        ("Gapfill", "Selected putative\ntransport reactions"),
        ("Validate and export", "Check results and\nmodel files"),
    ]
    for i, (stage, record) in enumerate(stages):
        x = 1 + i * 25
        ax.add_patch(Rectangle((x, 48), 22, 24, facecolor=PALE, edgecolor="none"))
        label(ax, x + 1, 65, stage, 13, TEAL, "bold")
        label(ax, x + 1, 54, record, 10)
        if i < 3:
            arrow(ax, (x + 22, 60), (x + 25, 60))
    comparison = json.loads((ROOT / "ws1/replay-b-vs-c/comparison.json").read_text())
    files = comparison["files"]
    assert all(item["equal"] for item in files.values())
    label(ax, 1, 36, "Replay on the same machine", 15, weight="bold")
    label(ax, 1, 23, "Resumed build B")
    label(ax, 1, 10, "Fresh build C")
    arrow(ax, (19, 23), (30, 17))
    arrow(ax, (19, 10), (30, 16))
    label(ax, 31, 18, "Identical bytes", 14, TEAL, "bold")
    label(ax, 50, 23, "SBML   " + files["thg-reference.xml"]["x"][:12], 11)
    label(ax, 50, 10, "JSON   " + files["thg-reference.json"]["x"][:12], 11)
    label(ax, 76, 18, "Gapfill plans also match", 11)
    return fig


def placements():
    fig, ax = canvas(4.9)
    label(ax, 1, 95, "A   A placement decision for B4GALT1", 16, weight="bold")
    for x, title in [(1, "UniProt location"), (37, "Model compartment"), (71, "Plan for MAR00081")]:
        label(ax, x, 84, title, 12, TEAL, "bold")
    rows = [("Golgi stack membrane", "Golgi apparatus", "Retain original"),
            ("Cell membrane", "Cell membrane", "Propose copy"),
            ("Filopodium", "Cytoskeleton", "Propose copy")]
    for y, (term, target, action) in zip([74, 66, 58], rows):
        label(ax, 1, y, term)
        arrow(ax, (28, y), (35, y))
        label(ax, 37, y, target)
        arrow(ax, (61, y), (69, y))
        label(ax, 71, y, action)
    ax.axhline(50, color="#bbc8ca", lw=0.8)
    label(ax, 1, 43, "B   Proposed reaction copies on the same frozen inputs", 16, weight="bold")
    variants = json.loads((ROOT / "ws2/compartment-resolution/summary.json").read_text())["variants"]
    assert [v["variant"] for v in variants] == [
        "both-older-rules", "retain-multi-location-genes", "current"]
    counts = [v["copies"] for v in variants]
    earlier, multi, current = counts
    terms = [(1, f"{earlier:,}", "Earlier standalone\nrules"),
             (24, f"+{multi - earlier:,}", "Retain multi-location\ngenes"),
             (51, f"+{current - multi:,}", "Update GO\nmapping"),
             (75, f"= {current:,}", "Current expansion\nplan")]
    for x, value, description in terms:
        label(ax, x, 28, value, 24, TEAL, "bold")
        label(ax, x, 13, description, 12)
    return fig


if __name__ == "__main__":
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "thg-v1"})
    for filename, figure in [("workflow", workflow()), ("placements", placements())]:
        figure.savefig(ROOT / f"figures/draft-v1-{filename}.svg", metadata={"Date": None})
        plt.close(figure)
