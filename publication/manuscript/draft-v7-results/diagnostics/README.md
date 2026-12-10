# Open diagnostics: ATP synthase in lung, and the GLPK task flag (plan Task 7)

Run locally on 2026-12-10.

## Why lung GIMME removes ATP synthase (MAR06916) without preservation

**Cause: the Human-GEM gene rule ANDs two genes that are not expressed in
lung.** MAR06916's rule joins 21 genes with AND. Two of them are below the
1 CPM activity threshold in all 604 GTEx lung samples (`expression.csv`,
SHA-256 `e609c557…`, the input of every lung run):

| Gene | Ensembl | Median CPM | Samples < 1 CPM |
|---|---|---:|---:|
| ATP5F1EP2 (ATP5F1E pseudogene 2) | ENSG00000180389 | 0.04 | 604 |
| ATP5MGL (ATP5MG-like) | ENSG00000249222 | 0.02 | 604 |
| the other 19 subunits (lowest: ATP5ME) | – | ≥ 15.85 | 0 |

With `AND = min`, the reaction scores 0 in every sample (checked in the v7 lung
run, `reaction-expression.jsonl`: score 0.0). GIMME penalises flux through it,
and biomass at 20 % of the optimum does not need it, so it is inactive in every
sample. With `presence_threshold` 0 (union), a reaction inactive in all
samples is removed. This is the COX7B2 mechanism of MAR06914. The rule is the
same in patched Human-GEM 2.1.1 (`runs/human211-patched/Human_211_patched.xml`)
and in the THG reference; THG did not change it.

In the preserved runs MAR06916 is kept by policy and is active in 0 of 604
samples (v2 `gimme-activity-matrix.csv`; v7
`runs/draft-v7-lung-preserved/.../gimme-activity-matrix.csv` and
`consensus-reaction-activity.jsonl`: `policy-preserved`, support 0.0). The
sentence in drafts v3 and v4, "ATP synthase is active in 48 samples", has no
source among these files and should not be used.

## The GLPK task flag

Drafts v3/v4 report one numerical flag in the Full tasks: task 179 under GLPK
(residual 2.2e-7, v5). The flag moves between builds:

| Build | GLPK Full: flagged task | Residual (constraint) |
|---|---|---:|
| v5 | 179 (13Z,16Z-docosadienoic acid synthesis) | 2.2e-7 |
| v6 | none | – |
| v7 | 114 (NADP de novo synthesis) | 6.3e-6 |

`task_residuals.py` runs tasks 114 and 179 on the v7 reference under both
solvers, once alone on a fresh copy and once after every preceding Full task on
the shared copy, as `run_tasks.py` runs the table:

```sh
PYTHONPATH=src python publication/manuscript/draft-v7-results/diagnostics/task_residuals.py \
  runs/draft-v7-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  task-residuals-v7.json 114 179
```

| Task | GLPK alone | GLPK in table order | Gurobi alone | Gurobi in table order |
|---|---|---|---|---|
| 114 | passed, 1.8e-16 | **error, 6.3e-6** (unreliable) | passed, 0 | passed, 0 |
| 179 | passed, 6.7e-15 | passed, 1.0e-15 | passed, 0 | passed, 0 |

The in-order GLPK run reproduces the pipeline's stored residual for task 114
exactly (6.313e-6). Alone, the same LP solves cleanly. The flag therefore comes
from GLPK reusing the basis of earlier solves on one model copy, not from the
model: which task it hits depends on the build's reaction set and order. Gurobi
passes every task either way. Report: Full 254/257 under GLPK with 2 invalid
tasks and 1 numerical flag that does not reproduce when the task runs alone or
under Gurobi. File: [`task-residuals-v7.json`](task-residuals-v7.json).

The plan named `publication/scripts/measure_task_numerics.py`; it hardcodes the
task-21 cases of an earlier build, so `task_residuals.py` uses the same model
preparation as `run_tasks.py` instead.
