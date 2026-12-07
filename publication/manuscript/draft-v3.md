# From enzyme location to transport in human metabolic models: a standalone THG reconstruction workflow

Draft v3, 7 December 2026. Every number is from the v5 reference
(`thg-reference.json`, SHA-256 `ed14dbba…`) and its downstream runs unless a
sentence says otherwise. Sources are linked after each paragraph.

## Abstract

Experimental protein locations are often finer than, broader than, or
different from the compartments a genome-scale metabolic model represents.
The standalone THG workflow uses the Gene Ontology graph to translate protein
locations into a modeller's chosen compartments. It places a copy of each
supported reaction there and then decides how metabolites cross the new
membranes. Starting from Human-GEM 2.1.1, the v5 reference grows from 9 to 11
compartments and from 12,748 to 17,196 reactions. It adds 4,380
compartment-specific copies, 14 human Rhea transports with experimental
evidence and 54 putative transfers. Before expansion, 60 reactions receive a
physiological direction from UniProt evidence or two chemical rules. The
reference keeps the input's chemistry and passes conservation and leak
checks. It has no energy-generating cycle in any of 90 assayed carrier pools
across all 11 compartments. It passes all 21 VerifyModel and 57 Essential
tasks and 254 of 257 Full tasks. One task carries a numerical flag and two
name a metabolite the model lacks. Its MEMOTE score, 0.648, matches the
input's 0.649. Placement is not flux capability: 1,073 of
the 4,380 copies can carry flux. Placing the Rhea transports first connects
none of the blocked copies. Applied to 604 GTEx lung samples, expression-guided
reduction keeps 16,962 reactions and passes 251 of 255 mapped tasks. The four
failures trace to two liver-specific bile acid reductases. An endothelial
variant adds a 307-reaction glycocalyx module, and all 307 reactions carry flux.

## Introduction

A general human metabolic model needs a finite set of compartments, but
experimental localization does not respect that set. A protein can be
annotated to a Golgi cisterna membrane when the model has one Golgi pool, to
the endomembrane system, which spans several organelles, or to several
structures at once. The reconstruction question is whether an observation
supports placing an enzyme-catalysed reaction in one of the model's metabolite
pools.

Placing a reaction raises a second problem. An enzyme can be present in an
organelle whose model has no route for its substrate to enter or its product
to leave. A transfer between pools can restore flux, but its equation is also
a biological claim about the membrane, the cargo, any coupled ions and the
direction.

