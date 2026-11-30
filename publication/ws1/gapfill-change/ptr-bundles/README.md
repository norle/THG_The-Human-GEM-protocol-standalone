# Joint PTR selection on frozen Build B

Build B had a configured cap of 1,000 additions. The selector reserved 152
places for topological connectors and selected 162 other PTRs at a cost of
0.01 per PTR to cover the 621 targets in its temporary-sink coverage
matrix. Verification retained 16 connectors, leaving 178 transports.
The cap did not bind. See the [original selection replay](../README.md).

This exploratory sweep first preserves the 49 measured Build B recoveries
using 54 of its transports. It samples 120 blocked compartment copies from
those that can carry flux with the candidate pool enabled. The LP for each
sampled direction minimizes transport flux under the saved exchange bounds
with all temporary exchanges absent. The MILP maximizes sampled targets
covered by whole bundles, counting a shared transport once against the cap.
Both LP and MILP prefer Rhea-supported transports when available. No
Rhea-supported candidate was selected in this sweep.

| Transport cap | Transport count | Blocked inputs recovered | Total blocked in resulting model | Sampled targets recovered |
|---:|---:|---:|---:|---:|
| Build B | 178 | 49 | 3,466 | 0 |
| 120 | 118 | 88 | 3,303 | 24 |
| 150 | 149 | 127 | 3,264 | 37 |
| 178 | 177 | 134 | 3,257 | 45 |
| 225 | 225 | 165 | 3,226 | 56 |
| 300 | 300 | 201 | 3,190 | 73 |
| 500 | 498 | 322 | 3,069 | 106 |

The counts use the gapfill flux tolerance of `1e-4` and the same
`unblockable` test for all models. The publication-wide COBRApy assay
reported 3,471 blocked reactions in Build B. The 140 candidate bundles
provide one LP witness per sampled direction when feasible. The sweep
therefore compares these bundles and this target sample.

The energy probe resolves MetaNetX targets among inherited cytosolic
metabolites and solves on the full model with closed boundaries. The saved
mappings and equations make this narrower lookup auditable. Ten of 16
couples resolved. Build B and all six arms attained the drain cap of 1 for
acetyl-CoA (MNXM21), while the other nine resolved probes had zero flux. This reveals a
shared positive probe under the alternate mapping and normalization.
The comparison cannot resolve the remaining six couples or distinguish
different routes that already attain the same drain cap.

[Budget results and checksums](sweep.json) · [LP witness bundles](bundles.json)

## Functional tasks

The 150- and 500-cap arms matched all 335 Build B outcomes. Both passed
21 VerifyModel, 57 Essential and 255 Full tasks, with the same two invalid
Full-task mappings. The 120-, 225- and 300-cap arms matched all 78 VerifyModel
and Essential outcomes.

The 178-cap arm had an unresolved VerifyModel task 21. Its bound violation
was `6.02e-7` against the pinned `1e-7` acceptance limit. A separate cold
solve using Gurobi dual simplex and `NumericFocus=3` returned infeasible,
the expected outcome. The pinned suite result remains unresolved.

[Per-task results](tasks.csv) · [178-cap numerical diagnostic](task21-diagnostic.json)

## Reproduce

From the repository root with the publication Gurobi environment:

```sh
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
python publication/scripts/compare_ptr_bundles.py /tmp/thg-ptr-sweep
python publication/scripts/run_tasks.py /tmp/thg-ptr-sweep/budget-150.json ptr-budget-150 /tmp/thg-ptr-sweep/tasks-150 VerifyModel Essential Full
```
