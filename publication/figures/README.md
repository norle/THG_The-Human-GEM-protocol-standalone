# Draft publication figures

## Current manuscript

The [current draft](../manuscript/draft-v7.md) uses the same five 180 mm figures as [draft 6](../manuscript/draft-v6.md).

| Figure | Editable SVG | Print PDF |
|---|---|---|
| 1 | [Reference reconstruction and specialization](draft-v6-fig1-workflow.svg) | [PDF](draft-v6-fig1-workflow.pdf) |
| 2 | [Energy-generating cycles](draft-v6-fig2-energy.svg) | [PDF](draft-v6-fig2-energy.pdf) |
| 3 | [CES1 localization and flux by compartment](draft-v6-fig3-placement.svg) | [PDF](draft-v6-fig3-placement.pdf) |
| 4 | [UniProt, Rhea and transport gap filling](draft-v6-fig4-flux.svg) | [PDF](draft-v6-fig4-flux.pdf) |
| 5 | [Endothelial specialization using GTEx lung data](draft-v6-fig5-specialization.svg) | [PDF](draft-v6-fig5-specialization.pdf) |

Run these commands from the repository root in the `thg_standalone` environment.
The second command uses Pandoc to make a sans-serif browser copy with embedded
figures and downloadable tables in `build/thg-review-v7.html`.

```sh
python publication/scripts/plot_draft_v6.py
python publication/scripts/render_draft_v6.py --draft v7
```

Omit `--draft v7` to rebuild draft 6 in `build/thg-review.html`.

Rendering uses checked-in results, catalogues and GO evidence. To refresh the
[figure data](../manuscript/draft-v8-results/figure-data.json), reference energy
pools and supplementary tables from the local run reports and activity matrices,
run `python publication/manuscript/draft-v8-results/extract_review_data.py`.

- [S11](../manuscript/supplementary-data-s11.csv) compares connectivity and HPA agreement.
  NA means the HPA comparison was omitted. The largest component share uses all
  reactions in the filtered graph as the denominator.
- [S12](../manuscript/supplementary-data-s12.csv) gives counts of flux-capable
  copies by compartment for each transport condition. The energy columns describe
  the whole model. Only the cytosolic test was common to all three conditions.

## Draft v4 (v5 reference, 5-figure redesign)

Regenerate all five figures (SVG and PDF) and `../manuscript/table1-v4.csv`
with `/home/reinism/miniconda3/envs/thg_standalone/bin/python publication/scripts/plot_draft_v4.py`.
Every number is read from `../ws1/draft-v5-reference/`,
`../manuscript/draft-v5-results/`, `../manuscript/draft-v4-results/ptr-ceiling/`,
and `../../configs/rhea-transports-v2.json`, and verified by assertions.

- **Figure 1.** [Workflow](draft-v4-fig1-workflow.svg) ([PDF](draft-v4-fig1-workflow.pdf)): compact two-track reference reconstruction and downstream specialization (lung GIMME + endothelial pathway extension).
- **Figure 2.** [Energy & directions](draft-v4-fig2-energy-directions.svg) ([PDF](draft-v4-fig2-energy-directions.pdf)): all-compartment 11×11 energy-cycle assay (90 pools), pre-expansion direction curation (60 changes), and default-bounds biomass optimum shift.
- **Figure 3.** [Compartments & ceiling](draft-v4-fig3-compartments-ceiling.svg) ([PDF](draft-v4-fig3-compartments-ceiling.pdf)): *CES1* GO placement (including unmodelled lipid droplet), per-compartment flux capability (marking `a: 85→39`), and PTR connectivity ceiling vs. energy barrier.
- **Figure 4.** [Rhea transports](draft-v4-fig4-rhea-transports.svg) ([PDF](draft-v4-fig4-rhea-transports.pdf)): single-solute PTR vs. SLC41A1 antiporter, membrane-stratified outcomes for 105 reaction–membrane pairs, and structured table of all 14 placed human transports.
- **Figure 5.** [Tissue & endothelial](draft-v4-fig5-tissue-endothelial.svg) ([PDF](draft-v4-fig5-tissue-endothelial.pdf)): 604-sample GTEx lung retention, AKR1D1/AKR1C4 bile-acid bottleneck, split-scale removed subsystems, and 307-reaction endothelial glycocalyx extension.

## Draft v3 (v5 reference, superseded 4-figure layout)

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
