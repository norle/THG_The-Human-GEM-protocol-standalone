# Why the current β2 has fewer copies than legacy, and what the fix changes

December 2, 2026. The plan analysis below used the frozen inputs of the November 30 corrected reference replay (`runs/draft-v2-reference-replay`). The full replay with the fix is reported in its own section further down.

## The cause: localization used a GPR from the wrong gene namespace

`infer-complex-and-isoenzyme-locations` resolves each reaction's locations from `candidate_sgpr` when one exists, and falls back to the model GPR otherwise (`src/thg_protocol/workflow/beta2/_stages.py:148`). For reactions that keep their model GPR, `candidate_sgpr` is often filled from KEGG EC-to-gene evidence written in Entrez IDs. Location evidence is keyed by Ensembl ID. Those reactions therefore find no gene locations and receive no copies.

- MAR00001: the model GPR lists six Ensembl genes, while `candidate_sgpr` is `4023`. The resolved rules are empty.
- Of the 7,746 reactions with a GPR, **2,992** use an all-Entrez sGPR for localization. Another 81 use an Ensembl sGPR that differs from the model GPR, usually Reactome complex structure.
- The stage's `unresolved` list holds 16,604 Entrez entries and 853 Ensembl entries.

The behaviour came in with commit `601b9d9` (canonical sGPR evidence, August 28). The sGPR documentation treats KEGG and Rhea candidates as supporting evidence. The fix uses the sGPR only when all of its genes are genes of the reaction's model GPR, and uses the model GPR otherwise. Reapplying the existing logic to the saved inputs reproduces the saved rules with zero mismatches.

## Current, fixed and legacy builds

All rows count β2 copies before gapfill. "Flux-capable" is COBRApy `find_blocked_reactions` on the retained copies, with inherited exchange bounds and a cutoff of 1e-7. The energy gate is `energy_gate_expansion`, the same gate the current pipeline uses.

| | Current (pool reuse, gated) | Fixed, pool reuse, gated | Fixed, isolated pools | Legacy 2023 β2 |
|---|---:|---:|---:|---:|
| Reactions with a location rule | 4,500 | 7,306 | 7,306 | — |
| Copies proposed | 2,111 | 5,102 | 5,152 | 5,067 |
| Rejected by energy gate | 7 | 17 | 0 | not gated |
| Retained | 2,104 | 5,085 | 5,152 | 5,067 |
| Flux-capable before gapfill | 236 (11.2%) | **720 (14.2%)** | 47 (0.9%) | 2,029 (40.0%) |

The legacy build used a different parent (Human1, June 2022), different location rules and its own saved exchange bounds. Its rate is a reference point, not a matched control.

### By compartment

| Compartment | Legacy copies | Legacy flux-capable | Fixed copies | Fixed flux-capable | Fixed copies using only native pools |
|---|---:|---:|---:|---:|---:|
| Cytosol `c` | 1,194 | 827 | 191 | 70 | 76 |
| Extracellular `e` | 945 | 416 | 0 | 0 | 0 |
| Nucleus `n` | 930 | 149 | 553 | 52 | 29 |
| ER `r` | 591 | 170 | 785 | 266 | 143 |
| Mitochondria `m` | 569 | 238 | 671 | 140 | 72 |
| Golgi `g` | 379 | 35 | 206 | 11 | 7 |
| Peroxisome `x` | 363 | 173 | 410 | 142 | 51 |
| Lysosome `l` | 96 | 21 | 119 | 6 | 4 |
| Cell membrane `a` | — | — | 776 | 17 | 0 |
| Inner mitochondria `i` | — | — | 596 | 10 | 0 |
| Vesicle `v` | — | — | 512 | 0 | 0 |
| Cytoskeleton `ck` | — | — | 208 | 3 | 0 |
| Cilium `ci` | — | — | 58 | 3 | 0 |
| **Total** | **5,067** | **2,029** | **5,085** | **720** | **382** |

