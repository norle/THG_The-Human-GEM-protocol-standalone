# MEMOTE on the v5 reference (plan Task 7 Step 6)

The overnight v5 pipeline ran MEMOTE on rigs-server. Started
2026-12-04T21:58:50+01:00, finished 2026-12-05T00:48:16+01:00, exit code 0.
The results were written up on 2026-12-07. v4 was run on the same setup on
2026-12-03.

**Input.** `draft-v5.xml` has SHA-256 `827df982…`. That is byte-identical to
the reference export `thg-reference.xml` (attempt 0001), whose JSON twin is
`ed14dbba…`. v4 is `draft-v4.xml`, `c67a5109…`.

**Settings.** These are the server settings of the Build B pair in
[`ws4/matched-refresh`](../../../ws4/matched-refresh/README.md#paired-memote-results):
MEMOTE 0.17.0, COBRApy 0.31.1, Gurobi 12.0.1, optlang 1.9.1, four Gurobi and
BLAS threads, one COBRA process, a 10-second solver timeout, and `1e-7`
feasibility, optimality and integrality tolerances. Patched Human-GEM 2.1.1 was
run the same way (`memote-patched-server/`), so it is the like-for-like
baseline.

`compare.py` checks each `result.json` against the SHA-256 recorded in its
`scores.json` and writes `comparison.json`. Rerun from the repo root:

```sh
W=publication/ws4/matched-refresh; D=publication/manuscript/draft-v5-results/memote
python3 $D/compare.py $D/comparison.json patched-server=$W/memote-patched-server \
  build-b=$W/memote-rebuilt-b v4=$D/memote-draft-v4 v5=$D/memote-draft-v5
```

## Scores and outcomes

The pytest outcomes come from each run's log summary. `compare.py` counts
parameters from `result.json` and finds one skip fewer in each model.

| Model | Pytest outcome | Total | Consistency | Met. annot. | Rxn annot. | Gene annot. | SBO annot. |
|---|---|---:|---:|---:|---:|---:|---:|
| Patched Human-GEM 2.1.1 | 88 failed, 49 passed, 10 skipped | 0.6490 | 0.452 | 0.777 | 0.764 | 0.467 | 0.818 |
| Build B (draft v2) | 85 failed, 45 passed, 17 skipped | 0.6488 | 0.452 | 0.789 | 0.772 | 0.467 | 0.813 |
| v4 | 88 failed, 49 passed, 10 skipped | 0.6479 | 0.450 | 0.777 | 0.770 | 0.467 | 0.816 |
| **v5** | **91 failed, 46 passed, 10 skipped** | **0.6478** | 0.450 | 0.777 | 0.770 | 0.466 | 0.816 |

All four results cover the same 77 test functions, and none errored. In
MEMOTE a failed test means a metric missed its threshold, not that the run
broke.

**v4 matches patched Human-GEM on every test outcome.** v5 differs from it on
three tests. All three are annotation defects of the new `add-rhea-transports`
stage:

| Test | Patched, v4 | v5 | Cause |
|---|---|---|---|
| `test_reaction_annotation_wrong_ids[rhea]` | passed | failed | All 14 `THG_RHEA_*` reactions store `rhea: ["RHEA:76339"]`. MEMOTE's pattern, like the 4,328 native Rhea annotations, uses the bare number (`76339`). |
| `test_gene_product_annotation_presence` | passed | failed | The 4 genes the stage adds (ENSG00000152128, ENSG00000161091, ENSG00000164073, ENSG00000151475) have no annotation. Native genes carry Ensembl, NCBI Gene, HGNC symbol and UniProt. |
| `test_gene_product_annotation_overview[uniprot]` | passed | failed | The same 4 genes have no UniProt accession, although the stage selected them by their UniProt entries. They also have no `name`. |

These three tests account for v5's 3 extra failures (88 → 91) and 3 fewer
passes. Their score effect is small: total 0.6479 → 0.6478. A fix in
`add-rhea-transports` would write the bare Rhea number and copy the catalogue's
UniProt accession and gene symbol onto new genes. It changes the reference
export, so it waits for the next rebuild.

## Network metrics

All values except the counts are fractions of the model's reactions or
metabolites.

| Metric | Patched | Build B | v4 | v5 |
|---|---:|---:|---:|---:|
| Blocked reactions | 0.099 | 0.230 | 0.255 | 0.259 |
| Dead-end metabolites | 0.044 | 0.152 | 0.153 | 0.155 |
| Orphan metabolites | 0.030 | 0.130 | 0.129 | 0.131 |
| Not consumed with open bounds | 0.123 | 0.424 | 0.417 | 0.418 |
| Not produced with open bounds | 0.092 | 0.405 | 0.400 | 0.400 |
| Duplicate metabolites in compartments | 0.002 | 0.231 | 0.002 | 0.002 |
| Duplicate reactions | 0.001 | 0.041 | 0.001 | 0.001 |
| Unconserved metabolites (count) | 6,487 | 6,661 | 7,457 | 7,457 |
| Minimal inconsistent sets (count) | 10 | 10 | 10 | 10 |

- **Connectivity.** MEMOTE's blocked fraction for v5, 0.2587, is exactly the
  validation's 4,448 blocked reactions out of 17,196. The two independent
  calls agree.
- **Duplicates.** Build B had duplicate-metabolite and duplicate-reaction
  fractions of 0.231 and 0.041. v4 and v5 are back at the input's level,
  0.002 and 0.001.
- **Stoichiometric consistency.** MEMOTE fails this test for all four models.
  It leaves out only boundary reactions and the biomass reactions it detects
  (`consistency_helpers.get_internals`), so Human-GEM's other
  pseudo-reactions stay in. The validation's curated check also excludes the
  64 verified pseudo-subsystems, and it passes for patched Human-GEM, v4 and
  v5. MEMOTE's unconserved count grows from 6,487 (input) to 7,457 (v4 and
  v5). Which added metabolites make up the difference was not traced. Every
  model passes the independent conservation-relation and matrix-rank tests.
- **Energy cycles.** MEMOTE's per-carrier test gives the same outcome in v5 as
  in patched Human-GEM: 4 passed, 7 failed, 5 skipped. The 7 failures record
  neither a cycle nor a message, as in the earlier pair, and their cause was
  not confirmed. The curated assay, which identifies each carrier pool per
  compartment, finds no cycle in any of 90 pools (see the
  [reference replay](../../../ws1/draft-v5-reference.md#energy)).

## Reading the total

The total combines one consistency score with four annotation scores. The four
models span 0.6478 to 0.6490, so the total does not separate them. The network
metrics and the three annotation defects above are the comparison worth
reporting.

## Files

- `memote-draft-v5/`, `memote-draft-v4/`: raw `result.json`, `scores.json`,
  exit code and timestamps, copied from
  `/data/rmui0001/thg-memote-20261125.lAPK5D/` on rigs-server. Snapshot HTML
  (about 10 MB each) and run logs stay on the server. The v5 pytest log is
  `runs/v5-rigs/memote.log`.
- `comparison.json`: scores, outcomes per parameter, metrics, and every test
  whose outcome differs from patched Human-GEM's.
