"""Generate publication Figure 1 and its stage/dependency source table.

Regenerate: python publication/scripts/plot_workflow.py
This is a workflow diagram, not evidence of successful model construction.
"""

import csv
from pathlib import Path

from thg_protocol.workflow.beta2._stages import Beta2Stage
from thg_protocol.workflow.reference import REFERENCE_STAGES

ROOT = Path(__file__).resolve().parents[2]
GROUP_ENDS = {
    "export-beta1": "Curate reference\n(beta1)",
    "gate-beta2": "Expand compartments\n(beta2)",
    "integrate-human-database": "Integrate database\n(optional)",
    "export-gapfilled-reference": "Gapfill",
    "export-reference": "Export",
}


def workflow_rows():
    if not set(GROUP_ENDS).issubset(stage.id for stage in REFERENCE_STAGES):
        raise ValueError("Reference workflow changed; review figure grouping")
    groups = iter(GROUP_ENDS.items())
    end, group = next(groups)
    rows = []
    for stage in REFERENCE_STAGES:
        rows.append(
            {
                "stage": stage.id,
                "group": group.replace("\n", " "),
                "dependencies": ";".join(stage.dependencies),
                "implicit_reference_upstream": "export-beta1"
                if isinstance(stage, Beta2Stage)
                else "",
            }
        )
        if stage.id == end and stage.id != "export-reference":
            end, group = next(groups)
    if rows[-1]["stage"] != "export-reference":
        raise ValueError("Reference workflow changed; review figure grouping")
    return rows


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = workflow_rows()
    data = ROOT / "publication/ws1/figure1_workflow.csv"
    with data.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    fig, ax = plt.subplots(figsize=(9, 3.65), layout="constrained")
    ax.set(xlim=(-0.05, 3.1), ylim=(0, 2.9))
    ax.axis("off")
    # Each column follows the same biological decision in the two workflows.
    headers = (
        "Curate the reference (β1)",
        "Place reactions (β2)",
        "Complete the model",
    )
    routes = (
        (
            "2023 protocol",
            "#46586A",
            1.8,
            (
                "Curate and balance\nthe Human1 reference",
                "Infer isoenzyme locations\nand copy reactions",
                "Merge with the separate\nHuman Database model",
            ),
        ),
        (
            "Human-GEM 2.1.1 update · Builds B and C",
            "#176B69",
            0.64,
            (
                "Curate the patched input\nand check reaction identity",
                "Use frozen gene and location\nevidence to propose copies",
                "Add putative transports,\nvalidate and export",
            ),
        ),
    )
    for x, header in enumerate(headers):
        ax.text(x, 2.72, header, weight="bold", fontsize=12)
    for label, color, y, descriptions in routes:
        ax.text(0, y + 0.43, label, color=color, weight="bold", fontsize=11)
        ax.plot([0, 3], [y + 0.32] * 2, color=color, linewidth=1)
        for x, description in enumerate(descriptions):
            ax.text(x, y, description, va="center", fontsize=10.5)
            if x < 2:
                ax.text(x + 0.91, y, "→", ha="center", va="center", color=color)
    ax.text(
        0,
        0.03,
        "B and C bypassed the optional Human Database merge. "
        "The task comparison uses the patched input and final B export.",
        fontsize=9,
    )
    out = ROOT / "publication/figures"
    out.mkdir(parents=True, exist_ok=True)
    for suffix in ("svg", "pdf", "png"):
        fig.savefig(out / f"figure1_workflow.{suffix}", dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
