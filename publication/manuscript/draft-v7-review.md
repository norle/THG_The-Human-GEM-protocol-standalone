# Review of THG draft 7

15 December 2026 · [Manuscript](draft-v7.md) · [Five figures](../figures/README.md) · [Reference build](draft-v8-results/README.md)

**Recommendation — major revision before submission.** The most persuasive result is the comparison in Figure 4C. With the same 4,314 copies, selective transport raised the flux-capable count by 54. Allowing every candidate raised it by another 860 and produced a positive cytosolic energy test. That comparison gives the paper a clear question to answer. The largest risks to the paper are the interpretation of the 217 enzyme additions, the meaning of activity in Figure 5 and causal claims drawn from different model builds.

I read draft 7, inspected all five figures in the HTML review copy and as rendered PDFs, and checked the benchmark tables, model exports, activity matrices, validation reports, analysis code and citation metadata. Line numbers refer to the current Markdown. I recomputed counts from saved outputs. I did not repeat the model builds, optimizations or experiments. Paths under `runs/` refer to the local archive.

## Corrections that change the interpretation

### 1. The 217 enzyme reactions do not establish isolated cycles

**Lines 404–407, 679–686 and 804–807.** The [classifier](draft-v8-results/human_database_flux.py) asks whether a reaction touches **at least one** newly created pool. I joined its reaction IDs in `runs/v8-rigs/hd-flux.json` to the metabolite IDs in the v8 reference. The 344 flux-capable enzyme additions break down as follows.

| Pools in the reaction | Reactions |
|---|---:|
| Pre-existing only | 127 |
| Pre-existing and newly created | 194 |
| Newly created only | 23 |

Even the last 23 need separate evidence to establish internal cycling or disconnection. The 127 likewise do not by themselves establish useful precursor production. Delete the inference about the 127 in the Discussion. Replace “which is left blocked” in Methods with “which was excluded from the putative transport search.” A further 33 flux-capable transports also involve created pools.

> Of the 2,123 enzyme reactions added, 344 (16.2%) could carry flux. Of these, 127 used only pre-existing metabolite pools, 194 used both pre-existing and newly created pools, and 23 used only newly created pools.

The [transport classifier](draft-v8-results/rhea/classify_v8.py) assigns the 50, 45 and 10 blocked transports by pool type. It does not test the proposed causes at lines 440–443. Drop “with no local reactions” and the explanation about every reaction on the other side being blocked unless supported separately.

### 2. Figure 5 mixes inclusion, expression and flux

**Lines 549–574, 586–601, 691–709 and 860–871.** The [GIMME implementation](../../src/thg_protocol/cell_specific/gimme.py) includes a reaction if its expression score reaches the threshold, its gene evidence is unknown or absent, or its absolute solution flux exceeds the tolerance. The exported binary matrix combines these criteria. In the lung model, **5,192 of the 16,108 reactions included in every sample were blocked in the final model**. Calling the entire set “active” invites a biological interpretation that the analysis cannot support.

Use “reactions selected per sample” in Figure 5B and define the rule at first mention. Report the 20% biomass requirement (33.65 of 168.27), 1 CPM expression threshold, flux threshold of 10⁻⁷ and treatment of missing evidence. The open-exchange optimum matters here because it sets the biomass requirement. Reserve “flux-capable” for the separate blocked-reaction check.

The archived lung reaction scores contradict “zero activity scores … in every sample” and “both unexpressed in lung.” All six reactions scored below 1 CPM in every sample, but many scores were positive.

| Reaction | Samples with a positive score, out of 604 | Maximum score in CPM |
|---|---:|---:|
| MAR01768 and MAR01769, each | 329 | 0.804 |
| MAR01770 and MAR01771, each | 565 | 0.632 |
| MAR06914 | 53 | 0.387 |
| MAR06916 | 329 | 0.099 |

