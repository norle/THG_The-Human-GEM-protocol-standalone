# Draft v4 results

Status as of 2026-12-04. Plan:
[`docs/plans/2026-12-03-reference-v4-energy-gate-pathways.md`](../../../docs/plans/2026-12-03-reference-v4-energy-gate-pathways.md).
Reference replay: [`publication/ws1/draft-v4-reference.md`](../../ws1/draft-v4-reference.md).
Every result below was computed on the v4 reference export,
`thg-reference.json` (SHA-256 `3e4596b7…`), unless a row says otherwise.

| Directory | What it holds | Plan step |
|---|---|---|
| [`quality/`](quality/README.md) | One validation pass over seven models: Human-GEM input, two legacy builds, Build B, and v2–v4 | Extra |
| [`ptr-ceiling/`](ptr-ceiling/README.md) | The most a PTR-only gapfill can reach | Extra |
| [`tasks/`](tasks/README.md) | VerifyModel, Essential and Full tasks on the reference | Task 8 |
| [`pathway-flux/`](pathway-flux/README.md) | Endothelial pathway config applied offline | Task 10, Step 5 |
| [`lung-preserved/`](lung-preserved/README.md) | Lung-informed GIMME, 604 samples | Task 11, Step 1 |
| [`endothelial/`](endothelial/README.md) | Endothelial model, pathways applied before GIMME | Task 11, Step 2 |
| [`rhea/`](rhea/README.md) | PTR-only, Rhea-only and hybrid plans | Task 11, Step 3 |

## Progress

- Tasks 1–10 are committed.
- Task 11 Steps 1–3 are archived here.
- Task 11 Step 4 (MEMOTE on the v4 reference) has not started.
- Task 11 Step 5 (figures, Table 1, manuscript text) has not started:
  - `publication/scripts/plot_draft_v3.py` exists but is uncommitted, and its
    `WHOLE_V4` blocked and dead-end counts are still `None`. Fill them in from
    [`quality/version-comparison.json`](quality/version-comparison.json): 4,379
    blocked and 3,825 dead ends.
  - There is no `draft-v3.md` yet. The latest manuscript text is still
    `../draft-v2.md`.

## v4 against earlier versions and legacy

Source: [`quality/`](quality/README.md), the same rules for every model.

| | Legacy (THG-2023 / 251106) | Build B / v2 | v3 | v4 |
|---|---|---|---|---|
| Reactions | 20,677 / 23,042 | 15,066 / 15,065 | 18,003 | 17,184 |
| Energy carriers charged from nothing (of 11) | 10 / 11 | 1 / 0 | 0 | 0 |
| Metabolites leaking with boundaries closed | 9 / 4,354 | 0 | 0 | 0 |
| Stoichiometrically unconserved metabolites | 7,331 / 8,221 | 0 | 0 | 0 |
| Mass / charge imbalances | 93 / 621 and 585 / 636 | 21 / 156 | 21 / 156 | 21 / 156 |
| Biomass optimum | 187.35 | 124.87 | 124.87 | 124.94 |
| Blocked reactions | 5,022 / 6,106 | 3,471 / 3,472 | 5,553 | 4,379 |
| Copies carrying flux | – | 9 of 2,140 | 775 of 5,085 | 1,129 of 4,381 |
| Gapfill transfers carrying flux | – | 53 of 178 / 52 of 177 | 78 of 170 | 55 of 55 |

- **Legacy models.** Both charge ATP and the other carriers from nothing and
  leak metabolites. They also fail stoichiometric consistency. Free energy
  explains their biomass optimum, 50% above the Human-GEM input's, and their
  low blocked-reaction share.
- **Rebuilds.** Every rebuild keeps the input's 21 mass and 156 charge
  imbalances, which are inherited from Human-GEM 2.1.1, and adds none.
- **v4.** It passes the conservation, leak and cytosolic energy checks. It has
  the most flux-capable copies of any version. It also unblocks 130 inherited
  Human-GEM reactions: 1,127 are blocked, against 1,257 in the input.
- **Build B and v2.** Their lower blocked count is not an advantage. Only 9 of
  their 2,140 copies carry flux.

