# A standalone implementation of the THG protocol for reproducible human metabolic model reconstruction

## Abstract

- The standalone THG package records the evidence and decisions used to build a human metabolic reference model. Curators can inspect a proposed change and resume a build from saved stages.
- On the same machine with the same frozen evidence, a resumed build and a fresh build from patched Human-GEM 2.1.1 produced byte-identical SBML models, JSON models, and transport plans.
- Retaining genes assigned to multiple locations added 1,511 proposed reaction copies. Revising the Gene Ontology (GO) mapping added six more, bringing the total to 2,140.
- The rebuild preserved the input’s metabolic task outcomes. Only nine new compartment copies could carry flux under the saved exchange bounds.

## Introduction

- The 2023 THG protocol curated a Human1 reference, expanded reactions into compartments supported by enzyme localization, and merged the result with a separately built Human Database. [Original THG protocol](https://doi.org/10.3390/bioengineering10050576) · [Historical workflow and model files](../ws3/README.md)

- The original repository used separate scripts with stage-specific outputs. The independently maintained Python package connects those stages and saves inputs, proposals, and validation results alongside the model. [Repository lineage](../../README.md) · [Legacy implementation comparison](../../docs/about/legacy-comparison.md)
- We assessed the update by replaying a reference build, isolating two compartment-rule changes, and comparing the final model with its patched Human-GEM 2.1.1 input. The published 2023 model provides historical context.

## Results

### A curator can inspect and replay a reference build

- A curator starts a configured build with `thg-run reference`. Reference curation (β1) records proposed metabolite consolidations and balance adjustments. [Reference workflow](../../docs/workflows/reference.md)
- Compartment expansion (β2) records the source reaction, gene rule, target compartment, and identifier for each proposed copy. Transport gapfill produces a separate plan. Both remain available for inspection after automatic application.
- The run manifest records stage attempts, input dependencies, and output checksums. On resumption, the runner can reuse completed work and repeat stages affected by an input change. [Run and resume semantics](../../docs/workflows/runs.md)

![Four stages of a reference build, the records a curator can inspect, and the agreement between resumed and fresh exports](../figures/draft-v1-workflow.svg)

**Figure 1. Records produced by the reference workflow and the result of replay.** The upper row follows the route used in the benchmark. The lower panel compares the resumed and fresh builds. Digest prefixes identify the exported files. Both builds used putative transport gapfill and bypassed the optional Human Database reconstruction and merge. [Build configuration](../ws1/reference-b-frozen.json) · [File comparison](../ws1/replay-b-vs-c/comparison.json)

- Build B reused earlier stages and recomputed later gapfill and export stages. Build C started from scratch on the same machine with the same frozen evidence.
- The final SBML model, JSON model, and gapfill plan matched byte for byte. Seven stages differed in records containing run names, paths, or fingerprints. [Replay procedure and results](../ws1/replay-b-vs-c/README.md)
- The replay tested reconstruction from saved evidence. Fresh database acquisition and replay across machines remain open questions.

### A curator can trace a compartment assignment and measure the effect of a rule

- Frozen UniProt annotations for *B4GALT1* include Golgi stack membrane, cell membrane, and filopodium. The resolver maps them to the Golgi apparatus, cell membrane, and cytoskeleton, respectively. [Frozen gene-location records](../ws1/frozen/sources/beta2-location-evidence.json) · [Compartment resolution rules](../../docs/protocol/beta2-compartment-resolution.md)
- For the β-1,4-galactosyltransferase reaction `MAR00081`, the expansion plan retains the Golgi reaction and proposes cell-membrane and cytoskeletal copies. A curator can trace the cytoskeletal proposal to the filopodium annotation and assess whether it supports catalysis at that site (Fig. 2A). [Archived expansion-plan checksum](../ws2/compartment-resolution/summary.json)

![Three B4GALT1 annotations traced to decisions for MAR00081, followed by the contribution of each rule change to the full expansion plan](../figures/draft-v1-placements.svg)

**Figure 2. From one location record to the effect of a rule across the reconstruction.** Panel A follows three selected UniProt annotations for *B4GALT1* (ENSG00000086062) through the saved build. Panel B counts proposed copies across all eligible reactions under three successive configurations of the standalone implementation. Each increment changes one rule on the same frozen inputs. [Per-compartment counts](../ws2/compartment-resolution/copies_by_compartment.csv)

- Earlier standalone rules discarded genes assigned to multiple locations and proposed 623 copies. Retaining those genes increased the number with an assigned location from 1,620 to 2,461 and the number of proposed copies to 2,134. [Frozen rule comparison](../ws2/compartment-resolution/README.md)
- Updating the GO mapping added five cytoskeletal copies and one cell-membrane copy. The resulting plan contained 2,140 proposed copies and matched the plan used for Build B.
- Of the 945 genes comparable across all three configurations, 645 had at least one location in common with the Human Protein Atlas in each configuration. [Agreement and plan checksums](../ws2/compartment-resolution/summary.json)

- The current metabolite-identity rule rejected all 11 archived proposals to merge isomers or generic and specific species with conflicting database identifiers. This check addressed a defect introduced during the redesign.
- Checking parent-reaction chemistry excluded 26 proposed copies of 14 unbalanced reactions. [Archived proposals and outcomes](../ws2/correctness.json)

### The Human-GEM rebuild preserves task outcomes and exposes gaps in connectivity

- The rebuild added four compartments (cell membrane, cilium, cytoskeleton, and vesicle) and retained the same 2,870 genes. Its 2,140 compartment copies and 178 putative transports were all assessable and balanced for mass and charge. [Model coverage](../ws4/coverage-rebuilt-b/coverage.json)
- Under the saved exchange bounds, nine compartment copies and 53 transports could carry flux. The latter comprised all 16 retained connectors and 37 of 162 other selected transports. [Flux classification](../ws4/coverage-rebuilt-b/flux_coverage.json)
- The input and rebuilt model passed the same metabolic tasks. Across the whole model, blocked reactions and structural dead-end metabolites increased (Table 1).

**Table 1. Matched input and output of the reference workflow.** Both columns use the same patched input lineage and task mappings. A VerifyModel pass means the model correctly failed to perform a forbidden task in closed medium. Two Full tasks in each model refer to an unmapped metabolite and remain unassessed. [Model checks](../ws4/matched-refresh/quality_table.csv) · [Input tasks](../ws0/pinned-refresh/task_results_human211-patched.csv) · [Rebuilt VerifyModel tasks](../ws1/rebuild-b/gates/task_results_b-rebuilt-final-verify.csv) · [Rebuilt Essential and Full tasks](../ws1/rebuild-b/gates/task_results_b-rebuilt-final.csv)

| Measure | Patched Human-GEM 2.1.1 | Rebuilt THG reference |
|---|---:|---:|
| Reactions | 12,748 | 15,066 |
| Metabolites | 8,374 | 12,927 |
| Genes | 2,870 | 2,870 |
| Compartments | 9 | 13 |
| Blocked reactions | 1,257 | 3,471 |
| Structural dead-end metabolites | 623 | 3,651 |
| VerifyModel tasks passed | 21/21 | 21/21 |
| Essential tasks passed | 57/57 | 57/57 |
| Full tasks passed | 255/257 | 255/257 |

- Overall MEMOTE scores were 0.6490 for the input and 0.6488 for the rebuild. Obligatory loops increased from two to eight. [Matched quality and MEMOTE results](../ws4/matched-refresh/README.md)
- The matched energy-cycle check could evaluate ten target metabolites in the input. Shared identifiers prevented unique target assignment in the rebuild, leaving its outcome unknown. The transport-selection energy-cycle filter was also skipped. [Transport verification](../ws1/gapfill-change/README.md)

## Methods

- **Implementation.** The package includes the reference command, an offline example, version-controlled configurations, and validation tools.
- **Benchmark input.** We set both bounds of `MAR20193` to zero in Human-GEM 2.1.1 and used the patched model for all input–output comparisons. In the unpatched recheck, 20 forbidden tasks were infeasible. Task 21 remained unresolved because the maximum bound violation exceeded the acceptance threshold. [Benchmark settings](../benchmark_settings.json) · [Unpatched task recheck](../ws0/unpatched-recheck/task_results_human211-unpatched.csv)
- **Build scope.** We used frozen gene, reaction, and location evidence. The benchmark bypassed the optional Human Database branch. The published 2023 model included the original merge. [Frozen build configuration](../ws1/reference-b-frozen.json) · [Historical comparison](../ws3/README.md)

- **Placement rules.** Alternative enzymes can support different locations. A complex requires its subunits to share a location. We replayed location resolution, gene-rule inference, and expansion planning while changing one rule at a time on the same evidence and parent model. [Compartment-rule replay](../ws2/compartment-resolution/README.md)
- **Transport selection.** The workflow generated candidate transfers of the same metabolite between eligible compartments. It selected connectors, used mixed-integer optimization to choose additional transports under a reaction budget, and removed connectors carrying no flux under verification conditions. [Gapfill method](../../docs/workflows/gapfill-sink-milp.md)

- **Task assessment.** We used pinned task tables and metabolite mappings with two Gurobi threads. Optimal solutions required finite bound and constraint residuals of at most 10⁻⁷. [Task settings](../benchmark_settings.json) · [Closed-medium verification detail](../figures/figure3_expansion_safeguards.svg)
- **Flux assessment.** We used the COBRApy blocked-reaction check under the saved exchange bounds. Transport selection used a separate coverage calculation. [Flux assessment](../ws4/coverage-rebuilt-b/flux_coverage.json)
- **MEMOTE.** The standalone MEMOTE 0.17.0 runs used different machines and thread counts. Repeating the patched input on the rebuild machine reproduced its total score and test outcomes. [MEMOTE run conditions](../ws4/matched-refresh/README.md)

## Discussion

- A curator can follow an individual proposal back to its evidence. For the cytoskeletal copy of `MAR00081`, the decision to review is how the workflow interpreted the protein’s filopodium annotation.
- Retaining multi-location genes accounted for 1,511 of the 1,517 additional proposals under the updated rules. This policy explains most of the increase in placements on the frozen evidence.

- Most new copies were blocked under the tested conditions. Distributing the evidence and validation records with the model lets curators review both the localization assignment and the routes that supply substrates or remove products.
- The task results establish preservation of the tested functions under the benchmark conditions. Establishing which proposed reactions operate at these sites in human cells requires additional biological evidence.

## Code and data availability

- The repository provides the package, installation instructions, and an offline quickstart. [Standalone repository](https://github.com/norle/THG_The-Human-GEM-protocol-standalone) · [Offline quickstart](../../docs/quickstart.md)
- The publication archive records the model, frozen configuration, solver settings, commands, and checksums. The benchmark used source revision `1805783f`, with earlier stages reused in Build B. [Publication evidence index](../README.md) · [Figure generation script](../scripts/plot_draft_v1.py)
