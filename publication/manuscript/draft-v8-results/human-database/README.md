# Human Database dry run on the release β2 export (2026-12-11)

`dry_run.py` run on rigs-server from `~/thg-dryrun` (`git archive` of
`9d17324`), 12:06–12:12 CET. Source: release `export-beta2`
(`thg-beta2-candidate.json`, SHA-256 `e61a9b0f…`, 17,062 reactions). Steps,
as the v8 stages will run them: ChEBI additions → `place_rhea_reactions`
(`configs/rhea-enzymes-v1.json`, energy gate over all compartments) →
`place_rhea_transports` (`configs/rhea-transports-v4.json`, gate over all
compartments). Outputs (SHA-256 equal on rigs and here): `dry-run.json`
`c92ff87b…`, `dry-run-enzymes-report.json` `04927f5a…`,
`dry-run-transports-report.json` `783ff035…`.

## Enzyme placement (Human Database), 242 s

| Outcome | Rhea reactions (records) |
|---|---:|
| Catalogue records | 7,949 |
| Added | 2,123 reactions (1,254 Rhea reactions; 366 records on native pools only, 2,554 records with a created pool) |
| … Rhea reactions needing a created pool | 1,148 of 1,254 |
| Present (existing reaction, same stoichiometry) | 540 (1,448 records) |
| … existing reactions that gained a Rhea number | 69 |
| Ambiguous (a term matches several pools) | 856 (2,130 records) |
| Generic chemical (pool would need a generic formula) | 541 (1,292 records) |
| Unbalanced on the model's species | 80 (125 records) |
| Rejected by the energy gate (1 round, status `checked`) | 28 reactions (34 records) |
| Undefined stoichiometry | 0 |
| Direction rules applied (reversible → one-way) | 285 (164 oxygenation, 121 phosphate hydrolysis) |
| Rule conflicts with experimental one-way directions | 0 |
| Added reactions flagged default-cytosol | 36 |
| Created pools | 2,581 (2,197 new metabolites, 384 compartment copies) |
| New genes | 259 |

Added reactions per compartment: a 292, c 353, e 71, g 115, i 49, l 129,
m 143, n 277, r 478, v 91, x 125. Created pools per compartment: a 351,
c 407, e 107, g 173, i 64, l 182, m 161, n 332, r 528, v 130, x 146.

## Rhea transports after the Human Database, 95 s

Added 272, present 254, annotated 63: the same as the release
(`transport_change_vs_release` all 0). Created pools fall from 148 to 139 and
new genes from 87 to 79, because the enzyme stage already created those pools
and genes; `added_new_pool` 94 (release 95).

Model size: 17,062 → 19,185 after enzymes → 19,457 after transports (before
gap filling).
