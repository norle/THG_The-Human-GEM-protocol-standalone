# v8 gap filling and the comparison-model tables (plan Task 9)

## Gap-filling evidence

[`summary.json`](summary.json) comes from
[`summarize_gapfill.py`](summarize_gapfill.py), which reads the stages
`generate-gapfill-plan` and `select-gapfill-connectors` of `runs/v8-reference`
and `runs/release-reference`. Both use the same method (`sink-milp`, one exact
MILP over the whole model, Gurobi optimal, gap 0) and stop with
`energy-cycle-gate` (status `partial`).

| | v8 | release |
|---|---:|---:|
| Targets (blocked reactions in components to connect) | 6,263 | 4,551 |
| … unblocked only by temporary sinks (`sink_only`, not counted) | 2,593 | 2,289 |
| … coverable by a PTR | 520 | 439 |
| PTR candidates in the MILP | 290 | 271 |
| PTRs selected by the MILP | 126 | 119 |
| … kept: still active without sinks | 56 | 58 |
| … dropped: inactive without sinks | 69 | 60 |
| … rejected by the all-compartment energy gate | 1 | 1 |
| Connectors proposed / kept | 34 / 1 | 37 / 1 |
| **PTRs in the model** | **57** | **59** |

In both builds the energy gate rejected `GAPFILL_PTR_MAM02530c_MAM02530m`,
which charges acetyl-CoA in c, g, m and x.

`sink_only` is the credit that the 2025 scripts counted as covered and the
update does not: 2,593 of 6,263 v8 targets (41%). The gap-fill stage's own
component counts (112 → 110 in v8) use the stage's graph, not the connectivity
graph below.

## Comparison tables with v8

Comparison models: [`../../comparison-results/README.md`](../../comparison-results/README.md)
(`runs/comparison-rigs`). The v8 rows come from `runs/v8-rigs/connectivity.json`,
`runs/v8-rigs/energy-all/v8.json` and `runs/v8-rigs/hpa/summary.json`. The
release rows in the v8 files match the comparison pipeline's release rows.

### Graph connectivity

These are bipartite metabolite–reaction graphs with boundary reactions and
currency metabolites removed. "Isolated" counts the components, other than
the largest, that lie entirely in one compartment.

| Model | Reactions | Components | Largest component | Compartment pairs linked | Isolated subnetworks | Dead ends |
|---|---:|---:|---:|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 12,748 | 220 | 0.968 | 26 | 119 | 623 |
| Human1 2022-06-21 | 13,070 | 204 | 0.968 | 26 | 99 | 509 |
| THG-2023 | 20,677 | 529 | 0.955 | 26 | 427 | 3,550 |
| Legacy 2025 (before PTRs) | 21,673 | 870 | 0.868 | 35 | 771 | 4,379 |
| Legacy 2025 (after PTRs) | 23,042 | 752 | 0.939 | 38 | 643 | 3,844 |
| Recon3D (BiGG) | 10,600 | 47 | 0.987 | 20 | 15 | 0 |
| Release reference | 17,393 | 737 | 0.907 | 31 | 614 | 3,865 |
| **v8 reference** | **19,514** | **1,065** | **0.894** | **31** | **948** | **4,473** |

v8 has 328 more components and 334 more isolated subnetworks than the
release, with the same 31 compartment pairs linked. The extra components come
from the Human Database. 372 of the 1,064 components outside the largest
consist only of Human Database reactions: 328 single reactions, 42 pairs and
2 larger. 27 more mix Human Database and other reactions, and 665 have none
(736 in the release, so the additions also merged about 70 old fragments
into the main network). 1,604 of the 2,123 Human Database reactions are in
the largest component, which grows from 14,190 to 15,868 reactions. Graph
membership is not flux capability: 1,779 Human Database reactions are
blocked ([`../README.md`](../README.md#quality)). The check script is
[`human_database_components.py`](human_database_components.py).

### Energy cycles in every compartment

| Model | Pools assayed | Cycles |
|---|---:|---:|
| Human-GEM 2.1.1 (patched) | 53 | 1 (acetyl-CoA, ER) |
| Human1 2022-06-21 | 49 | 1 (acetyl-CoA, ER) |
| THG-2023 | 73 | 51 |
| Legacy 2025 (before PTRs) | 98 | 56 |
| Legacy 2025 (after PTRs) | 98 | 66 |
| Recon3D (BiGG) | 29 | 3 (acetyl-CoA: g, m, x) |
| Release reference | 90 | 0 |
| **v8 reference** (and v8 lung, v8 endothelial) | **99** | **0** |

### HPA agreement (all compartments)

| Model | Genes | Exact match | Any overlap | Model ⊆ HPA | Mean Jaccard |
|---|---:|---:|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 1,494 | 244 | 975 | 614 | 0.365 |
| Human1 2022-06-21 | 1,631 | 254 | 1,064 | 640 | 0.359 |
| THG-2023 | 1,479 | 169 | 1,018 | 440 | 0.352 |
| Release reference | 1,494 | 230 | 1,140 | 501 | 0.400 |
| **v8 reference** | **1,641** | **284** | **1,254** | **597** | **0.413** |
