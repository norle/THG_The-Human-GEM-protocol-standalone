# Review of draft v9

Line numbers refer to `draft-v9.md` as reviewed on 2026-12-23. No builds were
rerun and the references were not checked.

**Later the same day:** the placement rule, the `i` mapping and the per-layout
transporter membranes (points 1 to 3) were built and screened on the branch
`compartment-placement`. See
[the results](../ws1/placement/results.md) and
[next steps](../ws1/placement/design-and-next-steps.md). They are not in v8 or in
the draft, so the points below still apply to the text. The revised gap filling
and the endothelial gene IDs are still open.

**Draft v9 isn't ready to submit.** The numbers are sound, but it leaves out everything your 16–21 December follow-up analyses found, and some of its explanations contradict them. I read the full draft and all five figures and checked them against the saved results, the code and the v8 reference model. I didn't rerun any builds or check the references, and I changed no files.

## Must fix

**1. The added membrane compartments are isolated, and the draft doesn't say so** (l. 427–435, 774–790)
- In the v8 model, only 4 of 842 cell-membrane reactions connect to another compartment, and only 12 of 489 for vesicles.
- Lines 432–433 blame missing exchange routes "in Human-GEM 2.1.1". Human-GEM has neither compartment. The cause is THG's own placement step, which gives each one private metabolite pools.
- The 491 inner-mitochondria copies come from mapping `i` to GO:0005743. Your analysis calls this a regression from the 2023 code, and 93% of the copies duplicate matrix chemistry.
- The Discussion proposes classifying blocked copies as future work, but you have already diagnosed much of this.

**2. "Flux-capable" includes reactions that only run in loops** (abstract, l. 427, Fig. 3B, Fig. 4C)
- None of the 50 flux-capable inner-mitochondria copies carries loopless flux.
- All 45 cell-membrane copies stay "capable" with the membrane's four links closed, so they are internal loops too.
- That is at least 95 of the 1,067 copies. Without them the share is 22.5%, not 24.7%, and vesicles haven't been tested.

**3. Configurability is now the main claim, but it is barely tested** (l. 28–33, 177–183, 401–405, 715–720)
- Only one compartment layout is shown. The one specialized compartment, the glycocalyx, was added by the module after Stage 6, not at configuration.
- Stage 5 uses a fixed membrane table (`rhea_catalogue.py:51`), so a declared lipid droplet would get no experimental transporters.
- The Stage 4 catalogue also has to be rebuilt with a separate script for each new layout.
- Either run a second configuration or soften the claim.

**4. The energy-cycle claims go beyond the evidence**
- The Author Summary (l. 74–77) reads as if the 25 corrections removed THG-2023's 51 cycles. The input model had only one.
- Lines 322–325 and 740–744 say curation stopped errors spreading to new compartments. The evidence was the uncurated build (6 of 90 pools cycling) and the `MAR02125` test, and v9 cut both. Restore them, at least in the supplement.
- "Preserving every supported protein location" (l. 743) conflicts with the 34 records rejected by the energy gate.

**5. The endothelial module's gene IDs are unreliable** (l. 637–648, Table 1)
- 26 of its 60 IDs point to unrelated genes, 5 can't be verified and 1 is a placeholder.
- They account for 27 of the 43 genes the module adds to the 3,234 total.
- The draft calls the module "curated" and never mentions this. Correct the IDs or disclose the problem.

## Should fix

- **Blocked reactions:** the THG example is 32% blocked, against 10% for its input. This appears only as a raw count in Table 1, so discuss it in the text.
- **Table 1:** fill in blocked counts for Human1 (1,186) and Recon3D (0, with a footnote about its sinks). The caption's reason for the Recon3D dash is wrong for that column.
- **Gap filling (l. 553):** "zero optimality gap" suggests 57 transfers is the best possible result. Your revised formulation recovers 151 reactions with 57 transfers, against 90 now.
- **HPA agreement (l. 619–623):** any-overlap scores rise as genes get more locations, and the gene sets differ. Add exact match (17.3% vs 16.3%) and mean Jaccard (0.413 vs 0.365).
- **GIMME threshold (l. 653):** the 20% biomass floor comes from the 168.27 optimum that you call misleading. Without the Human Database it would be about 21.4, not 33.65. State this or test it.
- **Components (l. 535–538):** the groups of 372 and 948 overlap, since only 1,064 components remain. Say so.
- **Abstract (l. 50–52):** "leaving 2,387 copies blocked" reads as if the acetyl-CoA cycle caused the blocking.

## What holds up

- The reaction totals, record breakdowns, energy-pool counts and transport comparison all add up and match the saved results.
- The v7 review's corrections on Human Database flux classes, "selected" reactions and lumped reactions are in.
- The figures are clear. The abstract (299 words) and Author Summary (177) are within the limits.

## Recommendation

Decide on the rebuild before editing further. I would rebuild with the membrane placement rule, the `i` mapping fix and the revised gap filling, after one test of the combined placement rule. Your notes put the full pipeline at about 13 hours of compute. It would change most headline numbers, so polishing v9 first would be largely wasted. If you keep v8, points 1, 2 and 5 need an explicit limitations section.
