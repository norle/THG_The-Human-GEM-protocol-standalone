# PTR-only (v4) against Rhea-first (v5) (v5 plan Task 7 Step 3)

`measure.py` compares the final references of the two runs. It ran on
rigs-server on 2026-12-04 as step `transport-arms` of
`publication/ws1/v5_pipeline.sh`, one process per model with pinned Gurobi,
about 19 min each. Blocked reactions use the validation's own call
(`consistency.blocked_reactions`, zero cutoff 1e-4). Results are in
`result.json`.

```sh
python publication/manuscript/draft-v5-results/transport-arms/measure.py \
  runs/draft-v4-reference runs/draft-v5-reference OUT_JSON
```

The two runs differ in more than the transport step: v5 also curates
reaction directions before β2 and runs the energy gates in every compartment.
The clean Rhea-only comparison, on one β2 export, is
[`../rhea-first/`](../rhea-first/README.md). It shows that Rhea placement
changes no blocked reaction. So the differences below come from direction
curation, not from Rhea. The reaction-level diff is in
`publication/ws1/draft-v5-reference/blocked-diff.json`.

| | PTR-only (v4) | Rhea-first (v5) |
|---|---:|---:|
| Reactions | 17,184 | 17,196 |
| Blocked reactions | 4,379 | 4,448 |
| Transports added | 55 | 68 |
| – Rhea (flux-capable) | – | 14 (13) |
| – PTRs selected (flux-capable) | 55 (55) | 54 (54) |
| Energy-gate rejections | 1 PTR (cytosol assay) | the same PTR (charging in c, g, m, x) |
| Flux-capable β2 copies | 1,129 | 1,073 |
| Native reactions flux-capable | 11,621 of 12,748 | 11,608 of 12,748 |
| Native reactions unblocked in v5 | – | 1 (MAR09586) |
| Native reactions blocked only in v5 | – | 14 |

Flux-capable / total β2 copies per compartment:

| compartment | v4 | v5 |
|---|---|---|
| a | 85 / 549 | 39 / 546 |
| c | 84 / 191 | 81 / 189 |
| e | 132 / 366 | 132 / 366 |
| g | 48 / 183 | 47 / 182 |
| i | 49 / 491 | 49 / 491 |
| l | 12 / 100 | 12 / 100 |
| m | 180 / 588 | 181 / 591 |
| n | 66 / 469 | 64 / 468 |
| r | 294 / 749 | 289 / 752 |
| v | 12 / 386 | 12 / 386 |
| x | 167 / 309 | 167 / 309 |

- **Rhea.** The 14 placed reactions match the offline count on the v4 source
  (`gates.json`, `rhea_counts_match_task3`). The blocked one is the lysosomal
  chloride import `THG_RHEA_29823_lc`. MAR09586 is the native reaction Rhea
  unblocks in both measurements.
- **PTRs.** v5 selects 54 of v4's 55. It drops the nuclear transfer
  `GAPFILL_PTR_MAM02128c_THG_mam02128_n_…`.
- **Cell membrane.** The 46 copies `a` loses relied on reversible
  phosphatases that the phosphate-hydrolysis rule now makes hydrolysis-only
  (`publication/ws1/draft-v5-reference.md`).
- **Native.** Of the 14 native reactions blocked only in v5, 6 were
  direction-curated (MAR01960, MAR01987, MAR02950 by the oxygenation rule;
  MAR03105, MAR03847, MAR09495 by UniProt). The other 8 are downstream of
  curated reactions: MAR02001, MAR03860, MAR03954, MAR04241, MAR04604,
  MAR07185, MAR07186 and MAR07187.

Rhea-first replaces the three-arm Rhea table of draft v4. Placing human Rhea
transports first gives 14 transports with experimental evidence and four new
genes, and connects nothing that was blocked. Whether Rhea or direction
curation explains the one PTR fewer was not measured separately.