## The matching total is a coincidence of composition

The fixed plan reproduces **1,261** of the 5,067 legacy placements, matched as parent reaction plus destination compartment. Of its 5,102 proposals, 2,150 are in the five compartments the legacy registry lacked. The legacy placements the fixed plan does not reproduce break down as follows:

| Reason | Legacy copies |
|---|---:|
| Current GO/UniProt evidence places the genes only in other compartments | 2,178 |
| The legacy copy's genes are not in the curated Human-GEM 2.1.1 parent GPR | 1,007 |
| The genes have no current location evidence | 269 |
| Parent reaction absent from the current model | 152 |
| Current parent has no GPR | 155 |
| Other (equivalent existing reaction, AND-complex intersection, parent already in destination) | 45 |

The first row is mostly legacy cytosol (866) and extracellular (587) copies. This agrees with the legacy substring rules and cytosol fallback described in [legacy-placement-rules.md](legacy-placement-rules.md). The current build uses no extracellular placement at all, because UniProt "Secreted" resolves to GO:0005576 and the configured target is GO:0005615. The earlier estimates of +34 and +285 extracellular copies ([beta2-rebuild-comparison.md](beta2-rebuild-comparison.md)) were measured with the sGPR bug present. They understate the effect and need remeasuring.

## Why flux capability before gapfill is low

A copy carries flux only if every participant connects to the rest of the network. Copy flux tracks pool connectivity almost completely:

| Copy participants | Flux-capable |
|---|---:|
| All native compartment pools | 348 / 382 (91%) |
| Generated pools shared with other copies | 372 / 1,217 (31%) |
| A generated pool used by no other reaction | 0 / 3,486 (0%) |

Most copies need a metabolite the destination compartment does not contain. None of the 2,150 copies in the five added compartments (cell membrane, inner mitochondria, vesicle, cytoskeleton, cilium) can use only native pools. Gapfill transport selection exists to connect these pools, and the low pre-gapfill rate is therefore expected. The legacy rate was probably higher mainly because 2,139 of its copies sat in cytosol and extracellular space, where pools exist. Their flux-capable rates were 69% and 44%.

Native pool reuse is what makes the connected copies possible. Without it, the fixed plan has 47 flux-capable copies of 5,152. With reuse and the energy gate there are 720. Reuse requires the same MAM stem, name, formula, charge and standard InChI, and the gate removes the 17 copies that create energy-generating cycles.

## Full reference replay with the fix

Commit `e382de2` was replayed end to end on rigs-server on December 2, 2026 as `draft-v3-sgpr-fix-reference`. The run used the frozen inputs and settings of the November 30 replay; only the paths and run name were changed ([config](../ws1/sgpr-fix-reference-rigs.json)). Pool reuse and both energy gates, after β2 and after gapfill, were on. The environment was pinned to the local versions: Python 3.12, cobra 0.31.1, optlang 1.9.1, Gurobi 12.0.1 and memote 0.17.0. The run directory is `runs/draft-v3-sgpr-fix-reference` and is not tracked in git.

| | November 30 reference | sGPR fix |
|---|---:|---:|
| β2 copies proposed | 2,140 | 5,102 |
| Removed by the β2 energy gate | — | 17 |
| Copies in the reference | 2,140 | 5,085 |
| Flux-capable copies before gapfill | 4 (0.2%) | 720 (14.2%) |
| Flux-capable copies after gapfill | 9 (0.4%) | 775 (15.2%) |
| Copies rescued by gapfill | 5 | 55 |
| Transports added by gapfill | 177 | 170 |
| Flux-capable transports | 52 | 78 |
| Reference reactions | 15,065 | 18,003 |
| Largest network component, before → after gapfill | 75.3% → 95.1% | 85.8% → 97.1% |
| Closed-boundary energy cycles, JSON and XML exports | 0 of 11 tested | 0 of 11 tested |

