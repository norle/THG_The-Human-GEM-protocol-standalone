# [Title TBD]

> **Research Article, draft 7 for *PLOS Computational Biology*, revised 15 December 2026**
> [Reference checksums and analysis records](evidence-audit.md) · [Five main figures](../figures/README.md)
>
> **Still open before submission:**
> 1. Select or edit a final title from the candidates below.
> 2. Supply author, title, and year for `[REF thesis]`, and verify author lists flagged `[check author list]` in References.
> 3. Finalize public repository / Zenodo deposit DOIs in Data and Code Availability.
>
> **Title candidates (for the user to choose or edit):**
> 1. *THG 2: an automated protocol for evidence-traced, energy-consistent
>    compartmentalization of human genome-scale metabolic models*
> 2. *An updated THG protocol for evidence-traced compartmentalization,
>    all-compartment energy gating, and tissue specialization of human metabolic models*
> 3. *Evidence-traced compartmentalization and all-compartment energy consistency
>    in an updated Human GEM (THG) protocol*

---

## Abstract

Genome-scale models of human metabolism assign reactions to subcellular
compartments using evidence about where enzymes occur. Copying reactions into
new compartments can also propagate errors in reaction direction or leave
reactions without access to their substrates. We updated the Human GEM (THG)
protocol to test how expanding a human metabolic model affects energy
conservation and the capacity of reactions to carry steady-state flux.

We applied the protocol to Human-GEM 2.1.1 and tested energy carriers in every
compartment. We identified an acetyl-CoA cycle in the endoplasmic reticulum
of the input model and five nucleotide cycles that arose when reversible
reactions were copied into the cell membrane compartment. Two chemical rules
applied before expansion corrected 25 reaction directions. We detected no
cycles in the 99 carrier–compartment pools of the updated reference. Under
open exchange conditions, however, two reversible ligases still increased
the predicted biomass optimum by producing ATP from imported peptides.

Protein localization evidence supported 4,314 reaction copies. Experimental
records from UniProt and Rhea contributed 2,123 enzyme reactions and 272
transport reactions. After adding 57 selected putative transports, 24.7% of
the copies could carry flux. Allowing all 3,461 candidate transports raised
this fraction to 44.7% but introduced a cytosolic acetyl-CoA cycle. More than
half of the copies remained blocked even with every candidate available.

The updated reference passed all 255 metabolic tasks that could be mapped to
the model. A lung model derived from 604 bulk transcriptomes passed 251 of
these tasks. In a separate application using the same samples, all 307
reactions in a preserved endothelial module could carry flux after reduction.
These results show why models built from protein localization data need
separate assessments of reaction direction, transport and flux capability.

## Author Summary

A human cell carries out thousands of chemical reactions in different places.
Finding an enzyme in two parts of the cell suggests that the same reaction
could take place in both locations. But can the ingredients reach the
enzyme, and can the cell use the products?

We explored these questions with a computer model of human metabolism. We
found that the model could generate energy even when we stopped all exchange
with its surroundings. Some reactions could run backwards in the model, and
copying them into new locations created more ways to generate energy. We
corrected their directions and checked for these errors throughout the cell.

We then asked how many reactions could operate if molecules could move more
freely between parts of the cell. Even when we allowed every transport route
on our list, more than half of the copied reactions remained blocked. The
model also regained the ability to generate energy without an external
supply. These results help us pinpoint where better evidence about how
cells move and use molecules could improve the model’s predictions.

## Introduction

The Human GEM (THG) protocol [1] was introduced in 2023 to automate the construction of
compartment-resolved genome-scale metabolic models (GEMs) of human metabolism. Its
architecture combined three components: standardization of a consensus human reference
model (β1), expansion of that reference into compartment-specific isoenzyme reactions from
protein-localization evidence (β2), and integration of a separately curated Human Database
of enzymatic reactions absent from the reference. Applied to the Human1 release available
at the time, the original protocol generated a 20,677-reaction model (THG-2023).

Our audit of THG-2023 raised two questions about the expanded network. Could
it generate energy without taking up nutrients, and could newly placed reactions
exchange metabolites with the rest of the cell? With all boundaries closed,
THG-2023 could charge 10 of 11 energy carriers tested in the cytosol. We also
found 7,331 stoichiometrically unconserved metabolites and nine metabolite
leaks. After excluding boundary reactions and common metabolites shared by
many pathways, we counted 529 connected components in THG-2023 and 220 in
Human-GEM 2.1.1 [2]. The models differ in both their starting reconstructions
and their curation histories. To isolate the effects of individual choices,
we therefore compared alternative reaction directions and transport selections
within the reconstruction workflow.

Several resources now allow us to trace these decisions to their underlying
evidence. The Gene Ontology (GO) [3] relates fine-grained protein locations
to broader cellular structures. UniProt [4] links human proteins to activities
and their experimental support, while Rhea [5] supplies reaction equations.
ChEBI [6] and MetaNetX [7] help identify the same chemical species across
databases. Recording which evidence supports each addition also makes it
possible to trace a reaction in a tissue model back to its origin in the
reference reconstruction.

Community human metabolic reconstructions have progressed from Recon 1 [8], Recon 2 [9],
and HMR 2.0 [10] to Recon3D [11] and Human-GEM [2], each covering 8–9 canonical compartments
following established reconstruction guidelines [12]. In these consensus models,
subcellular localization has largely been curated manually or assembled through one-off
mappings from UniProt [4], the Human Protein Atlas (HPA) [13], GO annotations (GOA) [14],
Reactome [15], or integrated resources such as COMPARTMENTS [16]. Protein localization
databases, however, annotate proteins to structures finer than a GEM (for example, the
endoplasmic reticulum (ER) lumen when a model uses a single ER compartment), to structures not
represented in the model (such as lipid droplets), or to multiple membranes simultaneously.
Projecting those annotations systematically onto additional compartments without
provenance tracking and thermodynamic safeguards causes copied reactions to inherit
unverified parent reversibility and land in compartments lacking native substrate or
cofactor pools.

Thermodynamic consistency presents a coupled challenge. Even a mass- and charge-balanced
network free of stoichiometric inconsistencies [17] can harbor energy-generating cycles
(EGCs) that synthesize ATP or other energy carriers from nothing when all boundary
reactions are closed [18]. Simulation-time constraints such as loopless flux balance
analysis (FBA) [19], CycleFreeFlux [20], and thermodynamics-based flux analysis (TFA) [21]
suppress infeasible flux distributions during optimization, whereas reconstruction-time
suites such as MEMOTE [22] assay EGCs only in the cytosol. Consequently, cycles confined
to organelles—or newly formed inside added compartments—escape detection, and individual
reversible reactions running against a strongly negative Gibbs energy can inflate
open-boundary objectives without forming closed cycles.

Reconnecting fragmented compartments through gap filling poses analogous biochemical
risks. Optimization-based methods such as GapFill [23] and fastGapFill [24] draw from
universal reaction pools to unblock reactions identified by flux-consistency algorithms
such as FASTCC [25]. Topology-based approaches such as Meneco [26] use answer-set
programming. Automated pipelines such as CarveMe [27] and gapseq [28] combine reaction
scoring with medium-dependent gap filling. Although putative single-solute transport
reactions (PTRs) connect compartments algebraically, every transmembrane reaction makes a
biochemical claim about ion coupling, directionality, and energetic cost. Curated
resources such as TCDB [29] and Rhea [5] document experimentally characterized symporters
and antiporters, yet integrating them cleanly requires reconciling species across ChEBI
[6] and MetaNetX [7] without duplicating existing reactions or silently reopening
curated directional constraints.

Here we update the THG protocol and apply it to Human-GEM 2.1.1. We first
examine which energy cycles the model inherits and which arise during
compartment expansion. We then use experimentally supported enzyme and
transport reactions to extend the network and measure how much additional
flux capability can be recovered by allowing putative transport. Comparing
the same network with no added transfers, selected transfers and all candidate
transfers separates the effect of transport availability from that of enzyme
placement. We benchmark the resulting reference against THG-2023, its Human1
input and Recon3D. Finally, we use the same set of lung transcriptomes to
derive a tissue model and to examine how adding a curated endothelial pathway
module affects the reactions retained after reduction.