Use “below the expression threshold in every lung sample.” Attribute subunit requirements to the model's gene rules. The reopening analysis identifies steps sufficient to restore the four tasks. It does not establish tissue exclusivity. MAR06914 entered the lung union in one sample. Only MAR06916 had to be added to that union. Both were outside the extended model's union.

These counts come from `runs/v8-lung-preserved/artifacts/` under `compute-reaction-expression`, `export-cell-specific` and `validate-cell-specific`, and the corresponding endothelial exports. Both final validation reports record four failed tasks (241–244) and two invalid ones (180 and 239). Distinguish the 604 successful sample optimizations from the final task results.

### 3. Correct the module size and Figure 5C legend

**Lines 576–584, 595–601 and 867–870.** The pre-reduction model rises from 16,299 to 16,518 metabolites, an increase of **219**, also listed in `runs/v8-rigs/endothelial/pathway-report.json`. The two reduced models differ by 202 metabolites. The 307 added reactions and 12 final compartments check out.

The [plot script](../scripts/plot_draft_v6.py) calls every reaction without a lumped flag “Element-balanced.” Matching the [module configuration](../../files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json) to `runs/v8-rigs/compare-cell-endothelial/endothelial.json` gives a different picture.

| Configuration group | Mass balanced | Imbalanced | Boundary excluded | Formula not evaluable |
|---|---:|---:|---:|---:|
| 205 without a lumped flag | 144 | 0 | 60 | 1 |
| 102 flagged as lumped | 7 | 89 | 0 | 6 |

Use “Non-lumped” and “Lumped” if retaining the current bars. The unevaluable non-lumped entry is `T_Core_GPC1_r_g`. The 307 include 60 demand reactions. Explain this beside the 307/307 result, which measures individual feasibility under the saved bounds. The two reductions removed exactly the same 305 reference reaction IDs. This is worth stating in the caption.

### 4. Separate the historical comparison from the intervention tests

**Lines 90–93, 186–205, 225–234, 290–311 and 348–354.** “Uncurated THG (ablation)” is an earlier build with 4,381 copies, 55 putative transfers and a cytosolic gate. The updated build has 4,314 copies, different transport and enzyme additions, and broader energy screening. The membrane comparison is **85/549 versus 45/546**. Report it descriptively. The [copy intervention](draft-v5-results/energy-all-compartments/copy-ablation.json) directly supports the five positive nucleotide tests disappearing when one membrane copy was restricted or removed. It does not isolate the cause of the 40-copy difference. See the [earlier comparison](draft-v5-results/transport-arms/README.md) and [current counts](supplementary-data-s12.csv).

Keep the direction sensitivity experiments in distinct sentences.

| Background | Original optimum | Reopening any one of the four phosphatases |
|---|---:|---:|
| [Earlier curated build, v7 model](draft-v7-results/directions/README.md) | 107.09 | 124.94 |
| Full v8 reference, `runs/v8-rigs/analyses/biomass-reopen.json` | 168.27 | 187.35 |

