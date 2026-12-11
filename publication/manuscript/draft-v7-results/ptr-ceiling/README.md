# Ceiling of PTR-only gapfill on the v7 gapfill source (plan Task 2)

`measure.py` adds PTR candidates to the v7 gapfill input (`source.json`, SHA-256
`5d0853db…`, curated β2 export plus 272 Rhea transports) exactly as the gapfill
stage does and counts blocked reactions with the validation's call (zero cutoff
`1e-4`, pinned Gurobi). Result in [`result.json`](result.json) (rigs-server,
2026-12-10, step `ptr-ceiling` of `v7_analyses.sh`).

| Arm | PTRs added | Blocked | Unblocked vs source | Flux-capable copies (of 4,379) | Flux-capable native (of 12,748) | Flux-capable Rhea (of 272) | Energy cycles |
|---|---:|---:|---:|---:|---:|---:|---|
| v7 source (β2 + Rhea) | 0 | 4,595 | – | 1,036 | 11,601 | 167 | not assayed separately |
| v7 selection | 55 | 4,518 | 77 | 1,090 | 11,624 | 167 | none (0/90) |
| All candidates | 3,489 | 4,423 | 1,075 | 1,968 | 11,740 | 171 | acetyl-CoA (`MAM01261c`) |

Flux-capable copies per compartment:

| | a | c | e | g | i | l | m | n | r | v | x | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Copies | 546 | 189 | 366 | 182 | 491 | 100 | 590 | 468 | 752 | 386 | 309 | 4,379 |
| v7 source | 39 | 80 | 131 | 46 | 49 | 12 | 157 | 64 | 296 | 12 | 150 | 1,036 |
| v7 selection | 39 | 82 | 132 | 47 | 49 | 12 | 180 | 65 | 305 | 12 | 167 | 1,090 |
| All candidates | 463 | 93 | 196 | 51 | 57 | 26 | 205 | 86 | 427 | 196 | 168 | 1,968 |

Most flux-capable copies (1,036) carry flux before PTR gap filling; the 55
retained PTRs add 54 more (to 1,090, matching `quality/rows.json`). Adding all
3,489 candidate PTRs adds 878 more flux-capable copies (608 of them in `a` +424
and `v` +184), reaching 1,968 of 4,379 and leaving **2,411 copies blocked
whatever PTRs are added**, while inducing a cytosolic acetyl-CoA energy cycle
(`MAM01261c`).
