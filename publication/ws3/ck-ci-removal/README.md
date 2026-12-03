# Cytoskeleton and cilium out of β2: removal or alias

Measured December 3, 2026 on rigs-server with [`measure.py`](measure.py), at commit `a233411`. The inputs are the frozen inputs of the draft v3 replay (`runs/draft-v3-sgpr-fix-reference`): `collect-location-evidence`, `normalize-compartments` (GO graph) and `resolve-gprs`. β2 locations were re-resolved for each registry, then planned with `reuse_pools=True`, screened with `energy_gate_expansion`, and tested for blocked reactions with exchanges as saved.

All three variants use the v4 aliases cytoplasm → `c` and extracellular region → `e`.

- **current:** `ck` and `ci` kept, as in v3.
- **removed:** `ck` and `ci` dropped from the registry and the GO terms.
- **aliased:** `ck` and `ci` dropped, and GO:0005856 and GO:0005929 aliased to `c`.

| | current | removed | aliased |
|---|---:|---:|---:|
| Copies proposed | 4,604 | 4,395 | 4,395 |
| Rejected by the expansion energy gate | 14 | 14 | 14 |
| Copies retained | 4,590 | 4,381 | 4,381 |
| Flux-capable copies | 1,097 | 1,075 | 1,075 |
| Genes whose location set changed (vs current) | 0 | 110 | 110 |

Flux-capable copies by compartment are identical across the three variants for every compartment except `ck` (9 in current) and `ci` (13 in current). The 22 flux-capable copies that removal loses are exactly those. No copy in another compartment gains or loses flux. The 14 gate rejections are the same reactions in all three.

Aliasing changes the location set of 110 genes, like removal does. For 10 of them it adds `c` where removal adds nothing (for example ENSG00000117480: `cytoskeleton` → `c`). It produces the same plan as removal, copy for copy, because every reaction those genes catalyse already has a native cytosolic parent or a cytosolic copy from another gene.

**Choice: removal.** The plan's default holds: aliasing adds no flux-capable `c` copy that removal loses.

## Comparison with the v3 replay

The v3 replay proposed 5,102 copies. Re-resolving with the v3 registry and aliases reproduces v3's gene locations and location rules exactly (2,870 genes; 0 rules differ). Current code proposes 4,238 copies from those rules. The difference comes from the December 2 planner changes committed in `a182036` (shared generated pools per metabolite and compartment). The extracellular alias then adds 366 `e` copies, giving the 4,604 above.

## Files

- `current.json`, `removed.json`, `aliased.json`: counts per compartment, gate rejections, flux-capable IDs and changed genes.
