# Endothelial model with pathways on the v5 reference (v5 plan Task 7 Step 5)

Run `runs/draft-v5-endothelial` on rigs-server, 2026-12-04, step
`endothelial` of `publication/ws1/v5_pipeline.sh`, with
`../endothelial-config.json`. That is the lung config plus the Task 5
contractile glycocalyx and cytoskeleton config
(`config_glycocalyx_cytoskeleton_contractile.corrected.json`, SHA-256
`93f881d9…`), applied before GIMME. Archived with
`publication/scripts/archive_cell_specific_run.py`, as for the lung model.

The pathway stage added 307 reactions and 220 metabolites, and one new
compartment, the glycocalyx `gl`. All 307 reactions carry flux
(`pathway-report.json`, epsilon 1e-4) and all were kept through GIMME. In
the final model, 91 reactions touch `gl`. Since Task 5 moved the pathway's
cytoskeleton terms into `c`, the config no longer adds `ck`. The v4 config
added 338 reactions in `ck` and `gl`.

The glycocalyx exists only in this endothelial model. The reference
workflow never applies pathway configs.

| | Lung (no pathways) | Endothelial |
|---|---:|---:|
| Reactions before reduction | 17,196 | 17,503 |
| Reactions kept | 16,962 | 17,269 |
| Removed | 234 | 234 (the same reactions) |
| Samples reaching the biomass requirement | 604 of 604 | 604 of 604 |
| Full tasks passed / failed / invalid | 251 / 4 / 2 | 251 / 4 / 2 |
| Blocked reactions before / after reduction | 4,448 / 4,841 | 4,440 / 4,833 |

The pathways change nothing that GIMME removes. The task results match the
lung model's (`../lung-preserved/README.md`).

**Stoichiometric consistency now passes**, before and after reduction, with
no unconserved metabolites. In v4 it failed with H⁺ unconserved in all 11
compartments. Task 5 fixed this. `metabolite-leaks` and
`energy-generating-cycles` (cytosolic assay) pass.

**Mass and charge balance.** The endothelial model has 110 mass-imbalanced
and 247 charge-imbalanced reactions, against 21 and 156 in the lung model. The
extra 89 and 92 are all pathway reactions. Every one is among the 102 the
config marks `"balance": "lumped"`: macromolecule assembly and turnover on
placeholder polymer formulas, for example the `HS_Chain_100` chains (see
`files/pathways/endothelial/MATCHING.md`). The pathway stage reports these and
refuses any imbalance without the marker. None was refused.

The run's validation status is `failed` because the release gate counts the
four failing Full tasks (241–244), as for the lung model.

Model JSON SHA-256 `77a85414f2a0ea3b…`, SBML `d3c14d9a25748dac…` (full values
in `lung-result.json`). The per-sample activity summary was not run for this
model.
