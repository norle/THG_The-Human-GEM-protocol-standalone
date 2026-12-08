# Thermodynamically gated compartmentalization and transport in human genome-scale metabolic models: a standalone THG reconstruction workflow

> **Draft v4** — 7 December 2026. All reference numbers come from the frozen
> THG reference export (`thg-reference.json`, SHA-256 `ed14dbba…`, replay
> `draft-v5-reference`) and its downstream analyses unless a comparison model
> is named explicitly. Regenerate Figures 1–5 and Table 1 with
> `publication/scripts/plot_draft_v4.py`.
>
> **Pending rewrite (8 December 2026):** UniProt-derived directions have been
> dropped and the reference rebuilt as v6 (rules-only direction curation, 25
> reactions). This draft still describes v5 (60 directions, including the
> UniProt paragraphs and Limitation 2). See
> [`draft-v6-results/README.md`](draft-v6-results/README.md).

---

## Abstract

Experimental protein localization data rarely match the finite compartment
architecture of a genome-scale metabolic model (GEM). Translating protein
locations into compartment-specific reactions also creates two coupled
reconstruction hazards: copying reversible reactions into new organelles can
spawn non-cytosolic energy-generating cycles missed by standard cytosolic
checks, while uncoupled putative transports can connect blocked copies only by
violating thermodynamic consistency. Here we present a deterministic,
standalone The Human GEM (THG) reconstruction workflow that integrates
pre-expansion direction curation, Gene Ontology (GO)-based compartment
placement, experimentally supported human Rhea transport curation, putative
transport gap filling, and all-compartment energy-cycle gating. Starting from
patched Human-GEM 2.1.1 (12,748 reactions, 9 compartments), the workflow
curates 60 reaction directions (20 reoriented) from UniProt physiological
evidence and two chemical rules before expanding to 11 compartments (adding
cell membrane and vesicle) and 17,196 reactions via 4,380 compartment-specific
copies, 14 experimentally supported human Rhea transports (4 new genes), and 54
putative transfers. Assaying 11 human energy carriers across all 11
compartments (90 carrier–compartment pools) uncovered one endoplasmic reticulum
acetyl-CoA cycle inherited from Human-GEM 2.1.1 and five cell-membrane
nucleotide cycles in an uncurated-direction ablation; pre-expansion direction
curation eliminated all six cycles (0/90) and lowered the default-bounds biomass
optimum from 124.94 to 107.09 by closing four backwards-running phosphatases.
The THG reference preserves its input's mass and charge balance, passes
stoichiometric conservation and closed-boundary leak checks, matches
Human-GEM's MEMOTE score (0.6478 vs. 0.6490), and passes all 21 VerifyModel,
all 57 Essential, and 254 of 257 Full metabolic tasks (two unmapped, one
numerically flagged). Placement and flux capability remain distinct: 1,073 of
4,380 placed copies (24.5%) carry flux, and an exhaustive ceiling test adding
all 4,225 putative transfer candidates still leaves 2,282 copies blocked while
breaking all 11 energy carriers. Placing curated Rhea transports first improves
biochemical specificity and gene coverage rather than connectivity, largely
because 40 of 105 reaction–membrane pairs lack a metabolite pool on one side
(16 of 23 in the lysosome). Finally, specializing the same versioned reference
with 604 GTEx bulk lung transcriptomes retains 16,962 reactions and passes 251
of 255 mapped tasks—with all four failures tracing mechanistically to two
liver-specific bile acid reductases (*AKR1D1* and *AKR1C4*)—and adding a
curated 307-reaction endothelial glycocalyx module introduces a 12th
compartment (`gl`) in which all 307 reactions carry flux and survive
expression-guided reduction with full stoichiometric conservation.

---

## Introduction

A genome-scale human metabolic model [1] requires a finite set of metabolite
compartments, yet experimental protein localization data [2] do not conform to that
partition. A single enzyme may be annotated to a sub-organellar structure finer
than the model (such as the endoplasmic reticulum lumen when the model has one ER
pool), to an unmodelled organelle (such as a lipid droplet), or to
multiple membranes and compartments simultaneously. Turning those annotations
into a metabolic reconstruction requires an explicit mapping rule that decides
whether each observation justifies placing an enzyme-catalysed reaction in a
modelled compartment while preserving provenance back to the underlying
ontology [3].

Expanding a model across compartments introduces two further structural and
thermodynamic problems. First, copied reactions inherit the reversibility
bounds of their parent model. Even in a mass- and charge-balanced model,
reversible reactions can run against their physiological direction to drive
free-energy-generating cycles [4]. Standard quality benchmarks such as MEMOTE
assay energy cycles only in the cytosol [5], leaving cycles in the endoplasmic
reticulum (ER) or newly added compartments undetected. Second, a placed copy
cannot carry flux unless its substrates can enter and its products can leave
the target compartment. Putative single-solute transport reactions (PTRs) can
restore connectivity, but every transmembrane reaction is also a biochemical
claim about coupled ions, directionality, and energetic cost; adding uncoupled
transfers indiscriminately can break thermodynamic consistency without
resolving missing cofactor pools.