The original THG protocol combined reference curation, compartment expansion
and integration of a separately reconstructed Human Database. Here we present
the standalone workflow around the two reconstruction decisions, placement
and transport. We evaluate their consequences on a matched input and show how
the reference is specialised for a tissue, using bulk lung transcriptomics and
an endothelial pathway module. [Original THG protocol](https://doi.org/10.3390/bioengineering10050576) ·
[Historical workflow and model](../ws3/README.md)

## Results

### A reference model and a tissue-specific model from one workflow

![Two columns flowing top to bottom. The left column builds the THG reference from Human-GEM 2.1.1 through β1 curation, direction curation, β2 placement, Rhea transports, PTR gap filling and validation. The right column starts from the same reference, optionally adds a pathway module, and derives a tissue-specific model through expression mapping, GIMME, consensus and validation.](../figures/draft-v3-workflow.svg)

**Figure 1. The two products of the workflow.** Panel A builds a reference
that can serve many tissues. Panel B starts from the same versioned reference,
optionally adds a curated pathway module, and integrates sample-level
expression through gene rules. Pills mark the evidence each stage uses.
[Reference replay](../ws1/draft-v5-reference.md) ·
[Build configuration](../ws1/draft-v5-reference-rigs.json)

The reference workflow has six stages (Figure 1A). β1 curation fixes
identifiers and balance on Human-GEM 2.1.1. A new direction stage then
assigns physiological directions before any reaction is copied. β2 places
reaction copies in the configured compartments. Human Rhea transports are
added next, and a putative-transfer gap fill connects what remains. Every
stage writes its inputs, outputs and checksums, so a curator can rerun any
step after an input changes. The tissue workflow (Figure 1B) maps expression
onto gene rules, solves GIMME once per sample and keeps the union of active
reactions. It then reruns the task suite on the reduced model. An optional
pathway stage can add a curated module first. The Human Database merge from
the original protocol is still available but was not used here (Methods).

### Directions are curated before reactions are copied

A reaction written as reversible in the parent model stays reversible in
every compartment it is copied to. The direction stage therefore runs on the
β1 export, before expansion. It applied 60 changes. UniProt physiological
directions, linked through Rhea, set 35 reactions, and 20 of those were
written against their physiological direction and were reoriented. Two
chemical rules set the rest: O₂-consuming oxygenations (12) and phosphate or
pyrophosphate hydrolyses (13) become irreversible in the hydrolytic or
oxidative direction. Biomass and the 57 Essential tasks pass before and after,
so no change had to be reverted. Ten UniProt candidates were skipped because
the model equation could not be oriented against its Rhea reaction.
[Direction stage report](../ws1/draft-v5-reference.md#direction-curation-new-stage-curate-directions)

The phosphate rule changes the biomass optimum under default bounds. It falls
from 124.94 in the v4 reference (124.87 in the Human-GEM input) to 107.09.
Reopening any one of four phosphatases restores the higher value: MAR02124,
MAR02125, MAR02186 or MAR04390. In the higher optimum the extracellular
alkaline phosphatase MAR02186 runs backwards at 414.6 flux units. It takes up
dihydroneopterin, attaches three phosphates and secretes the triphosphate.
That phosphorylates without ATP and disposes of phosphate and protons. The
input model's optimum depends on the same reversible reactions. We report
107.09 as the optimum without this route.
[Biomass analysis](draft-v5-results/quality/README.md#biomass-optimum)

### A reaction can belong in the model even when its annotated location has no compartment of its own

![Three GO paths for B4GALT1 annotations ending at the modelled Golgi, an unmodelled cytoskeleton, or the extracellular compartment through an exact-term alias; horizontal bars of placed copies per compartment with the flux-capable part in teal; and bars comparing placed and flux-capable copies, transfers and Rhea transports, with blocked reactions and dead-end metabolites against the input.](../figures/draft-v3-compartments.svg)

**Figure 2. One enzyme, three placement decisions, and what placement
achieves.** (A) Three UniProt location records for *B4GALT1* (P15291), traced
up the GO graph. (B) Copies placed per compartment in the v5 reference. The
teal part carries flux. (C) Placed reactions against those able to carry flux,
and blocked reactions and dead-end metabolites against the Human-GEM input.
[Frozen location evidence](../ws1/frozen/sources/beta2-location-evidence.json) ·
[Frozen GO graph and targets](../ws1/frozen/sources/compartment-registry.json)

The frozen UniProt record for B4GALT1 includes "Golgi apparatus, Golgi stack
membrane". The model has one Golgi compartment, `g`. The GO term for the
annotated membrane is part of a Golgi cisterna. That is a Golgi apparatus
subcompartment, which is part of the Golgi apparatus. The
β-1,4-galactosyltransferase reaction MAR00081 already exists in `g`, so THG
retains it without creating a separate cisternal pool (Figure 2A, left). A
filopodium record for the same enzyme reaches the cytoskeleton through
actin-based cell projection and actin cytoskeleton. The cytoskeleton has no
pool in this configuration, so that record places nothing (centre). A
"Secreted" record maps to the extracellular compartment because its exact GO
term is aliased to `e`, while that term's children are not. THG proposes an
extracellular copy of MAR00081 (right). Each placement keeps the GO path that
justified it. A curator can review it, and new evidence would show when to
split a pool. [Resolution rules](../../docs/workflows/beta2.md)

Across the reference, β2 placed 4,380 copies in 11 compartments (Figure 2B).
The most went to the ER (752), mitochondria (591) and cell membrane (546). Two
compartments are new relative to Human-GEM: the cell membrane `a` and
vesicles `v`. The expansion energy gate assays all 11 compartments in v5 and
rejected no copy. In v4, which assayed the cytosol only, it rejected 14. Two of
those are no longer proposed. The other 12 close no cycle once directions
are curated. [β2 copies](../ws1/draft-v5-reference.md#β2-compartment-copies)

### A location assignment and a flux-capable reaction answer different questions

A placed copy carries flux only if its substrates can reach it and its
products can leave. In the v5 reference, 1,073 of the 4,380 copies (24.5%)
can carry flux under the saved exchange bounds (Figure 2C). The share varies
widely by compartment: 167 of 309 in peroxisomes and 289 of 752 in the ER,
but 39 of 546 at the cell membrane and 12 of 386 in vesicles. Blocked
reactions rise from 1,257 in the Human-GEM input to 4,448, and dead-end
metabolites from 623 to 3,890. We keep the blocked copies in the reference
and report flux capability by class. A blocked copy still records a located
enzyme activity. Its dead ends show where biochemical evidence or
connectivity is missing.
[Version comparison](draft-v5-results/quality/README.md) ·
[Per-compartment counts](draft-v5-results/transport-arms/README.md)

The cell membrane shows why placement and flux are separate questions. The
`a` compartment has no native water, phosphate, proton, ATP or ADP pools. In
the v4 reference, 85 of its copies carried flux, but only through phosphatase
copies that could run backwards. The phosphate rule closes that route, and
β2 no longer creates three duplicate phosphatase copies that it now
recognises as equivalent. Of the 43 cell-membrane copies that lose flux in
v5, only 3 have a curated parent. The rest lost their supply of water,
phosphate or energy carriers. Gap filling cannot recover them: on the v4 β2
export, adding every one of 4,225 candidate transfers left 2,282 copies
blocked, and that model charged all 11 energy carriers from nothing.
[Cell-membrane analysis](../ws1/draft-v5-reference.md#why-the-cell-membrane-lost-46-flux-capable-copies) ·
[PTR ceiling, v4](draft-v4-results/ptr-ceiling/README.md)

### Transport chemistry constrains which links between compartments are plausible

![A cell membrane drawn twice: a single-solute putative transfer moving Mg²⁺ either way, and the SLC41A1 antiporter exporting Mg²⁺ against two entering Na⁺; a stacked bar of 100 Rhea reaction–compartment pairs split into 49 already present, 36 lacking a pool, 1 ambiguous and 14 placed; and bars showing identical blocked-reaction and flux-capable copy counts with and without the Rhea placements.](../figures/draft-v3-transport.svg)

**Figure 3. Human Rhea transports placed before gap filling.** (A) A putative
transfer and the catalogued antiporter for the same cation. (B) Outcomes for
the catalogue, counted as Rhea reactions per compartment pair. (C) Blocked
reactions and flux-capable copies on the same β2 export, with and without the
placements. [Catalogue](../../configs/rhea-transports-v2.json) ·
[Placement report](../ws1/draft-v5-reference/rhea-placement.json) ·
[With/without comparison](draft-v5-results/rhea-first/README.md)

A putative transport reaction (PTR) moves one metabolite between two pools,
in either direction. A real transporter often does more. SLC41A1 (RHEA:66616)
exports Mg²⁺ from the cell only in exchange for two entering Na⁺ (Figure 3A).
At any nonzero flux the two equations have different consequences for sodium
on both sides of the membrane, and the antiporter cannot run backwards. v5
places such transports before the PTR gap fill. A catalogue record qualifies
only if it meets all of these:
- a reviewed human protein with experimentally supported activity for that
  Rhea reaction;
- an experimental location on one of seven modelled membranes;
- a physiological direction from UniProt;
- every participant, including coupled ions, maps to exactly one model pool;
- the equation is balanced;
- it closes no energy cycle in any compartment.

The catalogue holds 127 such records, which describe 100 Rhea reactions per
compartment pair (Figure 3B). Of these, 49 were already in the model, and 36
name a chemical with no pool on one side. That includes cystinosin's lysosomal
cystine, the transporter used as the example in draft v2. One was ambiguous
because its chemical maps to two pools in the same compartment, and 14 were
placed. Four of the placements created new genes. None was unbalanced and
none closed an energy cycle. Thirteen of the 14 carry flux. The exception is
lysosomal chloride import, `THG_RHEA_29823_lc`.
[Placement table](../ws1/draft-v5-reference.md#rhea-transports-new-stage-add-rhea-transports)

The placements change the evidence behind the network more than its
connectivity. On the same β2 export, adding them left blocked reactions at
4,456 and flux-capable copies at 1,075. One native reaction, MAR09586, was
unblocked (Figure 3C). The PTR gap fill that follows selected 54 transfers
against v4's 55, and all 54 carry flux. Its energy gate rejected the same
transfer as in v4, an N-acetyl-L-alanine transport between cytosol and
mitochondria. In v5 that transfer is found to charge acetyl-CoA in four
compartments. Rhea-first therefore gives 14 transports with experimental
evidence and 4 new genes, and connects nothing that was blocked. Whether a
broader catalogue would connect more remains open. The missing pools suggest
it would first need new metabolite pools, in the lysosome above all.
[Transport arms](draft-v5-results/transport-arms/README.md)

### The reference keeps its input's chemistry and functions

Table 1 compares the v5 reference with the Human-GEM input and the 2023 THG
model, under one validation profile. The reference keeps the input's 21
mass-imbalanced and 156 charge-imbalanced reactions and adds none. Every
metabolite is stoichiometrically conserved, and nothing leaks with the
boundaries closed. The energy assay solved all 90 carrier pools it could form
across the 11 compartments and found no cycle. Pools are formed from 16
requested MetaNetX carriers; each compartment lacks some of them. The 2023
model, assayed the same way, charges 10 of 11 cytosolic carriers from
nothing, has 7,331 unconserved metabolites and a biomass optimum of 187.35.
That optimum is 50% above the input it was built from.
[Table 1](table1-v3.csv) · [Version comparison](draft-v5-results/quality/README.md) ·
[Energy assay](../ws1/draft-v5-reference.md#energy)

The reference passes all 21 VerifyModel tasks with both Gurobi and GLPK and
all 57 Essential tasks. It passes 254 of 257 Full tasks. Tasks 180 and 239
name 10,13,16-docosatriynoic acid, which no model metabolite matches. Task 179
is flagged as numerically unresolved, because its bound residual of
2.2 × 10⁻⁷ is above the 10⁻⁷ acceptance limit. The validation flags 158
unusual-proton and 22 fractional-coefficient reactions. All are inherited:
61 and 20 are Human-GEM's own, and the rest are copies with their parent's
stoichiometry. [Tasks](draft-v5-results/tasks/README.md) ·
[Proton and coefficient origins](draft-v5-results/protons/README.md)

MEMOTE 0.17.0 was run with the same settings on the reference and the input.
It scores the reference 0.6478 and the input 0.6490. The total combines one
consistency section with four annotation sections, and it does not separate
the two models. The test outcomes are more informative. The v4 reference
matched the input on every test. v5 fails three more, and all three come from
the new Rhea stage's annotations. The 14 transports store their Rhea
identifiers with a `RHEA:` prefix that MEMOTE's pattern rejects. The 4 genes
the stage adds carry no annotation, not even the UniProt accession they were
selected by. The fix is small and waits for the next rebuild. MEMOTE's blocked
fraction, 0.259, equals the validation's 4,448 of 17,196 reactions. Its
duplicate-metabolite and duplicate-reaction fractions stay at the input's
level, 0.002 and 0.001. MEMOTE fails stoichiometric consistency for both
models (6,487 unconserved metabolites in the input and 7,457 in v5). Unlike
the curated check, it keeps Human-GEM's pseudo-reactions other than biomass.
[MEMOTE comparison](draft-v5-results/memote/README.md)

### Bulk lung transcriptomics guides tissue-level reaction selection

![A histogram of reactions retained in each of 604 lung sample solutions against the consensus and reference counts; bars of the 234 removed reactions by subsystem, led by transport and bile acid biosynthesis; and a grid of 255 mapped tasks with 251 passing and 4 bile acid tasks failing.](../figures/draft-v3-lung.svg)

**Figure 4. A lung-informed model built from the v5 reference.** (A)
Reactions retained per sample solution, against the reactions active in every
sample, the consensus and the reference. (B) The 234 removed reactions by
subsystem, with each copy assigned its parent's subsystem. (C) Full tasks of
the lung-informed model.
[Run summary](draft-v5-results/lung-preserved/lung-result.json) ·
[Lung results](draft-v5-results/lung-preserved/README.md)

GIMME succeeded for all 604 GTEx lung samples. Each solution had to reach the
biomass requirement under the reference medium and bounds. Individual
solutions retained 15,262 to 16,137 reactions (median 15,750), and 14,386
were active in every sample (Figure 4A). GIMME retention covers reactions
supported by expression, reactions with unknown or no gene rule, and
reactions needed to carry flux. Consensus keeps the union of sample
activities. That is 16,961 reactions, plus cytochrome c oxidase (MAR06914),
which was preserved because of its inherited gene rule (see below), for
16,962 of the reference's 17,196. The 234 removed reactions are 204 inherited
from Human-GEM and 30 THG copies (Figure 4B). No gap-fill transfer or Rhea
transport was removed. Transport reactions (140) and bile acid biosynthesis
(15) lead.

The lung-informed model passes 251 of the 255 mapped Full tasks (Figure 4C).
The four failures are the de novo synthesis of glycocholate,
glycochenodeoxycholate, taurocholate and taurochenodeoxycholate. Each passes
on the reference and fails with the removed reactions closed. Reopening them
one at a time shows that each task needs exactly two:
- the 5β-reduction of a 3-oxo-Δ4 sterol by AKR1D1 (MAR01768 or MAR01769);
- the following 3α-reduction by AKR1C4 (MAR01770 or MAR01771).

Both enzymes are liver-specific, and lung expression does not support their
reactions. These failures are therefore expected for lung, not a defect of
the model. The release gate counts any failed task, so the run's validation
status is "failed".
[Task trace](draft-v5-results/lung-preserved/README.md#the-four-failing-tasks-v4-problem-5)

Two respiratory reactions, cytochrome c oxidase (MAR06914) and ATP synthase
(MAR06916), are preserved along with the 1,652 exchange and demand reactions.
Their preservation comes from draft v2. Without it, 102 of the tasks lost in
a first lung run depended on one of the two. The Human-GEM rule for
cytochrome c oxidase joins COX7B and the testis-enriched paralog COX7B2 with
AND. With AND scored as the minimum, the absent paralog scores the whole
complex zero. In v5, MAR06914 is active in no sample solution and is kept only
by preservation. ATP synthase is active in 48 samples; why it is removed
without preservation was not traced.
[Draft v2 diagnosis](draft-v2-results/lung/task-failure-diagnosis.json)

### A curated pathway module extends the reference for one cell type

An endothelial variant adds a curated glycocalyx and cytoskeleton module
before GIMME. The module brings 307 reactions, 220 metabolites and one new
compartment, the glycocalyx `gl`. All 307 reactions carry flux, and all were
kept through GIMME. Reduction removes the same 234 reactions as in the lung
model, and the task results match. The pathway stage refuses any imbalanced
reaction unless the configuration marks it as lumped. Lumped reactions
assemble or turn over macromolecules on placeholder polymer formulas, such
as a heparan sulfate chain of 100 units, and cannot balance element by
element. The model has 89 mass-imbalanced and 92 charge-imbalanced module
reactions, and all are among the 102 lumped. Stoichiometric consistency
passes. The v4 module failed it, with protons unconserved in all 11
compartments, until its cytoskeleton terms were moved to the cytosol and
proton terms corrected.
[Endothelial results](draft-v5-results/endothelial/README.md) ·
[Module corrections](../../files/pathways/endothelial/MATCHING.md)

## Methods

**Input and benchmark.** The input was Human-GEM 2.1.1 with both bounds of
MAR20193 fixed to zero. Without that patch, VerifyModel task 21 is feasible.
Stages ran in order: β1 curation, direction curation, β2 expansion, Rhea
placement and PTR-only gap filling. The optional Human Database merge was
disabled. The full build ran unattended on a 64-core server from a frozen
configuration in about 2.5 hours. A first attempt was stopped after review
found the oxygenation rule restricting the O₂ exchange; boundary reactions are
now never restricted. [Benchmark settings](../benchmark_settings.json) ·
[Reference replay](../ws1/draft-v5-reference.md)

**Direction curation.** Rules: an O₂-consuming oxygenation or a phosphate or
pyrophosphate hydrolysis becomes irreversible in that direction. Reactions
moving H⁺ or Na⁺ across a membrane are left alone. A UniProt physiological
direction, linked through Rhea in a frozen evidence file, is applied only when
every protein of the gene rule gives the same single direction. Biomass and
the Essential tasks gate every change, and a change that breaks a check is
found by bisection and reverted.

**GO placement.** Start at the supplied GO term or an exact name or synonym
match. Traverse `is_a` and `part_of` links upward to configured compartments.
Drop an enclosing compartment when a more specific reached target lies within
it. Keep distinct supported targets. Alternative enzymes contribute the union
of their locations. A complex needs a shared location for its required
subunits. Expansion keeps the parent reaction and checks for equivalent
reactions and imbalanced chemistry before copying.
[β2 methods](../../docs/workflows/beta2.md)

**Transport.** Rhea records come from Rhea 141 and reviewed human UniProt
entries. Each needs ECO:0000269 evidence for both the catalytic activity and
the membrane location, and a physiological direction. The PTR gap fill
generates candidate transfers, evaluates blocked-reaction coverage with
temporary sources and sinks, and selects transfers by mixed-integer
optimisation. It then verifies each selection in the real model with the sinks
removed. Flux capability uses the validation's blocked-reaction call at a
zero cutoff of 10⁻⁴ under the saved exchange bounds.
[Transport method](../../docs/workflows/gapfill-sink-milp.md)

**Energy assay.** For each compartment, each of 16 MetaNetX energy carriers
whose pools exist there is tested. The test asks for the carrier's
dissipation with all boundaries closed and the partner pools taken from the
same compartment. Any positive optimum above the 10⁻⁷ tolerance is a cycle.
The β2 and gap-fill gates use the same assay to reject additions.

**Tissue models.** GTEx v10 lung counts are converted to counts per million,
with a 1 CPM threshold. AND is scored as the minimum, OR as the maximum, and
unknown evidence is not penalised. GIMME is solved per sample and the
consensus is the union of sample activities.
[Configuration](draft-v5-results/lung-config.json)

**Solvers.** Model-scale LPs use Gurobi through optlang, pinned to two
threads with 10⁻⁷ tolerances. GLPK repeats the task suites. Every optimal
solve must have primal residuals at most 10⁻⁷, otherwise it is reported as
unresolved.

## Discussion

Model granularity is a biological choice. A curator can represent Golgi
metabolism with one pool and keep the finer cisternal annotation for later
review. The stored GO path explains why each placement was made and what new
evidence would justify splitting the pool.

Placement and flux capability are different claims. One in four placed
copies can carry flux. The gap between them is largest in compartments
without their own water, phosphate and energy-carrier pools. We keep the
blocked copies and report them by class rather than drop them. Dropping them
would make the model look better connected and would discard located enzyme
evidence. Gap filling cannot close the gap without free energy, and v4
already reached that limit. What would close it is evidence: transporters
and metabolite pools for the new compartments.

Curating directions before expansion matters because copies inherit them.
Two simple chemical rules and UniProt directions removed the reversible
phosphatase routes behind both the v4 cell-membrane flux and the higher
biomass optimum shared with Human-GEM. The lower optimum, 107.09, is the
honest one under the reference's own rules.

Rhea makes a proposed membrane crossing chemically explicit. In this
comparison the gain is evidence rather than connectivity: 14 transports with
experimental support, coupled ions and directions, and 4 new genes. Most
catalogue transports already exist in Human-GEM, and most of the rest need
pools the model lacks.

The lung model shows how a reference is specialised. Its failures are
interpretable because each traces to specific removed reactions and genes.
Gene rules are an input to the method: isoform pairs joined by AND can remove
an essential complex in any tissue that lacks one paralog. A rule scan for
such pairs belongs before any expression-based reduction.

## Limitations

The energy assay tests the carriers that have pools in each compartment, 90
of 176 possible carrier-compartment pairs. Copies remain blocked in large
numbers, so the reference is not a fully connected network outside the
native compartments. The new Rhea transports and genes lack the annotations
MEMOTE expects, so v5 fails three annotation tests that the input passes. Bulk
lung mixes cell types, so no retained reaction can be attributed to a single
cell type. The endothelial module's 102 lumped reactions are bookkeeping on
placeholder formulas, not balanced chemistry. The reasons ATP synthase is
removed without preservation, and task 179's numerical flag, are unresolved.

## Supplementary data

- **S1. Reference replay.** Gates, stage counts, copies per compartment,
  energy assay per compartment and checksums.
  [draft-v5-reference.md](../ws1/draft-v5-reference.md)
- **S2. Downstream results.** Quality, MEMOTE, tasks, transport arms, Rhea-first,
  lung, endothelial and proton origins.
  [draft-v5-results](draft-v5-results/README.md)
- **S3. Earlier versions.** [Draft v4 results](draft-v4-results/README.md) ·
  [Draft v2](draft-v2.md) · [Review of draft v2](draft-v2-review.md)