---

## Results

### Overview of the updated THG protocol

The six stages of the updated THG protocol determine which reactions can run in
each compartment, in which direction, and how metabolites move between compartments.
Figure 1 shows how we built and validated the reference and then used it to
construct an endothelial model.

We first standardized identifiers, formulas and stoichiometry in patched Human-GEM
2.1.1 (Stage 1, **β1**) and set reaction directions using two chemical rules (Stage 2).
We then used protein localization evidence to copy balanced reactions into the
appropriate compartments (Stage 3, **β2**) and added experimentally supported enzyme
reactions from UniProt and Rhea (Stage 4, **Human Database**). Finally, we placed
experimentally characterized transporters across seven membranes (Stage 5) and
tested putative single-solute transport reactions (PTRs) for the remaining gaps
(Stage 6). Each stage produces paired JSON and SBML models with SHA-256 checksums
and a report of the checks performed. We tested for energy-generating cycles in
every compartment after each stage that added reactions and in the final export.

![Figure 1. Reference reconstruction from Human-GEM followed by endothelial specialization.](../figures/draft-v6-fig1-workflow.svg)

**Figure 1. THG reference reconstruction and downstream specialization.**
Rounded nodes represent models and rectangles represent operations. Counts alongside
the reconstruction steps show the reactions changed or added. The endothelial example
uses bulk lung expression data from GTEx (Figure 5).

Applied to patched Human-GEM 2.1.1, the pipeline produces a THG reference of 19,514
reactions, 16,299 metabolites, 3,208 genes, and 11 compartments (completed unattended in
2 h 57 min). Table 1 benchmarks this reference against THG-2023, patched Human-GEM 2.1.1,
the Human1 release behind THG-2023 (2022-06-21), Recon3D (where checks apply), an
uncurated-direction ablation of THG, and the derived lung and endothelial models.

**Table 1. Structural, chemical, thermodynamic, and functional benchmark across human GEMs and THG builds.**
Energy cycles are reported as cycling pools / total carrier–compartment pools assayed across
every compartment. Full metabolic tasks were evaluated under GLPK for reference models and
Gurobi for tissue/cell-type models; tasks 180 and 239 reference an unmapped metabolite
(10,13,16-docosatriynoic acid) and are invalid in both Human-GEM 2.1.1 and THG, so 255/257
corresponds to 255/255 mapped tasks (and 251/257 to 251/255 mapped tasks). "—" indicates a
check that was not run or does not apply (Recon3D uses a different biomass objective and
default medium).

| Model | Reactions | Metabolites | Genes | Compartments | Biomass optimum | Mass / charge imbalanced | Unconserved | Leaks | Blocked | Energy cycles | MEMOTE | VerifyModel | Essential | Full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| THG-2023 | 20,677 | 14,058 | 3,394 | 9 | 187.35 | 93 / 621 | 7,331 | 9 | 5,022 | 51/73 | — | — | — | — |
| Human1 2022-06-21 | 13,070 | 8,369 | 3,067 | 9 | 187.35 | — | — | — | — | 1/49 (r) | — | — | — | — |
| Patched Human-GEM 2.1.1 | 12,748 | 8,374 | 2,870 | 9 | 124.87 | 21 / 156 | 0 | 0 | 1,257 | 1/53 (r) | 0.6490 | 21/21 | 57/57 | 255/257 |
| Recon3D (BiGG) | 10,600 | 5,835 | 2,248 | 9 | — | — | — | — | — | 3/29 (g, m, x) | — | — | — | — |
| Uncurated THG (ablation) | 17,184 | 13,577 | 2,870 | 11 | 124.94 | 21 / 156 | 0 | 0 | 4,379 | 6/90 (5 a, 1 r) | 0.6479 | 21/21 | 57/57 | 254/257 |
| **THG reference (updated)** | 19,514 | 16,299 | 3,208 | 11 | 168.27 (107.09 without Human DB) | 21 / 156 | 0 | 0 | 6,238 | 0/99 | 0.6464 | 21/21 | 57/57 | 255/257 |
| Lung (THG) | 19,209 | 16,196 | 3,191 | 11 | 168.27 | 21 / 155 | 0 | 0 | 6,578 | 0/99 | — | — | — | 251/257 |
| Endothelial + lung (THG) | 19,516 | 16,398 | 3,234 | 12 | 168.27 | 110 / 245 | 0 | 0 | 6,571 | 0/99 | — | — | — | 251/257 |

---

### Correcting reaction directions before expansion eliminates six energy cycles

We tested whether a compartment could replenish an energy carrier while
a simulated reaction consumed it. Closing all uptake and secretion routes
prevented the model from drawing energy from external substrates. Sustained
turnover under these conditions indicated an internal energy source. We
counted each carrier separately in each compartment because a cycle can
replenish a local pool without affecting the corresponding cytosolic pool.

With all boundaries closed, THG-2023 could charge 10 of 11 cytosolic carriers
(Table 1). We extended the cytosolic assay [22] to every compartment to test
whether cycles could also occur within organelles. Of 16 MetaNetX energy
couples, 11 had the required pools in at least one compartment. This yielded
53 testable carrier–compartment pools in patched Human-GEM 2.1.1 and 99 in
the updated THG reference. We also tested a comparison model
in which the protocol copied reactions without first correcting their
directions. This model had 90 testable pools, including nucleotide pools
in the newly added cell membrane compartment.

In this comparison model, six pools outside the cytosol
sustained energy-generating cycles (Figure 2A). Dissipation fluxes ranged
from 0.5 to 1.0 normalized units, well above the detection threshold of
`10⁻⁷`. One cycle was already present in the input model. The other five
appeared during compartment expansion.

**An inherited acetyl-CoA cycle.** In the ER of
Human-GEM 2.1.1, two oxygen-consuming CYP17A1 lyases (`MAR01960` and
`MAR01987`) were both reversible and balanced for mass and charge.
A parsimonious flux solution showed an acetate-forming lyase running
backwards while its acetaldehyde-forming counterpart (`MAR07936` or
`MAR07938`) ran forwards. The net conversion of acetate to acetaldehyde
released 0.5 mol of oxygen per mole of acetate. The reverse
lyase reaction also regenerated NADPH. Mitochondrial oxidative phosphorylation
supplied ATP for
acetyl-CoA synthesis. Because the model lacks a transporter for ER acetate,
the cytosolic assay missed this cycle.

**Five cycles introduced by copying.** When we checked only the cytosol
during expansion, a reversible copy of dTTP nucleotidohydrolase (`MAR02125`)
entered the cell membrane compartment. Running backwards, it phosphorylated
dTDP using inorganic phosphate. Nucleoside-diphosphate kinase copies then
transferred the phosphoryl group. These two- or three-reaction loops charged
ATP, CTP, GTP, UTP and ITP (Supplementary Data S3).

The earlier Human1 release also carried the ER acetyl-CoA cycle (1 of 49
pools). In Recon3D we detected acetyl-CoA cycles in the Golgi, mitochondria
and peroxisome (3 of 29 annotated pools). THG-2023 had 51 cycling pools
among 73 tested (Figure 2B). In two unpublished 2025 reconstructions based
on Human-GEM 1.19, 56 of 98 pools cycled before gap filling and 66 of 98
afterwards (Supplementary Data S3).

**Direction corrections.** Before copying reactions, we made 12 oxygenation
reactions and 13 phosphate or pyrophosphate hydrolysis reactions one-way
(Figure 2C). Five oxygenations required reversing the written equation.
All changes preserved biomass feasibility and all 57 Essential tasks. For
the 12 reactions that eQuilibrator could evaluate by component contribution
[30, 31], the estimated transformed Gibbs energies at 1 mM ranged from
−512 to −32 kJ/mol in the curated direction. The two CYP17A1 lyases had
estimated values of −512.3 and −510.7 kJ/mol. These estimates independently
supported restricting both reactions to the oxygen-consuming direction.
Unmapped or undecomposable
chemical groups prevented estimates for the other 13 (Supplementary Data S2).

