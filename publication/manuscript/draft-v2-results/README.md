# Draft v2 implementation progress

[Work plan](../draft-v2-work-plan.md) · [Manuscript](../draft-v2.md)

## Energy-cycle diagnosis

The pinned Gurobi assays found no positive dissipation on the patched input, β1, or β2. The archived Build B export sustained acetyl-CoA dissipation at the assay cap of 1.0 with all boundary reactions closed. Its nine-reaction witness included `GAPFILL_PTR_MAM02530c_MAM02530m`, a putative N-acetyl-L-alanine transfer between cytosol and mitochondria. The same native-pool equation carried zero flux at β2. [Patched](energy/patched.json) · [β1](energy/beta1.json) · [β2](energy/beta2.json) · [Archived export](energy/archived-reference.json)

| Model | MEMOTE targets requested | Targets with at least one optimal equation | Optimal pool equations | Positive pool equations |
|---|---:|---:|---:|---:|
| Patched Human-GEM 2.1.1 | 16 | 11 | 11 | 0 |
| β1 | 16 | 11 | 11 | 0 |
| β2 before gapfill | 16 | 11 | 25 | 0 |
| Archived Build B export | 16 | 11 | 25 | 1 |
| Replayed Build B selection | 16 | 11 | 25 | 0 |
| Applied replay candidate, reloaded from JSON | 16 | 11 | 25 | 0 |

Expansion copied ATP, ADP and other carriers from other compartments into the cytosol while preserving distinct pools. The resolver uses the source compartment to pair copied carriers and records the full equation, flux, solver status and supporting reactions. The glutamate equation distinguishes ammonium from ammonia by elemental and charge accounting for the redox half-reaction. Five targets lacked one or more metabolites. Two expanded pools lacked a matched carrier partner, and the report lists the missing partners. The zero-cycle counts apply to the solved equations.

The registered replay under `runs/draft-v2-reference-replay` reused checksum-verified Build B evidence. The new gapfill plan rejected the N-acetyl-L-alanine transfer and retained 177 additions, down from 178. In the registered selection-target verification, recovered reactions decreased from 46 to 45 at 10⁻⁴. The three-arm comparison uses a broader denominator of all input reactions blocked at that tolerance. The in-memory gate result was zero positive dissipations across 25 solved equations. The applied model passed the ledger-to-model diff and a separate energy assay after reloading candidate JSON. Its SHA-256 is `56f8ac86cba03b9bea6acf36002a69200727bf054996f0795631eed96596ba13`. The registered workflow then completed on 2026-11-30. The final JSON and SBML exports (15,065 reactions, 12,927 metabolites, 2,870 genes; SHA-256 `3041eef341e831ea67fb40f6b16c90da1d32479e9d97612139d89d42a74c787e` for the JSON) each passed the whole-model energy assay with 25 solved equations, zero positive dissipation, five targets not found and two missing pools. The archived Build B run and comparison files are intact. [Final export assay](energy/final-reference-validation.json) · [Replay configuration](reference-replay-config.json) · [Retained-plan evidence](energy/retained-plan.json) · [Reopened candidate assay](energy/applied-reference.json) · [Applied artifacts and checksums](energy/applied-reference-artifacts.json)

### Matched metabolic tasks

The corrected reference passes 255 of 257 Full tasks with the same two unmapped, the same as the archived Build B export. [Full-suite baseline](tasks/parent-full-tasks.json) The pinned Gurobi VerifyModel run on the applied candidate passed 20 of 21 checks. Task 21, ATP production from Pi and O₂, returned an optimal solver status with a maximum bound violation of 7.87 × 10⁻⁷. The benchmark requires residuals within 10⁻⁷, so this task remains numerically unresolved. The benchmark runner withheld the Essential and Full tables. Separate corroboration runs use native Gurobi `NumericFocus=3` and GLPK. [Pinned task report](tasks/task_results_replayed-b.json)

## Lung expression

