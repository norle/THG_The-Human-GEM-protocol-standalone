# Endothelial model on the v7 reference (plan Task 6)

Steps `endothelial` and `endothelial-archive` of the v7 pipeline (rigs-server,
2026-12-09). Config: [`../endothelial-config.json`](../endothelial-config.json),
module `files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json`
(SHA-256 `93f881d9…`, the v5 module unchanged). Source model: the v7 reference
(`8ebe448cd7e8…`). Files: `runs/v7-rigs/endothelial/` (pathway report, GIMME
sample status, validation report, model diff) and the model,
`runs/v7-rigs/endothelial-model/cell-specific-model.json`. Checked on
2026-12-10 against those files.

| | v5 | v7 |
|---|---:|---:|
| Reference + module → retained (removed) | 17,503 → 17,269 (234) | 17,761 → 17,518 (243) |
| Module reactions / metabolites / compartments | 307 / 220 / `gl` | 307 / 220 / `gl` |
| Module reactions flux-capable (pathway report, 1e-4) | 307 / 307 | 307 / 307 |
| Module reactions retained after GIMME (preserved) | 307 / 307 | 307 / 307 |
| GIMME samples passed | 604 / 604 | 604 / 604 |
| Full tasks passed / failed / invalid | 251 / 4 / 2 | 251 / 4 / 2 |
| Unconserved metabolites | 0 | 0 |
| Mass / charge imbalanced | 110 / 247 | 110 / 247 |
| Energy cycles, all compartments | 0 / 90 | 0 / 90 |
| Blocked reactions | 4,833 | 4,904 |

v7 values: reactions and tasks from `validation-report.json`; flux capability
and preservation from `pathway-report.json`; unconserved, imbalances and
blocked from the full validation (`compare_versions.py`, rigs 2026-12-10,
`runs/v7-analyses/compare-cell/endothelial.json`); energy from
`runs/v7-rigs/energy-all`. The 243 reactions removed are exactly those
removed from the lung model ([`../lung/README.md`](../lung/README.md)). As in v5,
`validation_status` is `failed` because 4 Full tasks fail (the bile acid tasks
241–244). The 89 extra mass- and 92 extra charge-imbalanced reactions relative
to the lung model (`21/155`; 89 and 91 relative to the v7 reference, `21/156`)
are module reactions marked lumped (v5 README); the module did not change.