Restricting the two CYP17A1 lyases eliminated the inherited cycle. Restricting
`MAR02125` before copying prevented all five membrane cycles while retaining
the reaction at the supported location. In a separate test, rejecting the
membrane copy alone removed the five nucleotide cycles but left the ER cycle
intact. We detected no cycles in the curated reference built without the Human
Database (0 of 90 pools) or in the full reference (0 of 99).

![Figure 2. Six cycling pools in uncurated THG, comparison across models and 25 direction corrections.](../figures/draft-v6-fig2-energy.svg)

**Figure 2. Reaction direction and energy-generating cycles.**
**(A)** Plus signs mark the six pools that sustained a cycle with all boundaries
closed in THG without direction curation. **(B)** Each fraction counts cycling
pools among those tested in that model. Coverage depends on compartment content
and carrier annotations. **(C)** Restriction preserves the forward direction.
Reorientation reverses the written reaction before making it one-way.

**Biomass sensitivity under open exchange bounds.** The biomass optimum was
124.94 in uncurated THG and 107.09 in the curated reference without the
Human Database (Table 1). Restoring reversibility to any one of four
phosphatases (`MAR02124`, `MAR02125`, `MAR02186` or `MAR04390`) restored
124.94. Reopening any of the other 21 reactions individually left the optimum
unchanged. In a parsimonious FBA solution [32], extracellular alkaline
phosphatase (`MAR02186`) ran backwards at 414.6 flux units. The model
imported dihydroneopterin, attached three phosphates without consuming ATP
and secreted the triphosphate. Closing the boundaries eliminated this route.
The estimated Gibbs energy for hydrolysis by this phosphatase was −130.6 kJ/mol
at 1 mM. Estimates for the other three phosphatases ranged from −46.9 to
−31.8 kJ/mol in the hydrolytic direction (Supplementary Data S2).

Adding the Human Database raised the optimum to 168.27. Disabling its 2,123
reactions restored 107.09. In the full model, two CARNS1 ligases
(`RHEA:19297` and `RHEA:59568`) ran backwards at the flux bound, producing
ATP from ADP and phosphate using imported carnosine and homocarnosine.
UniProt supplied no experimentally supported direction for these reactions.
Neither consumes water, so the hydrolysis rule did not apply. A broader
rule for nucleotide-dependent ligases also reversed the physiological
direction of succinyl-CoA synthetase (`MAR04147`, `MAR04152`). We therefore
retained the original two rules and report both biomass optima.

---

### Protein locations support 4,314 reaction copies across 11 compartments

The original THG localization queries lacked an organism filter, returned at most
500 results and excluded genes with multiple locations. Stage 3 now maps each
UniProt [4], GOA [14] or Reactome [15] record through a frozen GO graph [3].
The protocol follows `is_a` and `part_of` relations, records the path and
retains every resolved compartment for each protein. For a reaction with
alternative enzymes, any one of them can support a location. For a complex,
the required subunits must share that location. We applied these rules
before evaluating whether the reaction already existed in the compartment.

Liver carboxylesterase 1 (*CES1*, UniProt P23141) has three location annotations
(Figure 3A). The exact term “cytoplasm” maps to the modeled cytosol, where the
retinyl-ester reaction `MAR06636` already exists. This mapping applies only to
the term itself, so organelles within the cytoplasm keep their own identities.
The ER lumen belongs to the ER, supporting a copy of this reaction there.
The lipid droplet belongs to a branch of the ontology with no matching model
compartment.

![Figure 3. GO branches for CES1 and flux capability of reaction copies across 11 compartments.](../figures/draft-v6-fig3-placement.svg)

**Figure 3. From protein localization to compartment-specific reactions.**
**(A)** Follow the selected Gene Ontology branches upward from the three CES1
annotations. The highlighted relation places the ER lumen within the ER. Only
the direct cytoplasm annotation maps to the cytosol. **(B)** Bars count added
copies in the updated reference. Percentages give the share within each
compartment that can carry steady-state flux under the reference exchange bounds.

Expansion added 4,314 reaction copies across 11 compartments, including
546 in the cell membrane and 386 in vesicles, two compartments absent from
the input model (Figure 3B and Supplementary Data S4). We excluded 65
reversible duplicates that would have bypassed existing direction constraints.

In the updated reference, 1,067 copies (24.7%) could carry steady-state flux.
The fraction ranged from 53.0% in peroxisomes (160 of 302) to 3.1% in
vesicles (12 of 386). The cell membrane compartment lacked native pools of
water, phosphate, protons, ATP and ADP. In uncurated THG, reversible
phosphatases (`MAR02125`, `MAR02186` and `MAR03776`) helped balance these
cofactors. Restricting the phosphatases reduced the number of flux-capable
membrane copies from 85 to 45 (8.2% of 546).

---

### Rebuilding the Human Database from reviewed UniProt enzymes and Rhea

The 2023 THG protocol merged a separately constructed KEGG-based Human Database into the
expanded reference. In Stage 4, the updated protocol rebuilds the Human Database from
scratch using two curated, openly licensed resources: reviewed human UniProt entries with
annotated catalytic activity (UniProt 2026_04) and their corresponding Rhea 141 [5]
reactions. UniProt links a human protein to an experimentally observed activity,
and Rhea supplies the chemical equation and identifies its participants. We required
direct experimental evidence for activity (`ECO:0000269` with a PubMed reference).
We mapped enzyme activities to individual compartments and evaluated transport
activities separately against evidence for membrane localization (Figure 4A).

From 4,872 reviewed human enzymes, 9,505 protein–reaction activities spanning 4,733
distinct Rhea reactions carry experimental evidence, while 4,086 additional activities
have non-experimental evidence only (Supplementary Data S6). Among the experimentally supported
activities, 1,921 are transmembrane transports (deferred to Stage 5), 2,437 involve
generic chemical classes or polymers (protein residues, R groups, glycan chains), and 35
are unbalanced or unapproved in Rhea. Mapping the remaining enzymes' UniProt subcellular
locations through the Stage 3 GO-graph resolver produces 7,949 placement records (one per
protein, Rhea reaction and compartment) covering 2,774 distinct Rhea reactions.
For 351 records (4.4%) without a mappable location we used the cytosol and
flagged the assignment.

A placement record links a protein to a reaction at one location. Several
proteins can support the same model reaction, and a single Rhea equation
can give rise to separate reactions in several compartments. We therefore
distinguished the number of records, the number of distinct Rhea identifiers
and the number of reactions added to the model.

We matched participants to model metabolites using ChEBI [6] and MetaNetX
4.4 [7]. If a species was missing from the target compartment, we created
a tagged metabolite pool and excluded it from putative transport searches.
When an equation already existed, we attached its Rhea identifier and
preserved the existing bounds. We used the same matching procedure for
membrane transport (Stage 5).

Across the 7,949 records, Stage 4 added 2,123 new reactions representing 1,254 distinct
Rhea reactions (2,920 records), contributing 259 new genes and 2,581 created metabolite
pools (Supplementary Data S6). Among the remaining records, 540 Rhea reactions
(1,448 records) were already stoichiometrically present (annotating 69 existing Human-GEM
reactions with Rhea identifiers), 541 (1,292 records) involved generic chemicals, 856
(2,130 records) matched multiple pools ambiguously, and 80 (125 records) failed mass or
charge balance on the model's species definitions. The two chemical direction rules made
285 reversible additions one-way with zero conflicts against experimental directions, and
the all-compartment energy gate rejected 28 Rhea reactions (34 records).

Of the 2,123 added Human Database reactions in the final reference, 344 (16.2%)
can carry flux (Figure 4B). Of these, 127 connect to the native metabolic network
and 217 cycle solely on created pools. A further 1,731 reactions are blocked on a
created pool and 48 are blocked on native pools alone (Supplementary Data S6).

---

### Experimentally supported human transporters precede putative gap filling

Putative single-solute transport reactions (PTRs) move one metabolite reversibly across a
membrane, omitting biological ion coupling and thermodynamic driving forces. For example,
the plasma-membrane Mg²⁺/2 Na⁺ antiporter SLC41A1 (`RHEA:66616`) couples magnesium export
to sodium influx, stoichiometry that a single-solute PTR cannot represent.

