# MEMOTE on the v7 reference (plan Task 8)

Step `memote` of the v7 pipeline ran MEMOTE on rigs-server, started
2026-12-09T17:39:44+01:00, finished 2026-12-09T20:46:27+01:00 (3 h 04 min),
exit code 0. Input: `draft-v7.xml`, the reference export `thg-reference.xml`
(SHA-256 `d092052b…`; JSON twin `8ebe448cd7e8…`). Settings are those of the v5
run ([`../../draft-v5-results/memote/README.md`](../../draft-v5-results/memote/README.md)):
MEMOTE 0.17.0, COBRApy 0.31.1, Gurobi 12.0.1, four threads, 10 s solver
timeout, 1e-7 tolerances. Patched Human-GEM 2.1.1 run the same way is the
baseline.

```sh
W=publication/ws4/matched-refresh; D5=publication/manuscript/draft-v5-results/memote
D=publication/manuscript/draft-v7-results/memote
python3 $D5/compare.py $D/comparison.json patched-server=$W/memote-patched-server \
  v5=$D5/memote-draft-v5 v7=$D/memote-draft-v7
```

## Scores and outcomes

Pytest outcomes from the run log (`runs/v7-rigs/memote.log`); `compare.py`
counts one skip fewer, as for every earlier model.

| Model | Pytest outcome | Total | Consistency | Met. annot. | Rxn annot. | Gene annot. | SBO annot. |
|---|---|---:|---:|---:|---:|---:|---:|
| Patched Human-GEM 2.1.1 | 88 failed, 49 passed, 10 skipped | 0.6490 | 0.452 | 0.777 | 0.764 | 0.467 | 0.818 |
| v5 | 91 failed, 46 passed, 10 skipped | 0.6478 | 0.450 | 0.777 | 0.770 | 0.466 | 0.816 |
| **v7** | **91 failed, 46 passed, 10 skipped** | **0.6443** | 0.449 | 0.776 | 0.769 | 0.455 | 0.810 |

The total differs from patched Human-GEM by 0.0047.

## Tests that fail in v7 and pass in patched Human-GEM

The same three tests as in v5, all from the `add-rhea-transports` stage:

| Test | v7 metric | Cause |
|---|---:|---|
| `test_reaction_annotation_wrong_ids[rhea]` | 0.0156 (= 272 / 17,454) | Every `THG_RHEA_*` reaction stores `RHEA:<n>`; MEMOTE's pattern, like the native annotations, is the bare number. |
| `test_gene_product_annotation_presence` | 0.0294 (= 87 / 2,957) | The 87 genes the stage adds have no annotation. |
| `test_gene_product_annotation_overview[uniprot]` | 0.0294 | The same 87 genes have no UniProt accession and no name. |

## Why the total drops more than in v5

The outcomes are the same as v5, but the failed fractions are larger, and
several tests that pass still lose score:

| Metric | Patched | v5 | v7 | Cause |
|---|---:|---:|---:|---|
| Genes without annotation / SBO term | 0 | 0.0014 | 0.0294 | 87 new genes (4 in v5) |
| `test_gene_sbo_presence`, `test_gene_specific_sbo_presence` | 0 | 0.0014 | 0.0294 | the same genes have no `SBO:0000243` |
| Metabolites without SBO term | 0 | 0 | 0.0071 (= 97 / 13,727) | the 97 pools created as new metabolites have no SBO term |
| Rhea wrong-ID fraction | 0 | 0.0008 | 0.0156 | 272 Rhea transports (14 in v5) |

The gene-annotation section moves from 0.466 to 0.455 and SBO from 0.816 to
0.810; consistency and the other annotation sections move by at most 0.001.
The planned fix (bare Rhea numbers; name, UniProt, HGNC symbol and SBO on new
genes) removes the gene and Rhea rows. The metabolite SBO row needs the created
new metabolites to carry `SBO:0000247` as well; that is not in the plan's fix
as written (ledger ruling, Task 15).

## Network metrics

| Metric | Patched | v5 | v7 |
|---|---:|---:|---:|
| Blocked reactions | 0.099 | 0.259 | 0.259 |
| Dead-end metabolites | 0.044 | 0.155 | 0.151 |
| Orphan metabolites | 0.030 | 0.131 | 0.129 |
| Not consumed with open bounds | 0.123 | 0.418 | 0.419 |
| Not produced with open bounds | 0.092 | 0.400 | 0.402 |
| Duplicate metabolites in compartments | 0.002 | 0.002 | 0.002 |
| Duplicate reactions | 0.001 | 0.001 | 0.001 |
| Unconserved metabolites (count) | 6,487 | 7,457 | 7,495 |
| Minimal inconsistent sets (count) | 10 | 10 | 10 |

MEMOTE's blocked fraction for v7, 0.25885, is the validation's 4,518 blocked
reactions out of 17,454. The unconserved count is MEMOTE's own call, which
keeps Human-GEM's pseudo-reactions in (see the v5 README); the validation's
curated check finds 0. MEMOTE's energy-cycle test gives 4 passed, 7 failed, 5
skipped, as for patched Human-GEM and v5.

## Files

- `memote-draft-v7/`: raw `result.json`, `scores.json`, exit code and
  timestamps, from `/data/rmui0001/thg-memote-20261125.lAPK5D/` on rigs-server.
  HTML snapshot: `runs/v7-rigs/memote-snapshot.html`.
- `comparison.json`: scores, outcomes per parameter, metrics and the tests
  whose outcome differs from patched Human-GEM.
