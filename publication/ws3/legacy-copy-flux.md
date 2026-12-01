# Flux capability of legacy THG compartment copies

## Original 2023 reconstruction

| Stage | Model reactions | β2 copy IDs present | Flux-capable copies | Blocked copies |
|---|---:|---:|---:|---:|
| β1, before compartment expansion | 13,069 | 0 | — | — |
| β2, after compartment expansion | 18,136 | 5,067 | 2,029 (40.0%) | 3,038 |
| Published THG, after Human Database integration | 20,677 | 5,067 | 2,143 (42.3%) | 2,924 |

The 2023 archive added 5,067 IDs and removed zero between β1 and β2. Each added reaction has a β1 reaction with the same signed stoichiometry after stripping compartment suffixes from MAM species. The published merged model retains all 5,067 IDs. Of these, 5,049 retain precisely the β2 equation and 18 have changed stoichiometry. Tracking by ID, 114 became flux-capable after the merge and none lost flux capability. The original paper's merge included a separately reconstructed Human Database. This comparison therefore cannot isolate the effect of transport gapfilling.

Of the β2 additions, 956 use exclusively species that already participated in β1 reactions, and 937 of those 956 can carry flux. This is a descriptive association. In addition, 116 new IDs reproduce a β1 equation even with the compartments retained, and all 116 can carry flux. Among the additions themselves, 266 IDs share an equation with another addition and 202 of those are flux-capable. These groups can overlap. Counts are by reaction ID. Flux capability tests feasible steady-state flux under each archived model's saved exchange bounds and can include internal cycles. No closed-boundary energy assay was run for these historical results.

### Sources and calculation

The β1 and β2 SBML files came from commit `fad16c2c2764493e9185230fdb4b1e997ef4265e` in the legacy repository, under `compare_models/models/THG_beta1.xml` and `compare_models/models/THG_beta2.xml`. The similarly named hyphenated files in the standalone checkout have different contents. The merged model is the byte-verified 2023 publication supplement S2. The JSON records the original hashes, complete ID sets, solver method, and objective optima. [Reaction-level results](legacy-2023-copy-flux.json) · [Published model identity](README.md)

Recover the historical intermediates from the adjacent checkout:

```bash
git -C ../THG_The-Human-GEM-protocol show fad16c2:compare_models/models/THG_beta1.xml > /tmp/legacy-beta1.xml
git -C ../THG_The-Human-GEM-protocol show fad16c2:compare_models/models/THG_beta2.xml > /tmp/legacy-beta2.xml
```

Load the three models with COBRApy using the settings in [the publication solver script](../ws1/run_build.py). Use the reaction IDs in β2 minus those in β1 as the copy cohort. For β2 and the merged model separately, run `find_blocked_reactions(model, reaction_list=model.reactions.get_by_any(sorted(copy_ids)), zero_cutoff=1e-7, processes=1)`. The number of flux-capable copies is the cohort size minus the number returned. All model reactions participate in the constraints, and no exchanges are opened for the test.

## Later 2025 legacy transport comparison

The November 2025 batch archives use Human-GEM 1.19 and include the glycocalyx and cytoskeleton pathways. The canonical and combined compartment variants each have a corresponding connected-minPTR export. Compared within variant, the connected export retains the stoichiometry and bounds of every pre-existing reaction. It adds 1,369 reactions in the canonical model and 7,035 in the combined model.

The broad cohort consists of MAR-numbered reactions absent from Human-GEM 1.19. The stricter cohort requires the exact signed stoichiometry of an inherited reaction after stripping compartment suffixes. The two definitions matter because some generated MAR reactions alter stoichiometry when relocating participants from several compartments into one. Pathway-specific reaction IDs and the newly added transport IDs are excluded from both cohorts. Each cell below gives flux-capable IDs over cohort size.

| Variant | Before transport addition, all new MAR IDs | After transport addition, all new MAR IDs | Before, exact parent match | After, exact parent match |
|---|---:|---:|---:|---:|
| Canonical compartments | 2,709 / 8,365 | 3,435 / 8,365 | 2,376 / 7,580 | 2,990 / 7,580 |
| Combined compartments | 3,112 / 10,619 | 5,701 / 10,619 | 2,658 / 9,326 | 4,747 / 9,326 |

The transport assays use the same COBRApy function, solver settings, cutoff and inherited model bounds as the 2023 comparison. [Archive descriptions](../../models/Read.txt)

[Reaction-level measurements for all four 2025 exports](legacy-2025-copy-flux.json)