In Stage 5, the updated protocol therefore evaluates a frozen catalogue of experimentally
supported human transporters built from Rhea 141 [5], reviewed Swiss-Prot entries, and
MetaNetX 4.4 [7] *before* any putative transport is considered (Materials and Methods).
From 1,653 qualifying records covering 475 distinct Rhea reactions and 372 human proteins
across seven membranes, 272 transports were added and 254 were already stoichiometrically
present, annotating 63 existing Human-GEM reactions with Rhea identifiers without altering
their bounds (Supplementary Data S5). Remaining reaction–membrane pairs were
excluded as generic chemicals (45), undefined stoichiometry (18), or ambiguous pool
matches (3). All remaining pairs passed balance and energy checks.
Because the Human Database stage runs immediately prior, Stage 5 adds 79 further
transporter genes and 139 newly created metabolite pools (compared with 87 genes and 148
pools when run without the Human Database).

In a preliminary comparison, we counted a transport as present only if its
bounds allowed the direction specified by Rhea. This added 146 transports
with duplicate stoichiometry. One of them (`RHEA:29303`) bypassed the closure
of `MAR20193`, increasing the biomass optimum from 107.09 to 118.78. Matching
on stoichiometry alone eliminated all 146 duplicates and preserved the
curated bounds.

Of the 272 added Rhea transports, 167 (61.4%) can carry flux, including 134
connecting exclusively to native pools (Figure 4B). Of the 105 blocked
transports, 50 involve a chemical species absent from Human-GEM and 45
involve a compartment copy of an existing species with no local reactions.
The remaining 10 involve only native pools, but all reactions on the other
side of the membrane are blocked. The 139 new pools identify the chemical
species and locations missing from the consensus model.

---

### Selective gap filling unblocks 54 compartment copies

The updated reference contained 1,065 connected components after excluding
boundary reactions and currency metabolites, compared with 737 in the build
without the Human Database (Supplementary Data S11). The largest component
accounted for 89.4% of graph reactions. Of the remaining components, 372
contained only Human Database reactions, including 328 single reactions
involving newly created pools. Across the model, 948 smaller components lay
entirely within one compartment. A connection in this graph indicates that
reactions share metabolites. To determine whether those reactions could
sustain steady-state flux, we evaluated them separately under the model’s
exchange bounds.

The original protocol had no transport gap filling. Stage 6 replaces the
component-specific searches used in the 2025 follow-up models with a single
mixed-integer linear program (MILP). We checked each selected transfer after
removing temporary sinks and tested for energy cycles in all compartments
(Table 2).

**Table 2. Design changes from the 2025 follow-up gap-filling scripts to the updated THG protocol.**

| 2025 follow-up scripts | Updated THG protocol (Stage 6) |
|---|---|
| One MILP per hand-picked connected component | Single exact global MILP across the entire model |
| Targets unblocked only by temporary sinks counted as covered | `sink_only` targets excluded from coverage credit |
| Selected transports kept directly from the MILP solution | Re-verified *without* temporary sinks; inactive PTRs dropped |
| No energy-cycle check on added transports | All-compartment energy-cycle gate on every kept transport |

Of 6,263 blocked targets evaluated in Stage 6, 2,593 (41.4%) carried flux only
with temporary sinks, 520 could be unblocked by candidate transports and 3,150
remained blocked. The global MILP selected 126 PTRs. After removing temporary
sinks we dropped 69 inactive transfers, and the energy test rejected one more.
The remaining 56 transfers and one connector between network components yielded
57 verified PTRs, all capable of carrying flux.

Across the whole model, the selected transfers unblocked 90 previously
blocked reactions. Of these, 54 were compartment copies, 35 were native
Human-GEM reactions and one was a Rhea addition. This distinction matters
when comparing selection outcomes with Figure 3B, which counts only copies.
The number of flux-capable copies in mitochondria rose from 141 to 164
and in peroxisomes from 143 to 160. Neither the cell membrane nor vesicles
gained a flux-capable copy under selective gap filling (Supplementary Data S12).

**Effect of additional transport.** We compared
three sets of putative transports using the same model after enzyme and Rhea
transport integration (Figure 4C and Supplementary Data S12). Before gap filling,
1,013 of 4,314 copies (23.5%) could carry flux. The 57 selected transfers raised
this count to 1,067 (24.7%). Allowing all 3,461 candidates raised it to 1,927
(44.7%) and introduced a cytosolic acetyl-CoA cycle. Of the 860 additional
flux-capable copies relative to selective gap filling, 604 (70.2%) were in
the cell membrane (420) or vesicles (184).

Only 2,568 of the 3,461 candidate transfers could themselves carry flux
when added together. Even with all candidates available, 2,387 copies
(55.3%) remained blocked.
This sets an upper bound on recovery with this transport catalogue under the
tested conditions. We retained the selectively gap-filled model as the reference.

![Figure 4. Enzyme and transporter placement, flux capability and three levels of transport gap filling.](../figures/draft-v6-fig4-flux.svg)

**Figure 4. Experimental reaction evidence and the limits of transport gap filling.**
**(A)** One Rhea reaction can yield multiple records for different proteins or
locations. **(B)** Bars show the share of added reactions capable of flux in the
final reference. **(C)** All three conditions use the same 4,314 compartment
copies. The cycle column compares cytosolic assays. The first two models also
passed all 99 carrier–compartment tests. The all-candidate model was assayed
only in the cytosol.

---

### Reference model integrity and functional benchmarking

After adding 6,766 reactions and two compartments, the reference retained the
same counts of mass and charge imbalances as patched Human-GEM 2.1.1 (21
and 156, respectively). We detected no leaks or stoichiometrically unconserved
metabolites under the stated exclusions (Table 1). All 158 unusual proton
coefficients and 22 fractional coefficients occurred in input reactions or
their compartment copies. Of the 158 proton flags, 61 occurred in native
reactions and 97 in copies. Of the 22 fractional coefficients, 20 occurred in
native reactions and two in copies. No reaction introduced through the Human
Database, Rhea transport catalogue or gap filling contributed either type
of flag.

The reference passed all 21 VerifyModel tasks under both solvers, all 57
Essential tasks and all 255 mapped Full tasks (Supplementary Data S7).
Tasks 180 and 239 require 10,13,16-docosatriynoic acid, which neither model
contains. MEMOTE 0.17.0 scored the updated reference at 0.6464 and patched
Human-GEM at 0.6490 (Supplementary Data S8). Both failed the raw stoichiometric
consistency test, which includes the non-biomass pseudo-reactions excluded
from our conservation analysis.

---

### Per-sample tissue reduction and modular pathway extension

We applied GIMME [33] to each of 604 bulk lung transcriptomes from the
Genotype-Tissue Expression project (GTEx) [34] in two reconstructions. One
used the reference directly. For the other, we first
added a curated endothelial module (Figure 5A). Our standalone implementation
extends a MATLAB prototype developed in our group [REF thesis].

**Lung model.** All 604 samples met the biomass requirement at an expression
threshold of one count per million (CPM). Individual samples had 17,180–18,171 active reactions
(median 17,750), with 16,108 active in every sample (Figure 5B). We retained
the union of the sample-specific sets to include reactions active in subsets
of individuals. This choice complements approaches that derive separate
models for individual samples or cell types [35, 36]. The union contained 19,208 reactions. Preserving
ATP synthase (`MAR06916`) brought the final count to 19,209. The 305 removed
reactions comprised 204 native reactions, 30 compartment copies, 63 Human
Database reactions and eight Rhea transports. All 57 putative transfers
remained (Supplementary Data S9). Grouping the removals by subsystem
showed that 148 involved transport. Other losses included 15 reactions
in bile acid biosynthesis, seven in drug metabolism and five in fatty
acid oxidation.

