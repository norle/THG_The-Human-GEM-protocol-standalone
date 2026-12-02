# Why the current β2 has fewer copies than legacy, and what the fix changes

December 2, 2026. Measured on the frozen inputs of the November 30 corrected reference replay (`runs/draft-v2-reference-replay`). Nothing here has been run through gapfill or task validation. These numbers stand until a full replay with the fix replaces them.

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

## Reproduce

Scripts are in [sgpr-location-fix/](sgpr-location-fix/). Run them from the repository root in `thg_standalone`, passing an output directory as the first argument:

1. `legacy_map.py` extracts the legacy copies. Put the legacy β1 and β2 files from commit `fad16c2` in `<dir>/legacy/` first.
2. `replan.py` regenerates the plan with the sGPR rules and with the model-GPR rules.
3. `crosswalk.py` classifies each legacy placement.
4. `fixed_beta2.py` and `fixed_noreuse.py` run the energy gate and flux assay.
5. `conn.py` relates flux capability to pool connectivity.

The two `*_result.json` files list the retained and flux-capable copy IDs.
