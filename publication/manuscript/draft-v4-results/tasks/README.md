# Metabolic tasks on the v4 reference

Both runs used the v4 reference export (`thg-reference.json`, SHA-256
`3e4596b7…`) at code commit `d6c1f57`, on rigs-server, 2026-12-03. Full
results are in the JSON and CSV files here.

| Suite | Gurobi (pinned, 2 threads, 1e-7) | GLPK |
|---|---|---|
| VerifyModel (21) | 20 passed, 1 error | 21 passed |
| Essential (57) | not run | 56 passed, 1 error |
| Full (257) | not run | 254 passed, 2 invalid, 1 error |

Every `error` is a numerical flag, not a failed task. The runner requires
primal bound and constraint residuals of at most 1e-7 on every optimal solve
and reports anything above that as unresolved:

- Gurobi, VerifyModel task 21 (ATP from Pi and O₂): the same flag as v2.
- GLPK, Essential `BS-row12`: maximum bound violation 1.36e-7.
- GLPK, Full task 105: bound and constraint violation 3.2e-7.

The two invalid Full tasks (180, 239) name 10,13,16-docosatriynoic acid,
which no model metabolite matches. This is the same as in v2.

The reference workflow's own Essential run (`gate-gapfill`, tolerance 1e-6)
passed all 57 (`publication/ws1/draft-v4-reference.md`).

`run_full_tasks.py` runs the Full suite as the cell-specific validation does.
For the cell-specific models' task results, see `../lung-preserved/README.md`.