The recovered GTEx v10 bulk lung read-count matrix has 59,033 input rows and 604 sample columns. Its SHA-256 is `d2dc9d44bc5e34386d433f2a2e473922bd3847e16867c5356582f4b41d9188ed`. Preparation divides each count by the total across all rows in that sample, then multiplies by one million. Stable Ensembl gene IDs match 2,861 of 2,870 archived Build B genes. There were zero version-stripped ID collisions, 56,172 input rows outside this model, and 77,133 measured zeros among matched genes. The nine unmatched reference genes supply missing evidence to GPR evaluation. [GTEx read-count datasets](https://gtexportal.org/home/datasets/) · [Pilot mapping, sample IDs and library sizes](lung-pilot-mapping.json)

All three ingestion-pilot samples reached the biomass requirement of 24.973685, or 20% of the parent optimum of 124.868425. The standalone configuration uses a 1 CPM expression threshold, AND=min and OR=max, unknown evidence unpenalized, and an activity union across successful samples. All inherited boundary reactions are explicitly retained. These are declared settings for the standalone build. The recovered code read raw counts and stripped Ensembl versions. The legacy checkout currently contains two GIMME objectives and a cached-expression path, and the historical export's exact settings remain incompletely recorded. The 604-sample run used the final replay export, pinned by checksum. [Pilot configuration](lung-pilot-config.json) · [Sample status](lung-pilot-sample-status.jsonl) · [Historical methods](../../../../endothelial_gem/docs/methods.md)

### Lung-informed model, 604 samples

The runs used the server with 16 spawned GIMME workers (`gimme.workers`), which solve samples in parallel and return the same results in the same order as a serial run. All 604 samples reached the biomass requirement of 24.973685. GIMME and aggregation took about 3 minutes, and validation about 40 minutes.

| Run | Reactions kept | Tasks passed | Failed | Invalid |
|---|---:|---:|---:|---:|
| Reference (parent) | 15,065 | 255 | 0 | 2 |
| Lung-informed, nothing preserved | 14,838 | 148 | 107 | 2 |
| Lung-informed, `MAR06914` and `MAR06916` preserved | 14,840 | 250 | 5 | 2 |

In the first run, 102 of the 107 failed tasks needed cytochrome c oxidase (`MAR06914`) or ATP synthase (`MAR06916`). The Human-GEM rule for `MAR06914` joins COX7B and the testis-enriched paralog COX7B2 (`ENSG00000170516`) with AND, and COX7B2 has zero reads in 551 of 604 samples. With AND as minimum, one zero subunit scores the complex zero. The rule is the same in Human-GEM 1.19, the patched 2.1.1 input and the THG reference. Reactome lists only COX7B, and the UniProt subunit list names COX7B and not COX7B2. The ATP synthase removal was not traced. The second run preserved both reactions. The five remaining failures are glycocholate, glycochenodeoxycholate, taurocholate and taurochenodeoxycholate synthesis and beta-alanine synthesis. [First run](lung/lung-result.json) · [Task failure analysis](lung/task-failure-diagnosis.json) · [Preserved run](lung-preserved/lung-result.json) · [Preserved-run validation](lung-preserved/validation-report.json)

Per-sample solutions are much smaller than the union consensus. Each sample's GIMME solution has 13,543–14,149 active reactions (median 13,887). 12,845 reactions are active in every sample, 13,901 in at least half and 14,838 in any sample. The two preserved reactions bring the union to the 14,840 kept. Of the 225 removed reactions, 209 are inherited Human-GEM reactions and 16 are THG copies. None is a gap-fill transfer. By subsystem, 141 are transport reactions and 15 belong to bile acid biosynthesis, with copies assigned their parent reaction's subsystem. `publication/scripts/summarize_lung_activity.py` derives these counts from the run's activity matrix and the corrected reference export. It first checks both against the checksums in the run summary. The model diff was copied unchanged from the run's export stage. [Per-sample activity](lung-preserved/per-sample-activity.json) · [Removed reactions by subsystem](lung-preserved/removed-reactions.json) · [Model diff](lung-preserved/model-diff.json)

The lung-informed model JSON has SHA-256 `9075a9cdc8612e91…` and the SBML `4e319167d57a7a66…` (full values in the run summary). The run's overall validation status is failed because the release gate counts the five failed tasks.

**Open discrepancy.** The `metabolite-leaks` check passed on the reference inside the workflow and failed on the lung model, with 14 to 17 metabolites, mostly protons, reported as producible with boundaries closed. Calling the same function directly on the reference also reports 17 producible metabolites. The two results for the reference disagree, so this check's result is not yet a reliable comparison. It is non-blocking, and `energy-generating-cycles` passes on both.

## Legacy timing

The adjacent legacy checkout is at `b474d80a34ef3bda9754bad3e24a21dc6cf3e57f`. Its larger log reached the last reaction in pathway 86/86 and then raised a pickle compatibility error. The later log loaded a saved intermediate containing 1,210 compartment-specific metabolites, 1,041 reactions, 1,314 genes and 86 pathways. It exported 1,211 metabolites, 1,041 reactions and 1,163 genes to SBML. Neither log contains recoverable elapsed times. The logs establish workload and the warm-cache path. [Local logs](../../../../THG_The-Human-GEM-protocol/logs)

The initial same-host pilot matched the substrate and product ID sets for ten reactions in 230.068 s through the legacy HTML and fallback route and 1.803 s through REST. Ten failed secondary requests accounted for 200 s of legacy waiting. A follow-up used two disjoint batches of eight compound and two glycan records each, reversed the order of route execution for the held-out batch, and disabled the 20-second failure backoff so that endpoint latency could be measured separately. Each legacy batch returned ten HTTP 200 primary responses and ten HTTP 400 secondary responses. The REST route returned all ten records in one request per batch. Substrate and product ID sets matched for all 20 reactions, while four had identical EC sets. [Initial raw timing](retrieval-raw.json) · [Paired timing and warm observations](retrieval-paired.json) · [KEGG API](https://www.kegg.jp/kegg/rest/keggapi.html)

| Timing scope | Workload and state | Elapsed time | Evidence and limits |
|---|---|---:|---|
| Legacy HTML and fallback with original backoff | 10 reaction IDs, cold | 230.068 s | Includes 200 s of waiting after ten failed secondary requests |
| Standalone REST on the same initial batch | 10 matched participant records, cold | 1.803 s | One full multi-entry request |
| Legacy HTML and fallback with backoff disabled | Two ten-record batches, cold | 29.499–29.612 s per batch | Ten successful primary and ten unsuccessful secondary requests per batch |
| Standalone REST on the same two batches | Two ten-record batches, cold | 1.438–1.453 s per batch | All 20 substrate and product ID sets matched |
| Recorded-response replay | Two ten-record batches, warm | HTML 2.48–2.62 ms, REST 0.21–0.24 ms per batch | Local response bytes and parsing |
| Legacy successful primary responses, extrapolated | 1,041 archived reaction IDs, cold | 1,859 s | Bootstrap range 1,710–2,141 s, based on eight compound and two glycan responses |
| Standalone REST, extrapolated | 105 ten-record batches, cold | 152 s | Observed scaled batch range 151–153 s |
| Standalone reference construction, Build C | Completed stage durations with frozen evidence | 10,610 s | Includes β1, β2, gapfill, reporting and export |
| Comparable legacy stages and full legacy build | Original workflow, elapsed records unavailable | Unestimated | Full legacy build remains unexecuted |

The HTML estimate weights mean successful primary response time by the 959 compound and 82 glycan reaction IDs in the archived model. Resampling within strata 10,000 times gives the stated bracket under the sampled host and service conditions. A held-out ten-record batch returned successful primary responses in 16.828 s versus 17.650 s predicted. The REST estimate uses observed batch throughput. Timings compare matched participant IDs and exclude historic BioCyc access, secondary lookup recovery, compounds and pathways outside this sample, reconstruction, and merge. The archived Build C sum describes a standalone build with frozen evidence. No matched legacy elapsed time was recoverable for the shared compute stages. [Estimate, stratum samples and held-out check](runtime-estimate.json) · [Archived Build C stage timings](../../ws1/build-c/stages/stage_table.csv)

## Verification and outstanding work

All 66 targeted tests passed. The regression suite covers a cycle-free model, a cycle-forming addition removed by the registered workflow, an inherited cycle, distinct expanded ATP pools, and a non-optimal solve. It checks the serialized standalone gapfill products and preserves the archived reference artifacts. Figure 3 uses the replayed PTR plan now. Figure 4 now shows the standalone reference and the lung-informed model with the historical lineage as context only. The transport comparison on the corrected reference selects 177 transfers in the PTR-only and hybrid plans and unblocks 48 input reactions, with zero Rhea-supported selections. [Corrected comparison](rhea-comparison.json)

## Reproduction

Run from the repository root from the publication solver environment with `PYTHONPATH=src`. The replay script verifies archive checksums and rebases path-dependent stage fingerprints only when the archived fingerprint matches and the run directory is the only change. The duplicated preliminary run was interrupted once the verified fork reached the affected stages.

```bash
python publication/scripts/replay_reference_energy.py runs/thg-ws1-b \
  runs/draft-v2-reference-replay publication/manuscript/draft-v2-results/reference-replay-config.json
python publication/scripts/measure_legacy_retrieval.py ../THG_The-Human-GEM-protocol \
  publication/manuscript/draft-v2-results/retrieval-paired.json --failure-backoff 0
python publication/scripts/summarize_legacy_retrieval.py \
  publication/manuscript/draft-v2-results/retrieval-paired.json \
  publication/ws1/build-c/stages/stage_table.csv \
  publication/manuscript/draft-v2-results/runtime-estimate.json
python publication/scripts/compare_rhea_transports.py --run runs/draft-v2-reference-replay \
  --output publication/manuscript/draft-v2-results/rhea-comparison.json --workers 8
python publication/scripts/run_lung_expression.py runs/draft-v2-reference-replay \
  ../THG_The-Human-GEM-protocol/files/gene_reads_v10_lung.gct \
  publication/manuscript/draft-v2-results/lung-pilot-config.json runs/draft-v2-lung \
  publication/manuscript/draft-v2-results
```