The plan and β2 counts match the offline estimate above exactly. Gapfill stopped with a partial plan when the energy-cycle gate rejected further additions. The gate warnings are the same nine as in the November 30 run. The blocked-reaction count rises from 5,542 to 5,553 after gapfill only because 92 of the 170 added transports are blocked themselves. No inherited reaction or copy lost flux capability. Metabolic tasks were not part of this run.

## Shared metabolite pools

Measured December 2, 2026, offline, with `fixed_beta2.py` on the same frozen inputs as the "Fixed, pool reuse, gated" column above. Before this change, a copy reused a native pool only when the standard InChI matched, and every other participant got a pool keyed on its source compartment. Copies from c and r into the same compartment therefore used two separate pools of one metabolite. In the gapfilled sGPR-fix reference, 1,621 metabolite–compartment combinations had two or more pools, and 185 of them duplicated a native pool, mostly InChI-less glycoproteins. Gapfill only pairs metabolites across compartments, so it could never join them.

The planner now uses one generated pool per `MAM` stem and target compartment, and reuses a native pool without an InChI when stem, name, formula and charge match. Pools stay apart when the chemistry differs. The only remaining case is dehydrodolichol diphosphate (MAM01657), which Human-GEM gives formula C100H161O7P2 in c and C40H65O7P2 in r.

| | Separate pools | Shared pools |
|---|---:|---:|
| Copies proposed | 5,102 | 4,238 |
| Removed by the energy gate | 17 | 13 |
| Copies retained | 5,085 | 4,225 |
| Flux-capable before gapfill | 720 (14.2%) | 967 (22.9%) |
| Metabolite–compartment combinations with more than one pool | 1,621 | 1 |

Fewer copies are proposed because copies of chemically identical parents from different source compartments become identical in the target compartment and are recorded as equivalent. Flux-capable copies by compartment with shared pools: r 285, m 158, x 150, a 85, c 82, n 65, i 49, g 47, ci 13, v 12, l 12, ck 9. [Retained and flux-capable copy IDs](sgpr-location-fix/shared_pools_result.json)

## Pipeline changes not yet replayed

These changes were made after the replay above and have no full-run numbers yet:

- shared metabolite pools (above);
- gapfill compartment pairs: Golgi–inner mitochondria replaced by mitochondria–inner mitochondria, and mitochondria–nucleus removed, matching the legacy adjacency matrix. In the replay above, 586 of 596 inner-mitochondria copies were blocked, and 11 transports were added on the removed pairs;
- gapfill drops selected transports that carry no flux without temporary sinks. In the replay above, 92 of the 170 added transports were blocked;
- extracellular region (GO:0005576, UniProt "Secreted") resolves to `e`;
- validation counts blocked reactions at the gapfill threshold of 1e-4;
- the reference gapfill validates with the `post-gapfill` profile and the Essential task suite.

Copies that need energy carriers in compartments without native pools are an open decision in [remaining-work.md](../remaining-work.md).

## Reproduce

Scripts are in [sgpr-location-fix/](sgpr-location-fix/). Run them from the repository root in `thg_standalone`, passing an output directory as the first argument:

1. `legacy_map.py` extracts the legacy copies. Put the legacy β1 and β2 files from commit `fad16c2` in `<dir>/legacy/` first.
2. `replan.py` regenerates the plan with the sGPR rules and with the model-GPR rules.
3. `crosswalk.py` classifies each legacy placement.
4. `fixed_beta2.py` and `fixed_noreuse.py` run the energy gate and flux assay.
5. `conn.py` relates flux capability to pool connectivity.
6. `blocked_after_gapfill.py` classifies the copies still blocked in the gapfilled replay. It reads `runs/draft-v3-sgpr-fix-reference` and takes no argument.

The `*_result.json` files list the retained and flux-capable copy IDs. `fixed_beta2_result.json` and `fixed_noreuse_result.json` predate shared pools. `shared_pools_result.json` is `fixed_beta2.py` rerun with them.
