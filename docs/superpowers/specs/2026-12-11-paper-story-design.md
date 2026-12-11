# THG paper: story and structure as an update paper

*Design, 2026-12-11. Replaces the framing of draft v5 ("we present a deterministic,
standalone THG workflow", improvements measured only against Human-GEM 2.1.1).
Status: for the user's approval.*

## Intent

The THG protocol was published in 2023 (Marin de Mas et al., *Bioengineering*
10:576). This paper is **one paper reporting an update of that protocol**. It
should not read as a new method or as "another version". Several improvements
are interesting in their own right, so each gets its own Results section, and
each section explains the problem it solves. The 2023 work is presented as the
starting point, and its published model as something the update fixes and is
compared with. It is not a foil.

The user picked this approach (approach A below) on 2026-12-10: one paper, an
update built around three questions, compared with the published models. The
user will decide about the Human Database merge later.

## The story in one paragraph

THG (2023) expanded a human reference model into compartment-specific isoenzyme
reactions and merged it with a separately built Human Database. Updating it to
Human-GEM 2.1.1 meant answering three questions that every compartment
expansion has to answer:

1. **Where does an enzyme go?** Answered by the GO-graph compartment search.
2. **Which way can its reaction run in each compartment?** Answered by the
   direction rules and the all-compartment energy check.
3. **Can the placed reaction carry flux, that is, are the compartments
   connected?** Answered by placing Rhea transports first, then the redesigned
   gap filling.

Answering them exposed problems that matter beyond THG:

- Human-GEM 2.1.1 has an energy cycle in the ER that cytosol-only checks miss.
- Its biomass optimum relies on phosphatases running backwards.
- Copying reactions into new compartments creates new cycles.
- Placing an enzyme does not make it work.

The updated reference fixes the published THG model's defects and keeps
everything Human-GEM can do. A per-sample reduction method then builds lung and
endothelial models from the pinned reference.

## Goals

- Credit the 2023 protocol and state what changed at each step and why.
- Give six improvements a section each, all of equal standing:
  - GO-graph compartment search;
  - all-compartment energy check, with the two direction rules and the
    biomass finding;
  - Rhea transports;
  - redesigned gap filling;
  - per-sample tissue reduction with module extension (R6);
  - reproducibility.
- Compare with published models:
  - **THG-2023**: what the update changes;
  - **Human-GEM 2.1.1**: what the update adds to its input;
  - **Recon3D and the Human1 release behind THG-2023**: where the analyses
    apply, so the findings are tested beyond one model.
- State the findings about Human-GEM plainly in the abstract, so readers who
  never use THG see them.

## Non-goals

- Exact reproduction of the 2023 model. The base model, the scope and the code
  all differ, and the paper says so.
- Surveying models of other species (Mouse-GEM and others). The human
  state-of-the-art models are in scope (see New analyses).
- New tissue biology. The lung and endothelial models show reuse; they are not
  a biological finding.

## Anti-goals (a failure even if the text is correct)

- Reads as a new workflow that ignores or downplays the 2023 paper.
- Treats the 2023 model as a bad example rather than as the previous version
  and its fixes.
- Buries the Human-GEM findings in the middle of an update narrative.
- Overclaims. The banned phrases from the draft v4 review still apply:
  - MEMOTE is "equal to" Human-GEM, never "higher than".
  - 24–25% of copies carry flux, and the paper says so.

## Approaches considered

- **A. An update paper built around three questions (chosen).** Title and
  Introduction present an updated THG. Results follow the three questions, and
  the 2023 context appears only where it explains a change (user,
  2026-12-11). Most of the draft v5 content and figures carry over.
- **B. Two papers (rejected; the user wants one paper).** A THG update, plus a
  short paper on the Human-GEM findings with a survey of other models.
- **C. Lead with one finding and use the update only as the vehicle
  (rejected).** It would push the GO search and Rhea into Methods, against the
  user's wish to feature them.

## Structure

### Title

It names THG and the update, plus the main gain. Candidates for the user to
choose from or edit:

1. *THG 2: an updated Human GEM protocol for evidence-traced, energy-consistent
   compartmentalization of human metabolic models*
2. *Updating the Human GEM protocol: compartment-resolved human metabolism
   without hidden energy-generating cycles*
3. *An updated THG protocol traces enzyme locations and transports to evidence
   and keeps every compartment free of energy-generating cycles*

### Abstract (≤300 words) and Author Summary (150–200)

The abstract runs in this order:

1. THG 2023 and why it needed updating: new base model, defects in the
   published model, poorly connected compartments.
2. The update, organised by the three questions.
3. One sentence per improvement. The two Human-GEM findings are stated
   explicitly.
4. The comparison with THG-2023, Human-GEM 2.1.1 and the other comparison
   models.
5. The limit: placement is not flux capability.
6. Per-sample lung models and the endothelial glycocalyx module.
7. Availability.

The Author Summary does not overclaim the energy cycles. One cycle is in
Human-GEM; five appear only when reactions are copied without the rules.

### Introduction

1. **THG 2023.** What it set out to do: β1 curation of the reference, β2
   isoenzyme expansion, and the Human Database merge. What it produced.
2. **Why update.** Human-GEM 2.1.1 as the new base. New evidence resources
   (GO graph, Rhea 141, MetaNetX 4.4). An audit of the published model under
   one validation profile, written as "what the update had to fix":
   - 10 of 11 cytosolic carriers charge from nothing;
   - 7,331 unconserved metabolites;
   - 9 leaks;
   - biomass optimum 187.35;
   - poorly connected compartments (number from new analysis N1).
3. **Related work.** Keep the draft v5 paragraphs on compartment assignment,
   gap filling, and energy-cycle and loop detection.
4. **This paper.** The update, the three questions, and the comparison
   models.
   Scope sentence: the reference-model branch. The Human Database merge is
   either included or stated as not part of this update (see Open decisions).

### Results

**R1. The updated workflow (overview)**

- Fig 1 shows the new workflow only: stages, gates, checksums, and the
  downstream branch (per-sample tissue models, module extension). No
  side-by-side with 2023 (user, 2026-12-11).
- Table 1: the updated reference against the state-of-the-art human models
  (Human-GEM 2.1.1, the Human1 release THG-2023 was built on, Recon3D) and
  THG-2023, plus the uncurated ablation, lung and endothelial.
- The 2023 context lives in the Introduction and, where it is the reason for a
  change, in one sentence in the relevant section (for example the dropped
  multi-compartment genes in R2). Methods give each step's 2023 counterpart in
  one line. *(Writer's call, for the user to check.)*

**R2. Where: GO-graph compartment search traces every placement to evidence**

- The 2023 lookups had three problems:
  - no organism filter;
  - capped at 500 results;
  - genes found in more than one compartment were dropped.
- The update searches the GO graph along `is_a` and `part_of`, keeps the path,
  and keeps multi-compartment genes. Example: CES1.
- Copies placed per compartment, with new compartments `a` and `v`.
- Independent check: agreement with the Human Protein Atlas. It exists for
  Build B (`publication/ws2/hpa/`); rerun it on the release build if it holds
  up (N3).

**R3. Which direction: energy cycles in every compartment and biomass without
ATP-free phosphorylation**

- Draft v5's energy section, restructured:
  - the published THG-2023 model fails even the cytosol check;
  - the all-compartment check finds Human-GEM's ER cycle and the five cycles
    created by expansion;
  - the two rules remove them;
  - the backwards phosphatases inflate the biomass optimum (124.87 → 107.09);
  - curation and gating are not interchangeable.
- Add the all-compartment check of every comparison model (N4): does the
  ER cycle or any other non-cytosolic cycle also occur in Recon3D, Human1 or
  THG-2023?

**R4. Connecting compartments: Rhea transports first, then redesigned gap
filling**

- **R4a. Rhea.** Experimental transports with ion coupling, placed before any
  putative transport:
  - the stoichiometric presence rule, with the first v7 build as its reason;
  - 272 added, 63 annotated, 87 new genes;
  - flux status, with the reason for each blocked transport;
  - created pools as an inventory of missing organelle metabolites.
- **R4b. Gap filling.** The 2023 paper had no gap filling. The problem came
  later: the November 2025 legacy builds on Human-GEM 1.19 left compartments
  and components disconnected (`models/Read.txt`), and the unpublished legacy
  scripts were written to connect them. The table of those scripts against
  now:
  - one MILP per hand-picked component → one exact MILP for the whole model;
  - sink-only credit excluded;
  - recheck without sinks;
  - energy gate.
- **R4b evidence:**
  - connectivity in THG-2023 against the update (N1);
  - legacy (2025) selection rules against current ones on the same input, comparing
    what was claimed with what was delivered (N2);
  - 55 transports kept, none creating a cycle, and one rejected for charging
    acetyl-CoA.
- **R4c. Placement is not capability.** The ceiling of all candidate
  transports still leaves most copies blocked and creates a cycle. What limits
  flux is missing pools, not missing transports.

**R5. Nothing Human-GEM does is lost, and THG-2023's defects are gone**

- Chemistry, conservation, leaks, tasks and MEMOTE, against Human-GEM 2.1.1
  and THG-2023, with Recon3D and Human1 where the check applies.
- Proton and fractional-coefficient origins.

**R6. Tissue and cell-type models: per-sample reduction and module extension**

Promoted from "reuse" to its own improvement (user, 2026-12-11). Two parts:

- **Per-sample reduction with a union consensus.** GIMME is solved for each of
  the 604 GTEx lung samples separately. A reaction is removed only if it is
  inactive in every sample model, so a reaction needed by any sample is kept.
  Samples that fail are reported and left out of the denominator.
  - Results: 15,473–16,369 active reactions per sample, 14,575 in every
    sample, 243 removed, 251/255 tasks, failures traced to AKR1D1 and AKR1C4.
  - AND-paralog defects in Human-GEM rules (COX7B2, ATP synthase) found by the
    per-sample scores.
- **Module extension before reduction.** A curated endothelial glycocalyx and
  cytoskeleton module (307 reactions, a new compartment `gl`) is added to the
  pinned reference, then reduced with the same per-sample method. All 307
  reactions carry flux and are kept.
- **Prior work and novelty** (checked 2026-12-11).
  - The per-sample method is not in the 2023 paper. A MATLAB version of it is
    in a group thesis (user, 2026-12-11): cite the thesis, and present the
    new code's version as the update. What the new version adds:
    - union consensus;
    - failed samples reported and left out of the denominator;
    - preserved reactions;
    - pinned reference and checksums.
  - Do not call per-sample reduction itself new. Whether union consensus is
    new to the field waits on L1.
  - The glycocalyx module is in neither the paper nor the thesis. A quick
    search found no GEM with a glycocalyx compartment (the closest is the
    endothelial model iEC2812), which makes it the main novelty of R6.
- **Endothelial data: decided (user, 2026-12-11).** Reduce with the 604 bulk
  lung samples and state the limitation plainly in R6 and the Discussion.
  Wording: no endothelial bulk cohort of comparable size with per-sample
  counts is available. Do not write that endothelial data does not exist:
  single-cell lung atlases and cultured endothelial RNA-seq exist, but they
  do not match this per-sample bulk design.

### Discussion

1. **What the update means for users of THG-2023.** Which defects are fixed,
   and how to move to the new reference.
2. **Lessons for anyone expanding compartments.** The four reusable pieces:
   - the direction rules;
   - the all-compartment check;
   - the presence rule;
   - the AND-paralog screen.
   Add the gap-filling verification without sinks.
3. **Limitations**, folded in:
   - scope (Human Database);
   - blocked copies and created pools;
   - no loopless or thermodynamics-based flux analysis;
   - bulk lung data for the endothelial model (no matched endothelial cohort).
4. **What is next.** Human Database merge (if deferred), filling missing
   pools, models of other species.

### Methods

Draft v5 Methods, with these changes:

- Each method gets one line on its 2023 counterpart.
- Add the β2 rule from `b1d3b2b`: no copy may reopen a closed or one-way
  reaction.
- Add the methods for N0–N4.

### Figures (PLOS: no limit)

| New | Content | From |
|---|---|---|
| Fig 1 | Updated workflow only, with the per-sample tissue branch | v5 Fig 1, updated |
| Fig 2 | GO-graph search (CES1), copies and flux per compartment, HPA check | v5 Fig 3A–B + N3 |
| Fig 3 | All-compartment energy check, the two rules, biomass | v5 Fig 2 + N4 |
| Fig 4 | Rhea transports | v5 Fig 4 |
| Fig 5 | Gap filling: 2023 vs update connectivity, old vs new selection, ceiling | new (N1, N2) + v5 Fig 3C |
| Fig 6 | Per-sample lung reduction, union consensus, endothelial module | v5 Fig 5, reworked to show the method |

## New analyses

All final numbers come from the release build (running on rigs, `~/release`).

| ID | What | Where, cost |
|---|---|---|
Comparison set for N1, N3 and N4 (user, 2026-12-11: include state-of-the-art
models, not only THG-2023): **updated reference, Human-GEM 2.1.1, the Human1
release THG-2023 was built on, Recon3D, THG-2023.** Mouse-GEM and other species
stay out. Recon3D uses BiGG identifiers, so its carrier pools must be mapped to
MetaNetX first (BiGG → MetaNetX cross-references); check feasibility before
running.

| ID | What | Where, cost |
|---|---|---|
| N0 | Feasibility: download and pin each comparison model (SHA-256), load it, and count the carrier pools the energy check can match per compartment | local, about an hour |
| N1 | **Network connectivity** (graph, not flux; user, 2026-12-11) in each comparison model and the 2025 legacy builds: connected components of the metabolite–reaction graph (currency metabolites excluded), which compartments are linked by at least one transport, isolated subnetworks per compartment, dead ends. Flux capability is reported separately, because flux can come from loops or exchanges | local, hours |
| N2 | Gap-filling selection with the legacy 2025 rules (per component, sink credit counted, no recheck) vs current rules on the release gapfill source: claimed vs verified unblocked, energy cycles | feasibility check first (toggles in `src/thg_protocol/gapfill/ptr.py` or the legacy scripts); time-boxed, rigs |
| N3 | HPA agreement of gene-to-compartment assignments in each comparison model | local, minutes (`measure_hpa_agreement.py`) |
| N4 | All-compartment energy check on each comparison model | local or rigs, hours |
| L1 | Literature check: per-sample context-specific models and their consensus rules (frequency threshold, union); GEMs with a glycocalyx compartment; get the citation of the group thesis with the MATLAB per-sample method | desk, half a day |

## Constraints

- Every number comes from the release build, except named comparison models.
- Release build differs from v7 by 65 β2 copies (`b1d3b2b`). Task 19 is a full
  renumbering.
- Banned phrases and the "equal to" rule for MEMOTE stay.
- Decisions not reopened:
  - 25 rule-based directions;
  - biomass reported as 107.09;
  - blocked copies kept and reported;
  - PLOS Computational Biology as first target.
- Nothing is pushed, deposited or made public without asking.

## Open decisions (the user's)

1. **Human Database: decided 2026-12-11 (user).** Include a new Human
   Database built from reviewed human UniProt enzymes and their Rhea
   reactions, not KEGG and not the 2023 database.
   - **Goal:** add human reactions that Human-GEM lacks.
   - **Licence:** not a blocker. The user accepts working around any
     redistribution limit; UniProt, Rhea and MetaNetX are CC BY 4.0 anyway.
   - **Scale** (UniProt query, 2026-12-11): 4,872 reviewed human proteins
     with catalytic activity, linked to 6,252 Rhea reactions. 4,736 of those
     have experimental evidence, and about 4,755 carry no Rhea annotation in
     Human-GEM 2.1.1. That is an upper bound: generic and protein-residue
     reactions are skipped, and many reactions will match existing ones by
     stoichiometry. A dry run gives the real number.
   - It gets its own design doc and implementation, and needs a new build
     after the release build, so final numbers come from that build. The
     paper gains a Results section ("more human reactions") between R2 and
     R3.
2. **Title.** Pick from the three candidates or edit one.
3. **Thesis citation (R6).** Title, author and year of the thesis with
   the MATLAB per-sample method.
4. **Connectivity "before" (R4b): answered.** It refers to the 2025 legacy
   builds and to graph connectivity, not flux (see N1).

## Left to the writer

- Wording, the order within sections, and which details go to the supplement.
- Figure styling: follow `plot_draft_v5.py` and the dataviz skill.

## Human Database stage (approved 2026-12-11)

The user approved this design in conversation on 2026-12-11.

- **Sources.** The catalogue is built from three frozen inputs:
  - reviewed human UniProt entries with catalytic activity (query
    `organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*`);
  - Rhea 141, the same release as the transport catalogue;
  - the ChEBI pH 7.3 mapping and MetaNetX 4.4 identities, formulas and
    charges.
- **Evidence.** A reaction qualifies only if its catalytic activity carries
  experimental evidence (`ECO:0000269`). This is the same rule as the Rhea
  transports. Records with other evidence are counted and reported, not
  added.
- **Excluded records.** All of these are skipped and counted:
  - transport reactions (the Rhea transport stage handles them);
  - generic chemicals (ChEBI classes, R groups, protein residues and other
    polymers);
  - non-numeric stoichiometry;
  - unbalanced equations.
- **Placement.** Reuse the Rhea transport stage machinery: catalogue
  freezing, ChEBI and MetaNetX matching, curated ChEBI additions, created
  pools tagged and left blocked, and new genes annotated.
  - **Presence rule.** A candidate whose stoichiometry matches an existing
    reaction in that compartment is present. The existing reaction gains the
    Rhea ID, and its bounds are untouched.
- **Compartment.** The protein's UniProt subcellular location goes through
  the GO-graph resolver used by β2. If no location maps, the reaction goes
  to the cytosol and is flagged. Each mapped compartment gets one reaction.
- **Direction.** A reaction is one-way only where UniProt gives an
  experimentally supported physiological direction. Otherwise it is
  reversible, the two chemical direction rules (O₂ oxygenation,
  phosphate/PPi hydrolysis) are applied, and the all-compartment energy gate
  adjudicates. The `no-reopened-closures` gate covers the new reactions.
- **Genes.** UniProt accession → Ensembl gene, with OR between proteins.
  Complexes are not represented (stated limitation).
- **Pipeline position.** After `export-beta2`, before `add-rhea-transports`,
  as stage `add-human-database`. The existing `human-database-*` stages stay
  disabled.
- **Reporting.** The report lists, per record:
  - its outcome;
  - the reaction counts added, present and annotated;
  - created pools;
  - new genes;
  - flux status by class (as for Rhea).
