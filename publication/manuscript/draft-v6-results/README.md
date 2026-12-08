# Draft v6 results: v5 without UniProt directions

Status as of 2026-12-08, in progress.

## Decision

On 2026-12-08 the UniProt physiological-direction layer was removed from
pre-expansion direction curation. Only the two chemistry rules remain,
O2-consuming oxygenation and phosphate/pyrophosphate hydrolysis, so 25
reactions are curated instead of 60. The reasons are in
[`../draft-v5-results/directions/README.md`](../draft-v5-results/directions/README.md):

- **Weak evidence.** Only 7 of the 35 UniProt directions are experimental
  (`ECO:0000269`). The other 28 are curator inference from in vitro assays, or
  similarity.
- **Some are probably wrong.** Four are uphill at cellular redox ratios or
  contradict known physiology: MTHFD1 in `c` and `m`, CBR1, and mitochondrial
  CRAT.
- **They contribute nothing.** Reopening all 35 on v5 changes neither the
  biomass optimum (107.09) nor the all-compartment energy assay (0/90).

The rules carry every direction-curation result: they remove the inherited ER
acetyl-CoA cycle and the five membrane nucleotide cycles, and they fix the
backwards-phosphatase biomass inflation. All 12 rule directions that
eQuilibrator can estimate are favourable. Removing the rules too was
considered and rejected, because without them the reference would ship with
the ER cycle and an inflated optimum.

## Build

- **Config.** [`../../ws1/draft-v6-reference-rigs.json`](../../ws1/draft-v6-reference-rigs.json)
  is the v5 config with `reference.direction_curation.evidence_file` removed
  and the run renamed. Same code as v5 (rigs checkout `a238589`; `src/`
  unchanged since).
- **Pipeline.** [`../../ws1/v6_pipeline.sh`](../../ws1/v6_pipeline.sh) on
  rigs-server, state in `~/v6/`. Steps: reference build, release gates
  (`v5_gates.py`), VerifyModel/Essential/Full tasks (Gurobi and GLPK), quality
  comparison, lung GIMME and endothelial models
  ([`lung-config.json`](lung-config.json),
  [`endothelial-config.json`](endothelial-config.json); the v5 configs
  pointed at v6), the all-compartment energy assay on all three models, and
  MEMOTE.
- **Timing.** Started 12:05. Reference build completed 14:27 (2 h 22 min).

## Reference build (completed)

Reference: `runs/draft-v6-reference/artifacts/export-reference/attempt-0001/thg-reference.json`,
SHA-256 `ca5dee33392b…`.

| | v5 | v6 |
|---|---:|---:|
| Curated directions | 60 (12 oxygenation, 13 hydrolysis, 35 UniProt) | 25 (12 oxygenation, 13 hydrolysis) |
| Reverted by biomass or Essential gate | 0 | 0 |
| Cycles before / after curation (β1, all compartments) | `MNXM21@r` / none | `MNXM21@r` / none |
| β2 energy-gate rejections | 0 | 0 |
| Rhea transports added / new genes | 14 / 4 | 14 / 4 |
| PTR additions proposed / removed by energy gate | 55 / 1 | 56 / 1 |
| Reactions / metabolites / genes / compartments | 17,196 / 13,579 / 2,874 / 11 | 17,196 / 13,579 / 2,874 / 11 |
| Default-bounds biomass optimum | 107.09 | 107.09 |
| Export energy re-assay (JSON and SBML) | 0 cycles | 0 cycles, 11 compartments |
| Essential tasks (gapfill validation) | 57/57 | 57/57 |
| Gapfill gate | warning (same diagnostics) | warning (same diagnostics) |

The reaction count is unchanged, but gap filling proposed one more transport,
so the chosen transport set differs slightly. Blocked-reaction counts, Full
tasks and the lung results will show whether this matters.

## Still to do

When `~/v6/pipeline.done` appears:

1. Copy back the tasks, quality comparison, lung and endothelial archives,
   energy assay and MEMOTE results.
2. Rerun the biomass-reopening trace (25 reactions) and filter the ΔG table to
   the rule rows on v6.
3. Regenerate the figures and Table 1, and rewrite the manuscript for 25
   rule-based directions: drop the UniProt paragraphs, the evidence-code
   statements and Limitation 2; simplify Fig. 2B.
