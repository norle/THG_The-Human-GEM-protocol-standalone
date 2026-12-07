# Lung-informed model on the v5 reference (v5 plan Task 7 Step 4)

Run `runs/draft-v5-lung-preserved` on rigs-server, 2026-12-04, step `lung` of
`publication/ws1/v5_pipeline.sh`, with `../lung-config.json`. That is the v2
preserved-reactions config, re-pinned to the v5 reference (SHA-256
`ed14dbba…`). Archived with `archive_cell_specific_run.py` and
`summarize_lung_activity.py`, as in draft v4.

All 604 samples reached the biomass requirement.

| | v4 (reference 17,184) | v5 (reference 17,196) |
|---|---:|---:|
| Reactions kept | 16,942 | 16,962 |
| Removed | 242 (208 inherited, 34 copies) | 234 (204 inherited, 30 copies) |
| Removed transport reactions | 140 | 140 |
| Active per sample, min–median–max | 15,249–15,736–16,123 | 15,262–15,750–16,137 |
| Active in every sample | 14,383 | 14,386 |
| Full tasks passed / failed / invalid | 251 / 4 / 2 | 251 / 4 / 2 |
| Blocked reactions before / after reduction | 4,379 / 4,788 | 4,448 / 4,841 |
| Dead-end metabolites before / after | 3,825 / 3,824 | 3,890 / 3,888 |

Every reaction v5 removes was also removed in v4. The eight removed only in
v4 are four copies that v5 no longer creates (`THG_mar03776_c`,
`THG_mar06558_a`, `_g`, `_r`; see `publication/ws1/draft-v5-reference.md`)
and four native reactions v5 keeps (MAR06465, MAR06467, MAR06477, MAR06479).
No gapfill transfer or Rhea transport was removed.

Tasks 180 and 239 are invalid because 10,13,16-docosatriynoic acid does not
map to a model metabolite, as before. The run's validation status is
`failed` because the release gate counts the four failing tasks.
`metabolite-leaks`, `energy-generating-cycles` and stoichiometric consistency
pass.

## The four failing tasks (v4 problem 5)

Tasks 241–244 are de novo synthesis and excretion of glycocholate,
glycochenodeoxycholate, taurocholate and taurochenodeoxycholate.
`trace_tasks.py` closes on the reference every reaction the lung model lacks.
It then reopens them one at a time until the task passes, and keeps the
smallest set found. Closing any reaction in that set makes the task fail.
Each task passes on the reference and fails with all 234 removed reactions
closed.

| task | removed reactions it needs | genes |
|---|---|---|
| 241 glycocholate | MAR01768, MAR01770 | AKR1D1 (ENSG00000122787), AKR1C4 (ENSG00000198610) |
| 242 glycochenodeoxycholate | MAR01769, MAR01771 | AKR1D1, AKR1C4 |
| 243 taurocholate | MAR01768, MAR01770 | AKR1D1, AKR1C4 |
| 244 taurochenodeoxycholate | MAR01769, MAR01771 | AKR1D1, AKR1C4 |

The four reactions are the bile-acid A-ring reduction:
- 5β-reduction of the 3-oxo-Δ4 sterol, by AKR1D1 (MAR01768 on the
  12α-hydroxylated branch, MAR01769 on the other);
- then 3α-reduction, by AKR1C4 (MAR01770, MAR01771).

Both enzymes are liver-specific. GIMME removes the reactions because lung
expression does not support them. That makes the four failures a
tissue-specificity result, not a model defect. The v5 trace is identical to
the v4 trace (`trace-v4.json`, `trace-v5.json`).

The v5 trace ran on rigs-server on 2026-12-07 as four processes, one per task:

```sh
python publication/manuscript/draft-v5-results/lung-preserved/trace_tasks.py \
  runs/draft-v5-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  runs/draft-v5-lung-preserved/artifacts/export-cell-specific/attempt-0001/cell-specific-model.json \
  files/metabolic_tasks/metabolicTasks_Full.txt files/metabolic_tasks/human_gem_names.json \
  OUT_JSON 241
```

Model JSON SHA-256 `6cc68e02e1ff8e3e…`, SBML `81f36b2c165c29e7…` (full values
and paths in `lung-result.json`).
