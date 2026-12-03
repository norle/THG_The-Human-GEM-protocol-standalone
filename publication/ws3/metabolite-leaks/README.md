# The metabolite-leaks discrepancy

[draft-v2-results](../../manuscript/draft-v2-results/README.md) left this open: the workflow reported no leaks on the reference, while a direct `metabolite_leaks(model)` call on the same reference reported 17 producible metabolites, mostly protons.

Reproduced December 3, 2026 on rigs-server (Gurobi 12.0.1, tolerances pinned by `publication/ws1/run_build.py`) on the draft v3 reference, `runs/draft-v3-sgpr-fix-reference/.../export-reference/attempt-0001/thg-reference.json`.

| Call | Code | Produced | Consumed | Time |
|---|---|---:|---:|---:|
| `metabolite_leaks(model)` on a fresh model | current (`2a29da1` and later) | 0 | 0 | 89 s |
| `validate_model(model, "final-standard")`, check `metabolite-leaks` | current | 0 | 0 | 1,663 s (whole profile) |
| `metabolite_leaks(model)` on a fresh model | before `2a29da1` | 24 | 0 | 93 s |

The old code's 24 are protons in nine compartments (`MAM02039*`), plus `MAM02738c`, `MAM02759*`, `MAM02956*` and seven THG copies of `MAM02956e`/`MAM02959e`.

**Cause.** Before `2a29da1` (December 1), the leak LP ran at the model's 1e-7 feasibility and optimality tolerances. A simplex solution can spend bound slack of about 1e-8, amplified by large stoichiometric ratios, on a drain of the full `LEAK_FLUX`. Which metabolites then appear to leak depends on the warm-start basis left by earlier solves. The validation profile solves flux consistency and the objective first on the same model object, so it starts from a different basis than a fresh direct call. `2a29da1` runs the leak search at 1e-9 (`LEAK_TOLERANCE`, `_strict_tolerances`), and both calls now agree.

**One code path.** The validation check (`thg_protocol.validation.metabolite_leakage`) calls `thg_protocol.analysis.leakage.metabolite_leaks` directly, so there was never a second implementation. `tests/unit/test_leakage.py::test_metabolite_leaks_agree_between_validation_and_direct_call` keeps the direct call and the `post-gapfill` and `final-standard` checks in agreement.

The draft v2 numbers (17 on the reference, 14 to 17 on the lung model) came from code before `2a29da1`. The archived v2 evidence is left unchanged.

Files: `leak-direct.json`, `leak-final-standard.json`, `leak-old-direct.json`, and the scripts `leak_repro.py` and `leak_old.py`.
