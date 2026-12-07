# Rhea-first placement on the v4 gapfill source (v5 plan Task 3)

`measure.py` places the schema 2 human Rhea transport catalogue
(`configs/rhea-transports-v2.json`, SHA-256 `c2943ec3…`; 127 records, 94 Rhea
reactions, 53 proteins) on the v4 gapfill source with `place_rhea_transports`.
The v4 gapfill source is `load-gapfill-source/source.json`, SHA-256
`5ccc624a…`. `place_rhea_transports` is the code the `add-rhea-transports`
stage runs, with the energy gate over every compartment.

Blocked reactions are counted with the validation's own call, as in
`../../draft-v4-results/ptr-ceiling/`. It ran on rigs-server on 2026-12-04 with
pinned Gurobi, about 20 min per arm. Results are in `result.json`.

```sh
python publication/manuscript/draft-v5-results/rhea-first/measure.py \
  runs/draft-v4-reference configs/rhea-transports-v2.json OUT_JSON
```

## Placement (per Rhea reaction and compartment pair; 100 groups from 127 records)

| Outcome | Count |
|---|---:|
| Added | 14 |
| – cell membrane | 10 |
| – lysosome | 2 |
| – inner mitochondrial membrane | 2 |
| – ER | 1 |
| Already present (same equation and direction) | 49 |
| Missing pool | 36 |
| Ambiguous pool | 1 |
| Unbalanced on the model's formulas | 0 |
| Rejected by the energy gate (all compartments) | 0 |
| New genes | 4 |

The membrane rows count records, and one Rhea reaction can sit on two
membranes. The added reaction IDs are in `result.json`.

- **Missing pool.** 17 catalogue chemicals have no model metabolite with their
  ChEBI ID, or its pH 7.3 form, in any compartment. Nine more terms name a
  chemical that exists in the model but not in the lysosome (7) or the
  mitochondrion (2).
- **Ambiguous.** RHEA:28747 maps CHEBI:28938 to two pools in each compartment,
  MAM02578 and MAM02579, so it is skipped, not placed on either.

## Effect on blocked reactions

| | v4 gapfill source | + Rhea placements |
|---|---:|---:|
| Blocked reactions | 4,456 | 4,456 |
| Flux-capable β2 copies | 1,075 | 1,075 |
| Rhea reactions flux-capable | – | 13 of 14 |
| Native reactions unblocked | – | 1 (MAR09586) |

Flux-capable copies per compartment are the same in both arms: a 85, c 82,
e 131, g 47, i 49, l 12, m 157, n 65, r 285, v 12, x 150.

## Go/no-go

The plan expected Rhea placements to open blocked β2 copies before PTR
gapfill. On the v4 source they do not:

- Most catalogue transports already exist.
- The rest name chemicals or organelle pools that the model lacks.
- The 14 additions carry flux but connect nothing that was blocked.

The user was away, so the go/no-go was decided in advance (ledger ruling): v5
proceeds whatever the count. This result is the negative control for the
transport-arms comparison (Task 7 Step 3). Rhea-first changes the evidence
behind 14 transports, adds four genes, and leaves the network's connectivity as
it was.
