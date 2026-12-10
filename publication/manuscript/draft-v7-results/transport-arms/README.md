# Per-compartment flux capability, v6 against v7 (plan Task 3)

Run on rigs-server (2026-12-10, step `transport-arms` of `v7_analyses.sh`) via
`publication/manuscript/draft-v5-results/transport-arms/measure.py` on
`runs/draft-v6-reference` (SHA-256 `ca5dee33…`) and `runs/draft-v7-reference`
(SHA-256 `8ebe448c…`). Result in [`result.json`](result.json).

v6 and v7 share the exact same direction curation (25 rules) and β2 export; they
differ only in the Rhea transport catalogue (schema 2: 14 transports in v6;
schema 3: 272 transports in v7). Both builds retain 55 PTRs (1 rejected:
`GAPFILL_PTR_MAM02530c_MAM02530m`).

## Flux-capable copies per compartment

| Compartment | Total copies | v6 flux-capable | v7 flux-capable | Δ (v7 − v6) |
|---|---:|---:|---:|---:|
| Cell membrane (`a`) | 546 | 39 | 39 | 0 |
| Cytosol (`c`) | 189 | 82 | 82 | 0 |
| Extracellular (`e`) | 366 | 132 | 132 | 0 |
| Golgi (`g`) | 182 | 47 | 47 | 0 |
| Inner mito. (`i`) | 491 | 49 | 49 | 0 |
| Lysosome (`l`) | 100 | 12 | 12 | 0 |
| Mitochondria (`m`) | 590 | 180 | 180 | 0 |
| Nucleus (`n`) | 468 | 65 | 65 | 0 |
| ER (`r`) | 752 | 289 | 305 | **+16** |
| Vesicle (`v`) | 386 | 12 | 12 | 0 |
| Peroxisome (`x`) | 309 | 167 | 167 | 0 |
| **Total** | **4,379** | **1,074** | **1,090** | **+16** |

## Native reactions and totals

| Metric | v6 | v7 | Δ (v7 − v6) |
|---|---:|---:|---:|
| Total reactions | 17,196 | 17,454 | +258 |
| Blocked reactions | 4,439 | 4,518 | +79 |
| Native flux-capable (of 12,748) | 11,615 | 11,624 | +9 |
| PTRs flux-capable | 55 / 55 | 55 / 55 | 0 |
| Rhea transports flux-capable | 13 / 14 | 167 / 272 | +154 |

Nine native Human-GEM reactions are unblocked in v7 relative to v6
(`MAR07784`, `MAR08369`, `MAR08490`, `MAR08491`, `MAR08493`, `MAR08494`,
`MAR09199`, `MAR09200`, `MAR09580`) and **zero** native reactions are newly
blocked.