The lung model passed 251 of 255 mapped Full tasks with zero energy cycles across all 99
pools (Table 1). Systematic reopening traced all four failing tasks (tasks 241–244, *de
novo* synthesis and excretion of conjugated bile acids) to two sequential liver-specific
sterol A-ring reduction steps catalyzed by *AKR1D1* (`MAR01768`/`MAR01769`) and *AKR1C4*
(`MAR01770`/`MAR01771`), both unexpressed in lung.

Two inherited gene–protein–reaction (GPR) rules also assigned zero activity
scores to essential respiratory complexes in every sample when each complex
took the minimum score of its subunits. Cytochrome *c* oxidase
(`MAR06914`) requires the unexpressed paralog `COX7B2`, and ATP synthase (`MAR06916`)
requires `ATP5F1EP2` (median 0.04 CPM) and `ATP5MGL` (median 0.02 CPM). Both reactions
were explicitly preserved alongside exchange and demand reactions (Supplementary Data S10).

**Endothelial model.** The endothelial glycocalyx and cytoskeleton module
added 307 reactions, 220 metabolites and a glycocalyx compartment to the
reference before reduction (Figure 5A and Supplementary Data S9).
The module comprises 205 element-balanced reactions and 102 explicitly flagged
lumped reactions for macromolecule assembly or turnover. Of the 307 reactions,
91 involve the glycocalyx, 88 the cytosol and 86 the Golgi. These groups
overlap because transport reactions involve more than one compartment. We configured the
reduction to preserve all 307 module reactions and independently checked that
all 307 could carry flux in the reduced model (Figure 5C).

Across the 604 samples, the extended models had 17,487–18,478 active reactions
per sample (median 18,057), with 16,403 active in every sample and 19,514 in
the union (Figure 5B). Preserving the two respiratory reactions outside this
union yielded 19,516 reactions in 12 compartments. Both reductions removed the
same 305 reactions and passed the same 251 of 255 mapped tasks. Neither model
had unconserved metabolites or detectable cycles across the 99 pools (Table 1).

![Figure 5. Endothelial model construction, GTEx lung activity distributions and module reactions by compartment.](../figures/draft-v6-fig5-specialization.svg)

**Figure 5. Endothelial specialization using bulk lung transcriptomes.**
**(A)** We added the glycocalyx and cytoskeleton module before reduction.
**(B)** Histograms use 100-reaction bins. The core contains reactions active in
every sample and the union contains those active in at least one, before adding
any separately preserved reactions. **(C)** A module reaction counts once in
each compartment it touches. Retention was required by design. Flux capability
was assessed after reduction. Bulk lung data do not establish endothelial-specific activity.

The endothelial reconstruction iEC2812 [37] links glycan metabolism to
glycocalyx shedding. Our model represents the glycocalyx as a separate
compartment. Using the same lung samples in both analyses kept the expression
input constant.

---

## Discussion

The updated THG protocol links each added reaction to evidence about its
chemistry and location, then tests whether the expanded network can sustain
flux through it. The distinction matters for interpreting a human metabolic
model. Protein localization supported 4,314 reaction copies, yet fewer than
one in four could carry flux in the final reference. Even with every candidate
transport available, more than half remained blocked. At the same time,
correcting the directions of a small number of reactions removed six energy
cycles that a cytosolic test missed. These findings show how the same
expansion can leave some pathways disconnected while allowing others to run
in chemically implausible directions.

**Why the order of curation matters.** A reaction that can run backwards in
the reference passes that property to each new copy. The consequences depend
on the reactions already present at the destination. In the membrane
compartment, one hydrolase acting in reverse supplied a phosphoryl group that
kinases could transfer to five different nucleotides. Rejecting that copy
would have removed all five cycles at the cost of discarding a supported
location. Correcting the parent preserved the placement and prevented the
same error from propagating to other compartments. The inherited ER cycle
illustrates a complementary reason to test the input itself. A check limited
to newly added reactions would leave that cycle in place.

The comparison across human models also illustrates a limit of counting
energy cycles. The assay requires the relevant metabolites in the same
compartment and identifiers that allow the carrier to be recognized.
We could test 99 of 176 possible carrier–compartment combinations in the
updated reference. In Recon3D, only 3,703 of 5,835 metabolites carried the
required MetaNetX annotations. Reporting the denominator alongside each
cycle count makes these differences visible. A negative result applies to
the pools tested and leaves other internal loops and futile ion cycles
unresolved [19].

**Why biomass still depends on reaction direction.** Closing exchange
boundaries isolates energy generation within the model [18]. It also
removes the imported substrates that support the reverse phosphatase and
ligase routes. The CARNS1 example explains how a model with no detected
energy cycles can still achieve a higher biomass optimum by producing ATP
from imported peptides. Interpreting the change from 107.09 to 168.27 as a
gain in growth capacity would therefore be misleading. A general rule for
ligases introduced a separate error in the citric acid cycle. Reaction-specific
constraints on these ligases and thermodynamics-based flux analysis [21]
would help assess the sensitivity of predictions to the remaining reversible
steps.

**How much can transport explain?** The three transport conditions give
two estimates of the effect of connecting compartments. With the selection
and energy checks in place, the number of flux-capable copies increased by
54. Allowing every candidate increased that count by a further 860. Most
of the difference came from two locations. In the membrane compartment,
the number rose from 45 to 465 of 546 copies. In vesicles it rose from 12
to 196 of 386. These locations are particularly sensitive to assumptions
about which metabolites can cross a membrane. A reversible transfer of a
single solute can omit the coupling to an ion gradient that a characterized
transporter requires. The acetyl-CoA cycle in the unrestricted model shows
the risk of using the number of unblocked reactions alone to select transfers.

Because all candidate transfers were optional, any solution feasible with
a subset of transfers was also feasible with the complete set. The 2,387
copies that remained blocked therefore cannot be rescued by choosing a
different subset under the same bounds. Several biochemical explanations
remain possible. A substrate may lack a local source, a product may have no route for removal, or a reaction
direction may preclude a steady-state solution. The candidate catalogue
also excludes energy carriers and newly created metabolite pools. A useful
next analysis would classify blocked copies by which substrates and products
lack a feasible supply or removal route, then compare these gaps with
independent evidence for local enzymes and coupled transporters.

**Interpreting experimental reaction evidence.** The Rhea integration
highlights a second distinction. Even a reaction capable of flux can be
disconnected from the original metabolic network. Of 344 flux-capable
Human Database additions, 217 cycled solely on newly created pools.
For a study of precursor supply, the 127 reactions linked to native pools
would be the more informative starting point. The inventories of 2,581 new
enzyme-associated pools and 139 new transport-associated pools also identify
specific chemicals and locations for further curation. At the gene level,
the Human Database currently treats multiple proteins linked to a reaction
as alternatives. Where several subunits are required together, this rule
could overestimate reaction availability after expression filtering.

**What the tissue models establish.** Expression-based reconstruction
depends on both the gene rules and the decision about which reactions to
retain across individuals [38, 39]. The lung union preserves reactions
active in any sample. A pathway assembled from that union may combine
steps supported by different individuals, so its feasibility does not
establish that the entire pathway operated in any one sample. The four
failed bile acid tasks illustrate how tracing losses to individual enzymes
can make a task score biologically interpretable. The respiratory complexes
illustrate the opposite problem. Requiring every listed paralog can exclude
a reaction even when the tissue requires its function.

Using the same lung samples for the endothelial example held the expression
input constant. We explicitly preserved all 307 module reactions and found
that each could carry flux after reduction. This establishes the feasibility of each
reaction individually under the model bounds. Bulk lung expression mixes cell
types, and 102 lumped reactions use simplified macromolecular formulas.
Endothelial expression data and independent measurements of glycocalyx
synthesis or turnover would be needed to evaluate predictions for that
cell type.

For applications of the reference, the key question is which evidence a
prediction requires. A localization study can use a supported copy even
when it is blocked. A prediction of metabolite production also requires
a feasible route from substrates to products, with transport and reaction
directions that remain credible under the conditions being modeled.

---

## Materials and Methods

