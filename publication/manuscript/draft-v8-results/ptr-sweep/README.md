# Budgeted PTR sweep on the v8 reference (Stage 6)

Question: where does the gain from putative single-solute transports (PTRs)
level off, and how many PTRs is it reasonable to add?

Run 2026-12-16 on rigs (`~/analyses-20261216/ptr-sweep`, code from `git archive
HEAD`, 16 workers × 2 Gurobi threads, wall time about 7 min). Results were copied
back with tar. `out/SHA256SUMS-rigs.txt` lists the SHA-256 of every rigs file,
and the copied files matched them.

## Inputs (runs/v8-reference, SHA-256 in `summary.json`)

- Pre-gap-filling model: `load-gapfill-source/source.json`. It is the same file
  as `add-rhea-transports/rhea-augmented.json`, `27f77d8c…`, and is the source
  of `runs/v8-rigs/analyses/ptr-ceiling.json`.
- Candidate pool: `generate-gapfill-candidates/ptr-candidates.jsonl`. It holds
  3,461 candidates, of which 3,399 are addable. The protocol never adds the 62
  marked `present`.
- `select-gapfill-connectors/ptr-connectors.jsonl` (34 connectors),
  `compute-gapfill-coverage/ptr-coverage.jsonl` and
  `generate-gapfill-plan/gapfill-report.json`.

## Method

For each budget k in 5, 10, 25, 40, 57, 75, 100, 126, 150, 200, 300, 400, 600,
800, 1200, 1600 and all, a MILP selects PTRs with an added constraint
`sum(y) <= k`. Each selection is then processed as in `run_sink_milp`. The PTRs
are added to the source model. The all-compartment energy-cycle gate runs
(`apply_energy_cycle_gate`, `compartments="all"`, MEMOTE `ENERGY_COUPLES` via
`thg_protocol.analysis.leakage`). Flux is then verified without temporary sinks
(`ptr.unblockable`, ε = 1e-4), and inactive PTRs are dropped. Counts cover every
reaction and are split by origin: native (12,748), copy (4,314), Human Database
(2,123) and Rhea transport (272). They are also split by compartment. Adding
reactions cannot block a reaction, so only the 6,328 reactions blocked in the
source model and the added PTRs need to be re-tested.

Two selection arms:

1. **`protocol`**: the Stage 6 MILP unchanged. It uses single-PTR coverage under
   temporary sinks, the objective `sum z − 0.01·sum y` and the rank/ID tie-break,
   and it adds the 34 connectors outside k. It was reimplemented in gurobipy to
   set a time limit and read the gap. With k = 966 it reproduces the 126 v8
   selections exactly. The full pool was offered, but only 290 candidates cover
   any target alone (520 coverable targets), so the arm **saturates at k = 126**.
   Every k ≥ 126 gives the v8 result: 57 active PTRs, 1,067 copies and 90
   recovered reactions. The full-pool and 290-pool variants are therefore
   identical.
2. **`bundle`** (extension to reach the ceiling): all 3,399 addable PTRs are
   added. For each of the 1,100 Stage 6 targets that can then carry flux, and
   for each direction, one LP forces 1e-4 flux through the target without sinks
   and minimizes the summed PTR flux. This gives 1,330 "bundles", each the PTR
   set that alone lets a target carry flux; sizes range from 1 to 197, median 4.
   The MILP picks bundles to maximize the number of covered targets minus
   0.01 per PTR, subject to `sum y <= k`. The arm uses the same targets and λ
   as Stage 6 and is not a greedy heuristic. Min-L1 bundles are one witness per
   target, so the curve is a lower bound on what k PTRs can achieve.

Every MILP, in both arms, solved to **MIP gap 0** within 4 s (time limit 900 s).
The full-pool problem was tractable.

## Results (verified without sinks, after the energy gate)

Before gap filling, 1,013 of 4,314 copies (23.5%) and 13,129 of 19,457 reactions
carry flux.

| arm | k | active PTRs | flux-capable copies | flux-capable reactions (all) | recovered (copy/native/HDB/Rhea) | MIP gap | new energy cycle (gate rejects) |
|---|---|---|---|---|---|---|---|
| protocol | 25 | 4 | 1,022 | 13,144 | 15 (9/6/0/0) | 0 | no |
| protocol | 57 | 16 | 1,038 | 13,170 | 41 (25/15/1/0) | 0 | no |
| protocol | 100 | 42 | 1,056 | 13,207 | 78 (43/34/1/0) | 0 | yes (1) |
| protocol | ≥126 (= v8) | 57 | 1,067 | 13,219 | 90 (54/35/1/0) | 0 | yes (1) |
| bundle | 10 | 10 | 1,034 | 13,172 | 43 (21/21/1/0) | 0 | no |
| bundle | 25 | 25 | 1,049 | 13,214 | 85 (36/48/1/0) | 0 | no |
| bundle | 57 | 57 | 1,075 | 13,280 | 151 (62/85/4/0) | 0 | no |
| bundle | 100 | 100 | 1,189 | 13,408 | 279 (176/88/15/0) | 0 | no |
| bundle | 126 | 126 | 1,211 | 13,436 | 307 (198/91/16/2) | 0 | no |
| bundle | **150** | **150** | **1,226 (28.4%)** | **13,469** | **340 (213/97/28/2)** | 0 | **no** |
| bundle | 200 | 196 | 1,258 | 13,508 | 379 (245/101/30/3) | 0 | yes (3) |
| bundle | 400 | 397 | 1,389 | 13,668 | 539 (376/120/39/4) | 0 | yes (3) |
| bundle | 800 | 791 | 1,579 | 13,886 | 757 (566/141/46/4) | 0 | yes (8) |
| bundle | 1600 | 1,585 | 1,858 | 14,161 | 1,032 (845/135/48/4) | 0 | yes (13) |
| bundle | all (1,975 chosen) | 1,937 | 1,904 | 14,217 | 1,088 | 0 | yes (12) |
| all addable | 3,399 | 2,494 | 1,925 (44.6%) | 14,242 | 1,113 (912/148/49/4) | – | yes (12) |

