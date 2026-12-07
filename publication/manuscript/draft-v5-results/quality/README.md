# One validation pass across model versions, v5 added

`compare_versions.py` (copied unchanged from draft v4) ran the
`final-standard` profile on the v5 reference on rigs-server, 2026-12-04. This
was step `quality` of `publication/ws1/v5_pipeline.sh`. The settings match the
seven-model pass of draft v4: pinned Gurobi, the conservation exclusions of
`draft-v4-validate.json`, no reference model, and loop detection skipped. The
other seven columns are carried over from
[`../../draft-v4-results/quality/`](../../draft-v4-results/quality/README.md).
`version-comparison.json` has all eight. The v5 full report is
`~/v5/compare/v5.json` on the server (SHA-256 in the JSON).

| | Patched 2.1.1 | THG-2023 | Legacy 251106¹ | Build B | v2 | v3 | v4 | v5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Reactions | 12,748 | 20,677 | 23,042 | 15,066 | 15,065 | 18,003 | 17,184 | 17,196 |
| Metabolites | 8,374 | 14,058 | 16,240 | 12,927 | 12,927 | 15,870 | 13,577 | 13,579 |
| Genes | 2,870 | 3,394 | 3,178 | 2,870 | 2,870 | 2,870 | 2,870 | 2,874 |
| Compartments | 9 | 9 | 14 | 13 | 13 | 13 | 11 | 11 |
| Biomass optimum | 124.87 | 187.35 | 187.35 | 124.87 | 124.87 | 124.87 | 124.94 | **107.09** |
| Mass-imbalanced | 21 | 93 | 585 | 21 | 21 | 21 | 21 | 21 |
| Charge-imbalanced | 156 | 621 | 636 | 156 | 156 | 156 | 156 | 156 |
| Stoichiometrically unconserved metabolites | 0 | 7,331 | 8,221 | 0 | 0 | 0 | 0 | 0 |
| Energy carriers charged with no uptake (of 11) | 0 | 10 | 11 | 1 | 0 | 0 | 0 | 0 |
| Metabolites leaking with boundaries closed | 0 | 9 | 4,354 | 0 | 0 | 0 | 0 | 0 |
| Fractional coefficients | 20 | 203 | 61 | 20 | 20 | 22 | 22 | 22 |
| Unusual protons | 61 | 85 | 88 | 129 | 129 | 130 | 158 | 158 |
| Dead-end metabolites | 623 | 3,550 | 3,844 | 3,651 | 3,651 | 5,218 | 3,825 | 3,890 |
| Blocked reactions | 1,257 | 5,022 | 6,106 | 3,471 | 3,472 | 5,553 | 4,379 | 4,448 |
| THG copies (flux-capable) | – | – | – | 2,140 (9) | 2,140 (9) | 5,085 (775) | 4,381 (1,129) | 4,380 (1,073) |
| Gapfill transfers (flux-capable) | – | – | – | 178 (53) | 177 (52) | 170 (78) | 55 (55) | 54 (54) |
| Rhea transports (flux-capable) | – | – | – | – | – | – | – | 14 (13) |

¹ `models/THG-beta-batch_251106_connected_minptr_canonical_compartments_with_glycocalyx_cytoskeleton.json`,
the legacy build with its endothelial pathways (60 demands).

v5 keeps the input's chemistry (21 mass, 156 charge imbalances) and passes the
conservation, leak and cytosolic energy checks. The validation profile assays
cytosolic pools only (11 of 16 targets found). The reference report's
all-compartment assay (90 pools in 11 compartments, no cycles) is in
`publication/ws1/draft-v5-reference.md`. The copy and blocked-reaction changes
against v4 are explained there.

## Biomass optimum

The v5 optimum (107.09) is 14% below v4 (124.94) and below the patched
Human-GEM input (124.87). [`biomass_drop.py`](biomass_drop.py) reopens each of
the 60 reactions that direction curation restricted, one at a time
([`biomass-drop.json`](biomass-drop.json)):

- Reopening any one of four phosphatases restores 124.94. These are MAR02124
  (dTDP diphosphohydrolase), MAR02125 (dTTP nucleotidohydrolase), MAR02186
  (alkaline phosphatase, extracellular) and MAR04390 (DHAP phosphohydrolase).
  The phosphate-hydrolysis rule made all four hydrolysis-only.
- Reopening any of the other 56 leaves the optimum at 107.09. Reopening all 60
  gives 124.94.
- In a v4 pFBA optimum, MAR02186 runs backwards at 414.6. It takes up
  dihydroneopterin, adds 3 Pi and secretes the triphosphate, which phosphorylates
  without ATP and disposes of phosphate and protons. The input Human-GEM has
  the same reversible reactions, which is why its optimum is 124.87.

The higher optimum in Human-GEM and v4 depends on reversible phosphatases
running backwards. v5's 107.09 is the optimum without that route.

Decision (user, 2026-12-07): keep the phosphate-hydrolysis rule as it is and
report the v5 optimum, 107.09, with this explanation.
