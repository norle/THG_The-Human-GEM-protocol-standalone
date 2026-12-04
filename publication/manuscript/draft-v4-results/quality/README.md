# One validation pass across model versions

`compare_versions.py` runs the `final-standard` profile (pinned Gurobi, the
conservation exclusions of `draft-v4-validate.json`, no reference model, loop
detection skipped) on seven models, one process each, on rigs-server
(2026-12-04). `version-comparison.json` keeps the counts and the SHA-256 of
each full report; the full reports stay on the server (`~/v4-compare/out`).

| | Patched 2.1.1 | THG-2023 | Legacy 251106¹ | Build B | v2 | v3 | v4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reactions | 12,748 | 20,677 | 23,042 | 15,066 | 15,065 | 18,003 | 17,184 |
| Metabolites | 8,374 | 14,058 | 16,240 | 12,927 | 12,927 | 15,870 | 13,577 |
| Genes | 2,870 | 3,394 | 3,178 | 2,870 | 2,870 | 2,870 | 2,870 |
| Compartments | 9 | 9 | 14 | 13 | 13 | 13 | 11 |
| Biomass optimum | 124.87 | 187.35 | 187.35 | 124.87 | 124.87 | 124.87 | 124.94 |
| Mass-imbalanced | 21 | 93 | 585 | 21 | 21 | 21 | 21 |
| Charge-imbalanced | 156 | 621 | 636 | 156 | 156 | 156 | 156 |
| Stoichiometrically unconserved metabolites | 0 | 7,331 | 8,221 | 0 | 0 | 0 | 0 |
| Energy carriers charged with no uptake (of 11) | 0 | 10 | 11 | 1 | 0 | 0 | 0 |
| Metabolites leaking with boundaries closed | 0 | 9 | 4,354 | 0 | 0 | 0 | 0 |
| Fractional coefficients | 20 | 203 | 61 | 20 | 20 | 22 | 22 |
| Unusual protons | 61 | 85 | 88 | 129 | 129 | 130 | 158 |
| Dead-end metabolites | 623 | 3,550 | 3,844 | 3,651 | 3,651 | 5,218 | 3,825 |
| Blocked reactions | 1,257 | 5,022 | 6,106 | 3,471 | 3,472 | 5,553 | 4,379 |
| THG copies (flux-capable) | – | – | – | 2,140 (9) | 2,140 (9) | 5,085 (775) | 4,381 (1,129) |
| Gapfill transfers (flux-capable) | – | – | – | 178 (53) | 177 (52) | 170 (78) | 55 (55) |

¹ `models/THG-beta-batch_251106_connected_minptr_canonical_compartments_with_glycocalyx_cytoskeleton.json`,
the legacy build with its endothelial pathways (60 demands).

The two legacy models charge ATP and every other assayed carrier from
nothing, leak metabolites with every boundary closed, and are stoichiometrically
inconsistent; their biomass optimum (187.35) is 50% above that of the Human-GEM
input they were built from. Their lower blocked share is not comparable: free
energy and leaks let reactions carry flux that should not. Every rebuild keeps
the input's chemistry (21 mass, 156 charge imbalances) and passes conservation,
leak and cytosolic energy checks; Build B's one cycle (the N-acetylalanine
transfer) is gone from v2 on.

The energy assay tests cytosolic pools only (11 of 16 targets found); pools in
other compartments are listed in the reference report as not assayed.
