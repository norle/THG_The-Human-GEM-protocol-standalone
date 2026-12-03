# PTR, Rhea-only and hybrid transport plans on the v4 reference

The v4 gapfill selection changed from v3 (55 transfers, not 170), so the
three-arm comparison was rerun (plan Task 11 Step 3):

```sh
python publication/scripts/compare_rhea_transports.py --run runs/draft-v4-reference \
  --output rhea-comparison.json --workers 8
python publication/manuscript/draft-v4-results/rhea/count_pool.py runs/draft-v4-reference pool.json
```

Gapfill input: the v4 β2 export (SHA-256 `5ccc624a…`), 4,456 blocked input
reactions at 1e-4. Catalogue: the frozen 33-record Rhea catalogue
(`configs/rhea-transports.json`, SHA-256 `385c5bed…`).

| Plan | Selected | Rhea-supported | Newly flux-capable input reactions | Energy gate |
|---|---:|---:|---:|---|
| PTR-only | 55 | 0 | 77 | checked, 1 rejected |
| Rhea-only | 0 | 0 | 0 | checked |
| Hybrid | 55 | 0 | 77 | checked, 1 rejected |

PTR-only and hybrid select the same 55 transfers. The hybrid pool has 4,225
putative candidates (62 already covered by an existing transport) and no Rhea
placement. Build B's pool had four lysosomal placements (glutamine, leucine,
tyrosine), all between a native pool and a duplicated THG copy pool such as
`THG_mam01975l_c`. v4 expands with pool reuse, so those metabolites have only
their native `c` and `l` pools, which existing transports (for example
`MAR05052` for MAM01975) already join; the catalogue records find no gap.
`count_pool.py` reproduces Build B's four placements and 11,383 candidates on
`runs/thg-ws1-b`.