The original THG protocol combined reference curation (β1), compartment-specific
isoenzyme expansion (β2), and integration of a separately built Human Database
[6]. Here we present a standalone, reproducible THG reconstruction workflow
built around five coupled design choices: (i) curating physiological reaction
directions *before* compartment expansion; (ii) mapping protein localization
through the Gene Ontology (GO) graph [3] with full path provenance; (iii) placing
experimentally supported human Rhea [7] transporters before putative gap filling;
(iv) gating expansion, transport, and export with an all-compartment
energy-cycle assay; and (v) reusing the resulting checksum-pinned reference
across downstream tissue- and cell-type-specific specializations. We evaluate
each choice against patched Human-GEM 2.1.1, an uncurated-direction ablation,
and the historical 2023 THG model, and demonstrate downstream specialization
using 604 GTEx bulk lung samples and a curated endothelial glycocalyx pathway
module. [Original THG protocol](https://doi.org/10.3390/bioengineering10050576) ·
[Historical workflow and model](../ws3/README.md)

---

## Results

### A deterministic, gated workflow separates reference reconstruction from tissue specialization

![Figure 1. Standalone THG reference reconstruction and downstream specialization. Panel A shows the five-stage reference build from patched Human-GEM 2.1.1 (12,748 reactions, 9 compartments) through β1 curation, direction curation, β2 GO placement, Rhea transport placement, and PTR gap filling to the 17,196-reaction, 11-compartment THG reference, gated by biomass, Essential tasks, and all-compartment energy checks. Panel B shows two downstream branches reusing the same SHA-256-pinned reference: bulk lung GIMME reduction across 604 GTEx samples (16,962 reactions) and endothelial glycocalyx pathway extension followed by the same lung GIMME cohort (17,269 reactions, 12 compartments).](../figures/draft-v4-fig1-workflow.svg)

**Figure 1. Architecture of the standalone THG workflow.** **(A)** Reference
reconstruction converts patched Human-GEM 2.1.1 into an energy-consistent
11-compartment reference through five checksum-tracked stages. Thermodynamic
and functional gates operate at direction curation (biomass and 57 Essential
tasks) and across β2 expansion, Rhea transport placement, PTR gap filling, and
final export (90 energy-carrier pools across all 11 compartments). **(B)** The
same versioned reference supports downstream specialization via sample-level
expression integration (bulk lung GTEx cohort) or modular pathway extension
(endothelial glycocalyx module plus lung expression context).
[Reference replay](../ws1/draft-v5-reference.md) ·
[Build configuration](../ws1/draft-v5-reference-rigs.json)

The standalone workflow separates general reference reconstruction (Figure 1A)
from context-specific specialization (Figure 1B). Reference construction runs
five deterministic stages in sequence: β1 curation standardizes identifiers
and reaction balance on patched Human-GEM 2.1.1; direction curation assigns
physiological irreversibility before any reaction is copied; β2 placement
resolves protein locations through the GO graph into 11 configured
compartments; Rhea transport curation places experimentally supported human
transporters; and sink-MILP PTR gap filling connects remaining reachable
targets. Every stage records input checksums, configurations, and gate reports,
enabling selective replay when upstream evidence changes. The optional Human
Database merge from the 2023 protocol remains supported by the codebase but was
disabled here so that all differences reflect the standalone reconstruction
stages (Methods).

Downstream specialization starts from the exact SHA-256-pinned reference
(Figure 1B). For bulk tissue modelling, sample-level RNA-seq counts are mapped
through gene–protein–reaction (GPR) rules, solved per sample with GIMME [8], and
aggregated into a union consensus followed by metabolic task validation. For
cell-type-specific biology not represented in the general reference, a curated
pathway module can be validated and appended before expression-guided
reduction.

---

### Pre-expansion direction curation eliminates six non-cytosolic energy cycles and corrects an inflated biomass optimum

![Figure 2. All-compartment energy-cycle validation and pre-expansion direction curation. Panel A shows the 11 human energy carriers assayed across all 11 compartments (90 existing pools, 31 absent): 84 pools have zero cycles in all builds, 1 ER acetyl-CoA cycle was inherited from Human-GEM 2.1.1 (CYP17A1), and 5 cell-membrane nucleotide cycles (ATP, CTP, GTP, UTP, ITP) arose in the uncurated-direction build (MAR02125); all 6 are eliminated in the curated THG reference. A callout notes the historical THG-2023 comparator (10/11 cytosolic cycles, 7,331 unconserved metabolites, 9 leaks). Panel B breaks down the 60 curated directions into UniProt via Rhea (35: 20 restricted, 15 reoriented), phosphate/PPi hydrolysis (13 restricted), and O2 oxygenation (12: 7 restricted, 5 reoriented). Panel C compares default-bounds biomass optima across THG-2023 (187.35), patched Human-GEM 2.1.1 (124.87), uncurated THG (124.94), and curated THG reference (107.09), annotating the four reversible phosphatases responsible for the drop.](../figures/draft-v4-fig2-energy-directions.svg)

**Figure 2. Pre-expansion direction curation eliminates non-cytosolic energy
cycles and exposes backwards-phosphatase biomass inflation.** **(A)** Energy
assay of 11 human carriers across all 11 compartments (90 existing pools; `*`
denotes compartments new relative to Human-GEM 2.1.1). Extending the assay
beyond the cytosol revealed an inherited ER acetyl-CoA cycle in Human-GEM 2.1.1
(diamond) and five cell-membrane nucleotide cycles in the uncurated-direction
THG build (coral rings); pre-expansion direction curation eliminated all six
cycles (`0/90`). **(B)** Breakdown of the 60 reactions made irreversible before
β2 by evidence source and whether the equation was reoriented (`20` flipped,
`40` restricted). **(C)** Default-bounds biomass optimum across models, showing
that closing four reversible phosphatases (`MAR02124`, `MAR02125`, `MAR02186`,
`MAR04390`) removes a non-physiological backwards-phosphorylation route.
[All-compartment energy assay](draft-v5-results/energy-all-compartments/README.md) ·
[Direction curation](draft-v5-results/directions/README.md) ·
[Biomass analysis](draft-v5-results/quality/README.md#biomass-optimum)

Standard GEM quality suites assay energy-generating cycles only in the cytosol,
which conceals thermodynamic defects in organelles and newly added
compartments. To test every modelled compartment, we generalized the energy
assay to evaluate all 16 requested MetaNetX energy couples in each compartment,
dissipating each compartment's own carrier pool (Methods). Eleven human carriers have pools in
at least one compartment (ATP, CTP, GTP, UTP, ITP, NADPH, NADH, FADH₂, FMNH₂,
acetyl-CoA, and glutamate), yielding 53 testable carrier–compartment pools in
patched Human-GEM 2.1.1 (9 compartments) and 90 pools across the 11-compartment
THG reconstructions (Figure 2A).

Assaying all compartments revealed six non-cytosolic cycles that a
cytosol-only check misses (Figure 2A; each cycle sustains 0.5–1.0 normalized flux
units, against a detection threshold of `10⁻⁷`). First,
patched Human-GEM 2.1.1 itself carries an ER acetyl-CoA cycle (`MNXM21@r`)
driven by two mass- and charge-balanced, O₂-consuming CYP17A1 lyases
(`MAR01960` and `MAR01987`) written as reversible. In the least-flux witness, the
acetate-forming lyase runs backwards (acetate + steroid + NADP⁺ → 17α-hydroxy
steroid + NADPH + O₂) while its irreversible acetaldehyde-forming twin
(`MAR07936` or `MAR07938`) runs forwards. The net reaction, acetate →
acetaldehyde + ½ O₂, regenerates O₂ and reducing power that mitochondrial
oxidative phosphorylation converts to ATP for acetyl-CoA synthesis. Because ER
acetate has no transporter, the cycle can only be detected by dissipating the
ER pool. Second, in an uncurated-direction THG build whose β2 gate assayed only
the cytosol, copying reversible reactions into the new cell membrane
compartment (`a`) spawned five additional cycles charging ATP, CTP, GTP, UTP,
and ITP (`MNXM3`, `MNXM63`, `MNXM51`, `MNXM121`, and `MNXM423` in `a`). Each is
a two- or three-reaction loop in which a membrane copy of reversible dTTP
nucleotidohydrolase (`MAR02125`) phosphorylates dTDP from inorganic phosphate and
membrane nucleoside-diphosphate kinase copies pass the phosphate on (net
NDP + Pᵢ → NTP). Supplementary Data S4 lists every witness reaction with its
flux. By comparison, the historical 2023 THG model charges 10 of 11
cytosolic carriers from nothing, has 7,331 stoichiometrically unconserved
metabolites, and leaks 9 metabolites with closed boundaries (Table 1).

Because copied reactions inherit parent reversibility, we inserted an automated
direction-curation stage on the β1 export immediately before β2 expansion
(Figure 2B). Sixty reactions were made irreversible: 35 from frozen UniProt
physiological directions linked through Rhea (requiring unanimous agreement
across all proteins in the gene rule; 20 restricted to forward and 15
reoriented against their original model direction), 12 from an O₂-consuming
oxygenation rule (7 restricted and 5 reoriented), and 13 from a phosphate or
pyrophosphate hydrolysis rule (all 13 restricted), for 20 reoriented reactions
in total. Reactions translocating H⁺ or Na⁺ across a membrane and all boundary
reactions were left untouched; 10 UniProt candidates whose model equations
could not be aligned unambiguously against Rhea were skipped. Every change
passed the biomass and 57-task Essential gate without reversion. As an
independent check, we estimated reaction Gibbs energies in the curated direction
by component contribution [9, 10] (Supplementary Data S5). All 12 rule-curated
reactions that could be estimated are strongly favourable (ΔrG′m from −32 to
−512 kJ/mol), including both CYP17A1 lyases and the four phosphatases discussed
below. Of the 24 estimable UniProt directions, 12 are favourable, six are near
equilibrium, and six are uphill by 4–13 kJ/mol at 1 mM; 24 of the 60 reactions
could not be estimated (unmapped or undecomposable metabolites). With cellular
free-cofactor ratios [11, 12] instead of 1 mM, the three NADPH-dependent
reductions among these become favourable (−13 to −31 kJ/mol). Three NADP⁺-
dependent oxidations become strongly uphill: MTHFD1 (`MAR04442`, `MAR04444`;
+23.7 kJ/mol) and CBR1 (`MAR08546`; +14.7 kJ/mol). For all but one of the 12, the
UniProt physiological direction is a curator inference (`ECO:0000305`) from in
vitro assays; only PAICS (`MAR04804`) has experimental direction evidence
(Supplementary Data S5).

Pre-expansion direction curation resolved all six non-cytosolic cycles
simultaneously (Figure 2A): the oxygenation rule closed `MAR01960` and
`MAR01987` (clearing `MNXM21@r`), and the phosphate-hydrolysis rule closed
`MAR02125` before expansion (preventing all five cell-membrane cycles). During
β2 expansion, the all-compartment energy gate subsequently rejected zero copies
(compared with 14 rejections under the uncurated cytosol-only gate: two of
those copies are no longer proposed and the remaining 12 close no cycle once
parent directions are fixed).

Gating and curation are not interchangeable. In the uncurated build, removing
the membrane `MAR02125` copy alone, as an all-compartment gate would, also
abolishes all five membrane cycles, but it discards a localization-supported
copy and leaves the ER cycle, which is present in the input model before any
copying. Curating the parent direction removes both classes of cycle and keeps
the copy. The same all-compartment assay finds no cycle in the curated
reference or in either downstream model (`0/90` each; the endothelial `gl`
compartment holds no carrier pool; Table 1).

Closing reversible phosphatases also exposed an artifact in the default-bounds
biomass optimum (Figure 2C). Under default bounds, the optimum falls from
124.94 in the uncurated THG build (and 124.87 in patched Human-GEM 2.1.1;
187.35 in THG-2023) to 107.09 in the curated THG reference. Single-reaction
reopening experiments across all 60 curated reactions show that reopening any
one of four phosphatases—`MAR02124` (dTDP diphosphohydrolase), `MAR02125`
(dTTP nucleotidohydrolase), `MAR02186` (extracellular alkaline phosphatase), or
`MAR04390` (DHAP phosphohydrolase)—immediately restores 124.94, whereas
reopening any of the other 56 leaves the optimum at 107.09. In a parsimonious
FBA optimum [13] of the uncurated model, extracellular alkaline phosphatase
`MAR02186` runs backwards at 414.6 flux units, taking up dihydroneopterin,
attaching three inorganic phosphates without ATP, and secreting the
triphosphate while disposing of protons and phosphate. This route is not an
energy-generating cycle in the assay's sense: it does not close a loop under
closed boundaries, so the assay cannot flag it, and the patched Human-GEM
cytosol passes the assay. It is instead a single reaction run against a
strongly negative Gibbs energy (ΔrG′m −130.6 kJ/mol for hydrolysis; −31.8 to
−46.9 kJ/mol for the other three phosphatases), coupled to uptake and
secretion. Because Human-GEM 2.1.1's optimum depends on the same reversible
phosphatases, we report 107.09 as the default-bounds optimum without
phosphoryl transfer from inorganic phosphate. It is not a claim of global
thermodynamic consistency, which would require loopless [14] or
thermodynamics-based [15] flux analysis.

---

### GO-based placement expands compartmental coverage, but missing pools cap flux capability below a hard ceiling

![Figure 3. Gene Ontology placement, per-compartment flux capability, and the putative-transport ceiling. Panel A traces all three UniProt localization records for CES1 (P23141): Cytoplasm maps via an exact-term alias to modelled cytosol (c, retain MAR06636), Lipid droplet has no modelled ancestor (no placement), and ER lumen maps via part_of to modelled ER (r, propose copy of MAR06636). Panel B shows placed copies per compartment (4,380 total, 1,073 flux-capable = 24.5%), noting new compartments (cell membrane a* and vesicle v*) and the cell-membrane flux drop from 85 to 39 after closing backwards phosphatases. Panel C compares flux-capable copies across four regimes: curated β2 alone (1,021; 0/90 cycles), curated reference with 14 Rhea + 54 PTRs (1,073; 0/90 cycles), uncurated build + 55 PTRs (1,129; 6/90 cycles), and an exhaustive ceiling adding all 4,225 PTR candidates (2,099; 2,282 still blocked; all 11 energy carriers cycling), with a breakdown showing that 679 of the 970 ceiling-only gains occur in cell membrane (a*) and vesicle (v*).](../figures/draft-v4-fig3-compartments-ceiling.svg)

**Figure 3. Compartment placement and flux capability answer distinct
questions.** **(A)** All three frozen UniProt localization records for *CES1*
(P23141) resolved through the GO graph into retention, non-placement, and new
copy proposal. **(B)** Placed β2 copies and their flux-capable fraction across
all 11 compartments in the THG reference (`*` denotes compartments new relative
to Human-GEM 2.1.1). The coral circle marks the uncurated cell-membrane flux
count (`85 → 39`) before closing backwards phosphatases. **(C)** Connectivity
versus thermodynamic integrity across transport regimes (top) and where the
970 ceiling-only flux gains occur when all 4,225 PTR candidates are added
without gating (bottom).
[Frozen location evidence](../ws1/frozen/sources/beta2-location-evidence.json) ·
[Per-compartment counts](draft-v5-results/transport-arms/README.md) ·
[PTR ceiling analysis](draft-v4-results/ptr-ceiling/README.md)

The β2 placement engine translates UniProt, GOA, and Reactome annotations into
a modeller's chosen compartment set via upward traversal of `is_a` and
`part_of` relations in the GO graph. Figure 3A illustrates the three decision
classes across all three UniProt records of a single enzyme, liver
carboxylesterase 1 (*CES1*, P23141). First, its `"Cytoplasm"` record
(`GO:0005737`) matches an exact-term alias to the modelled cytosol (`c`,
`GO:0005829`) whose child terms are not aliased—preventing cytoplasmic
organelles from collapsing into `c`; because `MAR06636` already resides in `c`,
THG retains it. Second, its `"Lipid droplet"` record (`GO:0005811`) ascends
through `is_a` to intracellular membraneless organelle (`GO:0043232`) without
reaching any modelled compartment, so no copy is placed. Third, its
`"Endoplasmic reticulum lumen"` record (`GO:0005788`) maps via `part_of` to the
modelled endoplasmic reticulum (`r`, `GO:0005783`), proposing an ER copy of
`MAR06636` (`THG_mar06636_r_16c5aad6cb0c`). Every retained or proposed
placement records its justifying GO path for downstream audit.

Across the full human proteome mapped to Human-GEM genes, β2 placed 4,380
compartment-specific copies across 11 compartments (Figure 3B), expanding the
nine native Human-GEM compartments by adding cell membrane (`a`, 546 copies)
and vesicle (`v`, 386 copies). The largest additions went to the ER (752),
mitochondria (591), and cell membrane (546).

However, placing an enzyme in an organelle does not imply that its reaction can
carry steady-state flux under the model's exchange bounds. In the finished THG
reference, 1,073 of the 4,380 copies (24.5%) carry flux (Figure 3B), while
whole-model blocked reactions increase from 1,257 in patched Human-GEM 2.1.1 to
4,448 and dead-end metabolites from 623 to 3,890 (Table 1). Flux capability
varies sharply by compartment: 54% in peroxisomes (167/309), 43% in cytosol
(81/189), and 38% in ER (289/752), compared with only 7% at the cell membrane
(39/546), 10% in the inner mitochondrial compartment (49/491), and 3% in
vesicles (12/386).

The cell membrane (`a`) illustrates why flux capability depends on local
cofactor chemistry rather than transport alone. Compartment `a` has no native
H₂O, Pᵢ, H⁺, ATP, or ADP pools. In the uncurated-direction build, 85 copies in
`a` carried flux (Figure 3B, coral marker), but 43 of the 46 copies that lose
flux after direction curation did not even have a direction-curated parent;
they had balanced their copied H₂O/Pᵢ (23 copies) or ATP/ADP (20 copies) pools
solely via backwards-running phosphatase copies (`MAR02125`, `MAR02186`,
`MAR03776`), while three redundant duplicates were collapsed once direction
curation made them equivalent to existing one-way copies.

To test whether more aggressive putative gap filling could close the remaining
blocked-copy gap, we compared flux-capable copy counts across four regimes
(Figure 3C). In the curated reference, β2 copies alone yield 1,021 flux-capable
copies, and adding the 14 Rhea transports plus 54 energy-gated PTRs raises that
to 1,073 (all 54 PTRs carry flux; 0/90 energy cycles; one candidate PTR,
N-acetyl-L-alanine exchange between cytosol and mitochondria, was rejected
because the all-compartment gate caught it charging acetyl-CoA in `c`, `g`, `m`,
and `x`). Even in an unconstrained ceiling experiment on the uncurated β2
export that forces all 4,225 candidate PTRs into the model simultaneously,
flux-capable copies plateau at 2,099 of 4,381—leaving **2,282 copies
permanently blocked** while causing **all 11 assayed cytosolic energy carriers
to cycle from nothing** (Figure 3C). Moreover, 679 of the 970 ceiling-only
gains occur in `a` (+382) and `v` (+297), reflecting uncoupled shortcut routes
into cofactor-poor compartments rather than viable biology. We therefore retain
blocked copies in the reference as an explicit record of located enzyme
evidence and report flux capability separately by reaction class.

---

### Curated Rhea transports improve biochemical realism and gene coverage but are bottlenecked by missing organelle pools

![Figure 4. Experimentally supported human Rhea transports placed before putative gap filling. Panel A contrasts a bidirectional single-solute putative transfer moving Mg2+ alone against the curated SLC41A1 antiporter (RHEA:66616) exporting Mg2+ in exchange for two entering Na+. Panel B stratifies all 105 Rhea reaction-membrane pairs (from 127 protein records) across four membranes (Cell membrane: 73, Lysosome: 23, ER: 5, Inner mitochondria: 4), showing 50 already present, 40 missing a metabolite pool (including 16/23 in lysosome), 1 ambiguous, and 14 placed. Panel C lists all 14 placed human Rhea transports with Rhea ID, direction, mechanism (antiport, symport, uniport), cargo/coupled ions, and flux status (13 active, 1 blocked: lysosomal Cl- export RHEA:29823), noting that on the matched pre-gapfill β2 export they unblock 1 native reaction (MAR09586) and 0 blocked copies.](../figures/draft-v4-fig4-rhea-transports.svg)

**Figure 4. Experimentally grounded human Rhea transports.** **(A)**
Stoichiometric contrast between an illustrative reversible single-solute PTR
for Mg²⁺ and the curated antiporter SLC41A1 (`RHEA:66616`) placed in the THG
reference. **(B)** Outcomes for all 105 distinct Rhea reaction–membrane pairs
(derived from 127 human protein records with experimental `ECO:0000269`
activity and membrane localization) stratified by membrane. **(C)** Biochemical
summary of all 14 newly placed Rhea transports (`0` unbalanced, `0` energy
cycles, `4` new genes, `13/14` carrying flux).
[Rhea catalogue](../../configs/rhea-transports-v2.json) ·
[Placement report](../ws1/draft-v5-reference/rhea-placement.json) ·
[Matched pre-gapfill test](draft-v5-results/rhea-first/README.md)

A putative transport reaction moves a single solute reversibly between two
compartments, whereas biological transporters frequently couple cargo to ion
gradients or counter-substrates in a fixed physiological direction. For
example, SLC41A1 (`RHEA:66616`) exports Mg²⁺ across the plasma membrane only in
exchange for two entering Na⁺ ions (Figure 4A), imposing coupled sodium
stoichiometry and unidirectionality that a single-solute PTR omits.

In the THG reference workflow, a frozen human transport catalogue built from
Rhea 141 and reviewed Swiss-Prot entries is evaluated *before* PTR gap filling.
A catalogue entry qualifies for placement only if it has experimental
(`ECO:0000269`) catalytic activity and membrane localization across seven
configured membranes, an explicit UniProt physiological direction, unambiguous
one-to-one mapping of every participant (including coupled ions) to existing
model pools, exact mass and charge balance, and zero induced energy cycles in
any compartment.

The frozen catalogue contains 127 qualifying protein records representing 94
unique Rhea reactions and **105 distinct reaction–membrane pairs** across four
represented membranes (Figure 4B; collapsing repeated outcomes by Rhea ID
yields 100 unique ID–outcome entries in the raw stage ledger). Half of these
pairs (`50/105`) were already covered by native Human-GEM reactions, led by the
cell membrane (`42/73`). Another `40/105` pairs could not be placed because at
least one chemical participant lacked a metabolite pool on one side of the
membrane—most starkly in the lysosome, where `16 of 23` pairs (70%) failed on
missing pools (including cystinosin's lysosomal cystine export, `RHEA:66172`).
One pair (`RHEA:28747` at the cell membrane) was skipped due to an ambiguous
multi-pool match, leaving **14 new human transports placed** across four
membranes (`9` cell membrane, `2` inner mitochondrial membrane, `2` lysosome,
and `1` ER), with zero unbalanced equations and zero energy-cycle rejections.

Figure 4C catalogues all 14 placed transports: eight antiporters (including
SLC41A1 Mg²⁺/2 Na⁺ exchange, four plasma-membrane arginine/amino-acid
exchangers, two mitochondrial deoxynucleotide/ADP exchangers, and ER
UDP-GlcNAc/UDP-glucuronate exchange), one symporter (urate/2 Na⁺ import,
`RHEA:76339`), and five uniporters. Together they introduce four new transporter
genes (`ENSG00000151475`, `ENSG00000152128`, `ENSG00000161091`,
`ENSG00000164073`), raising model gene count from 2,870 to 2,874. Thirteen of
the 14 carry flux; only lysosomal chloride export (`THG_RHEA_29823_lc`) is
blocked.

To isolate the connectivity impact of placing Rhea transports first without
confounding from direction curation, we evaluated the exact same 14 placements
on the uncurated β2 export before PTR gap filling. Blocked reactions remained
unchanged at 4,456 and flux-capable β2 copies at 1,075, while one native
reaction (`MAR09586`) became unblocked (Figure 4C, footer). In the curated
reference workflow, subsequent PTR gap filling selected 54 transfers (compared
with 55 in the uncurated build). Placing Rhea transports first therefore yields
higher-confidence transport mechanisms and new genes, while demonstrating that
meaningful gains in organelle connectivity require curating missing metabolite
pools—above all in the lysosome—before adding more transport rules.

---

### The THG reference preserves Human-GEM's chemistry and functional task performance

Table 1 summarizes model size, chemical integrity, thermodynamic validation,
metabolic task outcomes, and MEMOTE scores across models evaluated under one
matched validation profile.

**Table 1. Structural, chemical, thermodynamic, and functional benchmark across
models.** Values are from a single matched validation pass (`final-standard`
profile), all-compartment energy assays (90 pools in the 11- and 12-compartment
builds, as the endothelial `gl` holds no carrier pool; 53 in 9-compartment
patched Human-GEM 2.1.1; THG-2023 cytosol only), pinned Gurobi/GLPK task suites, and
MEMOTE 0.17.0. Dashes (`—`) indicate checks not run or not applicable for that
model. [Source CSV](table1-v4.csv)

| Model | Reactions | Metabolites | Genes | Comps | Biomass opt. | Mass / charge imb. | Unconserved mets | Leaks | Blocked rxns | Energy cycles | MEMOTE | VerifyModel | Essential | Full tasks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| THG-2023 (historical) | 20,677 | 14,058 | 3,394 | 9 | 187.35 | 93 / 621 | 7,331 | 9 | 5,022 | 10/11 (cytosol) | — | — | — | — |
| Patched Human-GEM 2.1.1 | 12,748 | 8,374 | 2,870 | 9 | 124.87 | 21 / 156 | 0 | 0 | 1,257 | 1/53 (ER) | 0.6490 | 21/21 | 57/57 | 255/257 |
| Uncurated THG (cytosol-gated) | 17,184 | 13,577 | 2,870 | 11 | 124.94 | 21 / 156 | 0 | 0 | 4,379 | 6/90 (5 a, 1 r) | 0.6479 | 21/21 | 57/57 | 254/257 |
| **THG reference (curated)** | **17,196** | **13,579** | **2,874** | **11** | **107.09** | **21 / 156** | **0** | **0** | **4,448** | **0/90** | **0.6478** | **21/21** | **57/57** | **254/257** |
| Lung-informed (GIMME) | 16,962 | — | — | 11 | — | 21 / 156 | 0 | 0 | 4,841 | 0/90 | — | — | — | 251/257 |
| Endothelial + lung (GIMME) | 17,269 | — | — | 12 | — | 110* / 247* | 0 | 0 | 4,833 | 0/90 | — | — | — | 251/257 |

*\*In the endothelial model, all 89 additional mass-imbalanced and 92 additional
charge-imbalanced reactions belong to the 102 module reactions explicitly marked
as lumped macromolecule assembly/turnover.*

The THG reference retains Human-GEM 2.1.1's exact counts of mass-imbalanced
(21) and charge-imbalanced (156) reactions without introducing any new
imbalances, has zero stoichiometrically unconserved metabolites under curated
pseudo-reaction exclusions, leaks zero metabolites with closed boundaries, and
passes all 90 all-compartment energy-cycle assays. All 158 unusual-proton and
22 fractional-coefficient flags trace directly to Human-GEM's native reactions
(61 and 20, respectively) and compartment copies inheriting their parent's
stoichiometry. [Proton and coefficient origins](draft-v5-results/protons/README.md)

On functional testing, the THG reference passes all 21 VerifyModel tasks under
both Gurobi and GLPK, all 57 Essential tasks, and 254 of 257 Full tasks
(Table 1). Tasks 180 and 239 specify 10,13,16-docosatriynoic acid, which maps
to no metabolite in either Human-GEM 2.1.1 or THG; Task 179 is reported as
numerically unresolved under GLPK because its primal bound residual
(`2.2 × 10⁻⁷`) exceeds the strict `10⁻⁷` acceptance cutoff.
[Task benchmark](draft-v5-results/tasks/README.md)

MEMOTE 0.17.0 scores the THG reference at 0.6478 versus 0.6490 for patched
Human-GEM 2.1.1. As noted previously, composite MEMOTE totals mask key
differences: MEMOTE's blocked-reaction fraction (`0.2587`) matches our
independent validation (`4,448/17,196`), while duplicate-metabolite (`0.002`)
and duplicate-reaction (`0.001`) fractions remain at Human-GEM's baseline. Both
models fail MEMOTE's raw stoichiometric consistency check (6,487 unconserved
metabolites in Human-GEM; 7,457 in THG) because MEMOTE retains Human-GEM's
non-biomass pseudo-reactions. Across all 77 MEMOTE test functions, the
uncurated THG build matched Human-GEM on every test outcome (88 failed, 49
passed, 10 skipped), whereas the curated THG reference failed three additional
annotation tests (91 failed, 46 passed): all three stem from the new Rhea stage
writing a `RHEA:` prefix onto reaction annotations instead of bare digits and
leaving the four newly created gene objects without UniProt/symbol metadata.
[MEMOTE comparison](draft-v5-results/memote/README.md)

---

### Bulk lung specialization traces task failures to liver-specific biology, and an endothelial glycocalyx module integrates cleanly

![Figure 5. Downstream specialization of the THG reference with 604 GTEx lung samples and an endothelial glycocalyx module. Panel A shows the zoomed per-sample distribution of active reactions across 604 GTEx lung GIMME solutions (15,262 to 16,137; median 15,750) above a full-span track linking core reactions active in every sample (14,386), consensus kept (16,962), and the THG reference (17,196), noting that preserved cytochrome c oxidase (MAR06914) scores 0 across all 604 samples due to COX7B AND COX7B2. Panel B shows that 251 of 255 mapped tasks pass (98.4%) and traces all 4 failures (tasks 241-244) to two sequential liver-specific bile acid A-ring reductases removed by GIMME: AKR1D1 (MAR01768/69) and AKR1C4 (MAR01770/71). Panel C splits the 234 removed reactions into Transport reactions (140) and metabolic subsystems (94, led by 15 in bile acid biosynthesis). Panel D summarizes the 307-reaction endothelial glycocalyx module added before lung GIMME: 205 element-balanced and 102 lumped reactions, 91 touching the new glycocalyx compartment gl, 0 unconserved metabolites, and 307/307 flux-capable and retained through GIMME (17,269 reactions total).](../figures/draft-v4-fig5-tissue-endothelial.svg)

**Figure 5. Tissue- and cell-type-specific specialization from the pinned THG
reference.** **(A)** Zoomed distribution of active reactions across 604 GTEx
bulk lung GIMME solutions (top) aligned against the core, consensus, and
reference milestones (bottom). **(B)** Full metabolic task outcomes (`251/255`
mapped pass; `2` unmapped in both models) and single-reaction reopening trace
of the four failing bile acid synthesis tasks (`241–244`) to *AKR1D1* and
*AKR1C4*. **(C)** Breakdown of the 234 reactions removed by GIMME (`204`
inherited, `30` β2 copies, `0` PTR/Rhea transports), separating transport
reactions (`140`) from metabolic subsystems (`94`). **(D)** Composition,
stoichiometric classification, compartment distribution, and retention of the
307-reaction endothelial glycocalyx module applied before the same lung GIMME
cohort. [Lung results](draft-v5-results/lung-preserved/README.md) ·
[Endothelial results](draft-v5-results/endothelial/README.md)

To test tissue-level specialization, we integrated 604 bulk lung RNA-seq
samples from GTEx v10 [16] into the THG reference using per-sample GIMME with a 1
CPM threshold and union consensus. All 604 samples satisfied the biomass
requirement, retaining between 15,262 and 16,137 active reactions per sample
(median 15,750), with 14,386 reactions active in every sample (Figure 5A). The
union of sample activities kept 16,961 reactions, plus preserved cytochrome c
oxidase (`MAR06914`), for 16,962 reactions overall.

Preserving two respiratory complexes—cytochrome c oxidase (`MAR06914`) and ATP
synthase (`MAR06916`)—alongside the 1,652 exchange and demand reactions was
motivated by an earlier unadjusted lung run in which omitting them caused 102
additional task failures. Inspecting the Human-GEM GPR rule for `MAR06914`
explains why: it joins `COX7B` with its testis-enriched paralog `COX7B2` using
`AND`. Under standard minimum-scoring of `AND`, absent `COX7B2` forces the
entire complex to zero in all 604 lung samples, so `MAR06914` survives only via
preservation. ATP synthase (`MAR06916`) is active in 48 samples; why it was
dropped in the unadjusted run has not been traced further.
[Unadjusted diagnosis](draft-v2-results/lung/task-failure-diagnosis.json)

GIMME removed 234 reactions from the reference: 204 inherited from Human-GEM
and 30 β2 copies, while keeping every gap-fill transfer and Rhea transport
(Figure 5C). Transport reactions accounted for 140 removals (60%); among the 94
removed metabolic reactions, bile acid biosynthesis led with 15 reactions,
followed by inositol phosphate metabolism (10), aromatic amino acid
biosynthesis (8), and drug metabolism (7).

The lung-informed model passed 251 of 255 mapped Full tasks (98.4%; Figure 5B).
All four failures (tasks 241–244) are *de novo* synthesis and excretion of the
conjugated bile acids glycocholate, glycochenodeoxycholate, taurocholate, and
taurochenodeoxycholate. Reopening the 234 removed reactions systematically on
the reference proved that each failing task depends on exactly two sequential
A-ring reduction steps: 5β-reduction of a 3-oxo-Δ⁴ sterol by *AKR1D1*
(`MAR01768` or `MAR01769`) followed by 3α-reduction by *AKR1C4* (`MAR01770` or
`MAR01771`; Figure 5B). Because both reductases are liver-specific and
unexpressed in lung, these four failures reflect expected tissue specificity
rather than reconstruction error (though the strict release gate still marks
the run as `failed` whenever any Full task fails).

Finally, to demonstrate modular cell-type extension, we appended a curated
endothelial glycocalyx and cytoskeleton pathway configuration to the pinned
reference before running the same 604-sample bulk lung GIMME workflow
(Figure 5D). The module added 307 reactions, 220 metabolites, and one new
compartment—the endothelial glycocalyx (`gl`, touched by 91 module
reactions)—comprising 205 element-balanced reactions and 102 macromolecule
assembly/turnover reactions explicitly flagged as `"balance": "lumped"`
(placeholder polymer formulas such as 100-unit heparan sulfate chains). The
pathway loader enforces balance strictly and rejects any unflagged imbalance.
After relocating the module's cytoskeletal species to the cytosol and
correcting proton stoichiometry (resolving a prior H⁺ conservation failure
across all 11 compartments), stoichiometric consistency passed completely both
before and after GIMME reduction (Table 1). All 307 added reactions carried
flux and all 307 were retained through GIMME, producing a 17,269-reaction,
12-compartment endothelial lung-context model with the exact same 234 removed
reactions and 251/255 task outcomes as the lung model.
[Module corrections](../../files/pathways/endothelial/MATCHING.md)

---

## Discussion

Building a multi-compartment human metabolic reference requires separating
three concerns that earlier workflows conflated: where an enzyme is located,
whether its reaction direction is thermodynamically valid across compartments,
and whether local metabolite pools and transporters can sustain steady-state
flux.

First, **direction curation belongs before compartment expansion, and energy
gating belongs in every compartment.** Cytosol-only assays missed six real
energy-generating cycles across Human-GEM 2.1.1 and the uncurated THG build,
including an ER acetyl-CoA cycle inherited directly from Human-GEM and five
cell-membrane nucleotide cycles spawned by copying one reversible phosphatase
(`MAR02125`). An all-compartment gate alone would have stopped the membrane
cycles only by discarding the copy, and could not have touched the inherited ER
cycle. Making 60 reactions irreversible before expansion cleared all six
cycles with zero Essential-task regressions, and every rule-curated direction
that could be estimated is thermodynamically favourable. It also revealed that
Human-GEM's higher default-bounds biomass optimum (124.87 vs. 107.09) relies on
backwards-running phosphatases phosphorylating substrates from inorganic
phosphate without ATP, a defect that energy-cycle assays cannot detect because
it needs open boundaries. Reporting 107.09 alongside the four responsible
phosphatases makes that dependence explicit.

Second, **compartment placement and flux capability answer different biological
questions.** Only one in four β2 copies carries flux (1,073/4,380), with the
steepest deficits in newly introduced compartments (`a` and `v`) that lack
native water, phosphate, proton, and nucleotide pools. Our ceiling analysis
proves that putative transport gap filling cannot resolve this deficit: even
adding all 4,225 candidate PTRs leaves 2,282 copies blocked while breaking all
11 energy carriers. Keeping blocked copies in the reference while reporting
flux capability by class preserves experimental localization evidence and
pinpoints where missing organelle metabolite pools—rather than algorithmic gap
filling—limit flux.

Third, **experimentally curated Rhea transports improve biochemical fidelity
more than connectivity.** Placing 14 reviewed human transporters with explicit
ion coupling, physiological directions, and four new genes added no flux to
blocked β2 copies because half of the 105 reaction–membrane pairs were already
in Human-GEM and 40 lacked a metabolite pool on one side (70% of lysosomal
pairs). Expanding organelle-specific metabolite coverage—starting with the
lysosome—is therefore the clear prerequisite for increasing curated transport
connectivity.

Fourth, **reusable references make downstream specialization auditable.**
Pinning both bulk lung GIMME and the endothelial glycocalyx module to the same
SHA-256 reference let us trace every lung task failure cleanly to two
liver-specific enzymes (*AKR1D1* and *AKR1C4*), diagnose a subtle GPR defect
(`COX7B AND COX7B2` zeroing cytochrome c oxidase across all 604 samples), and
validate that a 307-reaction pathway extension can introduce a new compartment
(`gl`) with 100% flux capability and zero unconserved metabolites. Automated
screening of inherited GPR rules for tissue-restricted paralogs joined by `AND`
is a practical safeguard that should precede any expression-guided model
reduction.

---

## Limitations

Several limitations bound interpretation and guide the next release build:

1. **Energy-assay scope:** The all-compartment assay tested all 90 existing
   carrier–compartment pools out of 176 possible pairs (`16` MetaNetX carriers
   × `11` compartments); carriers lacking pools in a compartment cannot be
   assayed there. The assay detects energy-generating cycles that charge a
   listed carrier. It does not detect internal flux loops that dissipate
   nothing (type III loops [14]), futile ion cycles across membranes (H⁺ and Na⁺
   translocations were deliberately left uncurated), or infeasible directions
   that need open boundaries, such as the backwards phosphatases above. The
   reference has not been subjected to loopless or thermodynamics-based flux
   analysis [14, 15].
2. **Inferred UniProt directions:** 28 of the 35 UniProt-derived directions
   rest on curator inference or sequence similarity rather than experimental
   evidence, and 24 of all 60 curated reactions could not be checked
   thermodynamically. Four curated directions are doubtful. Cytosolic MTHFD1
   (`MAR04442`) and its mitochondrial copy (`MAR04444`) are restricted to NADP⁺
   oxidation, which is uphill at cellular NADPH/NADP⁺ and opposes the reductive
   cytosolic one-carbon flux observed in proliferating cells [17]. CBR1
   (`MAR08546`) is likewise restricted to NADP⁺ oxidation. Mitochondrial
   carnitine O-acetyltransferase (`MAR02593`) is near equilibrium and
   physiologically reversible. Reopening all four, together with the ER and
   peroxisomal CRAT copies, leaves the biomass optimum (107.09) and the
   all-compartment assay (`0/90`) unchanged, so these closures only remove flux
   routes. They are candidates to reopen in the next build; until then,
   analyses that need these routes should reopen them.
3. **Blocked copies in new compartments:** Large numbers of β2 copies remain
   blocked outside native compartments (notably in `a`, `v`, and `i`), so the
   reference represents compartmentalized enzyme evidence rather than a fully
   connected organelle network.
4. **Minor export annotation defects:** The Rhea stage wrote `RHEA:`-prefixed
   reaction IDs (instead of bare digits) and left the four newly added genes
   without UniProt/symbol annotations, causing three extra MEMOTE annotation
   failures relative to Human-GEM 2.1.1; compartments `a` and `v` also carry
   empty display names in the export. All are trivial code fixes queued for the
   next release rebuild.
5. **Tissue specificity and lumped chemistry:** Bulk GTEx lung combines
   heterogeneous cell types, and the endothelial variant was specialized using
   the same bulk lung cohort rather than sorted endothelial RNA-seq. Within the
   endothelial module, 102 reactions are lumped polymer bookkeeping on
   placeholder formulas rather than element-balanced chemistry.
6. **Two unresolved diagnostics:** Why ATP synthase (`MAR06916`) was dropped
   without preservation in the unadjusted lung run (despite being active in 48
   samples here), and the `2.2 × 10⁻⁷` GLPK bound residual on Full task 179,
   remain open.

---

## Methods

**Input model and benchmark execution.** The starting model was Human-GEM 2.1.1 [1]
patched by fixing both bounds of `MAR20193` to zero; without that patch,
VerifyModel task 21 becomes feasible. Reference reconstruction ran unattended
from a frozen configuration on a 64-core Linux server in ~2.5 hours, executing
β1 curation, direction curation, β2 expansion, Rhea transport placement, and
PTR-only gap filling in sequence (Human Database integration disabled).
[Benchmark settings](../benchmark_settings.json) ·
[Reference replay](../ws1/draft-v5-reference.md)

**Pre-expansion direction curation.** Applied to the β1 export before β2
expansion. Two chemical rules restrict (and reorient where written backwards)
O₂-consuming oxygenations and phosphate/pyrophosphate hydrolyses to their
oxidative or hydrolytic direction while leaving transmembrane H⁺/Na⁺-moving
reactions and all boundary reactions untouched. Frozen UniProt [2] physiological
directions linked through Rhea [7] (`configs/direction-evidence.json`, 2,848 Rhea
reactions) are applied only when every annotated protein in the reaction's GPR
rule agrees on a single direction. Any UniProt evidence code is accepted: of
the 35 directions applied, 7 are experimental (`ECO:0000269`), and 28 are
curator inference (`ECO:0000305`) or inferred from sequence similarity
(`ECO:0000250`). Every change is gated by biomass feasibility and the 57-task
Essential suite, with bisection rollback on failure.

**GO-based compartment placement (β2).** Frozen location evidence from UniProt,
GOA [18], and Reactome [19] is mapped from each supplied GO term (or exact name/synonym)
upward along `is_a` and `part_of` links in a frozen GO graph [3] to 11 configured
compartment targets (`a, c, e, g, i, l, m, n, r, v, x`), with an exact-term
alias mapping `GO:0005576` ("Secreted") to `e` without propagating to its
children. When a more specific target lies inside an enclosing target, the
enclosing target is dropped. Alternative enzymes (`OR`) contribute the union of
locations; required complex subunits (`AND`) require a shared target
compartment. Parent reactions are kept, mass- or charge-unbalanced parents are
excluded from copying, and equivalent existing reactions are deduplicated.
[β2 methods](../../docs/workflows/beta2.md)

**Transport curation and PTR gap filling.** The frozen Rhea catalogue
(`configs/rhea-transports-v2.json`, schema v2) extracts approved, balanced,
non-lipid-flip transport reactions from Rhea 141 linked to reviewed human
Swiss-Prot proteins with `ECO:0000269` evidence for both catalytic activity and
membrane localization across seven configured membranes and explicit UniProt
physiological direction. Distinct reaction–membrane pairs are grouped with `OR`
gene rules, checked for unique pool mapping and element/charge balance, and
gated against energy cycles in all compartments. Subsequent PTR-only gap
filling generates candidate single-solute transfers, evaluates blocked-reaction
coverage using temporary sources and sinks, selects transfers via mixed-integer
linear programming (MILP), verifies selections with sinks removed, and applies
the all-compartment energy gate. Flux capability is evaluated via the
validation blocked-reaction routine at a `10⁻⁴` flux cutoff under saved
exchange bounds. [Transport method](../../docs/workflows/gapfill-sink-milp.md)

**All-compartment energy-cycle assay.** The assay extends MEMOTE's
energy-generating-cycle test [4, 5], which uses the 16 MetaNetX [20] energy couples
and the cytosol only, to every compartment. Following MEMOTE, all boundary
reactions are closed and internal bounds are set to `[-1, 1]` or `[0, 1]` by
reversibility. For each compartment and couple, the carrier pools are the
compartment's metabolites whose MetaNetX annotations best match MEMOTE's
reference identifiers. A dissipation reaction (for ATP: ATP + H₂O → ADP + Pᵢ +
H⁺; for NADH: NADH → NAD⁺ + H⁺; analogously for the other couples) is added on
those pools with bounds `[0, 1]`, and its flux is maximized. Every partner of the
dissipation (uncharged carrier, water, protons, phosphate, acetate and similar)
is a pool in the assayed compartment. In the THG copy compartments (`a`, `v`),
one chemical can have several pools copied from different source pools. There,
partners are taken from the pool copied from the same source as the carrier,
otherwise from a native pool, otherwise from the compartment's only pool of
that chemical, and an equation already assayed under another source counts
once. Couples whose charged or uncharged form has no pool in a compartment are
not assayed there. Optima above `10⁻⁷` flag a cycle. For each
flagged cycle, a parsimonious FBA [13] solution at the maximum dissipation is
kept as a least-flux witness. The assay runs at β2 expansion, Rhea placement,
PTR gap filling, and final export, and was rerun on the downstream lung and
endothelial models (Gurobi 12.0.1; 90 assays per 11- or 12-compartment model,
all solved to optimality).

**Thermodynamic check of curated directions.** ΔrG′° and ΔrG′m (all reactants
at 1 mM except water) were estimated by component contribution [9] with
equilibrator-api 0.8.1 [10] (pH 7.5, ionic strength 0.25 M, pMg 3, 298.15 K)
for each curated reaction in its curated direction, mapping metabolites by
MetaNetX, ChEBI, then KEGG identifiers and leaving protons to the pH
transform. A direction is called favourable if ΔrG′m + 1.96σ < 0 and
unfavourable if ΔrG′m − 1.96σ > 0. A reaction is not estimable if a metabolite
is unmapped, the mapped equation does not balance, two isomers cannot be
distinguished, or σ exceeds 1000 kJ/mol (eQuilibrator's marker for groups
outside its decomposition). These estimates were not used by the curation
itself.

**Tissue-specific reduction and pathway extension.** GTEx v10 [16] bulk lung counts
(604 samples) were normalized to counts per million (CPM) with a 1 CPM activity
threshold; GPR rules were scored with `AND = min`, `OR = max`, and no penalty
for unmapped genes. GIMME [8] was solved once per sample under reference exchange
bounds requiring biomass feasibility, preserving 1,652 exchange/demand
reactions plus `MAR06914` and `MAR06916`, and aggregated via the union of
active reactions. For the endothelial variant, the corrected contractile
glycocalyx/cytoskeleton configuration (307 reactions, 220 metabolites,
compartment `gl`) was validated and appended before running the identical lung
GIMME workflow. [Lung config](draft-v5-results/lung-config.json) ·
[Endothelial config](draft-v5-results/endothelial-config.json)

**Solvers and validation.** Models were handled with COBRApy 0.31.1 [21].
Model-scale LPs used Gurobi 12.0.1 via optlang 1.9.1 [22]
pinned to two threads and `10⁻⁷` feasibility/optimality tolerances; GLPK
repeated the Essential and Full metabolic task suites. The VerifyModel,
Essential and Full task tables are Human-GEM's [1], in RAVEN format [23]. Any optimal solution
with primal bound or constraint residuals exceeding `10⁻⁷` is flagged as
unresolved. MEMOTE 0.17.0 [5] was run with matched settings (four threads, 10 s
timeout, `10⁻⁷` tolerances) on patched Human-GEM 2.1.1 and the THG exports.

---

## Data and Code Availability

The standalone THG package, frozen configuration files, evidence snapshots,
validation scripts, and figure-generation script
([plot_draft_v4.py](../scripts/plot_draft_v4.py)) are version-controlled in
this repository. Complete stage checksums, replay logs, and downstream JSON
summaries are archived in the supplementary directories linked below.
**[TODO before submission: public repository URL, archived release DOI (e.g.
Zenodo), and licence; deposit the reference, lung and endothelial SBML/JSON
models with their SHA-256 checksums.]**

## Supplementary Data

- **S1. Reference replay:** Stage counts, direction curation ledger, β2
  per-compartment copies, 14 placed Rhea transports, all-compartment energy
  denominators, and SHA-256 checksums.
  [draft-v5-reference.md](../ws1/draft-v5-reference.md)
- **S2. Downstream results:** All-compartment energy baseline, direction
  ablation, eight-model quality comparison, biomass reopening trace, metabolic
  task reports, transport-arm comparison, bulk lung GIMME and bile acid trace,
  endothelial module validation, MEMOTE comparison, and proton/fractional
  origins. [draft-v5-results](draft-v5-results/README.md)
- **S3. Prior analyses and PTR ceiling:** Unconstrained PTR ceiling experiment
  and earlier draft reviews. [PTR ceiling](draft-v4-results/ptr-ceiling/README.md) ·
  [Draft v3](draft-v3.md) · [Draft v2 review](draft-v2-review.md)
- **S4. Energy-cycle witnesses:** Every reaction carrying flux in the
  least-flux witness of the six detected cycles (model, cycle, maximum, flux,
  reversibility, gene rule, equation), with the copy-removal ablation and the
  downstream all-compartment assays.
  [cycle-witnesses.csv](draft-v5-results/energy-all-compartments/cycle-witnesses.csv) ·
  [README](draft-v5-results/energy-all-compartments/README.md)
- **S5. Gibbs energies of curated directions:** eQuilibrator ΔrG′° and ΔrG′m
  with uncertainty and verdict for all 60 curated reactions.
  [curated-deltag.csv](draft-v5-results/directions/curated-deltag.csv) ·
  [README](draft-v5-results/directions/README.md)

## References

1. Robinson JL, Kocabaş P, Wang H, Cholley PE, Cook D, Nilsson A, et al. An
   atlas of human metabolism. *Sci Signal*. 2020;13(624):eaaz1482.
   doi:10.1126/scisignal.aaz1482.
2. UniProt Consortium. UniProt: the Universal Protein Knowledgebase in 2025.
   *Nucleic Acids Res*. 2025;53(D1):D609–D617. doi:10.1093/nar/gkae1010.
3. Gene Ontology Consortium, Aleksander SA, Balhoff J, Carbon S, Cherry JM,
   Drabkin HJ, et al. The Gene Ontology knowledgebase in 2023. *Genetics*.
   2023;224(1):iyad031. doi:10.1093/genetics/iyad031.
4. Fritzemeier CJ, Hartleb D, Szappanos B, Papp B, Lercher MJ. Erroneous
   energy-generating cycles in published genome scale metabolic networks:
   identification and removal. *PLoS Comput Biol*. 2017;13(4):e1005494.
   doi:10.1371/journal.pcbi.1005494.
5. Lieven C, Beber ME, Olivier BG, Bergmann FT, Ataman M, Babaei P, et al.
   MEMOTE for standardized genome-scale metabolic model testing. *Nat
   Biotechnol*. 2020;38(3):272–276. doi:10.1038/s41587-020-0446-y.
6. Marin de Mas I, Herand H, Carrasco J, Nielsen LK, Johansson PI. A protocol
   for the automatic construction of highly curated genome-scale models of human
   metabolism. *Bioengineering (Basel)*. 2023;10(5):576.
   doi:10.3390/bioengineering10050576.
7. Bansal P, Morgat A, Axelsen KB, Muthukrishnan V, Coudert E, Aimo L, et al.
   Rhea, the reaction knowledgebase in 2022. *Nucleic Acids Res*.
   2022;50(D1):D693–D700. doi:10.1093/nar/gkab1016.
8. Becker SA, Palsson BO. Context-specific metabolic networks are consistent
   with experiments. *PLoS Comput Biol*. 2008;4(5):e1000082.
   doi:10.1371/journal.pcbi.1000082.
9. Noor E, Haraldsdóttir HS, Milo R, Fleming RMT. Consistent estimation of Gibbs
   energy using component contributions. *PLoS Comput Biol*. 2013;9(7):e1003098.
   doi:10.1371/journal.pcbi.1003098.
10. Beber ME, Gollub MG, Mozaffari D, Shebek KM, Flamholz AI, Milo R, et al.
    eQuilibrator 3.0: a database solution for thermodynamic constant estimation.
    *Nucleic Acids Res*. 2022;50(D1):D603–D609. doi:10.1093/nar/gkab1106.
11. Veech RL, Eggleston LV, Krebs HA. The redox state of free
    nicotinamide-adenine dinucleotide phosphate in the cytoplasm of rat liver.
    *Biochem J*. 1969;115(4):609–619. doi:10.1042/bj1150609a.
12. Williamson DH, Lund P, Krebs HA. The redox state of free
    nicotinamide-adenine dinucleotide in the cytoplasm and mitochondria of rat
    liver. *Biochem J*. 1967;103(2):514–527. doi:10.1042/bj1030514.
13. Lewis NE, Hixson KK, Conrad TM, Lerman JA, Charusanti P, Polpitiya AD, et
    al. Omic data from evolved *E. coli* are consistent with computed optimal
    growth from genome-scale models. *Mol Syst Biol*. 2010;6:390.
    doi:10.1038/msb.2010.47.
14. Schellenberger J, Lewis NE, Palsson BØ. Elimination of thermodynamically
    infeasible loops in steady-state metabolic models. *Biophys J*.
    2011;100(3):544–553. doi:10.1016/j.bpj.2010.12.3707.
15. Henry CS, Broadbelt LJ, Hatzimanikatis V. Thermodynamics-based metabolic
    flux analysis. *Biophys J*. 2007;92(5):1792–1805.
    doi:10.1529/biophysj.106.093138.
16. GTEx Consortium. The GTEx Consortium atlas of genetic regulatory effects
    across human tissues. *Science*. 2020;369(6509):1318–1330.
    doi:10.1126/science.aaz1776.
17. Ducker GS, Chen L, Morscher RJ, Ghergurovich JM, Esposito M, Teng X, et al.
    Reversal of cytosolic one-carbon flux compensates for loss of the
    mitochondrial folate pathway. *Cell Metab*. 2016;23(6):1140–1153.
    doi:10.1016/j.cmet.2016.04.016.
18. Huntley RP, Sawford T, Mutowo-Meullenet P, Shypitsyna A, Bonilla C, Martin
    MJ, et al. The GOA database: Gene Ontology annotation updates for 2015.
    *Nucleic Acids Res*. 2015;43(D1):D1057–D1063. doi:10.1093/nar/gku1113.
19. Milacic M, Beavers D, Conley P, Gong C, Gillespie M, Griss J, et al. The
    Reactome Pathway Knowledgebase 2024. *Nucleic Acids Res*.
    2024;52(D1):D672–D678. doi:10.1093/nar/gkad1025.
20. Moretti S, Tran VDT, Mehl F, Ibberson M, Pagni M. MetaNetX/MNXref: unified
    namespace for metabolites and biochemical reactions in the context of
    metabolic models. *Nucleic Acids Res*. 2021;49(D1):D570–D574.
    doi:10.1093/nar/gkaa992.
21. Ebrahim A, Lerman JA, Palsson BO, Hyduke DR. COBRApy: COnstraints-Based
    Reconstruction and Analysis for Python. *BMC Syst Biol*. 2013;7:74.
    doi:10.1186/1752-0509-7-74.
22. Jensen K, Cardoso JGR, Sonnenschein N. Optlang: an algebraic modeling
    language for mathematical optimization. *J Open Source Softw*.
    2017;2(9):139. doi:10.21105/joss.00139.
23. Wang H, Marcišauskas S, Sánchez BJ, Domenzain I, Hermansson D, Agren R, et
    al. RAVEN 2.0: a versatile toolbox for metabolic network reconstruction and
    a case study on *Streptomyces coelicolor*. *PLoS Comput Biol*.
    2018;14(10):e1006541. doi:10.1371/journal.pcbi.1006541.