**Input model and build execution.** To demonstrate the updated protocol on the current
human consensus reconstruction, we started from Human-GEM 2.1.1 [2] patched by setting
both bounds of `MAR20193` to zero (without this patch, VerifyModel task 21 becomes
feasible). Reference reconstruction ran unattended from a frozen configuration on a
64-core Linux server, executing β1 standardization, pre-expansion direction curation, β2
compartment placement, Human Database integration, Rhea transport placement, and PTR gap
filling sequentially (2 h 57 min total runtime). All software executed in a pinned conda
environment (Python 3.12, COBRApy 0.31.1 [40], optlang 1.9.1 [41], Gurobi 12.0.1, MEMOTE
0.17.0 [22]). *2023 counterpart: the original protocol ran interactively on the Human1
release through a manual sequence of steps.*

**Pre-expansion direction curation.** Before expansion, we applied two chemical
rules to the β1 export. They restrict O₂-consuming oxygenations
and phosphate or pyrophosphate hydrolyses to their oxidative or hydrolytic direction.
We reversed equations written in the opposite direction and left boundary
reactions and transmembrane H⁺/Na⁺ translocation unchanged.
No UniProt-inferred directions are applied to consensus Human-GEM reactions. Every
direction change is gated by biomass feasibility and the 57-task Essential suite, with
bisection rollback on failure. *2023 counterpart: none.*

**All-compartment energy assay and release gates.** The assay generalizes MEMOTE's
cytosolic EGC test [18, 22] (16 MetaNetX energy couples) to every compartment. All boundary
reactions are closed and internal bounds are normalized to `[-1, 1]` or `[0, 1]` according
to reversibility. For each compartment and energy couple with present pools, a dissipation
reaction acting on that compartment's pools is maximized; an optimum exceeding `10⁻⁷`
flags an energy-generating cycle, and a parsimonious FBA solution [32] is saved as a
minimal-flux witness. Because carriers are matched by MetaNetX identity, Recon3D was
evaluated across the 3,703 of 5,835 metabolites carrying MetaNetX annotations. Release
gates require β2 and gap-filling gate status `passed` or `warning`, zero energy cycles
across every compartment in both JSON and SBML exports, 57/57 Essential tasks, and zero
reopened closures relative to the post-direction-curation baseline.

**Thermodynamic check of curated directions.** Standard transformed reaction Gibbs
energies ΔrG′° and ΔrG′m (all reactants at 1 mM except water) were estimated by component
contribution [30] using eQuilibrator 3.0 (`equilibrator-api` 0.8.1 [31]; pH 7.5, ionic
strength 0.25 M, pMg 3, 298.15 K) in each reaction's curated direction. A curated
direction was classified as thermodynamically favorable when ΔrG′m + 1.96σ < 0.

**GO-based compartment placement (β2).** Frozen protein-localization records from UniProt
[4], GOA [14], and Reactome [15] are mapped from each supplied GO term (or exact
name/synonym) upward along `is_a` and `part_of` links in a frozen GO graph [3] (release
2026-06-19) to 11 configured target compartments (`a, c, e, g, i, l, m, n, r, v, x`).
Exact-term aliases map `GO:0005576` ("Secreted") to `e` and `GO:0005737` ("Cytoplasm") to
`c` without propagating to child terms. When a more specific target compartment lies
within an enclosing target, the enclosing target is dropped. Alternative isoenzymes (`OR`)
contribute the union of locations, whereas required complex subunits (`AND`) require a
shared compartment. Parent reactions are preserved, mass- or charge-unbalanced parents are
not copied, and equivalent existing reactions are deduplicated. To prevent expansion from
reopening curated directions, any reversible copy whose stoichiometry matches an existing
closed or one-way reaction is suppressed. *2023 counterpart: per-gene localization queries
without an organism filter, capped at 500 results, discarding genes present in multiple
compartments.*

**Human Database (UniProt/Rhea enzyme catalogue).** The frozen enzyme catalogue is built
from reviewed human UniProt entries with catalytic activity (UniProt 2026_04; 4,872
entries), Rhea 141 [5], the Rhea pH 7.3 ChEBI mapping [6], and MetaNetX 4.4 [7]. An
activity qualifies only when its UniProt evidence includes `ECO:0000269` with a PubMed
reference. The linked Rhea reaction must be approved, chemically balanced, and
non-transport, with every participant resolving to a concrete ChEBI compound (`GENERIC:`
and `POLYMER:` entries in `rhea.rdf`—protein residues, R groups, and polymers—are
excluded). Non-numeric stoichiometric coefficients (`n`, `2n`, `(n+1)`) mark a record
undefined and prevent placement. Each enzyme's UniProt subcellular locations map to GO
terms via UniProt's location–GO table and then through the Stage 3 GO-graph resolver; each
resolved compartment yields one placement record, and proteins with no mappable location
default to the cytosol with a flag. A record is oriented one-way when UniProt specifies a
single experimentally supported physiological direction. Placement invokes the shared
ChEBI/MetaNetX engine (below), creating one reaction `THG_RHEA_<number>_<compartment>` per
Rhea reaction and compartment with an `OR` rule across Ensembl genes, `SBO:0000176`, and
subsystem `"Human Database (Rhea)"`. Prior to energy gating, reversible additions are
evaluated under the two chemical direction rules (any disagreement with an experimental
one-way direction is logged without overriding the experimental direction). Stage 4 runs
after the β2 gate and feeds directly into Stage 5. *2023 counterpart: a Human Database
assembled separately from KEGG and merged after β2.*

**Rhea transport curation and stoichiometric presence rule.** The frozen human transport
catalogue (1,653 records spanning 475 Rhea reactions and 372 proteins) extracts approved,
chemically balanced, non-lipid-flip transport reactions from Rhea 141 [5] linked to
reviewed human Swiss-Prot entries carrying `ECO:0000269` (PubMed) evidence for both
transport activity and localization to one of seven configured membranes (including mapped
membrane subtypes). A transport is placed one-way only when UniProt provides an
experimentally supported physiological direction; otherwise it enters as reversible and is
adjudicated by the all-compartment energy gate. Participants match model pools via ChEBI
[6] (including Rhea pH 7.3 aliases) or MetaNetX 4.4 [7] identity, supplemented by 11
curated ChEBI reconciliation entries. A participant lacking a pool in the target
compartment generates a tagged created pool (`thg_rhea_pool`; either a compartment copy or
a new species with MetaNetX formula and charge), which is left blocked and excluded from
PTR gap filling. Under the stoichiometric presence rule, any candidate whose stoichiometry
matches an existing reaction up to a non-zero scalar factor is classified as present
regardless of bounds; the existing reaction preserves its bounds and gains the Rhea
identifier. *2023 counterpart: none.*

**Sink-verified global-MILP gap filling.** Stage 6 generates candidate single-solute
transfers `X[c1] → X[c2]` between metabolites sharing a compartment-free base identifier
across 14 curated compartment pairs, excluding energy carriers and created pools.
Candidates are classified by dead-end status, and a Kruskal minimum spanning tree selects
initial cross-component connectors. Coverage is evaluated per connected component (≥ 4
nodes) using temporary dead-end sources and sinks; targets unblocked solely by temporary
sinks (`sink_only`) are excluded from coverage credit. A single global MILP then solves

$$\max \sum_r z_r - \lambda \sum_p c_p y_p \quad \text{subject to} \quad z_r \le \sum_{p \text{ covers } r} y_p, \quad \sum_p y_p \le B_{\text{rem}}, \quad y_p \in \{0,1\},\; z_r \in [0,1]$$

with $\lambda = 0.01$, unit cost $c_p = 1$, `MIPGap = 0`, and deterministic tie-breaking.
Selected PTRs are re-verified *without* temporary sinks, inactive transfers are dropped,
and the all-compartment energy gate removes any PTR participating in an induced cycle.
*2023 counterpart: none; unpublished 2025 follow-up scripts solved separate MILPs per
hand-picked component and counted `sink_only` targets as covered.*

**Transport sensitivity analysis.** We started from the same model containing
the Human Database and the 272 added Rhea transports. We compared no putative
transfers, the 57 retained by the protocol and all 3,461 candidates. Adding a
candidate allowed transport without requiring nonzero flux. We identified
blocked reactions with COBRApy under the saved exchange bounds and a flux
cutoff of `10⁻⁴`. The denominator was the set of compartment copies present
before gap filling. For the first two conditions we extracted the cytosolic
results from the full energy assays. For the all-candidate condition we ran
the cytosolic assay alone, using the same `10⁻⁷` threshold.