The [database removal experiment](draft-v8-results/quality/biomass-check.json) gives 107.09 after disabling 2,123 reactions in v8. The two CARNS1 reactions run backwards in one optimum alongside other routes. That observation does not quantify their individual contribution to the increase. Both reactions come from **one enzyme** and both received a default cytosolic placement. The [experimental paper](https://pubmed.ncbi.nlm.nih.gov/20097752/) reports synthesis of both peptides. Distinguish missing direction metadata from missing biochemical evidence.

> Under the default exchange bounds, one biomass-maximizing solution used two reactions catalyzed by CARNS1 in reverse to generate ATP from imported peptides.

### 5. Correct the benchmark and define the tests

**Table 1 and lines 721–751, 873–879.** The [archived uncurated results](draft-v4-results/tasks/README.md) show 56 Essential passes and one unresolved GLPK result at the stated 10⁻⁷ cutoff. The 57/57 count uses a 10⁻⁶ workflow check. Full has 254 passes, two invalid and one unresolved (task 105). VerifyModel has 21 GLPK passes and one unresolved Gurobi result among 21. Give the solver and threshold per suite. The [unpatched task 21 recheck](../ws0/unpatched-recheck/task_results_human211-unpatched.json) has a 5.52 × 10⁻⁷ bound violation. Describe the patch as a benchmark choice and qualify the claim of feasibility. Explain that this task is expected to be infeasible.

State the 66 exclusions in the curated conservation test (64 pseudo-subsystem and two biomass-related entries). Distinguish the leak test and the raw MEMOTE result. The [historical S2 audit](../ws3/README.md) explains why Table 1 counts 14,058 declared metabolites and 3,394 genes while the paper reports 13,840 and 3,392. Footnote this discrepancy.

**Lines 30–37, 211–246, 637–642.** Count positive carrier–compartment tests consistently. Five nucleotide positives share a mechanism. The ER acetyl-CoA result identifies the pool tested, while the [flux solution](draft-v5-results/energy-all-compartments/README.md) includes mitochondrial reactions. The 99 tests in the extended model include no testable glycocalyx pool. The [boundary-normalization code](../../src/thg_protocol/analysis/leakage.py) uses MEMOTE's helper, which also changes a zero-bounded internal reaction such as MAR20193 to [0, 1] during the assay. Distinguish this temporary test from the closure check on exported models.

## Placement and transport accounting

- **Lines 172–174 and 317–324.** The v8 export has 26,725 raw gene-location rows labeled UniProt and an empty reaction-location metadata record. Describe the input actually used separately from supported sources. The [configuration](../ws1/v8-reference-rigs.json) distinguishes UniProt 2026_02 for expansion from 2026_04 for the enzyme catalogue. The intermediate direction, enzyme and transport stages have JSON models and reports. Limit the paired JSON/SBML claim to the exports that have both.
- **Lines 370–402.** In the [enzyme placement report](draft-v8-results/human-database/dry-run-enzymes-report.json), 34 rejected records represent **28 placements for 25 distinct Rhea IDs**. Of 69 newly annotated reactions, 28 are MAR reactions and 41 are THG copies. A Rhea ID can be added in one compartment and already present in another. Move the definition of a record before the first counts. Distinguish the 351 default-location records from 36 flagged additions.
- **Lines 415–426.** Attribute the 2 Na⁺ per Mg²⁺ equation to the [catalogue](../../configs/rhea-transports-v4.json), which allows both directions. Studies report both [sodium exchange](https://pubmed.ncbi.nlm.nih.gov/22031603/) and [sodium-independent extrusion](https://pubmed.ncbi.nlm.nih.gov/30417250/). The 272 additions represent 217 Rhea IDs. The 254 present, 45 generic, 18 undefined and three ambiguous counts are distinct IDs within outcomes. For an additive breakdown of 1,653 records use 450, 1,067, 79, 26 and 31, respectively.
- **Lines 476–504 and 812–836.** The [coverage screen](draft-v8-results/gapfill/README.md) evaluated 6,263 targets among 6,328 initially blocked reactions. Temporary exchanges alone enabled 2,593. A single candidate with temporary exchanges covered 520 additional targets. The other 3,150 were uncovered by that screen. Only the final no-sink comparison establishes 90 recoveries. Define the MILP variables and remaining budget (966 after 34 proposed connectors), identify the 290 candidates in the optimization and use a reversible arrow. The plan status was partial after the energy check. The optimization itself reached zero gap.
- **Lines 753–757 and 763–764.** Add the [thermodynamic exclusion criteria](draft-v5-results/directions/deltag.py). One reaction was unmapped and 12 had uncertainty above 1,000 kJ/mol, including seven flagged as unbalanced after mapping. Label GO:0005576 “extracellular region” and explain “Secreted” as the source label.

## Visual review

The SVGs in the browser and the five PDFs agree visually. I saw no clipped figure labels, overlapping panels or missing glyphs. The consistent color scheme and direct numerical labels make the comparisons easy to check. The main changes concern the meanings of labels and the order in which the reader encounters the evidence.

| Figure | What works | Recommended change |
|---|---|---|
| [1. Workflow](../figures/draft-v6-fig1-workflow.pdf) | The centered sequence and counts are readable. The four addition counts sum to 6,766. | Mark the input “Patched Human-GEM 2.1.1.” The bottom arrow suggests that expression alone turns 19,514 reactions into 19,516. Show the module input and label the two outputs “Lung, 19,209” and “Lung + endothelial module, 19,516.” Number stages 1–6 so validation reads as a check. |
| [2. Energy](../figures/draft-v6-fig2-energy.pdf) | The plus signs make all six positive tests visible even without color. Panel B gives denominators. | Gray in A means “No complete assay,” since a partner may be missing. State that only the 11 testable carriers appear. Identify the earlier build in A and B. Use “Patched” in B. In C define “Restricted” as keeping the written direction and “Reoriented” as reversing it first. Both end one-way. |
| [3. Placement](../figures/draft-v6-fig3-placement.pdf) | The highlighted ER path and the aligned fractions in B work well. I confirmed the CES1 terms and the ER copy of MAR06636. | Label A as one enzyme's contribution to a multi-enzyme reaction. Add a small upward reading cue and identify MAR06636 in the caption. Replace “Inner mitochondria” in Figures 2–3 and S12 with “Mitochondrial inner membrane” for the configured GO:0005743 target. Use “% capable” above the last column. |
| [4. Flux](../figures/draft-v6-fig4-flux.pdf) | The three aligned rows in C make the trade-off easy to see. The cytosolic scope is correctly stated. | C places the percentages on the pale blocked segment. Put them outside the bars beside 1,013, 1,067 and 1,927, with a common denominator of 4,314. Mark the +54 and +860 increments. Label A's counts as catalogue entries and B's as model additions. |
| [5. Specialization](../figures/draft-v6-fig5-specialization.pdf) | The shared histogram scale and the separate preservation and feasibility labels are useful. | Use “Lung” and “Lung + endothelial module” throughout. Core and union are set sizes outside the sample distributions. Move them beside the medians to avoid implying percentile cutoffs. Label the union-to-export increments +1 and +2. Correct B and C as above. |

**Table 1** measured 1,408 pixels in an 860-pixel browser column. Scrolling hides the central energy and task results on first view. Keep the main table to model, size, blocked fraction, cycling pools, biomass objective and mapped tasks. Move the detailed chemistry and software scores to a companion table. Use meaningful compartment names or a key for a, r, g, m and x. Define the biomass objective and units or state that these are model objective values. **Table 2** interrupts the transport result with a comparison to unpublished scripts. Move it to Methods or the supplement.

**Production.** The 180 mm figures fit the journal's maximum width. Figure 3 is 219 mm high, close to the height limit. The current generator uses Liberation Sans and 13-point panel letters. Prepare TIFF or EPS submission copies with the journal's specified fonts and 8–12 point text, and retain the editable originals. Check the smallest labels again at final size. See [PLOS figure instructions](https://journals.plos.org/ploscompbiol/s/figures).

## Wording and flow

**Suggested title**

*Testing energy generation and transport limits in compartment-resolved models of human metabolism with THG*

“Energy-consistent” in the proposed titles promises more than the tested pools establish. The title above also makes the central biological question visible before the protocol name.

**Abstract and Author Summary, lines 23–71.** At approximately 281 and 178 words, both fit [PLOS Computational Biology guidance](https://journals.plos.org/ploscompbiol/s/submission-guidelines). Keep the Author Summary's opening question about whether ingredients reach the enzyme. Name the starting model in its second paragraph and clarify that only the unrestricted transport experiment brought the problem back. In the abstract, identify the patched input, describe a positive ER pool assay, and give the missing baseline. A possible replacement for the transport paragraph follows.

> Protein localization supported 4,314 reaction copies. After adding experimentally supported enzyme and transport reactions, 1,013 copies (23.5%) could carry steady-state flux. Adding 57 selected putative transports raised this count to 1,067 (24.7%). Allowing all 3,461 candidates raised it to 1,927 (44.7%) but also enabled the model to regenerate cytosolic acetyl-CoA with all exchanges closed.

**Introduction, lines 75–152.** The opening questions are effective. Paragraphs 95–116 then introduce the evidence resources twice. Merge them around the ER-lumen example, condense the history of reconstructions, and move the algorithm inventory to Methods. Qualify “causes” at line 114 as “can propagate.” End by specifying which comparisons use the same starting network. Avoid the ambiguous “its Human1 input” by naming THG-2023 again.

**Results, lines 158–607.** Keep Figure 1 first. Move Table 1 to the benchmarking subsection so readers learn what the assays mean before comparing scores. Introduce the Human Database briefly before discussing its biomass effect. Compress the two catalogue sections to the number added, the fraction capable of flux and one example apiece. Put rejection categories in S5–S6. Move Figure 4 closer to its first callout or introduce panels A–B and C separately. A useful transition after Figure 3 would be “The low fraction of flux-capable copies raised a second question. How many could carry flux if the model allowed more transport between compartments?”

**Discussion and Methods, lines 610–879.** Keep the explanation of why the all-candidate set bounds recovery and the caveat about combining samples. Replace the first sentence's universal claim about location evidence with “The protocol records the evidence or assumption behind each placement.” State that the selected transfers improved the fraction by about 1.3 percentage points using unrounded counts. Move the repeated italicized 2023 comparisons into one short paragraph. Replace the claim of guaranteed byte-identical replay with the specific versions and outputs actually compared. In S11 flag Recon3D's zero dead ends as sensitive to its demand and sink reactions, as the [comparison notes](comparison-results/README.md) explain.

## References and submission files

The numbered DOIs matched the intended works in the bibliographic checks. The following items need attention.

- **34.** The [GTEx atlas](https://pubmed.ncbi.nlm.nih.gov/32913098/) analyzes v8. Keep it as background and cite the exact v10 count file, release, checksum and sample-selection rule separately.
- **35.** Foguet C, Xu Y, Ritchie SC, Lambert SA, Persyn E, Nath AP, et al. [Genetically personalised organ-specific metabolic models in health and disease](https://www.nature.com/articles/s41467-022-35017-7). *Nat Commun*. 2022, 13, 7356.
- **36.** The [seven authors and order](https://pubmed.ncbi.nlm.nih.gov/36719923/) match. Remove the check note and apply the same author truncation convention used elsewhere.
- **37.** Use “Palsson S” for the sixth author per the [published byline](https://pubmed.ncbi.nlm.nih.gov/29717213/). The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5931560/) supports the iEC2812 comparison. Move the two sentences at lines 603–606 to the Discussion.
- **Submission files.** Only S11 and S12 are linked as supplementary files. Assemble S1–S10, including the actual assay exclusions, task flags and denominators. Add the thesis details or remove the unsupported attribution. Complete the title page, availability statement, repository and deposit identifiers. Update the [publication checklist](../remaining-work.md), which still describes seven figures and draft 6.

## Results I would retain

The archived data support the reference size (19,514 reactions, 16,299 metabolites, 3,208 genes), 25 direction changes, 99 optimal energy tests with zero positives in each final model, and 255/255 mapped reference tasks under both solvers. [S12](supplementary-data-s12.csv) reconciles with the three matched transport runs. The 90 recoveries split into 54 copies, 35 native reactions and one Rhea addition. The 604-sample ranges, medians, core and union counts agree with the [figure data](draft-v8-results/figure-data.json). Both reduced models passed 251/255 mapped tasks. All 307 module reactions were retained and absent from the final blocked list. These results remain informative with the narrower interpretations above.

