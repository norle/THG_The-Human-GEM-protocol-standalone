# Scientific review of draft v2 and its figures

## Main argument

The review covered [draft v2](draft-v2.md) and its four rendered figures. The corrected reference is the latest completed general reference in this workspace as of December 1, 2026. Its export finished on November 30 at 10:40 UTC. It contains 15,065 reactions and 177 gapfill transfers. The full lung run records the same JSON checksum as its parent. The pool-reuse run is a separate experimental comparison. [Reference export audit](draft-v2-results/energy/final-reference-validation.json) · [Lung input provenance](draft-v2-results/lung-preserved/lung-result.json)

The central question is how often an enzyme-location assignment yields a functional compartment-specific reaction under the saved exchange bounds. The corrected standalone reference gives the paired result directly. β2 adds 2,140 copies, four are flux-capable before gapfill, and nine afterward. Gapfilling therefore rescues five copies. At final validation, 2,131 copies remain blocked. Feasible flux in the model does not establish tissue activity.

Use the corrected November 30 reference replay throughout the main paper. The archived November 20 build and corrected build share the final 9/2,140 copy result, but the flux-capable transport count changes from 53/178 to 52/177. Keep historical and corrected numbers attached to their own assays. There are 45 recovered selection targets and 48 recovered reactions among 3,391 initially blocked inputs in the corrected gapfill comparison. [Corrected reference run](../../runs/draft-v2-reference-replay/manifest.json) · [Transport comparison](draft-v2-results/rhea-comparison.json)

## Four figure revisions

1. **Workflow.** Draw the measured path from patched Human-GEM through placement, transport selection and energy validation to the corrected reference. Mark where the rule and transport comparisons enter. Carry the corrected reference into the bulk-lung application. Move the unused Human Database branch to Methods and simplify repeated boxes, evidence pills and legend.
2. **Compartment expansion.** Show all three conditions together. Earlier rules proposed 623 copies, retaining multi-location genes raised that to 2,134, and revised GO traversal raised it to 2,140. Put the paired functional result (4 before gapfill, 9 after) beside those counts. Keep one B4GALT1 placement as a worked example. Move the full GO paths and per-compartment breakdown to the supplement.
3. **Transport selection.** Lead with matched arms. PTR-only, Rhea-only and hybrid retained 177, 0 and 177 transports, respectively, and rescued 48, 0 and 48 initially blocked inputs. Four Rhea directional placements were eligible for the hybrid pool. Use cystinosin to illustrate coupling. The present funnel changes units from catalogue records to placements and draws positive width for zero. Give the energy-cycle rejection and its tested denominator space in Results.
4. **Bulk lung.** Relabel the histogram “Reactions retained per lung sample” and add a sample-count axis. GIMME retention includes expression-supported reactions, unknown/no-rule reactions and reactions carrying flux. In the checksum-verified activity matrix, 2,878 reactions classified as blocked in the parent were marked present in all 604 samples. Separate the 14,838-reaction union from the 14,840-reaction curated model. Replace the task grid with parent 255/255, unadjusted lung 148/255 and lung with two complexes preserved 250/255. Two more tasks were unmapped. The first run's failures informed the preservation decision. The isoform explanation was traced for cytochrome c oxidase only. ATP synthase's removal remains unexplained. [GIMME rule](../../src/thg_protocol/cell_specific/gimme.py) · [Lung validation](draft-v2-results/lung-preserved/validation-report.json)

## Results and limitations

Move flux capability next to compartment assignment in Results. Present the historical acetyl-CoA cycle, rejected transfer, and corrected result of zero positive dissipations across 25 solved equations covering 11 of 16 targets. Move KEGG retrieval timings and extrapolation to a supplementary benchmark. Replace the bullet-point Results with paragraphs centered on each comparison, outcome and biological interpretation. Preserve the unresolved pinned VerifyModel check and the lung release-gate failure in the appropriate comparison.

## Follow-up experiments

In the corrected standalone export, 1,748 of the 2,131 blocked copies contained a species participating in just one reaction. In 440 blocked copies, a single-use generated species matched a native target-compartment species on name, compartment, formula and charge. Those descriptive matches motivated a more restrictive intervention requiring curated MAM identity and the same standard InChI. The experiment applied the rule across the whole frozen plan, so its counts use different denominators from the diagnostic subset.

For example, the cytosolic copy of MAR00046 uses the generated adenosine pool `THG_mam01280l_c_84153cb1068f`. The corrected model already contains cytosolic adenosine `MAM01280c`. Both entries carry CHEBI:16335, the same standard InChI including stereochemistry, the formula C10H13N5O4, and charge zero. A flux into one species cannot supply a reaction consuming the other because the solver balances each species ID separately. [Corrected reference JSON](../../runs/draft-v2-reference-replay/artifacts/export-reference/attempt-0003/thg-reference.json)

