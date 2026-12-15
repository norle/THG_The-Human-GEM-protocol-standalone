# Draft v8 results: release + Human Database

Status as of 2026-12-15: **v8 finished** on rigs-server, and its results are
copied back and checked. v8 is the release build plus the `add-human-database`
stage (`gapfill.rhea_enzyme_catalogue` → `configs/rhea-enzymes-v1.json`).
The config is [`publication/ws1/v8-reference-rigs.json`](../../ws1/v8-reference-rigs.json)
and the pipeline is [`publication/ws1/v8_pipeline.sh`](../../ws1/v8_pipeline.sh).
The dry run that came before it is in [`human-database/`](human-database/README.md).

**Decision (user, 2026-12-15): v8 is used as built.** Its default-bounds
biomass optimum is 168.27, and 107.09 with the Human Database reactions
knocked out. See [Biomass](#biomass).

## Build

The main pipeline ran from `~/thg-standalone` (`git archive` of `3378231`),
state `~/v8`, run `runs/v8-reference`. The endothelial steps were rerun after
the pathway-name fix (`afaf498`). That rerun used
[`publication/ws1/v8_endothelial_rerun.sh`](../../ws1/v8_endothelial_rerun.sh)
at `5ee26af`, and the failed weekend logs are kept as `*.weekend.log`.

| Step | Start (CET) | End | rc |
|---|---|---|---|
| reference | 2026-12-11 15:02 | 18:00 | 0 |
| gates | 18:00 | 18:00 | 0 |
| tasks-gurobi (VerifyModel) | 18:00 | 18:02 | 0 |
| tasks-glpk (all suites) | 18:02 | 18:41 | 0 |
| quality | 18:41 | 19:08 | 0 |
| lung (+ archive, activity) | 19:08 | 20:27 | 0 |
| endothelial (weekend) | 20:27 | 20:29 | 2, superseded |
| energy-all (weekend) | 20:29 | 20:30 | 1, superseded |
| quality-cell (lung) | 20:30 | 20:55 | 0 |
| memote | 20:55 | 2026-12-12 00:59 | 0 |
| analyses | 00:59 | 04:19 | 0 |
| hd-flux, connectivity, hpa | 04:19 | 04:22 | 0 |
| compare-release | 04:22 | 04:22 | 1 (expected: builds differ) |
| endothelial (rerun) | 2026-12-14 10:09 | 11:33 | 0 |
| endothelial-archive | 11:33 | 11:33 | 0 |
| energy-all (rerun, all three models) | 11:33 | 11:34 | 0 |
| quality-cell (endothelial) | 11:34 | 11:59 | 0 |

The weekend endothelial step failed (rc 2) because the pathway loader resolved
`L-glycine` to Acetyl-Glycine. energy-all then failed (rc 1) only because the
endothelial model was missing. See `publication/remaining-work.md`.

## Copy back

The copy back was done 2026-12-14 (tar over ssh) and checked again on
2026-12-15. Every file matches rigs by SHA-256:

| Local | From rigs | Files |
|---|---|---:|
| `runs/v8-rigs` | `~/v8` | 107 (the three ad hoc `v8_*.py` scripts are not copied) |
| `runs/v8-reference` | `~/thg-standalone/runs/v8-reference` | 147 |
| `runs/v8-lung-preserved` | `…/runs/v8-lung-preserved` | 43 |
| `runs/v8-endothelial` | `…/runs/v8-endothelial` (rerun) | 43 |
| `runs/v8-endothelial.failed-20261211` | weekend run | 7 |
| `runs/v8-rigs/memote` | `/data/…/thg-memote-20261125.lAPK5D/{memote-v8,v8.xml}` | 7 |

| Model | JSON SHA-256 | SBML SHA-256 |
|---|---|---|
| v8 reference (`export-reference`) | `84f03554f5d8…` | `05794c5b3ff6…` |
| v8 lung | `e49da8b05845…` | `15644b39b38f…` |
| v8 endothelial | `6e2d746bf15e…` | `3c6f40d465e1…` |

## Checks against expectations (plan Task 8)

- **Gates passed** (`runs/v8-rigs/gates.json`). The β2 gate passed. The gap-filling
  gate gives `warning` with the same validation warnings as the release, and
  the energy gate removed 1 of 58 PTR additions (release: 1 of 60). No
  closures were reopened.
- **Energy:** 0 cycles. 99 carrier–compartment pools were assayed in each of
  v8, lung and endothelial, all solved and all at 0. The release assayed 90;
  the extra pools come from Human Database metabolites.
- **Tasks:** VerifyModel 21/21 (Gurobi and GLPK), Essential 57/57, Full 255
  passed and 2 invalid (tasks 180 and 239, 10,13,16-docosatriynoic acid), 0
  failed.
- **Human Database stage = dry run.** `human-database-placement.json` matches
  the dry run's `counts`, `created_pools`, `direction_rules`, `energy_gate`,
  `rejected_energy`, `annotated` and `direction_conflicts` exactly:
  - 7,949 records;
  - 2,123 reactions added;
  - 540 present, of which 69 gained a Rhea number;
  - 2,581 created pools;
  - 259 new genes;
  - 285 direction-rule orientations;
  - 28 rejected by the energy gate.
- **Rhea transports as in the dry run:** 272 added, 254 present, 63 annotated,
  139 created pools, 79 new genes, 94 `added_new_pool`.
- **`compare-release.json`** (release `ca39420beaae…` vs v8 `84f03554f5d8…`):
  - 2,124 new reactions: the 2,123 `THG_RHEA_*` enzyme additions and 1 PTR.
  - 3 release PTRs dropped: c→r for MAM00351, MAM01336 and MAM01337. MAM00292
    c→r is new. This is a PTR selection change, which the plan allows.
  - 2,585 new and 13 dropped metabolite IDs. The 13 are release Rhea-transport
    pools that v8 creates under new IDs (`THG_thg_chebi_…`), because the enzyme
    stage now creates the species first. This changes the stoichiometry of 14
    transport reactions by ID only. None of the 13 has a same-ChEBI twin in
    its compartment.
  - 251 new genes (259 + 79 − 87). Rhea annotations changed on 125 existing
    reactions and 9 metabolites.

## Biomass

Script and output: [`quality/biomass_check.py`](quality/biomass_check.py) →
[`quality/biomass-check.json`](quality/biomass-check.json).

| Model state (default bounds, Gurobi) | Optimum |
|---|---:|
| v8 as built | 168.27 |
| 2,123 Human Database reactions knocked out | 107.09 (= release) |
| Rejected NTP rule, Human Database reactions only (40) | 124.94 |
| Rejected NTP rule, all reactions (40 + 8 Human-GEM + 1 copy) | 107.09 |

All of the gain comes from Human Database reactions. In a pFBA optimum, the
reversible ATP-using ligases carnosine synthase and homocarnosine synthase
(CARNS1, `THG_RHEA_19297_c` and `THG_RHEA_59568_c`) run in reverse at the 1,000
bound on imported carnosine and homocarnosine. Together with a deoxyribose
route (`THG_RHEA_27658_c`, `THG_RHEA_12821_c`), they supply ATP and
phosphorylated carbon without ATP. The catalogue records are `direction:
both` (no experimental UniProt direction), and neither direction rule covers
them, because no water is consumed.

The extended rule tried here (NTP → Pi/PPi without water runs NTP-consuming)
was **rejected**. It would also orient near-equilibrium reactions, such as
succinyl-CoA synthetase (MAR04147/MAR04152) against its TCA direction. It
reaches 107.09 only by doing so, and 35 of its 40 Human Database matches are
PPi-releasing nucleotidyltransferases or ligases that are near equilibrium on
their own. The draft reports 168.27 with this cause, and 107.09 without the
Human Database. A per-reaction thermodynamic check is future work. The lung
and endothelial optima are also 168.27.

## Quality

[`quality/rows.json`](quality/rows.json) comes from
[`quality/v8_rows.py`](quality/v8_rows.py). It uses the v7 `extend_table.py`
row with the Rhea group split into Human Database and transports. Each cell
gives flux-capable / total.

| | v8 | v8 lung | v8 endothelial |
|---|---:|---:|---:|
| Reactions | 19,514 | 19,209 | 19,516 |
| Metabolites | 16,299 | 16,196 | 16,398 |
| Genes | 3,208 | 3,191 | 3,234 |
| Mass / charge imbalanced | 21 / 156 | 21 / 155 | 110 / 245 |
| Unconserved / cytosolic cycles / leaks | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Dead-end metabolites | 4,473 | 4,466 | 4,452 |
| Blocked reactions | 6,238 | 6,578 | 6,571 |
| THG copies | 1,067 / 4,314 | 1,054 / 4,284 | 1,057 / 4,284 |
| PTRs | 57 / 57 | 57 / 57 | 57 / 57 |
| Rhea transports | 167 / 272 | 158 / 264 | 158 / 264 |
| Human Database | 344 / 2,123 | 337 / 2,060 | 337 / 2,060 |

The endothelial model has 89 more mass-imbalanced reactions than the
reference. All of them are the endothelial module's lumped proteoglycan and
glycan reactions (`R_HS_*`, `R_CS_*`, `R_Synth_*`, `R_Versican_*` and others),
whose polymer pools have no balanced formula.

**Human Database flux classes** (`runs/v8-rigs/hd-flux.json`, 2,123 reactions):

| | Flux-capable | Blocked |
|---|---:|---:|
| Only existing pools | 127 | 48 |
| With created pools | 217 | 1,731 |

**Cell-specific models** (604/604 samples each; `validation_status` `failed`,
as in v5 and v7):

| | Source → retained (removed) |
|---|---|
| Lung | 19,514 → 19,209 (305) |
| Endothelial (with the pathway module) | 19,821 → 19,516 (305) |

## MEMOTE

[`memote/memote-v8`](memote/memote-v8) and [`memote/memote-release`](memote/memote-release)
hold the results and scores; both were copied from the rigs MEMOTE directory and
checked by SHA-256. The HTML snapshot is only in `runs/v8-rigs/memote`. The test
counts are taken from the results in `result.json` (v7 by the same count:
91 failed, 46 passed, 9 skipped).

| | v8 | release |
|---|---:|---:|
| Total score | 0.6464 | 0.6480 |
| Failed / passed / skipped | 88 / 49 / 9 | 88 / 49 / 9 |
| Consistency | 0.449 | 0.450 |
| Metabolite annotation | 0.768 | 0.776 |
| Reaction annotation | 0.764 | 0.769 |
| Gene annotation | 0.463 | 0.466 |
| SBO | 0.816 | 0.816 |

The small annotation drops are likely from the Human Database's created metabolites
and new genes, which carry less annotation than Human-GEM's (not checked per test).

## Comparison models, connectivity, HPA

The comparison-model results are in
[`../comparison-results/README.md`](../comparison-results/README.md). The v8
rows (`runs/v8-rigs/connectivity.json` and `runs/v8-rigs/hpa`) are added in
Task 9.
