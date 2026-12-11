# Release build: copy-back record

The release build ran on rigs-server in `~/release` from code `b1d3b2b`
(the log line "started at a238589" comes from a stale `.git` in the rigs
checkout; the code files were checked by SHA-256 against `b1d3b2b`).
It was copied back on 2026-12-11 by tar over ssh:

- `~/release` → `runs/release-rigs/` (logs, rc files, gates, tasks, energy,
  quality, memote, analyses);
- `runs/release-reference`, `runs/release-lung-preserved`,
  `runs/release-endothelial` → `runs/` (229 files, the same count as on rigs).

## Steps (`pipeline.log`)

| Step | Start | End | rc |
|---|---|---|---|
| reference | 2026-12-10 13:59:53 | 16:23:21 | 0 |
| gates | 16:23:21 | 16:23:46 | 0 |
| tasks-gurobi | 16:23:46 | 16:25:16 | 0 |
| tasks-glpk | 16:25:16 | 16:56:30 | 0 |
| quality | 16:56:30 | 17:17:37 | 0 |
| lung | 17:17:37 | 18:23:55 | 0 |
| lung-archive | 18:23:55 | 18:23:55 | 0 |
| lung-activity | 18:23:55 | 18:23:56 | 0 |
| endothelial | 18:23:56 | 19:32:43 | 0 |
| endothelial-archive | 19:32:43 | 19:32:43 | 0 |
| energy-all | 19:32:43 | 19:33:34 | 0 |
| quality-cell | 19:33:34 | 19:54:34 | 0 |
| memote | 19:54:34 | 22:47:47 | 0 |
| analyses | 22:47:47 | 2026-12-11 01:16:01 | 0 |

Every step returned 0, and the pipeline finished on 2026-12-11 at 01:16:01
(times are CET).

## SHA-256 (local copy equals rigs)

| File | SHA-256 |
|---|---|
| `runs/release-reference/artifacts/export-reference/attempt-0001/thg-reference.json` | `ca39420beaae27d6bda4d6feeda3072647d5056d3c723a8ecea04bc84c509948` (log: `ca39420beaae`) |
| `runs/release-reference/artifacts/export-reference/attempt-0001/thg-reference.xml` | `21576ac915d9936c6a5b1a2b2b09f7e75fb882c5a6d8f19b0a93cbbca0151f35` |
| `runs/release-lung-preserved/artifacts/export-cell-specific/attempt-0001/cell-specific-model.json` | `e65b392370fd9be4ee3b5274db7f22e42e9e416a40f768b8323eb90060e8bb6f` |
| `runs/release-endothelial/artifacts/export-cell-specific/attempt-0001/cell-specific-model.json` | `7613d57b18a4cf02db79ba4eb6f7e6e5e526d549d73c5bd5504ddc79243bebba` |