Pool reuse raised the number of flux-capable copies before gapfill from 4 to 243 and after gapfill from 9 to 252. It also introduced closed-boundary dissipation for all 11 testable energy targets. One verified ATP witness used the ER placement of MAR08357 and 23 inherited reactions. Keep the corrected control as the reference. Review that placement, direction and cofactor access before interpreting increased flux as functional recovery. The experimental model also needs gene-rule reconciliation for seven equivalent pairs before expression analysis. [Paired study and reproduction command](draft-v2-results/pool-reuse/README.md)

The original 2023 β2 and merged models use a different input and workflow. The 2025 legacy batch archives permit a separate within-model transport comparison. [Historical measurements and methodology](../ws3/legacy-copy-flux.md)

## Why the current build has fewer copies and fewer flux-capable copies

**Pool assignment explains much of the flux deficit.** β2's plan normally generates the destination metabolite ID from both the source metabolite ID and the target compartment. Two placements from different source pools can therefore produce distinct species IDs for the same chemical in the same compartment, and a native target-compartment pool can sit alongside them. The 2023 legacy builder instead looked for the destination ID first and reused it when present. For the current corrected export, 1,748 of the 2,131 blocked copies have at least one species occurring in no other reaction. Mass balance alone forces their flux to zero. The conservative pool-reuse experiment increased pre-gapfill flux-capable copies from 4 to 243 but introduced energy dissipation before transport selection. The sink-MILP targets blocked reactions across the network and evaluates individual transport candidates with temporary sources and sinks; it gives no guarantee that every β2 copy will have a complete pathway under the final bounds. [Expansion planning](../../src/thg_protocol/curation/beta2.py) · [Gapfill method](../../docs/workflows/gapfill-sink-milp.md) · [Paired study](draft-v2-results/pool-reuse/README.md)

**Placement explains the smaller denominator.** Comparing compartment suffixes of the 5,067 added IDs in the archived 2023 β2 with the current plan gives the following counts. These compare builds with different parents and annotation sources.

| Destination | 2023 additions | Current additions | Difference, legacy minus current |
|---|---:|---:|---:|
| Cytosol | 1,194 | 73 | 1,121 |
| Extracellular | 945 | 0 | 945 |
| Nucleus | 930 | 285 | 645 |
| All other destinations | 1,998 | 1,782 | 216 |
| Total | 5,067 | 2,140 | 2,927 |

The first three destinations account for 2,711 of the 2,927 net difference. The historical builder included a cytosol fallback for unrecognized location names; the current run sets fallback_location to null. The contribution of the fallback to the historical total has not been measured. The current plan also recorded 657 equivalent-existing decisions and 36 unbalanced-parent decisions. These are counts of decisions in the current run and cannot be subtracted from the historical total to attribute the difference. [Per-compartment counts](../ws2/compartment-resolution/copies_by_compartment.csv) · [Current config](draft-v2-results/reference-replay-config.json) · [2023 source archive and model identities](../ws3/legacy-copy-flux.md)

The saved current evidence resolves zero genes to the extracellular target. Among raw UniProt entries, 637 labelled “Secreted” and 46 labelled “Secreted, extracellular space” were assigned GO:0005576 (extracellular region). The configured target is GO:0005615 (extracellular space). The resolver traverses upward, and the frozen graph records GO:0110165 as the parent of GO:0005576. For example, the P19801 record for “Secreted, extracellular space” carries SL-0112 and GO:0005576. The gene's final location list contains only cell membrane. Preserving explicit extracellular-space evidence during acquisition and resolving it against the configured target is a concrete issue to test. Broad secretion evidence alone does not establish an extracellular reaction. The number of additional placements recoverable by a corrected mapping remains unmeasured. [Frozen evidence](../ws1/frozen/sources/beta2-location-evidence.json) · [Frozen target registry](../ws1/frozen/sources/compartment-registry.json)

## Open questions for the next matched replay

| Question | Discriminating check | What remains unknown |
|---|---|---|
| How many extracellular placements did the current mapping miss? | Preserve the explicit extracellular-space annotation for records such as P19801. Replay the frozen location and placement stages with the same parent and count affected genes and reactions separately. | The 46 raw entries can include repeated proteins or genes. They do not establish how many of the 945 historical placements are supported. |
| Why are there fewer cytosolic and nuclear copies? | Compare historical and current placement decisions on common parent reactions. Trace cytosolic fallback assignments separately from direct localization evidence. | The cytosolic fallback's contribution is unquantified. The nuclear shortfall remains unexplained. |
| Which pool-reuse gains survive an energy-consistent reconstruction? | Review the ER copy of MAR08357, its direction and its access to ER NAD⁺/NADH. Recheck closed-boundary dissipation immediately after β2 and again after gapfill, then remeasure flux-capable copies under the same exchange bounds. | The ATP witness proves one route exists. Alternative routes and the number of physiologically credible rescued copies remain unresolved. |

These are proposed follow-ups. The completed checks and model-specific denominators are in the [pool-reuse experiment](draft-v2-results/pool-reuse/README.md) and [legacy comparison](../ws3/legacy-copy-flux.md).
