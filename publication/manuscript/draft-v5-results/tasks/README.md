# Metabolic tasks on the v5 reference

Both runs used the v5 reference export (`thg-reference.json`, SHA-256
`ed14dbba…`) at code commit `a238589`, on rigs-server, 2026-12-04. They ran
unattended as steps `tasks-gurobi` and `tasks-glpk` of
`publication/ws1/v5_pipeline.sh`. Full results are in the JSON and CSV files
here. No forced bounds needed relaxing.

| Suite | Gurobi (pinned, 2 threads, 1e-7) | GLPK | v4 for comparison |
|---|---|---|---|
| VerifyModel (21) | 21 passed | 21 passed | Gurobi 20 passed, 1 error; GLPK 21 passed |
| Essential (57) | not run | 57 passed | GLPK 56 passed, 1 error |
| Full (257) | not run | 254 passed, 2 invalid, 1 error | GLPK 254 passed, 2 invalid, 1 error |

No task fails in v5. The `error` is a numerical flag, not a failed task. The
runner requires primal bound and constraint residuals of at most 1e-7 on
every optimal solve and reports anything above that as unresolved:

- GLPK, Full task 179: maximum bound violation 2.2e-7 (constraint violation
  9.9e-8). In v4 the GLPK flags were on Essential `BS-row12` and Full task 105.
  Both pass in v5.

The v4 Gurobi flag on VerifyModel task 21 (ATP from Pi and O₂) is gone.

The two invalid Full tasks (180, 239) name 10,13,16-docosatriynoic acid,
which no model metabolite matches. This is unchanged since v2.

The reference workflow's own Essential run (`gate-gapfill`, tolerance 1e-6)
passed all 57 (`publication/ws1/draft-v5-reference.md`).

The rigs-server checkout had uncommitted changes to model and data files that
the reference path does not read (`code_diff_sha256` in the JSON). They were
the same for every v5 step.