**Graph connectivity.** Each model is represented as a bipartite metabolite–reaction graph
after removing boundary reactions and 13 currency metabolites (H⁺, H₂O, ATP, O₂, NADP⁺,
NADPH, ADP, NAD⁺, Pᵢ, NADH, PPᵢ, CoA, and CO₂, matched via MetaNetX 4.4, legacy MetaNetX,
or BiGG identifiers). We report connected components with ≥ 2 nodes, the fraction of graph
reactions in the largest component, compartment pairs linked by at least one reaction,
single-compartment isolated subnetworks, and dead-end metabolites.

**Comparison models and HPA agreement.** Benchmark models—THG-2023, the underlying Human1
2022-06-21 release, patched Human-GEM 2.1.1, the November 2025 follow-up builds before and
after their gap filling, and Recon3D from BiGG (SHA-256 `aba925f1…`)—were pinned by
SHA-256 checksum. For the HPA comparison (Supplementary Data S11), we mapped HPA
protein locations [13] to the same 11 compartments with the Stage 3 GO rules,
excluding records rated “Uncertain”. On the model side, we collected the compartments
of each gene’s single-compartment reactions. The shared mapping standardizes the
vocabulary. The two sets can differ because HPA records protein locations and a
model includes only locations represented by reactions linked to the gene. We
compared genes with at least one location on each side, so the denominator varies
by model. An exact match requires identical sets. Any overlap requires at least one shared
compartment and includes exact matches. We excluded Recon3D because it uses Entrez
identifiers. The two 2025 follow-up models were assessed for connectivity only
in Supplementary Data S11.

**Per-sample tissue reduction and modular pathway extension.** GTEx v10 [34] bulk lung
RNA-seq counts (604 samples) were normalized to counts per million (CPM) with a 1 CPM
activity threshold; GPR rules were evaluated with `AND = min` and `OR = max`. GIMME [33]
was solved per sample under reference exchange bounds requiring biomass feasibility while
preserving exchange and demand reactions plus `MAR06914` and `MAR06916`. Failed samples
are logged and excluded from the denominator, and the tissue model retains the union of
reactions active in at least one successful sample plus explicitly preserved reactions.
For the endothelial demonstration, we checked the 307-reaction glycocalyx and
cytoskeleton module for chemical balance, allowing exceptions only for explicitly
flagged lumped reactions. We inserted it before the same 604-sample reduction. All module reactions
were on the preservation list. *2023 counterpart: none in
the 2023 publication; a MATLAB per-sample implementation was described in [REF thesis].*

**Determinism, solvers, and validation.** Every pipeline stage records SHA-256 checksums
for its inputs, configuration, and exports, and deterministic tie-breaking guarantees
byte-identical plans across replays. Linear and mixed-integer programs ran under Gurobi
12.0.1 via optlang (two threads, `10⁻⁷` tolerances); GLPK independently evaluated the
VerifyModel, Essential, and Full task suites (Human-GEM tables in RAVEN format [42]). Any
optimal task solution with primal or dual residuals above `10⁻⁷` is flagged unresolved.
MEMOTE 0.17.0 [22] ran under matched settings across models.

---

## Data and Code Availability

The standalone THG package, frozen configurations and evidence snapshots (including the
reviewed UniProt and Rhea catalogues for the Human Database and transport stages),
benchmarking scripts, and figure-generation code (`publication/scripts/plot_draft_v6.py`)
are version-controlled in the project repository. **[TODO before submission: add public
repository URL, archived Zenodo release DOI, licence, and deposit DOIs with SHA-256
checksums for the updated THG reference, lung, and endothelial models.]**

## Supplementary Data

- **S1.** Reference replay, stage counts, and SHA-256 checksums.
- **S2.** Pre-expansion direction curation ledger with eQuilibrator 3.0 ΔrG′° and ΔrG′m estimates (25 reactions).
- **S3.** All-compartment energy-cycle witnesses across THG and published comparison models.
- **S4.** Per-compartment β2 placements and flux capability.
- **S5.** Rhea transport catalogue placement table (1,653 records).
- **S6.** Human Database catalogue funnel, placement table, and flux classes (7,949 records).
- **S7.** Metabolic task benchmarks (VerifyModel, Essential, Full) and GLPK residual diagnostics.
- **S8.** Matched MEMOTE 0.17.0 benchmark comparison.
- **S9.** Per-sample GTEx lung GIMME reduction and endothelial glycocalyx module results.
- **S10.** Reaction-level diagnostics (`MAR06914`/`MAR06916` GPR rules and endothelial module notes).
- **[S11](supplementary-data-s11.csv).** Graph connectivity and gene-level overlap with HPA locations where available.
- **[S12](supplementary-data-s12.csv).** Flux capability by compartment and energy assay scope for the three transport conditions.

## References