The full table is in `sweep.csv`, and copies per compartment for every point
are in `sweep-by-compartment.csv`. The figure is `ptr-sweep.svg`/`.pdf`. The
all-addable row agrees with `ptr-ceiling.json` (1,927 copies, 1,121 recovered):
that run used all 3,461 candidates, including the 62 `present` ones, and no gate.

**Energy cycles.** Every cycle found is acetyl-CoA regeneration (MAM01261 in
c, g, m, r, x, and at large k also in the a and e pools). In the protocol arm it
first appears at k = 100: this is the PTR the v8 gate rejected. In the bundle arm
it first appears at **k = 200**, where the gate rejects 3 PTRs. The number of
rejections then grows to 12–13 at the ceiling. The gate removes all of them, so
none of the final models has a new cycle.

## Knee

The curve shows diminishing returns without a sharp elbow. The criteria below
apply to the bundle arm, measured as reactions recovered against active PTRs:

- **Marginal gain** (`summary.json` → `marginal_bundle_arm`), in reactions
  recovered per added active PTR: 4.6 → 4.0 → 2.8 → 2.3 → 1.8 up to 57 PTRs. One
  segment, 57 → 75, reaches 5.2. There, 23 newly affordable PTRs, nearly all
  into cell-membrane (`a`) pools of cofactors such as H2O, ADP and Pi, together
  unlock 95 cell-membrane copies. Gain is 1.4/1.1/1.4 up to 150, then **falls below 1
  from 150 → 196 onward and never recovers**. It is 0.85 to 0.64 up to about
  600 and below 0.5 beyond 600: 0.47, 0.42, 0.28, 0.16. For copies alone the gain
  is near or below 1 from about 25 PTRs, except for the lipid bundle.
- **Kneedle** (linear axes, Satopaa et al. 2011), with x the number of active
  PTRs from 0 to the 2,494-PTR ceiling: the knee is at **k = 600** (594 active
  PTRs, 665 recovered reactions, 60% of the ceiling), for both all reactions and
  copies. Kneedle on log10 x is uninformative, since it returns the first point.
- **Energy-cycle onset**: k = 200.

## Recommendation

About **150 PTRs**, with 100–150 a defensible range, chosen by a no-sink
formulation such as the bundle MILP. That is the largest budget at which:
(i) every added PTR still recovers at least one previously blocked reaction on
average; (ii) no new energy-generating cycle appears, so the gate rejects
nothing; and (iii) every selected PTR is active once the sinks are removed.
With 150 PTRs, 340 reactions are recovered (213 copies, 97 native, 28 Human
Database, 2 Rhea) and 1,226 copies (28.4%) carry flux. The current v8 result is
90 recovered reactions and 1,067 copies (24.7%), from 57 PTRs out of 126 selected.

The Kneedle knee near 600 is an upper bound. Past 150 PTRs, each additional
transport recovers fewer than one reaction, and the acetyl-CoA cycle has to be
removed by the gate. Past 600, it takes more than two hypothetical transports to
recover one reaction.

The count matters less than the formulation. The current Stage 6 MILP cannot
use more than 126 selections, because its single-PTR, sink-based coverage
credits only 520 targets. Of those 126 selections, 69 carry no flux without
sinks. At the same 57 PTRs, the bundle MILP recovers 151 reactions instead of 90.
At 126 selections, it recovers 307 instead of 90.

## Caveats

- The bundle arm is an extension, not the protocol. Bundles are min-L1 witnesses,
  one per target and direction, so the optimum is only as good as the bundles.
  Copies outside the Stage 6 targets (65 reactions in small components) are
  recovered only incidentally.
- Protocol-arm k excludes the 34 connectors, of which 1 stays active.
- The recommended set (`selections.json` → `bundle/150`) consists of hypothetical
  transports with no evidence. Each still needs biological review, just like the
  current 57 PTRs.
- "Flux-capable" is defined under the model's exchange bounds with ε = 1e-4, as
  in the validation. Energy assays close the boundaries (MEMOTE).

## Files

- `ptr_sweep.py`: computation on rigs, run with `PYTHONPATH=src` from the repo
  root: `python …/ptr_sweep.py INPUTS OUT --workers 16`.
- `analyze_ptr_sweep.py`: tables, knee and figure, run locally.
- `out/`: raw results, namely `prepare.json`, `bundles.json`,
  `selections.json` (selected PTR IDs, MIP gap, runtime), `evals/*.json` (gate,
  active and inactive PTRs, counts, recovered IDs) and `run.log`.
- `sweep.csv`, `sweep-by-compartment.csv`, `summary.json`, `ptr-sweep.svg`,
  `ptr-sweep.pdf`.
