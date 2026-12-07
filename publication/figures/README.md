# Draft publication figures

## Draft v3 (v5 reference)

Regenerate all four figures (SVG and PDF) and `../manuscript/table1-v3.csv`
with `python publication/scripts/plot_draft_v3.py` in `thg_standalone`. Every
number is read from `../ws1/draft-v5-reference/` and
`../manuscript/draft-v5-results/`, and checked by assertions.

- **Figure 1.** [Workflow](draft-v3-workflow.svg): reference build and tissue-specific derivation.
- **Figure 2.** [Placement and flux](draft-v3-compartments.svg): B4GALT1 GO paths, copies per compartment with their flux-capable part, and whole-model counts.
- **Figure 3.** [Rhea first](draft-v3-transport.svg): a placed antiporter, catalogue outcomes, and the with/without comparison.
- **Figure 4.** [Lung](draft-v3-lung.svg): retention per sample, removed reactions, and tasks.

## Earlier drafts

- **Figure 1.** [How the reference workflow changed](figure1_workflow.svg). The two rows follow the 2023 reconstruction and the frozen benchmark through curation, compartment expansion and model completion. Regenerate with `python publication/scripts/plot_workflow.py`. [Historical mapping](../ws3/README.md) · [Registered stage dependencies](../ws1/figure1_workflow.csv)
- **Figure 2.** [Effect of compartment rules](figure2_compartment_ablation.svg). Assigned genes and proposed copies are counted on the same frozen inputs for each successive rule change. [Ablation results](../ws2/compartment-resolution/summary.json) · [Per-compartment counts](../ws2/compartment-resolution/copies_by_compartment.csv)
- **Figure 3.** [Closed-medium verification](figure3_expansion_safeguards.svg). The left panel uses checksum-matched Build B stage results. The right panel shows two separate task-21 solves relative to the pinned acceptance limit. [Numerical settings](../benchmark_settings.json)
- **Figure 4.** [Flux capability and model connectivity](figure4_flux_coverage.svg). Counts and percentages describe additions to Build B. Whole-model counts compare Build B with patched Human-GEM 2.1.1. [Flux classification](../ws4/coverage-rebuilt-b/flux_coverage.json) · [Matched quality checks](../ws4/matched-refresh/quality_table.csv)

Regenerate Figures 2–4, their PDF versions and the draft Table 1 with
`python publication/scripts/plot_update_results.py` in `thg_standalone`.