1. Marin de Mas I, Herand H, Carrasco J, Nielsen LK, Johansson PI. A protocol for the automatic construction of highly curated genome-scale models of human metabolism. *Bioengineering (Basel)*. 2023;10(5):576. doi:10.3390/bioengineering10050576.
2. Robinson JL, Kocabaş P, Wang H, Cholley PE, Cook D, Nilsson A, et al. An atlas of human metabolism. *Sci Signal*. 2020;13(624):eaaz1482. doi:10.1126/scisignal.aaz1482.
3. Gene Ontology Consortium, Aleksander SA, Balhoff J, Carbon S, Cherry JM, Drabkin HJ, et al. The Gene Ontology knowledgebase in 2023. *Genetics*. 2023;224(1):iyad031. doi:10.1093/genetics/iyad031.
4. UniProt Consortium. UniProt: the Universal Protein Knowledgebase in 2025. *Nucleic Acids Res*. 2025;53(D1):D609–D617. doi:10.1093/nar/gkae1010.
5. Bansal P, Morgat A, Axelsen KB, Muthukrishnan V, Coudert E, Aimo L, et al. Rhea, the reaction knowledgebase in 2022. *Nucleic Acids Res*. 2022;50(D1):D693–D700. doi:10.1093/nar/gkab1016.
6. Hastings J, Owen G, Dekker A, Ennis M, Kale N, Muthukrishnan V, et al. ChEBI in 2016: improved services and an expanding collection of metabolites. *Nucleic Acids Res*. 2016;44(D1):D1214–D1219. doi:10.1093/nar/gkv1031.
7. Moretti S, Tran VDT, Mehl F, Ibberson M, Pagni M. MetaNetX/MNXref: unified namespace for metabolites and biochemical reactions in the context of metabolic models. *Nucleic Acids Res*. 2021;49(D1):D570–D574. doi:10.1093/nar/gkaa992.
8. Duarte NC, Becker SA, Jamshidi N, Thiele I, Mo ML, Vo TD, et al. Global reconstruction of the human metabolic network based on genomic and bibliomic data. *Proc Natl Acad Sci U S A*. 2007;104(6):1777–1782. doi:10.1073/pnas.0610772104.
9. Thiele I, Swainston N, Fleming RMT, Hoppe A, Sahoo S, Aurich MK, et al. A community-driven global reconstruction of human metabolism. *Nat Biotechnol*. 2013;31(5):419–425. doi:10.1038/nbt.2488.
10. Mardinoglu A, Agren R, Kampf C, Asplund A, Uhlen M, Nielsen J. Genome-scale metabolic modelling of hepatocytes reveals serine deficiency in patients with non-alcoholic fatty liver disease. *Nat Commun*. 2014;5:3083. doi:10.1038/ncomms4083.
11. Brunk E, Sahoo S, Zielinski DC, Altunkaya A, Dräger A, Mih N, et al. Recon3D enables a three-dimensional view of gene variation in human metabolism. *Nat Biotechnol*. 2018;36(3):272–281. doi:10.1038/nbt.4072.
12. Thiele I, Palsson BØ. A protocol for generating a high-quality genome-scale metabolic reconstruction. *Nat Protoc*. 2010;5(1):93–121. doi:10.1038/nprot.2009.203.
13. Thul PJ, Åkesson L, Wiking M, Mahdessian D, Geladaki A, Ait Blal H, et al. A subcellular map of the human proteome. *Science*. 2017;356(6340):eaal3321. doi:10.1126/science.aal3321.
14. Huntley RP, Sawford T, Mutowo-Meullenet P, Shypitsyna A, Bonilla C, Martin MJ, et al. The GOA database: Gene Ontology annotation updates for 2015. *Nucleic Acids Res*. 2015;43(D1):D1057–D1063. doi:10.1093/nar/gku1113.
15. Milacic M, Beavers D, Conley P, Gong C, Gillespie M, Griss J, et al. The Reactome Pathway Knowledgebase 2024. *Nucleic Acids Res*. 2024;52(D1):D672–D678. doi:10.1093/nar/gkad1025.
16. Binder JX, Pletscher-Frankild S, Tsafou K, Stolte C, O'Donoghue SI, Schneider R, et al. COMPARTMENTS: unification and visualization of protein subcellular localization evidence. *Database (Oxford)*. 2014;2014:bau012. doi:10.1093/database/bau012.
17. Gevorgyan A, Poolman MG, Fell DA. Detection of stoichiometric inconsistencies in biomolecular models. *Bioinformatics*. 2008;24(19):2245–2251. doi:10.1093/bioinformatics/btn425.
18. Fritzemeier CJ, Hartleb D, Szappanos B, Papp B, Lercher MJ. Erroneous energy-generating cycles in published genome scale metabolic networks: identification and removal. *PLoS Comput Biol*. 2017;13(4):e1005494. doi:10.1371/journal.pcbi.1005494.
19. Schellenberger J, Lewis NE, Palsson BØ. Elimination of thermodynamically infeasible loops in steady-state metabolic models. *Biophys J*. 2011;100(3):544–553. doi:10.1016/j.bpj.2010.12.3707.
20. Desouki AA, Jarre F, Gelius-Dietrich G, Lercher MJ. CycleFreeFlux: efficient removal of thermodynamically infeasible loops from flux distributions. *Bioinformatics*. 2015;31(13):2159–2165. doi:10.1093/bioinformatics/btv096.
21. Henry CS, Broadbelt LJ, Hatzimanikatis V. Thermodynamics-based metabolic flux analysis. *Biophys J*. 2007;92(5):1792–1805. doi:10.1529/biophysj.106.093138.
22. Lieven C, Beber ME, Olivier BG, Bergmann FT, Ataman M, Babaei P, et al. MEMOTE for standardized genome-scale metabolic model testing. *Nat Biotechnol*. 2020;38(3):272–276. doi:10.1038/s41587-020-0446-y.
23. Kumar VS, Dasika MS, Maranas CD. Optimization based automated curation of metabolic reconstructions. *BMC Bioinformatics*. 2007;8:212. doi:10.1186/1471-2105-8-212.
24. Thiele I, Vlassis N, Fleming RMT. fastGapFill: efficient gap filling in metabolic networks. *Bioinformatics*. 2014;30(17):2529–2531. doi:10.1093/bioinformatics/btu321.
25. Vlassis N, Pacheco MP, Sauter T. Fast reconstruction of compact context-specific metabolic network models. *PLoS Comput Biol*. 2014;10(1):e1003424. doi:10.1371/journal.pcbi.1003424.
26. Prigent S, Frioux C, Dittami SM, Thiele S, Larhlimi A, Collet G, et al. Meneco, a topology-based gap-filling tool applicable to degraded genome-wide metabolic networks. *PLoS Comput Biol*. 2017;13(1):e1005276. doi:10.1371/journal.pcbi.1005276.
27. Machado D, Andrejev S, Tramontano M, Patil KR. Fast automated reconstruction of genome-scale metabolic models for microbial species and communities. *Nucleic Acids Res*. 2018;46(15):7542–7553. doi:10.1093/nar/gky537.
28. Zimmermann J, Kaleta C, Waschina S. gapseq: informed prediction of bacterial metabolic pathways and reconstruction of accurate metabolic models. *Genome Biol*. 2021;22(1):81. doi:10.1186/s13059-021-02295-1.
29. Saier MH, Reddy VS, Moreno-Hagelsieb G, Hendargo KJ, Zhang Y, Iddamsetty V, et al. The Transporter Classification Database (TCDB): 2021 update. *Nucleic Acids Res*. 2021;49(D1):D461–D467. doi:10.1093/nar/gkaa1004.
30. Noor E, Haraldsdóttir HS, Milo R, Fleming RMT. Consistent estimation of Gibbs energy using component contributions. *PLoS Comput Biol*. 2013;9(7):e1003098. doi:10.1371/journal.pcbi.1003098.
31. Beber ME, Gollub MG, Mozaffari D, Shebek KM, Flamholz AI, Milo R, et al. eQuilibrator 3.0: a database solution for thermodynamic constant estimation. *Nucleic Acids Res*. 2022;50(D1):D603–D609. doi:10.1093/nar/gkab1106.
32. Lewis NE, Hixson KK, Conrad TM, Lerman JA, Charusanti P, Polpitiya AD, et al. Omic data from evolved *E. coli* are consistent with computed optimal growth from genome-scale models. *Mol Syst Biol*. 2010;6:390. doi:10.1038/msb.2010.47.
33. Becker SA, Palsson BO. Context-specific metabolic networks are consistent with experiments. *PLoS Comput Biol*. 2008;4(5):e1000082. doi:10.1371/journal.pcbi.1000082.
34. GTEx Consortium. The GTEx Consortium atlas of genetic regulatory effects across human tissues. *Science*. 2020;369(6509):1318–1330. doi:10.1126/science.aaz1776.
35. *[Personalised GEMs from GTEx-trained expression, check authors and title]*. *Nat Commun*. 2022. doi:10.1038/s41467-022-35017-7.
36. Gustafsson J, Anton M, Roshanzamir F, Jörnsten R, Kerkhoven EJ, Robinson JL, Nielsen J. Generation and analysis of context-specific genome-scale metabolic models derived from single-cell RNA-Seq data. *Proc Natl Acad Sci U S A*. 2023;120(6):e2217868120. doi:10.1073/pnas.2217868120. *[check author list]*
37. McGarrity S, Anuforo Ó, Halldórsson H, Bergmann A, Halldórsson S, Pálsson S, et al. Metabolic systems analysis of LPS induced endothelial dysfunction applied to sepsis patient stratification. *Sci Rep*. 2018;8:6811. doi:10.1038/s41598-018-25015-5. *[check author list]*
38. Opdam S, Richelle A, Kellman B, Li S, Zielinski DC, Lewis NE. A systematic evaluation of methods for tailoring genome-scale metabolic models. *Cell Syst*. 2017;4(3):318–329.e6. doi:10.1016/j.cels.2017.01.010.
39. Agren R, Mardinoglu A, Asplund A, Kampf C, Uhlen M, Nielsen J. Identification of anticancer drugs for hepatocellular carcinoma through personalized genome-scale metabolic modeling. *Mol Syst Biol*. 2014;10(3):721. doi:10.1002/msb.145122.
40. Ebrahim A, Lerman JA, Palsson BO, Hyduke DR. COBRApy: COnstraints-Based Reconstruction and Analysis for Python. *BMC Syst Biol*. 2013;7:74. doi:10.1186/1752-0509-7-74.
41. Jensen K, Cardoso JGR, Sonnenschein N. Optlang: an algebraic modeling language for mathematical optimization. *J Open Source Softw*. 2017;2(9):139. doi:10.21105/joss.00139.
42. Wang H, Marcišauskas S, Sánchez BJ, Domenzain I, Hermansson D, Agren R, et al. RAVEN 2.0: a versatile toolbox for metabolic network reconstruction and a case study on *Streptomyces coelicolor*. *PLoS Comput Biol*. 2018;14(10):e1006541. doi:10.1371/journal.pcbi.1006541.
[REF thesis]. *[User to supply: author, title, year.]*
