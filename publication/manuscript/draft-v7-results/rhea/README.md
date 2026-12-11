# Rhea transports in v7: flux status, blocked reasons and dead ends (plan Task 1)

Run locally and on rigs-server, 2026-12-10, on the v7 reference
(`runs/draft-v7-reference`, export SHA-256 `8ebe448cd7e8…`) and the v6
reference (`runs/draft-v6-reference`).

```sh
# rigs-server (the full v6 run is only there), Gurobi, 16 processes, ~3 min
PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea_summary.py \
  runs/draft-v6-reference runs/draft-v7-reference \
  --state v6=$HOME/v6 --state v7=$HOME/v7 --processes 16 > summary.json
# local
PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea/deadends.py \
  runs/draft-v6-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  runs/draft-v7-reference/artifacts/export-reference/attempt-0001/thg-reference.json deadends.json
PYTHONPATH=src python publication/manuscript/draft-v7-results/rhea/classify.py \
  runs/draft-v7-reference summary.json classification.json
```

Files: [`summary.json`](summary.json) (`rhea_summary.py` output for v6 and v7;
Gurobi's licence banner removed from stdout), [`deadends.json`](deadends.json),
[`classification.json`](classification.json) (one row per Rhea transport).

## Reconciliation

| | `rhea_summary.py` (FVA, fraction 0, 1e-4) | Validation (`quality/rows.json`, `blocked_reactions`, 1e-4) |
|---|---:|---:|
| Rhea transports, flux-capable (v7) | 167 / 272 | 167 / 272 |
| Blocked reactions (v7) | 4,518 | 4,518 |
| Blocked reactions (v6) | 4,439 | 4,439 |
| Biomass, default bounds (v6 / v7) | 107.09 / 107.09 | – |
| PTRs (v6 / v7), touching created pools | 55 / 55, 0 | 55 / 55 |
| Dead-end metabolites (v6 / v7) | 3,863 / 3,847 (`deadends.py`) | 3,863 / 3,847 |

Both definitions of "blocked" agree on every count.

## Placement funnel (`add-rhea-transports` report)

1,653 catalogue records → 272 added (128 reactions touching a created pool: 95
blocked and 33 flux-capable; 95 unique Rhea IDs in `added_new_pool`), 254
present (63 of these are Human-GEM reactions that gained the Rhea ID), 3
ambiguous, 45 generic chemical, 18 undefined stoichiometry, 0 unbalanced, 0
rejected by the energy gate. 148 pools created, 87 new genes.

## Outcome

A blocked transport gets one reason (`classify.py`):

- **compartment copy** (42): it touches a pool created by copying a model
  species into a compartment where the model had no pool for it (for example
  K⁺ in the lysosome, ER and vesicle).
- **new chemical** (53): it touches a pool created as a new metabolite, a
  chemical the model did not have (for example 2′,3′-cGAMP, fluoride, Co²⁺).
- **native pools** (10): every pool existed before placement, but the pool on
  the far side has no net route in or out (below).

Created pools are used only by Rhea transports (checked: no other reaction
touches any of the 148), so they have no source or sink.

| Membrane | Flux-capable | Blocked: compartment copy | Blocked: new chemical | Blocked: native pools | Total |
|---|---:|---:|---:|---:|---:|
| Cell membrane (c–e) | 99 | 5 | 27 | 1 | 132 |
| Lysosome (c–l) | 30 | 17 | 8 | 3 | 58 |
| Mitochondrion (c–m) | 17 | 3 | 3 | 3 | 26 |
| ER (c–r) | 10 | 7 | 8 | 1 | 26 |
| Golgi (c–g) | 2 | 5 | 7 | 0 | 14 |
| Vesicle (c–v) | 3 | 5 | 0 | 2 | 10 |
| Peroxisome (c–x) | 6 | 0 | 0 | 0 | 6 |
| **Total** | **167** | **42** | **53** | **10** | **272** |

| Mechanism | Flux-capable | Blocked: compartment copy | Blocked: new chemical | Blocked: native pools | Total |
|---|---:|---:|---:|---:|---:|
| uniport | 44 | 30 | 32 | 9 | 115 |
| antiport | 82 | 10 | 6 | 1 | 99 |
| symport | 41 | 2 | 15 | 0 | 58 |
| **Total** | **167** | **42** | **53** | **10** | **272** |

| Compartment | Created as copy | Created as new metabolite |
|---|---:|---:|
| c | 0 | 38 |
| e | 5 | 33 |
| g | 6 | 7 |
| l | 20 | 8 |
| m | 6 | 3 |
| r | 7 | 8 |
| v | 6 | 0 |
| x | 1 | 0 |

## Flux-capable transports on created pools

33 of the 167 flux-capable transports touch a created pool. Because those
pools are used only by Rhea transports, the flux runs in a cycle between two
transports of the same chemical, for example Mn²⁺ uniport against Mn²⁺/H⁺
symport, which moves only the co-transported ion. Without these, **134
of 272** transports carry flux that reaches the rest of the network. The text
should give both numbers. IDs: 28699_ec, 28707_ec, 29007_ec, 29351_lc, 29351_vc, 29463_mc, 29467_mc, 29671_mc, 29671_vc, 29831_ec, 34923_ec, 34963_lc, 64408_ec, 66172_lc, 68236_lc, 70995_lc, 71195_lc, 71219_ec, 71383_lc, 71539_ec, 72199_mc, 72847_xc, 73031_ec, 73039_ec, 73059_ec, 73147_xc, 73155_xc, 73171_xc, 73451_xc, 75843_ec, 76263_ec, 76375_ec, 82863_vc.

## Five largest blocked groups (by cargo and reason)

Groups are small: no cargo has more than three blocked transports.

| Cargo | Transports (`THG_RHEA_…`) | Reason |
|---|---|---|
| 2',3'-cGAMP | 66320_ec, 66320_lc, 66320_rc | new chemical: new metabolite in both compartments; no reaction in the model makes or uses it |
| Cu2+ | 28703_gc, 28703_rc, 28703_vc | compartment copy: pool copied into a compartment where the model has no reaction for it |
| K+ | 29463_lc, 29463_rc, 29463_vc | compartment copy: pool copied into a compartment where the model has no reaction for it |
| fluoride | 76159_ec, 76159_gc, 76159_lc | new chemical: new metabolite in both compartments; no reaction in the model makes or uses it |
| 17beta-estradiol 17-O-(beta-D-glucuronate) | 72691_ec, 72691_rc | new chemical: new metabolite in both compartments; no reaction in the model makes or uses it |

## Blocked on native pools

The far-side pool exists, mostly as a β2 compartment copy, but every other
reaction on it is blocked in the reference. The exception is lysosomal
chloride (`MAM01442l`): its only other reactions are MAR03141 and its own
reverse copy (`THG_mar06535_l_…`, hypochlorite formation), a pair that cancels,
so chloride has no net route in or out of the lysosome.

| Reaction | Equation |
|---|---|
| `THG_RHEA_29675_vc` | glycerol <=> glycerol |
| `THG_RHEA_29823_lc` | chloride <=> chloride |
| `THG_RHEA_29823_rc` | chloride <=> chloride |
| `THG_RHEA_60368_lc` | urate <=> urate |
| `THG_RHEA_71823_ec` | 3,3-diiodo-L-thyronine <=> 3,3-diiodo-L-thyronine |
| `THG_RHEA_72847_mc` | ADP + PAP <=> ADP + PAP |
| `THG_RHEA_73863_lc` | dopamine <=> dopamine |
| `THG_RHEA_74375_vc` | H2O2 <=> H2O2 |
| `THG_RHEA_74391_mc` | methylamine <=> methylamine |
| `THG_RHEA_86419_mc` | N6,N6,N6-trimethyl-L-lysine <=> N6,N6,N6-trimethyl-L-lysine |

## Dead ends

| | Count |
|---|---:|
| v6 dead-end metabolites | 3,863 |
| v7 dead-end metabolites | 3,847 |
| Resolved (dead in v6, not in v7) | 16 |
| New native dead ends in v7 | 0 |
| Created pools that are dead ends | 0 |

No created pool is a dead end: each is touched by at least one reversible
transport (checked), so by topology it is both made and used. Created pools are blocked, not dead ends. Several resolved dead
ends (for example `THG_mam00720_e_…`, `THG_mam01983_v_…`) are now touched by a
reversible blocked transport: they are no longer dead ends by topology, but
they still carry no flux. Resolved: `MAM01624c`, `MAM01668l`, `MAM01736l`, `MAM02382c`, `MAM02577c`, `MAM03157g`, `THG_mam00720_e_3a8b7292e82f`, `THG_mam01442_r_6ec169a923c8`, `THG_mam01797_r_e69bc446ca3f`, `THG_mam01821_l_e42011bb7ba5`, `THG_mam01983_r_af0ebd832c91`, `THG_mam01983_v_2e101daaf122`, `THG_mam02473_m_3800c6ec19b7`, `THG_mam02517_m_9c1391224333`, `THG_mam02681_m_d9e2b4c544b5`, `THG_mam03123_r_f7f5aca8cbe5`.
