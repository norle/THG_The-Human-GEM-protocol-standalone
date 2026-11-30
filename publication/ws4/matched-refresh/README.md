# Matched final-standard validation

Run the patched baseline and rebuilt B sequentially in `thg_standalone`.
The candidate SBML lacks subsystem names that the original baseline retains.
Its config explicitly supplies the 64 verified pseudo-subsystem exclusions
for the curated stoichiometric-consistency check. The MEMOTE suite runs on the
SBML files under MEMOTE's own validation semantics.

```sh
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
for model in patched rebuilt-b; do
  python -c 'import runpy,sys; runpy.run_path("publication/ws1/run_build.py")["pin_solver"](); from thg_protocol.workflow.cli import main; sys.argv=["thg-run","validate",sys.argv[1],"-v"]; raise SystemExit(main())' "publication/ws4/matched-refresh/$model.json" > "publication/ws4/matched-refresh/$model.log" 2>&1
done
```

Run directories: `runs/publication-ws4-patched-memote` and
`runs/publication-ws4-rebuilt-b-memote`.

The first baseline attempt was stopped during the default MEMOTE subprocess
after the curated checks had completed. The candidate configuration omits
MEMOTE so its curated checks can finish independently. Use the two curated
validation reports for the matched quality table. MEMOTE scores have their
own benchmark pass and output files.

```sh
python publication/scripts/quality_table.py publication/ws4/matched-refresh/quality_table.csv \
  patched=runs/publication-ws4-patched-memote/artifacts/assemble-validation-report/attempt-0001/validation-report.json \
  rebuilt-b=runs/publication-ws4-rebuilt-b-memote/artifacts/assemble-validation-report/attempt-0001/validation-report.json
```

