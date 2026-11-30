# Updating THG for Human-GEM 2.1.1

## Abstract

- We adapted the 2023 THG reference-model workflow to Human-GEM 2.1.1 and compared the reconstruction with its own input, in which reaction `MAR20193` was blocked. The published THG model provides a historical structural comparison.
- On frozen evidence, retaining genes assigned to multiple compartments raised the number of proposed reaction copies from 623 to 2,134. Updating the Gene Ontology (GO) mapping brought the total to 2,140. A fresh run reproduced the final model files byte for byte.
- The updated THG model (Build B) retains the patched baseline's passing task outcomes and adds 2,140 compartment copies and 178 putative transports. The blocked-reaction check classified 9 of 2,140 copies and 53 of 178 putative transports as flux-capable under the model exchange bounds. Matched quality checks show more blocked reactions and dead ends. The standalone MEMOTE total scores are tied at 0.649, while individual MEMOTE metrics show the same increase in blocked reactions and dead ends.

## 1. Introduction

- Original THG curated a Human1 reference in β1, expanded compartment-specific isoenzyme reactions in β2, and merged the expanded reconstruction with a separately built Human Database. [Marin de Mas et al. 2023](https://doi.org/10.3390/bioengineering10050576)
- A compartment-specific copy proposes that a reaction can occur at a second site. Whether it can carry flux also depends on the availability of substrates and routes for its products. We therefore measured both the placements added to Human-GEM 2.1.1 and their flux capability under the model’s exchange bounds.
- The benchmark covers reference curation, compartment expansion and transport gapfill. The optional Human Database branch was disabled in builds B and C. [Workflow comparison](../ws3/README.md)

## 2. Methods and implementation

### From legacy scripts to a replayable reference build

- The legacy protocol ran reconstruction scripts separately and wrote their outputs to stage-specific folders. The standalone package connects these stages in one command, `thg-run reference`. A run records inputs, attempts, validation outcomes and output checksums. Changed upstream artifacts invalidate dependent results, so a curator can resume an interrupted build and trace which input produced an exported model. [Legacy implementation review](../../docs/about/legacy-comparison.md) · [Run and resume semantics](../../docs/workflows/runs.md)
- The 2023 Human Database merge used names and reaction similarity to reconcile models. The optional standalone merge produces a plan a curator can inspect. It links metabolite identifiers within a compartment using shared annotations and requires matching formula and charge before consolidating the species. Builds B and C bypassed this step. Their sizes therefore reflect a different starting model and reconstruction scope from the published THG. [Historical workflow mapping](../ws3/README.md) · [Merge method](../../docs/workflows/final-thg.md)

### Reconstruction and assessment

- **β1 curation.** Protect objective reactions during cleanup. Require exact structural identity and compatible shared database identifiers for metabolite consolidation. Preserve protons and water in reaction identity. Limit automated β1 balancing to supported proton/water adjustments.
- **β2 expansion.** Record versions of GO, GOA, UniProt, Rhea and Reactome in the frozen configuration. Earlier acquisition read only the first 500 UniProt matches without an organism filter. The updated client restricts queries to human entries, reads every page and obtains GO identifiers from the UniProt location vocabulary. Resolve GO annotations to the most specific configured targets. Retain multi-location genes, apply confidence criteria to gene–protein–reaction (GPR) rules and exclude mass- or charge-unbalanced parent reactions from copying. [Acquisition history and rule changes](../../docs/contributing/refactoring-changes-2026-10.md)
- **Gapfill.** Generate putative transport reactions (PTRs) between compartments for copies of the same source metabolite. Connectors join otherwise separate network components. A mixed-integer linear program (MILP) selects additional transports to recover flux under a reaction budget. Use directional bounds for type A candidates and exclude sink-only target coverage from MILP credit. Solve to zero relative gap, apply the secondary rank-and-ID objective and remove connectors carrying no flux under the verification conditions. [Gapfill method](../../docs/workflows/gapfill-sink-milp.md)
- **Human transport evidence comparison.** A separate analysis applies a membrane-specific Rhea 141 catalogue to the frozen Build B gapfill input. The hybrid solver retains putative alternatives and prefers supported mechanisms at equal coverage count and cost. Build B and its independent replay, Build C, used the PTR-only method. [Catalogue and comparison](../ws1/rhea/README.md)
- **Benchmark and controls.** Block both bounds of `MAR20193` in the patched comparison model. Use the pinned RAVEN mapping, closed medium and two native Gurobi threads. Treat any optimal result with bound or constraint violation above `1e-7` as unresolved. Record invalid mappings separately. [Benchmark settings](../benchmark_settings.json)
- **Replay.** Use the frozen acquisition snapshot, record artifact checksums and stage attempts, and compare resumed B with fresh C. B reused its early stages. [Replay protocol and limits](../ws1/replay-b-vs-c/README.md)
- **Safeguards exercised in regression tests.** GPR rules preserve the distinction between required subunits (AND) and alternative enzymes (OR) during simplification. Reaction equivalence requires matching source metabolites and bounds. Gapfill rejects reaction-ID collisions and returns the input model intact after failure. Tests exercise these failure cases individually. Their contributions to final-model flux have yet to be quantified. [Audit reproductions and fixes](../../reviews/2026-11-03-function-audit/fixes.md) · [Evidence by change](../ws2/fixes.csv)
- **Capabilities outside the benchmark.** Curators can review proposed conservation or chemistry repairs, apply approved changes to a model copy and recheck the result. The package also supports configured pathway additions, the HiGHS gapfill solver and downstream expression-based reconstruction with GIMME. GIMME reports per-sample failures and excludes failed samples from the expression consensus denominator. [Repair workflow](../../docs/workflows/conservation.md) · [Cell-specific workflow](../../docs/workflows/cell-specific.md) · [Pipeline inventory](../ws2/fixes.csv)

![Two reconstruction routes from reference curation through the final model](../figures/figure1_workflow.svg)

**Figure 1.** The 2023 protocol and the benchmark share β1 curation and β2 expansion. Read each row from left to right. The 2023 route ends with a Human Database merge. The benchmark adds putative transport reactions to the expanded reference and compares the final B export with the patched input.

## 3. Results

### 3.1 Compartment resolution

- Retaining genes assigned to multiple compartments accounted for 1,511 of the 1,517 additional proposed copies on frozen B evidence (Fig. 2). It also assigned locations to 841 additional genes. In a separate earlier evidence set, the corresponding gene gain was 848 of 2,870 baseline genes. Both comparisons replay earlier standalone rules. [Frozen ablation](../ws2/compartment-resolution/summary.json) · [Earlier evidence set](../ws2/gene_locations.json)
- Changing the GO resolver then added five cytoskeletal copies and one cell-membrane copy. The resolver can place an axonemal microtubule term in both cilium and cytoskeleton, and maps the mitochondrial inner membrane to the more specific inner mitochondrial compartment. The final proposal file matches Build B byte for byte. [Compartment counts](../ws2/compartment-resolution/copies_by_compartment.csv) · [Resolution rules](../../docs/protocol/beta2-compartment-resolution.md)
- Human Protein Atlas (HPA) locations overlapped inferred gene targets for the same number of genes in each variant (645 of 945 comparable genes). Mean Jaccard similarity, the fraction of locations shared across the two sets, was 0.5027, 0.5027 and 0.5022. The gain in placements therefore came with little change in concordance on these genes. [Ablation agreement](../ws2/compartment-resolution/summary.json)
- Preliminary final-model HPA comparison across all mapped compartments (1,494 comparable genes per model): any overlap 975 → 1,118, mean Jaccard 0.365 → 0.394, exact matches 244 → 229. Agreement describes concordance with mapped HPA evidence. [HPA results and limits](../ws2/hpa/README.md)

![Comparison of assigned genes and proposed reaction copies across compartment-rule variants](../figures/figure2_compartment_ablation.svg)

**Figure 2.** Effect of two successive rule changes on the same frozen evidence. Rows show cumulative changes from the earlier standalone policy, which discarded multi-location genes and used the earlier GO mapping. Panel A counts genes with an assigned location. Panel B counts proposed reaction copies. A gene can support several placements.

### 3.2 Safeguards during expansion

- **Identity.** The shared-identifier safeguard vetoed all 11 archived isomer or generic/specific merge proposals. The consolidation defect was introduced during the redesign. [Archived proposals](../ws2/correctness.json)
- **Chemistry.** The parent-balance safeguard excluded 26 proposed copies of 14 unbalanced parents. Eleven of those parents were charge-only cases. [Archived proposals](../ws2/correctness.json)
- **Numerics.** Archived β1 task 21 returned an optimal point with a `3.03e-7` bound violation. The recheck on unpatched Human-GEM 2.1.1 returned 20 infeasible tasks and an unresolved task 21. The new optimal point had a `5.52e-7` maximum bound violation. [Archived β1](../ws2/historical-failure/task_results_archived-beta1.json) [Unpatched recheck](../ws0/unpatched-recheck/task_results_human211-unpatched.csv)
- **Transport selection.** Build B retained 16 of the 152 proposed connectors after flux verification. The gapfill plan added 178 putative transports in total. The 162 non-connector transports covered 621 targets in the MILP coverage matrix. The transport energy-cycle filter was enabled and recorded as skipped because no energy metabolite was identified. [Gapfill evidence](../ws1/gapfill-change/README.md)
- **Rhea transport comparison.** Build B's compartment rules excluded 26 of the 33 catalogue records. Four Rhea-supported directional placements entered the hybrid pool and zero survived verification. The Rhea-only arm retained no transports and recovered no reactions. Hybrid and PTR-only each retained 178 putative transports and restored flux in the same 49 of 3,391 initially blocked input reactions under the gapfill flux test at `1e-4` with temporary sinks removed. The energy-cycle gate was skipped in all three arms. [Three-way comparison](../ws1/rhea/README.md#build-b-results)
- **Checking existing transport annotations.** With model Rhea IDs hidden, matching the chemistry and compartment pair identified 25 existing reactions. On revealing the IDs, 22 agreed, one had no Rhea annotation and two disagreed. For example, the participants of `MAR08676` matched R-carnitine while its reaction annotation identified S-carnitine. This provides a specific curation target. The denominator comprises equation matches only. [Masked identity audit](../ws1/rhea/README.md#existing-reaction-identities)

![VerifyModel results by build stage and numerical residuals for unresolved task-21 solves](../figures/figure3_expansion_safeguards.svg)

**Figure 3.** Panel A shows how often the model correctly failed to perform a forbidden task in closed medium. All 21 tests passed at each Build B stage. Panel B shows two separate task-21 solves for ATP production from phosphate and oxygen. Both returned an optimal solver status, but their maximum bound violations exceeded the acceptance limit (dashed line, 10⁻⁷). Both outcomes remain unresolved.

### 3.3 Updated model and benchmark

- **Historical comparator.** The repository THG-2023 SBML file matches supplement S2 byte for byte. Under the current COBRApy loader it contains 20,677 reactions, 14,058 metabolites, 3,394 genes and 9 compartments. The file has 13,840 reaction-linked species, matching the paper’s metabolite count. The paper reported 3,392 genes, two fewer than the 3,394 gene products declared in the file. [Historical evidence](../ws3/README.md)
- **Updated model.** Build B contains 15,066 reactions, 12,927 metabolites, 2,870 genes and 13 compartments. Patched Human-GEM 2.1.1 contains 12,748 reactions, 8,374 metabolites, 2,870 genes and 9 compartments. The added compartments are cell membrane, cilium, cytoskeleton and vesicle. [Build B statistics](../ws3/model_stats_rebuilt-b.csv) [Patched baseline statistics](../ws0/model_stats_patched.csv)
- **Coverage and topology.** All 2,140 compartment copies and 178 putative transports are assessable and mass- and charge-balanced. Structural dead-end metabolites increase from 623 to 3,651 against the patched baseline. In the COBRApy blocked-reaction check under the saved exchange bounds, 9 copies, all 16 retained connectors and 37 of 162 other transports were flux-capable. That check measured 47 recoveries among 3,393 initially blocked reactions, including five β2 copies. The total blocked count increased to 3,471 after adding the transports. [Flux classification](../ws4/coverage-rebuilt-b/flux_coverage.json) [Coverage results](../ws4/coverage-rebuilt-b/coverage.json)
- **Functional tasks.** On both Build B and the patched baseline, VerifyModel 21/21, Essential 57/57 and Full 255 passes with two invalid mappings. Both invalid tasks use 10,13,16-docosatriynoic acid and have no matching model metabolite. [Build B VerifyModel](../ws1/rebuild-b/gates/task_results_b-rebuilt-final-verify.csv) [Build B Essential and Full](../ws1/rebuild-b/gates/task_results_b-rebuilt-final.csv) [Patched baseline](../ws0/pinned-refresh/task_results_human211-patched.csv)
- **Consistency and quality.** Build B's SBML and JSON have identical reaction stoichiometry. Both fail the raw MEMOTE stoichiometric-consistency LP. The unfiltered result differs from curated validation. JSON preserves 64 pseudo-subsystem exclusions missing from the SBML metadata. Native curated checks therefore pass on JSON and fail on SBML. With the same 66 exclusions, including two biomass reactions, both formats pass the curated check. [Raw check](../ws4/consistency/rebuilt-b-raw.json) [Shared-exclusion check](../ws4/consistency/rebuilt-b-exclusions.json)

- **Matched quality.** Both SBML models pass curated stoichiometric consistency with 66 exclusions. Blocked reactions rise from 1,257 to 3,471, dead-end metabolites from 623 to 3,651 and obligatory loops from 2 to 8. Counts of mass- and charge-imbalanced reactions are unchanged under the matched checks. [Quality table](../ws4/matched-refresh/quality_table.csv)
- **Standalone MEMOTE.** MEMOTE 0.17.0 gives total scores of 0.6490 for the patched baseline and 0.6488 for Build B. The consistency score is 0.452 in both. The annotation scores are 0.777 and 0.789 for metabolites, 0.764 and 0.772 for reactions, 0.467 and 0.467 for genes, and 0.818 and 0.813 for SBO terms. Of 77 test functions, only the per-metabolite energy-cycle test changes outcome between the models. The fraction of blocked reactions rises from 0.099 to 0.230, dead-end metabolites from 0.044 to 0.152, and duplicate metabolites within compartments from 0.002 to 0.231. The total score does not capture these differences. Build B ran on a different machine and thread count from the patched score reported here. A patched run on Build B's machine matched on every test outcome and on the total score. [MEMOTE results and limits](../ws4/matched-refresh/README.md#paired-memote-results)
- **Closed-boundary and energy checks.** The metabolite leakage check reports 25 producible metabolites in the baseline and zero in Build B. The energy-cycle check ran on 10 recognised baseline metabolites and was unevaluable in B. Candidate copies share MetaNetX cross-references with existing cytosolic metabolites, so the routine cannot uniquely identify its targets. [Quality evidence](../ws4/matched-refresh/README.md)

![Flux capability by addition class and blocked-reaction and dead-end counts for both models](../figures/figure4_flux_coverage.svg)

**Figure 4.** Panel A shows reactions that can carry flux under the saved exchange bounds, divided by all additions in each class. The 178 putative transports comprise 16 connectors and 162 other selected transports. Panel B counts blocked reactions and dead-end metabolites across each entire model. The patched baseline precedes both compartment expansion and gapfill.

**Table 1.** Model structure and task outcomes. Task entries give passes / tasks in the suite. The two remaining Full tasks had invalid metabolite mappings in both models. Dashes mark the historical model, for which no matched task benchmark was performed. [Source CSV](table1.csv)

| Model | Reactions | Metabolites | Genes | Compartments | VerifyModel | Essential | Full |
|---|---:|---:|---:|---:|---:|---:|---:|
| THG-2023 (S2 file) | 20,677 | 14,058 | 3,394 | 9 | — | — | — |
| Patched Human-GEM 2.1.1 | 12,748 | 8,374 | 2,870 | 9 | 21/21 | 57/57 | 255/257 |
| Rebuilt THG (Build B) | 15,066 | 12,927 | 2,870 | 13 | 21/21 | 57/57 | 255/257 |

### 3.4 Reproducibility

- Resumed B and fresh C produced byte-identical final JSON, SBML and PTR-only gapfill plans. Seven stage output differences were in fingerprints or run provenance. [Replay evidence](../ws1/replay-b-vs-c/README.md)
- Current-code coverage produced identical records for all 141 components with one and eight workers. The one-worker rerun took 2,093 seconds and the saved eight-worker B run took 722 seconds. These timings came from separate runs. [Serial comparison](../ws1/gapfill-change/serial/comparison.json) [B coverage](../ws1/gapfill-change/README.md)
- Both builds ran on the same machine using the same frozen snapshot. The result verifies computational replay under those conditions.

## 4. Discussion

- The rebuild extends the model from nine compartments to thirteen with the same 2,870 genes. Most additional placements came from retaining evidence that one gene product can occur at more than one site. Only nine compartment copies could carry flux under the tested exchange bounds. The blocked copies identify sites where the localisation evidence and the connected metabolic network need to be examined together.
- Passing the same functional tasks constrains what can be claimed about the expansion. Those tests establish preservation of the measured functions, while the rise in blocked reactions and dead ends shows that many new placements lack a usable route under the benchmark conditions.
- The published THG model establishes historical scope. The patched Human-GEM comparison measures the combined effect of the current reference workflow. Only the frozen rule and transport comparisons isolate individual reconstruction choices. The standalone replay establishes reproducibility with the same machine and evidence snapshot.

## Data and code availability

- The evidence archive links each reported measurement to its regeneration command, input hashes and solver settings. [Evidence index](../README.md) [Claim audit](evidence-audit.md)
- Archive the release artifacts after the release decision.
