# Comparison models: connectivity, energy cycles, HPA agreement

Run on rigs-server from `~/thg-comparison` (`git archive` of `fab78f2`) by
`publication/ws1/comparison_pipeline.sh`, state `~/comparison`. Copied back on
2026-12-11 to `runs/comparison-rigs/` (tar over ssh). All 25 files match rigs
by SHA-256 (checked again 2026-12-15). Model inputs and their SHA-256 are in
`runs/comparison-rigs/inputs.log` and `publication/comparison-models/README.md`.

| Step | Start (CET) | End | rc |
|---|---|---|---|
| inputs (SHA-256 check of all 7 models) | 2026-12-11 11:34:29 | 11:34:30 | 0 |
| connectivity | 11:34:30 | 11:36:27 | 0 |
| energy (all compartments) | 11:36:27 | 11:41:30 | 0 |
| hpa | 11:41:30 | 11:42:46 | 0 |

## Graph connectivity (`connectivity.json`)

Bipartite metabolite–reaction graph, boundary reactions and 13 currency
metabolites removed. Components have at least 2 nodes; "isolated" counts
components (other than the largest) lying entirely in one compartment.

| Model | Reactions | Components | Largest component (share of graph reactions) | Compartment pairs linked | Isolated subnetworks | Dead ends |
|---|---:|---:|---:|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 12,748 | 220 | 0.968 | 26 | 119 | 623 |
| Human1 2022-06-21 | 13,070 | 204 | 0.968 | 26 | 99 | 509 |
| THG-2023 | 20,677 | 529 | 0.955 | 26 | 427 | 3,550 |
| Legacy 2025 (before PTRs) | 21,673 | 870 | 0.868 | 35 | 771 | 4,379 |
| Legacy 2025 (after PTRs) | 23,042 | 752 | 0.939 | 38 | 643 | 3,844 |
| Recon3D (BiGG) | 10,600 | 47 | 0.987 | 20 | 15 | 0 |
| Release reference | 17,393 | 737 | 0.907 | 31 | 614 | 3,865 |

Recon3D's BiGG version closes dead ends with demand and sink reactions, so
its 0 dead ends are not comparable with the others.

## Energy cycles in every compartment (`energy/summary.json`)

| Model | Pools assayed | Cycles | Where |
|---|---:|---:|---|
| Human-GEM 2.1.1 (patched) | 53 | 1 | acetyl-CoA in ER (`MNXM21@r`) |
| Human1 2022-06-21 | 49 | 1 | acetyl-CoA in ER (`MNXM21@r`) |
| THG-2023 | 73 | 51 | 10 carriers across c, e, g, l, m, n, r, x |
| Legacy 2025 (before PTRs) | 98 | 56 | 11 carriers, all compartments with pools |
| Legacy 2025 (after PTRs) | 98 | 66 | as before, plus the `ci` compartment |
| Recon3D (BiGG) | 29 | 3 | acetyl-CoA in Golgi, mitochondria, peroxisome |
| Release reference | 90 | 0 | — |

Recon3D: only the 3,703 of 5,835 metabolites with a MetaNetX annotation can
be matched to carriers, hence 29 pools. The ER cycle of Human-GEM 2.1.1 is
already in the Human1 release THG-2023 was built on.

## HPA agreement (`hpa/summary.json`, all compartments)

| Model | Genes | Exact match | Any overlap | Model ⊆ HPA | Mean Jaccard |
|---|---:|---:|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 1,494 | 244 | 975 | 614 | 0.365 |
| Human1 2022-06-21 | 1,631 | 254 | 1,064 | 640 | 0.359 |
| THG-2023 | 1,479 | 169 | 1,018 | 440 | 0.352 |
| Release reference | 1,494 | 230 | 1,140 | 501 | 0.400 |

Recon3D (Entrez genes) and the legacy 2025 builds are not in the HPA
comparison. The v8 rows come from `~/v8/connectivity.json` and `~/v8/hpa`
(Task 9).
