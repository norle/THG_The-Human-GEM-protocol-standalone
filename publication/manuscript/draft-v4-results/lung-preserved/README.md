# Lung-informed model on the v4 reference (plan Task 11 Step 1)

Run `runs/draft-v4-lung-preserved` on rigs-server with `../lung-config.json`
(the v2 preserved-reactions config, re-pinned to the v4 reference, SHA-256
`3e4596b7…`). Archived with:

```sh
python publication/scripts/archive_cell_specific_run.py runs/draft-v4-lung-preserved lung-preserved
python publication/scripts/summarize_lung_activity.py \
  runs/draft-v4-lung-preserved/artifacts/export-cell-specific/attempt-0001/gimme-activity-matrix.csv \
  runs/draft-v4-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  --results lung-preserved
```

All 604 samples reached the biomass requirement.

| | v2 (reference 15,065) | v4 (reference 17,184) |
|---|---:|---:|
| Reactions kept | 14,840 | 16,942 |
| Removed | 225 (209 inherited, 16 copies) | 242 (208 inherited, 34 copies) |
| Removed transport reactions | 141 | 140 |
| Active per sample, min–median–max | 13,543–13,887–14,149 | 15,249–15,736–16,123 |
| Active in every sample | 12,845 | 14,383 |
| Full tasks passed / failed / invalid | 250 / 5 / 2 | 251 / 4 / 2 |

No gapfill transfer was removed. Task 76 (beta-alanine synthesis), which failed in
v2, passes on v4. The four remaining failures are tasks 241–244 (glycocholate,
glycochenodeoxycholate, taurocholate, taurochenodeoxycholate synthesis), which
are infeasible, as in v2. Tasks 180 and 239 are invalid because
10,13,16-docosatriynoic acid does not map to a model metabolite, also as in v2.
The run's validation status is `failed` because the release gate counts these
four tasks.

`metabolite-leaks` now passes on both the reference and the lung model: the
v2 discrepancy is gone after the single-assay fix (`e6eceaf`).
`energy-generating-cycles` passes. Blocked reactions: 4,379 before, 4,788
after reduction. Dead-end metabolites: 3,825 before, 3,824 after.

Model JSON SHA-256 `cd7cca1683d89305…`, SBML `35645bfa16138df8…` (full
values and paths in `lung-result.json`).
