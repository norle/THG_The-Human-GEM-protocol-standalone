# Rhea-first comparison on the v7 β2 export (plan Task 2)

`measure.py` compares the two existing v7 artifacts—the curated β2 export
(`export-beta2/attempt-0001/thg-beta2-candidate.json`, SHA-256 `846b9e06…`) and
the Rhea-augmented model (`add-rhea-transports/attempt-0001/rhea-augmented.json`,
SHA-256 `5d0853db…`)—using the validation blocked-reaction call (zero cutoff
`1e-4`, pinned Gurobi). Result in [`result.json`](result.json) (rigs-server,
2026-12-10, step `rhea-first` of `v7_analyses.sh`).

| Arm | Reactions | Blocked | Unblocked vs β2 | Flux-capable copies (of 4,379) | Flux-capable native (of 12,748) | Flux-capable Rhea (of 272) |
|---|---:|---:|---:|---:|---:|---:|
| v7 β2 export | 17,127 | 4,516 | – | 1,020 | 11,591 | – |
| v7 β2 + 272 Rhea | 17,399 | 4,595 | 26 | 1,036 (+16) | 11,601 (+10) | 167 |

Placing the 272 schema 3 Rhea transports on the curated β2 export unblocks **26
existing reactions**: **16 ER (`r`) β2 copies** (280 → 296) and **10 native
Human-GEM reactions** (`MAR07784`, `MAR08369`, `MAR08490`, `MAR08491`,
`MAR08493`, `MAR08494`, `MAR09199`, `MAR09200`, `MAR09580`, `MAR09586`).
Overall blocked reactions increase by 79 (+105 blocked Rhea transports minus 26
unblocked existing reactions).