## Cell-specific models

Source: [`lung-preserved/`](lung-preserved/README.md) and
[`endothelial/`](endothelial/README.md).

| | v2 lung | v4 lung | v4 endothelial |
|---|---:|---:|---:|
| Reactions before / kept | 15,065 / 14,840 | 17,184 / 16,942 | 17,522 / 17,280 |
| Full tasks passed / failed / invalid | 250 / 5 / 2 | 251 / 4 / 2 | 251 / 4 / 2 |
| `metabolite-leaks` | discrepancy | passed | passed |
| Stoichiometric consistency | passed | passed | **failed** |

- **Samples.** All 604 reached the biomass requirement.
- **Tasks.** v4 fixes beta-alanine synthesis (task 76). Bile-acid conjugate
  synthesis (tasks 241–244) still fails, as in v2. These four tasks are why
  each run's validation status is `failed`.
- **Endothelial pathways.** All 338 pathway reactions carry flux and GIMME
  keeps all of them. GIMME removes the same 242 reactions as in the lung model.

## Can more gapfill unblock the copies?

Source: [`ptr-ceiling/`](ptr-ceiling/README.md), with the gapfill report under
`runs/draft-v4-reference/artifacts/generate-gapfill-plan/`.

| | Copies carrying flux (of 4,381) |
|---|---:|
| β2, before gapfill | 1,075 |
| v4 selection, 55 PTRs | 1,129 |
| All 4,225 candidates | 2,099, and every carrier then cycles |

- **The budget is not the limit.** It allowed 962 additions. The sink MILP
  reached optimality on the 419 targets that a single candidate can cover,
  out of 4,403. During verification, 71 MILP picks turned out to be inactive
  in the real model. 77 reactions were actually unblocked.
- **Where the ceiling's gain is.** 679 of the 970 extra copies are in `a` and
  `v`, and none of them is among the 419 coverable targets. They probably need
  two or more transfers together.
- **What stays blocked.** 2,282 copies stay blocked with every candidate
  added. No transfer can fix these.
- **What could raise the count.** Gapfill in rounds aimed at `a` and `v`,
  verified in the real model and gated each round, could add up to about 970
  copies. Fewer once the energy gate applies.

## Open problems

1. **Most copies are blocked:** 74% overall, and 85–97% in `a`, `v` and `l`.
   Choose one: gapfill in rounds (see above), or drop blocked copies from the
   published reference.
2. **The energy assay is cytosol-only.** It tests 11 cytosolic pools.
   Carriers in `m`, `r`, `x` and the THG copy compartments are listed as
   "not assayed" in the reference report. So "no energy-generating cycles"
   holds for the cytosol only. Extend the assay or state the limit in the
   manuscript.
3. **More unusual-proton reactions.** v4 has 158, against 129 in v2. It also
   has 22 fractional-coefficient reactions, against 20. Probably copies
   inherit their parent's stoichiometry; not yet checked.
4. **The endothelial pathway config is proton-imbalanced.** H+ is unconserved
   in all 11 compartments once the config is applied. It also adds back `ck`,
   which v4 removed from expansion.
5. **Bile-acid conjugate tasks 241–244 fail** in both cell-specific models.
   They pass on the reference, so GIMME removes something they need. This
   was not traced in v2 either.
6. **Numerical flags in the reference task runs.** There are three, on
   residuals between 1.4e-7 and 3.2e-7 (see [`tasks/`](tasks/README.md)).
   Report them as unresolved, not as failures.

## Next steps

1. Run MEMOTE on the v4 reference (Task 11, Step 4).
2. Decide what to do about blocked copies (problem 1) and the energy-assay
   scope (problem 2) before the text is written.
3. Fill in `plot_draft_v3.py`, regenerate Figures 1–4 and Table 1, then write
   `draft-v3.md` (Task 11, Step 5).

## Where the full outputs are

All on rigs-server:

- Run directories: `~/thg-standalone/runs/draft-v4-*`.
- Full validation reports for the seven models: `~/v4-compare/out`.
- Ceiling run log: `~/v4-ceiling/run.log`.
