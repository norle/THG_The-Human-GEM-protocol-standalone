# Endothelial model with pathways on the v4 reference (plan Task 11 Step 2)

Run `runs/draft-v4-endothelial` on rigs-server with `../endothelial-config.json`:
the lung config plus the corrected contractile glycocalyx and cytoskeleton
config (`config_glycocalyx_cytoskeleton_contractile.corrected.json`, SHA-256
`6932ae38…`), applied before GIMME. Archived as in `../lung-preserved/`.

The pathway stage added 338 reactions (60 demands, 103 transports, 175 others)
in compartments `ck` and `gl`. All 338 carry flux (`pathway-report.json`,
epsilon 1e-4) and all were preserved through GIMME.

| | Lung (no pathways) | Endothelial |
|---|---:|---:|
| Reactions before reduction | 17,184 | 17,522 |
| Reactions kept | 16,942 | 17,280 |
| Removed | 242 | 242 (the same reactions) |
| Active per sample, min–median–max | 15,249–15,736–16,123 | 15,587–16,074–16,461 |
| Full tasks passed / failed / invalid | 251 / 4 / 2 | 251 / 4 / 2 |

The pathways change nothing that GIMME removes, and the task results match
the lung model's (`../lung-preserved/README.md`).

**New check failure.** `stoichiometric-consistency` passes on the lung model
and fails on the endothelial one, before and after reduction. The unconserved
set is H+ in all 11 compartments, including the pathway's `ck` and `gl`, so at
least one pathway reaction is proton-imbalanced. The check is not
release-blocking. `metabolite-leaks` and `energy-generating-cycles` pass.

**Note.** The v4 reference drops the `ck` compartment from β2 expansion
(Task 2), but the pathway config adds it back for its own 338 reactions.

Model JSON SHA-256 `adf82b681293eb06…`, SBML `52d0f1e907f2f740…` (full
values in `lung-result.json`). SBML export logged libSBML "setting notes"
warnings on four ER transports (`T_PI_c_r`, `T_UDP_GlcNAc_c_r`,
`T_Dol_P_Man_c_r`, `T_PE_c_r`); the export completed.
