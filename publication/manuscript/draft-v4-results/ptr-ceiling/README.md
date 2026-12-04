# Ceiling of PTR-only gapfill on the v4 β2 export

`measure.py` adds PTR candidates to the gapfill input (`source.json`, SHA-256
`5ccc624a…`) exactly as the gapfill stage does and counts blocked reactions
with the validation's call (zero cutoff 1e-4, pinned Gurobi). Result in
`result.json` (rigs-server, 2026-12-04).

| Arm | PTRs added | Blocked | Unblocked vs β2 | Flux-capable copies (of 4,381) | Flux-capable native (of 12,748) | Energy cycles |
|---|---:|---:|---:|---:|---:|---|
| β2 | 0 | 4,456 | – | 1,075 | 11,598 | none |
| v4 selection | 55 | 4,379 | 77 | 1,129 | 11,621 | none |
| All candidates | 4,225 | 4,168 | 1,164 | 2,099 | 11,738 | all 11 carriers |

Flux-capable copies per compartment:

| | a | c | e | g | i | l | m | n | r | v | x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Copies | 549 | 191 | 366 | 183 | 491 | 100 | 588 | 469 | 749 | 386 | 309 |
| β2 | 85 | 82 | 131 | 47 | 49 | 12 | 157 | 65 | 285 | 12 | 150 |
| v4 selection | 85 | 84 | 132 | 48 | 49 | 12 | 180 | 66 | 294 | 12 | 167 |
| All candidates | 467 | 95 | 196 | 52 | 61 | 27 | 206 | 87 | 431 | 309 | 168 |

Most of the β2 copies that work (1,075) work without gapfill; the selection adds
54. With every candidate, 970 more copies carry flux, 679 of them in `a` and
`v`. Outside `a`, `v` and `r` the ceiling is close to the selection: 2,099 is the
most any PTR-only plan under the v4 rules reaches, and 2,282 copies stay blocked
whatever is added.

The full candidate set charges all 11 assayed carriers, so the ceiling is not
reachable through the energy gate. The sink MILP counted 419 coverable targets,
each covered by one candidate alone; the `a` and `v` gains are not among them,
which suggests they need two or more transfers together.