For the separate MEMOTE pass, run once per model with Gurobi, one COBRA
process and the MEMOTE default 10-second per-solver timeout. Generate scores
and HTML from the same raw result rather than running the suite a second time
to render it. The pass that produced the saved scores used four solver
threads on `rigs-server` and two locally; see
[Paired MEMOTE results](#paired-memote-results).

```sh
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
run_memote() {
  model=$1
  out=$2
  mkdir -p "$out"
  python -c 'import runpy,sys; runpy.run_path("publication/ws1/run_build.py")["pin_solver"](); from memote.suite.cli.runner import cli; sys.argv=["memote","run","--solver","gurobi","--solver-timeout","10","--ignore-git","--filename",sys.argv[2],sys.argv[1]]; cli()' "$model" "$out/result.json" > "$out/run.log" 2>&1 &&
  python publication/scripts/score_memote_result.py "$out/result.json"
}
run_memote runs/human211-patched/Human_211_patched.xml publication/ws4/matched-refresh/memote-patched
run_memote runs/thg-ws1-b/artifacts/export-reference/attempt-0002/thg-reference.xml publication/ws4/matched-refresh/memote-rebuilt-b
```

## Matched check outcomes

Both curated reports completed. The table records blocked reactions (1,257
and 3,471), structural dead ends (623 and 3,651) and the passing curated
stoichiometric check in each model. The candidate's energy-cycle test was
unevaluable. Several cytosolic metabolites share each relevant MetaNetX
cross-reference after expansion. For example, the detailed candidate report
lists four matches for MNXM3. The table uses `n/a` for the skipped count.
See `quality_sources.json` for the curated report paths and checksums.

The MEMOTE status row of the quality CSV describes the original integrated
attempts. Paired MEMOTE scores should come from the separate pinned runs.

## Standalone MEMOTE checkpoint

The November 23 baseline attempt ended during
`test_find_metabolites_not_produced_with_open_bounds` at 84% without writing a
raw result. Its log is preserved locally as
`memote-patched/run-2026-11-23.partial.log`.

The November 25 benchmark uses MEMOTE 0.17.0, COBRApy 0.31.1, Gurobi 12.0.1,
optlang 1.9.1, pytest 9.1.1, libSBML 5.21.1 and Python 3.12.13. The model
checksums match the publication ledger. Both bounds of `MAR20193` are zero
in the patched baseline. The solver configuration uses two threads, one
COBRA process, a 10-second timeout per solve, and feasibility, optimality
and integrality tolerances of `1e-7`.

| SBML input | SHA-256 |
|---|---|
| Patched Human-GEM 2.1.1 | `04cb9de9e9ea3236c2ba06487847348ec2b7d5576d2e1c33e2f1ef9c58ab3f38` |
| Rebuilt B | `087cf3b5ab3b3c578b235c994c87052a3a59a953ad84c9a5a456b74daa2ef4ee` |

## Paired MEMOTE results

Rebuilt B was first attempted locally on November 25. That run ended without a
raw result, at 89% in `test_number_independent_conservation_relations`, with
no error in the log. A second local attempt on November 26 was cancelled at
68%. Both logs are in `memote-rebuilt-b/local-attempts/`. The saved Build B
result comes from the November 25 run on `rigs-server`
(Python 3.12.4, EL9 kernel 5.14, MEMOTE 0.17.0, COBRApy 0.31.1,
Gurobi 12.0.1, optlang 1.9.1). That run used four solver and BLAS threads
instead of two, a single COBRA process, a 10-second solver timeout and
`1e-7` tolerances. Its environment list, run scripts and model checksums are
in `memote-server-provenance/`. Input checksums match the table above. Each
`scores.json` records the SHA-256 of its own `result.json`, and both match.

| Model | Result | Pytest outcome | Total score | Consistency | Met. annot. | Rxn annot. | Gene annot. | SBO annot. |
|---|---|---|---|---|---|---|---|---|
| Patched Human-GEM 2.1.1 | `memote-patched/` (local, 2 threads) | 88 failed, 49 passed, 10 skipped | 0.6490 | 0.452 | 0.777 | 0.764 | 0.467 | 0.818 |
| Rebuilt B | `memote-rebuilt-b/` (server, 4 threads) | 85 failed, 45 passed, 17 skipped | 0.6488 | 0.452 | 0.789 | 0.772 | 0.467 | 0.813 |

Both results cover the same 77 test functions. No test errored. In MEMOTE a
failed test means the metric missed its threshold, not that the run broke.

**Cross-check.** The patched baseline was also run on `rigs-server` with the
same settings as Build B (`memote-patched-server/`). It matches the local
patched run on every test outcome and on the total score,
0.6490067739550075. Raw `result.json` files differ because they record the
run timestamp and environment. The Build B score comes from a different
machine and thread count from the patched score in the table. The server
patched run is the like-for-like reference, and because the two patched runs
agree, the pairing does not appear to depend on that difference.

**What differs between the models.** The total score is effectively tied.
Differences appear in the underlying MEMOTE fractions, all of which stayed on
the same side of their pass thresholds except where noted:

| Metric (fraction of the model unless stated) | Patched | Rebuilt B |
|---|---|---|
| Blocked reactions | 0.099 | 0.230 |
| Dead-end metabolites | 0.044 | 0.152 |
| Orphan metabolites | 0.030 | 0.130 |
| Metabolites not consumed with open bounds | 0.123 | 0.424 |
| Metabolites not produced with open bounds | 0.092 | 0.405 |
| Duplicate metabolites in compartments | 0.002 | 0.231 |
| Duplicate reactions | 0.001 | 0.041 |
| Unconserved metabolites (count) | 6,487 | 6,661 |

Both models fail MEMOTE's stoichiometric-consistency test, as in the raw
check described above, and both pass the independent conservation-relations
and matrix-rank tests.

**Energy-generating cycles.** Of 16 per-metabolite checks, the patched model
had 4 passed, 7 failed and 5 skipped. Rebuilt B had 0 passed, 4 failed and
12 skipped. The failed checks record no data or message, which fits the
ambiguous target identification described above, but I did not confirm that
cause. The four patched passes report no reactions in a cycle, which agrees
with the curated result. This is the only test whose outcome differs between
the two models.

**Limits.** The 10-second per-solver timeout applies to every LP; I did not
check whether any test hit it. The MEMOTE total combines one consistency
score with four annotation scores, and the two models have the same gene
annotation score. The equal totals therefore say little about network
quality; the metric table above is the better comparison. The patched
cross-check covers one model, so repeatability of Build B itself is untested.
