# Follow-up questions on the v8 reference (2026-12-16)

Six questions on the v8 reference. Each section gives the question, the method,
the numbers and what they mean for the manuscript. Each section also links to its
own folder, which holds the scripts, raw results and a detailed README. Nothing
in `src/` or the drafts was changed by these analyses.

| # | Question | Folder | Short answer |
|---|---|---|---|
| 1 | Blocked reactions compared with other models | [`blocked-comparison/`](blocked-comparison/README.md) | Human1 1,186 and Recon3D 0 fill the Table 1 gaps; opening exchanges changes nothing |
| 2 | Blocked reactions per compartment (supplementary figure) | [`blocked-comparison/`](blocked-comparison/README.md) | 85–97% blocked in the compartments THG adds, 8–28% in Human-GEM |
| 3 | Inflection point for PTRs | [`ptr-sweep/`](ptr-sweep/README.md) | About 150 PTRs (100–150), but only with a no-sink formulation; the current Stage 6 MILP stops at 57 |
| 4 | Why ~500 copies in inner mitochondria | [`inner-mitochondria/`](inner-mitochondria/README.md) | All 491 come from one GO mapping (`i` → GO:0005743); 93% duplicate `m`; none carries loopless flux |
| 5 | Minimum sinks to unblock the cell membrane | [`sinks/`](sinks/README.md) | 821; the membrane is a closed island, and cofactor pools are not the cause |
| 6 | Genes in the endothelial module (GL, CK) | [`endothelial-genes/`](endothelial-genes/README.md) | Yes: 98 reactions with GPRs and 60 IDs (+43 genes), but about half of the IDs are wrong |

The models are those of Table 1 in [draft 8](../draft-v8.md). "Flux-capable" uses
the project rule everywhere: `thg_protocol.analysis.consistency.blocked_reactions`,
which is COBRApy `find_blocked_reactions`, zero cutoff 1e-4, Gurobi at
tolerance 1e-7, with the model's default bounds. "Copies" are compartment
copies (`THG_mar…_<letter>_…`), counted as in Figure 3B, Figure 4C and S12.

---

## 1. Blocked reactions compared with other models

**Question.** How does the number of blocked reactions in THG compare with other
models?

**Method.** The analysis uses the same blocked-reaction call as Table 1 and
covers all eight Table 1 models. Each model is tested under two conditions:

- (a) the model's own default bounds;
- (b) every exchange, demand and sink opened to [-1000, 1000] with MEMOTE
  `open_boundaries`.

Condition (b) was added to check whether Recon3D's different medium explains
anything. There were 16 runs on rigs.

**Validation.** All six blocked counts already in Table 1 were reproduced
exactly. For v8, lung and endothelial, the blocked reaction IDs are also
identical to the archived validation reports.

| Model | Reactions | Blocked (default) | % | Blocked (all open) | Table 1 now |
|---|---:|---:|---:|---:|---:|
| THG-2023 | 20,677 | 5,022 | 24.3 | 5,022 | 5,022 |
| Human1 2022-06-21 | 13,070 | **1,186** | 9.1 | 1,186 | — |
| Patched Human-GEM 2.1.1 | 12,748 | 1,257 | 9.9 | 1,257 | 1,257 |
| Recon3D (BiGG) | 10,600 | **0** | 0.0 | 0 | — |
| Earlier THG build, uncurated (v4) | 17,184 | 4,379 | 25.5 | 4,379 | 4,379 |
| THG reference (v8) | 19,514 | 6,238 | 32.0 | 6,238 | 6,238 |
| Lung | 19,209 | 6,578 | 34.2 | 6,578 | 6,578 |
| Lung + endothelial | 19,516 | 6,571 | 33.7 | 6,571 | 6,571 |

**Findings.**

- **Opening the boundaries changes nothing, for any model.**
  - Every Human-GEM-derived model already has all exchanges open by default.
  - Recon3D has all 1,560 `EX_` exchanges open and 92 of its 101 `SK_` sinks
    open.
  - The blocked test runs FVA at `fraction_of_optimum = 0`, so the biomass
    objective plays no part.
  - The Table 1 caption gives "different biomass objective and default medium" as
    the reason for "—". That reason does not hold for the Blocked column. Human1
    can take **1,186** and Recon3D **0**.
- **Recon3D's 0 depends on its sink reactions.** With the 101 sinks closed, 183
  reactions are blocked: the 101 sinks plus 82 others (26 ER, 21 transports, 15
  boundary, 15 cytosol, 5 mitochondria). This is about 0.8%. Recon3D is
  distributed as a flux-consistent network with sinks that cover its dead ends.
  It therefore needs a footnote rather than a like-for-like comparison.
- **THG has more blocked reactions because it keeps blocked copies.** Earlier
  curated, pruned networks (Human-GEM, Recon3D) remove them. THG keeps blocked
  copies and Human Database reactions on purpose and reports them by class.
  - From v4 to v8, 1,859 more reactions are blocked. The largest increases are
    in ER (+359), cell membrane (+296), cytosol (+262) and nucleus (+231),
    mostly from Human Database reactions on created pools (1,731 of 2,123 are
    blocked).
  - Lung and endothelial have 340 and 333 more than v8, because extraction
    removes reactions that kept others flux-capable.
- **Caveat:** the test counts a reaction that carries flux only in an internal
  loop as flux-capable. Sections 4 and 5 show that this matters for the
  compartments THG adds.

**For the manuscript.** Fill in Human1 (1,186) and Recon3D (0, with a footnote
on its sinks) in Table 1. Fix the caption. One Blocked column is enough.

---

## 2. Blocked reactions per compartment (supplementary figure)

**Figure:** [`blocked-comparison/supplementary-blocked-reactions.svg`](blocked-comparison/supplementary-blocked-reactions.svg)
(and `.pdf`). This is for the supplement, not the main text.

**Compartment rule.**

- A reaction whose metabolites are all in one compartment belongs to that
  compartment.
- A reaction that spans two or more compartments is "Transport". The per-pair
  counts are in the JSON.
- Boundary reactions form their own class. Because of this, "Extracellular"
  here excludes exchanges, unlike the original validation reports.

Values are % blocked at default bounds; blocked/total counts are in the CSV.

| Compartment | THG-2023 | Human1 2022 | HG 2.1.1 | Recon3D | THG v4 | **THG v8** | Lung | Lung+endo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Cytosol | 20.0 | 15.0 | 15.2 | 0 | 16.8 | **22.2** | 26.1 | 26.0 |
| Extracellular | 46.4 | 0 | 0 | 0 | 44.3 | **50.2** | 50.4 | 50.4 |
| Mitochondria | 29.1 | 9.5 | 10.3 | 0 | 32.2 | **36.3** | 39.5 | 39.5 |
| Inner mitochondria | — | — | — | — | 90.0 | **90.4** | 90.4 | 90.4 |
| ER | 36.3 | 12.7 | 16.5 | 0 | 34.7 | **44.2** | 47.3 | 46.8 |
| Peroxisome | 29.2 | 14.5 | 14.6 | 0 | 24.9 | **33.0** | 40.0 | 40.0 |
| Lysosome | 30.4 | 8.4 | 8.0 | 0 | 26.8 | **40.9** | 41.3 | 41.3 |
| Golgi | 56.4 | 8.4 | 11.9 | 0 | 34.2 | **44.2** | 44.8 | 42.3 |
| Nucleus | 71.2 | 20.9 | 27.6 | 0 | 70.8 | **74.9** | 76.2 | 76.2 |
| Cell membrane | — | — | — | — | 84.5 | **90.7** | 90.5 | 90.5 |
| Vesicle | — | — | — | — | 96.9 | **97.5** | 97.4 | 97.4 |
| Glycocalyx | — | — | — | — | — | — | — | 0 (of 5) |
| Transport | 3.2 | 3.5 | 4.1 | 0 | 3.6 | **5.2** | 6.6 | 6.3 |
| Boundary | 9.6 | 9.9 | 9.8 | 0 | 9.7 | **9.4** | 10.4 | 10.0 |

"—" means the model has no reaction confined to that compartment. In Human-GEM,
`i` holds only H+ and Pi, which are used only by transports.

**Reading.**

- **Blocked reactions are concentrated where expansion creates or enlarges a
  compartment.**
  - The compartments THG adds (cell membrane, vesicle, the new
    inner-mitochondria reactions) are 85–97% blocked.
  - In the nucleus, extracellular space, ER and Golgi, the THG builds have
    roughly 3–5 times the Human-GEM share, or start from 0% in the
    extracellular space.
- **Native-like compartments change little.** Cytosol goes from 15% to 22% and
  transports from 4% to 5%. Boundary reactions stay at about 10% in all
  Human-GEM-derived models.
- THG-2023 shows the same pattern, with an even higher share in the Golgi (56%).
- The most often blocked transport pair is `c+e` in every model. In v8 it is
  followed by `c+l` and `c+m`.

---

## 3. Inflection point for putative transports (PTRs)

**Question.** How many PTRs is it reasonable to add?

**Method.** A budgeted MILP sweep. The Stage 6 MILP gets an extra constraint,
"at most k PTRs", for k from 5 to all. Each selection then goes through the
protocol's own steps:

- the all-compartment energy-cycle gate;
- verification without temporary sinks;
- removal of PTRs that carry no flux.

Recovered reactions are counted in total and by origin (copy, native, Human
Database, Rhea) and by compartment.

- **Inputs:** the pre-gap-filling model `load-gapfill-source/source.json` and
  the full candidate pool of 3,461 (3,399 addable).
- **Solver:** every MILP solved to a zero gap within 4 s.
- **Runtime:** about 7 min on rigs.

**The current formulation cannot go past 57.** The Stage 6 MILP credits a
target only if one PTR covers it with temporary sinks open. Only 290 of the
3,461 candidates do that, for 520 targets. So:

- the selection saturates at 126 PTRs for any budget of 126 or more;
- this reproduces v8 exactly: 126 selected, 69 inactive without sinks, 1
  rejected by the energy gate, 57 kept;
- the full-pool and 290-pool variants are identical.

A larger budget changes nothing.

**Extension (the "bundle" MILP).** All 3,399 addable PTRs are added first.
For each blocked target that can then carry flux, one LP finds a minimal set of
PTRs (a "bundle") that lets the target carry flux **without sinks**. This gives
1,330 bundles, sized 1 to 197 with a median of 4. The MILP then chooses whole
bundles under the same targets, the same penalty λ and budget k. Each bundle is
only one minimal solution per target, so this curve is a lower bound.

| Run | Active PTRs | Flux-capable copies (of 4,314) | Recovered reactions (copy/native/HDB/Rhea) | Energy gate |
|---|---:|---:|---|---|
| no PTRs | 0 | 1,013 (23.5%) | 0 | – |
| current Stage 6 (= v8) | 57 | 1,067 (24.7%) | 90 (54/35/1/0) | 1 rejected |
| bundle k = 25 | 25 | 1,049 | 85 (36/48/1/0) | clean |
| bundle k = 57 | 57 | 1,075 | 151 (62/85/4/0) | clean |
| bundle k = 100 | 100 | 1,189 | 279 (176/88/15/0) | clean |
| **bundle k = 150** | **150** | **1,226 (28.4%)** | **340 (213/97/28/2)** | **clean** |
| bundle k = 200 | 196 | 1,258 | 379 (245/101/30/3) | 3 rejected |
| bundle k = 400 | 397 | 1,389 | 539 | 3 rejected |
| bundle k = 800 | 791 | 1,579 | 757 | 8 rejected |
| bundle k = 1600 | 1,585 | 1,858 | 1,032 | 13 rejected |
| all addable | 2,494 | 1,925 (44.6%) | 1,113 (912/148/49/4) | 12 rejected |

Figure: [`ptr-sweep/ptr-sweep.svg`](ptr-sweep/ptr-sweep.svg). Every cycle the
gate rejects is the acetyl-CoA regeneration cycle (MAM01261), the same one that
appears when all candidates are added.

**Where the knee is.**

- **Marginal gain** is the number of reactions recovered per added active PTR:
  - about 4.6, falling to 1.8, up to 57 PTRs;
  - 1.1–1.4 up to 150;
  - **below 1 from 150 onwards, and it never recovers**;
  - below 0.5 beyond about 600.

  One segment, 57 → 75, spikes to 5.2, because 23 cheap PTRs into
  cell-membrane cofactor pools unlock 95 membrane copies.
- **Kneedle** (linear axes) puts the knee at k = 600, which is 60% of the
  ceiling. Treat this as an upper bound, not a target.
- **Energy-cycle onset:** k = 200 for the bundle MILP and k = 100 for the
  current one.

**Recommendation.** About **150 PTRs**, with 100–150 defensible, selected
without sinks. At 150:

- every added PTR still recovers at least one reaction on average;
- the energy gate rejects nothing;
- every selected PTR carries flux.

This gives 340 recovered reactions and 28.4% flux-capable copies, against 90
and 24.7% now. Beyond 150, each PTR is a hypothetical transport that recovers
less than one reaction. Beyond 600, it takes more than two PTRs to recover one
reaction.

**The formulation matters more than the count.** With the same 57 PTRs, the
bundle MILP recovers 151 reactions instead of 90. At 126 selections it recovers
307 instead of 90. Adopting this means changing Stage 6 and rebuilding, which
is a decision for the authors. In any case, all recommended PTRs are
hypothetical and need the same review as the current 57.

---

## 4. Inner-mitochondria reaction copies

**Question.** Why are there about 500 copies in inner mitochondria (`i`)? How many
were there before, and what do the original reactions and the copies do?

**Before and after.**

| Model | `i` metabolites | Native reactions touching `i` | Reactions entirely in `i` |
|---|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 2 (H+, Pi) | 56, all transmembrane | 0 |
| THG-2023 | 2 (H+, Pi) | 59, all transmembrane | 0 |
| THG draft-v4 … release | 663 | 56 | 491 (copies) |
| THG v8 reference | 727 | 56 | 540 (491 copies + 49 Human Database) |

**What the original reactions do.** In Human-GEM, `i` is the proton reservoir
of the intermembrane space and has no chemistry of its own.

- 48 of its reactions are c/i/m transports, mostly proton-coupled carriers.
- 8 are i/m membrane energetics: complexes I, III and IV, ATP synthase, H+ and
  Pi transport, and the NADPH:NAD+ transhydrogenase.
- All 56 remain in v8 and 48 carry flux.
- Expansion never copies them, because transports are excluded from copying.

**Where the 491 copies come from: one mapping.**

- `configs/reference.json` (`beta2.compartment_go_terms`) maps `i` →
  GO:0005743, *mitochondrial inner membrane*.
- The only evidence that resolves there is UniProt "Mitochondrion inner
  membrane" (SL-0168): 1,045 records for 179 genes. GOA and HPA contribute
  nothing.
- The mapping is inverted. UniProt "Mitochondrion intermembrane space"
  (GO:0005758, 14 genes) resolves to `m`, while inner-membrane proteins, whose
  active sites are mostly on the matrix face, go to the intermembrane-space
  proton compartment.
- The number is stable: 491 in every build from draft-v4 to v8. The expansion
  plan has 596 `i` rows, 491 `create` and 105 `retain`.

**What the copies do.**

- **Genes.** 54 genes produce copies, and four groups account for 394 of the
  491:
  - six β-oxidation and carnitine-shuttle enzymes: HADHA 105, ACADVL 84,
    CPT2 65, CRAT 65, ACAD9 57 and HADHB 53, giving 223;
  - seven cytochromes P450 (CYP1A1, CYP2E1, CYP27A1, CYP2U1, CYP11A1/B1/B2),
    giving 117;
  - THEM4, giving 27;
  - HIGD2A, giving 27. HIGD2A is a complex IV assembly factor that Human-GEM
    lists in the gene rule of the cytosolic HACD dehydratases, so this is an
    inherited oddity.
- **Parents:** 279 from matrix (`m`) reactions, 188 from cytosol (`c`), 21 from
  ER (`r`).
- **Subsystems:** fatty acid oxidation, carnitine shuttle, β-oxidation,
  xenobiotics, bile acid synthesis and acyl-CoA hydrolysis.
- **Duplication:** 456 of the 491 (93%) duplicate chemistry the model already has
  in `m`, either because the parent is an `m` reaction or because the same gene
  also plans an `m` copy. Only 35 have no matrix version.

**Why only 50 carry flux, and why even those don't count.**

- Each copy runs on new `i` pools, 725 `THG_*_i_*` metabolites, and no
  reaction connects any of them to another compartment.
- FVA finds 50 copies flux-capable, the same as S12.
- A loopless FVA (cycle-free flux, Gurobi) finds **none**. All 50 carry flux
  only through thermodynamically infeasible internal cycles.
- The 49 Human Database reactions in `i` have the same origin and the same
  problem.

| Copy | Parent | Gene | Status |
|---|---|---|---|
| `THG_mar01556_i_…` | MAR01556 carnitine transferase (m) | CPT2 | loop flux only |
| `THG_mar03108_i_…` | MAR03108 trifunctional enzyme (m) | HADHA | β-oxidation duplicated in `i` |
| `THG_mar20029_i_…` | MAR20029 myristate ω-1 hydroxylase (r) | CYP2E1 | ER P450 with a minor inner-membrane entry |
| `THG_mar02193_i_…` | MAR02193 HACD dehydratase (c) | HIGD2A | inherited GPR quirk |

**Recommendation.**

- **Fix (needs a rebuild):** stop GO:0005743 from creating internal copies in
  `i`. Either resolve it to `m`, or point `i` at GO:0005758 and exclude it from
  expansion. This removes the 491 copies and the 49 Human Database `i`
  reactions. At most 35 would become new `m` copies.
- **If v8 stays as built,** state in the text that:
  - the 491 copies come from one UniProt location;
  - 93% duplicate matrix chemistry;
  - none carries loopless flux.
- **Figure label:** do **not** relabel `i` "Mitochondrial inner membrane" (the
  open figure item). In the model's chemistry it is the intermembrane-space
  proton pool. Use "Inner mitochondria (i; intermembrane-space proton
  compartment)", and state the GO:0005743 mapping in Methods.

---

## 5. Minimum sinks to unblock the cell membrane

**Question.** What is the minimum number of sink reactions that unblocks the
cell membrane? The starting point is a sink on every metabolite that has only
one reaction. First the membrane alone, then per compartment.

**Method.**

- Sinks are `SINK_<met>`, reversible at [-1000, 1000]. A consume-only variant
  uses [0, 1000].
- A faster flux engine gives the same answer as the project's
  `blocked_reactions`: 6,238 = 6,238 blocked on the reference, 6,273 = 6,273
  with the membrane singleton sinks. It also reproduces S12: 45 of 546 membrane
  copies are flux-capable.
- **Minimum sets** come from a Gurobi MILP: one binary per candidate sink, with
  every target required to carry |v| ≥ 0.01. Every minimum set was re-checked
  with the exact engine.

### Part A: cell membrane (`a`)

The membrane has 1,146 metabolites and 842 reactions (546 copies, 292 Human
Database reactions, 4 PTRs). There are 710 singletons (metabolites in one
reaction), 308 metabolites that can only be produced and 271 that can only be
consumed: 787 dead ends in all. Iterating exposes no new dead ends.

| Sinks on membrane metabolites | Sinks | Copies flux-capable (of 546) | All membrane reactions (of 842) |
|---|---:|---:|---:|
| none | 0 | 45 | 82 |
| cofactors H2O, Pi, H+, ATP, ADP | 5 | 86 | 127 |
| 12 cofactors (+ NAD(P)(H), CoA, O2, CO2) | 12 | 88 | 130 |
| best 12 of any kind (MILP) | 12 | – | 227 |
| singletons | 710 | 214 | 406 |
| dead ends | 787 | 433 | 697 |
| **minimum set (proven optimal)** | **821** | **546** | **842** |
| any set as consume-only sinks | – | 45 | 82 |

- **The minimum is 821 sinks.** That is all 787 dead ends plus 34 metabolites in
  short chains with no source, such as GSH/GSSG, CTP, dTTP, choline, VLDL
  remnant and fatty acids. Of the 12 cofactors, only Pi and O2 are needed.
- **The last reaction alone costs about 35 sinks.** It is a lumped
  protein-synthesis copy (`THG_mar05164_a_…`) with 46 metabolites, mostly
  charged tRNAs.
- **Budget curve:**

  | Sinks | 5 | 12 | 25 | 50 | 100 | 200 | 400 | 600 | 800 | 821 |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
  | Targets unblocked | 117 | 145 | 184 | 241 | 320 | 420 | 568 | 668 | 759 | 760 |

  There is no small set that does most of the work.

**Why the membrane is blocked.**

- 838 of the 842 membrane reactions use only membrane metabolites, confirmed
  directly on the v8 model. The only 4 links out are gap-fill PTRs: a bile-acid
  aldehyde (r↔a↔e) and VLDL remnant (r↔a↔v).
- With those 4 closed, 78 of the 82 flux-capable membrane reactions stay
  flux-capable. In a closed subnetwork that can only be internal cycles:
  - 13 pairs of the same equation, written once irreversible and once
    reversible;
  - nucleotide-kinase and creatine-kinase loops.
- So the 8.2% "flux-capable" share in S12 is loop flux.
- Consume-only sinks unblock nothing, even on all 1,146 metabolites, because
  nothing flows into the membrane.
- **The draft's explanation needs changing.** It says the membrane lacks
  native pools of water, phosphate, protons, ATP and ADP. Sinks on exactly
  those 5 add only 41 copies. The real gap is missing transports: each copied
  reaction needs its own substrates and products, so the minimum is close to one
  sink per blocked reaction.

**Energy and leaks.**

- Biomass stays 168.27 for every sink set, and 0 with exchanges closed, so the
  sinks feed nothing outside the membrane.
- The protocol's all-compartment energy assay passes, but only because it closes
  the sinks.
- With the sinks left open, up to 10 energy couples can be charged for free
  inside the membrane: ATP, CTP, GTP, UTP, ITP, NADH, NADPH, FADH2, acetyl-CoA
  and glutamate.
- Nothing leaks elsewhere today, but these would become real leaks if the
  membrane were connected by transports.

### Part B: per compartment

Sinks are placed only on metabolites of the compartment. All minimum MILPs
solved to optimality and were validated.

| Compartment | Singletons / dead ends | Copies flux-capable: base → singleton sinks → ceiling | Targets | **Min. sinks** | Most-connected sinks in the minimum set |
|---|---|---|---:|---:|---|
| Cell membrane | 710 / 787 | 45 → 214 → 546 (of 546) | 760 | **821** | Pi, O2, UDP-galactose, H2O2 |
| Vesicle | 459 / 575 | 12 → 116 → 386 (of 386) | 472 | **581** | Pi, ADP, GlcNAc, sulfate |
| Inner mitochondria | 467 / 500 | 50 → 183 → 491 (of 491) | 489 | **518** | O2, ADP, glutamate, H2O2 |
| Nucleus | 742 / 832 | 70 → 284 → 467 (of 467) | 686 | **844** | GlcNAc, GalNAc, amino acids |
| Lysosome | 306 / 318 | 14 → 87 → 100 (of 100) | 259 | **314** | NH3, PIP2, ethanolamine |
| Golgi | 351 / 372 | 55 → 148 → 180 (of 180) | 281 | **373** | CMP, NAD+, NADP+ |
| Cytosol | 896 / 959 | 59 → 109 → 166 (of 166) | 893 | **970** | tRNA(met), nitrate, cGAMP |
| Mitochondria | 631 / 675 | 164 → 431 → 572 (of 572) | 630 | **683** | FADH2, Neu5Ac, thioredoxin |
| Extracellular | 378 / 423 | 132 → 311 → 366 (of 366) | 463 | **551** | Na+, GS-conjugates, K+ |
| ER | 1,015 / 1,084 | 306 → 597 → 738 (of 738) | 942 | **1,085** | amino acids |
| Peroxisome | 304 / 328 | 160 → 274 → 302 (of 302) | 301 | **341** | acetamidopropanal, C18:1-CoA |

- Every compartment needs 1.06–1.33 sinks per unblocked reaction, and singletons
  make up most of each minimum set.
- **Global run:** with sinks on all 6,259 singletons, flux-capable copies rise
  from 1,067 to 2,763 of 4,314. With all 6,853 dead-end sinks, they rise to
  3,737.
- The membrane numbers are identical in the global run, which again shows that
  it is isolated.

**Caveats.**

- Sinks are a diagnostic, not a fix. "Flux-capable with sinks" means only that
  a reaction is not structurally isolated.
- One transport per metabolite would need about as many reactions as one sink
  per metabolite.
- Extracellular sinks act like extra exchanges.
- The budget MILPs for small k hit their time limits, so those points are not
  proven optimal.

---

## 6. Genes in the endothelial module (glycocalyx GL, cytoskeleton CK)

**Question.** Is there gene information in the endothelial module?

**Answer.** Yes. 98 of the 307 module reactions carry a GPR, using 60 distinct
Ensembl IDs. The config has a `gpr` key on 118 reactions, but on 20 of them it
is an empty string.

| | GL | CK | Shared transport |
|---|---:|---:|---:|
| Reactions | 234 | 16 | 57 |
| Lumped / non-lumped | 98 / 136 | 4 / 12 | 0 / 57 |
| With GPR | 88 (84 lumped) | 10 | 0 |
| With EC number | 106 | 11 | 0 |
| GPR structure | 65 single, 22 OR, 1 AND | 9 single, 1 OR | – |
| Distinct genes | 51 | 10 | – |
| Already in v8 / new | 15 / 36 | 3 / 7 | – |

CK is every reaction whose subsystem starts with "Cytoskeleton". Shared transport
is the amino acid, cofactor, ion, solvent, waste and GPI-precursor transports. GL
is everything else. GL GPR coverage by step:

- 16/16 on chain elongation and 20/20 on sulfation;
- 35/35 on editing, shedding and degradation;
- 13/16 on core-protein synthesis;
- 4/91 on trafficking and assembly;
- 0/56 on demand reactions.

**New genes.** The 43 module IDs absent from the v8 reference are exactly the
genes the endothelial model adds: 3,191 → 3,234. Every GPR resolves to a gene
object, but none of the 43 new gene objects has a symbol annotation.

**About half of the IDs are wrong.** Checked against GENCODE v39 symbols:

- 24 fit their reaction and 4 are loose matches;
- 26 are real but unrelated genes;
- 5 are not in GENCODE v39;
- 1 is the literal placeholder `ENSG000001XXXXXX`, on the 5 NG2 reactions.

Examples of wrong IDs:

| Intended gene | ID points to |
|---|---|
| SDC2 | CDKN2B (`ENSG00000147883`, checked) |
| GPC1 | GOLM1 |
| CSPG4 (NG2) | SEZ6L2 |
| EXT1 / EXT2 | TRAPPC5 / RFC4 |
| NDST1 | NEXN |
| CHSY1 | ST6GAL2 |
| CHST15 | FGF16 |
| ADAMTS4 | ADIPOR1 (9 reactions) |
| hyaluronan synthase | IRF2BP2 |
| tubulin | RAB7A |
| MYL9 | CD40 |
| OGT | RMDN2 |
| PPP1R12A | SH3GL2 |

- **50 of the 98 GPR reactions have only wrong, missing or placeholder genes.**
- **Correct IDs:** SDC1, SDC4, HSPG2, VCAN, BGN, DCN, LUM, FMOD, SRGN, ACAN,
  ACTB, TUBB, VIM, MYLK, SULF2, HPSE, HS2ST1, HS6ST1, CSGALNACT1, HAS1, HAS2,
  HYAL2 and ADAM17.
- [`endothelial-genes/genes.csv`](endothelial-genes/genes.csv) gives the
  expected symbol and Ensembl ID for each wrong one.

**Effect on the model: none.**

- All 307 module reactions were preserved (`policy-preserved`), so the GPRs did
  not decide which reactions the model contains.
- The GIMME expression input (2,861 genes) contains none of the 43 new genes,
  and not ACTB.
- Over the 604 samples, the 98 GPR reactions were:
  - 66 `unknown` (unpenalized);
  - 9 `partial`;
  - 23 measured, from reference genes only.

  Only the 9 HPSE reactions fell below 1 CPM, and only in 2 samples.
- Separate, pipeline-wide gap: 347 of the 3,208 v8 reference genes are missing
  from the expression input, 248 of which are in GTEx.

**Expression.** CPM recomputed from the raw GTEx lung file reproduces the
pipeline exactly.

- 51 of the 54 resolvable genes have a median of at least 1 CPM. Below the
  threshold are MMP13, NKX6-2 and FGF16; the last two are wrong IDs.
- The correct core-protein genes are highly expressed: DCN 1,520, VIM 795,
  BGN 794, LUM 616, HSPG2 262, SDC4 234, SDC1 103 and ACTB 4,455 CPM.
- So are the intended genes behind several wrong IDs: SDC2 80, GPC1 62,
  CSPG4 104, NDST1 169, MYL9 552 and OGT 411 CPM.
- If the expression input were extended to the new genes, the wrong IDs would
  start to drive penalties.

**Gaps.**

- **No GPR on some core steps:** betaglycan core (TGFBR3, 140 CPM), GPI anchor
  synthesis and GPI attachment.
- **Trafficking and assembly:** 87 of 91 reactions have no GPR. This is
  expected for lumped steps.
- **35 canonical genes are in neither the module nor the reference,** including
  SDC2/3, GPC1/3/4/6, TGFBR3, CSPG4, CD44, MMP2/9/14, MYH9/10, MYL9, ROCK1/2,
  PPP1R12A and RHOA.
- **38 are in Human-GEM but unused by the module,** including EXT1/2, NDST1/2,
  CHSY1, the CHSTs, XYLT1/2 and B4GALT7. The correct IDs for most of the wrong
  GPR genes are therefore already in the reference.
- **No GAG linkage-tetrasaccharide step:** chains are elongated directly on the
  core protein.
- **Contraction** is a single MLCK reaction. Myosin heavy chain, ROCK and RhoA
  are absent.

**For the manuscript.** Don't present the module's GPRs as gene evidence until
the IDs are corrected. A correction does not change the model's reactions,
because they are preserved. It would only matter for GIMME scoring if the
expression input were extended.

---

## Decisions for the authors

1. **Rebuild or disclose.**
   - Fixing the `i` mapping (section 4) or switching Stage 6 to a no-sink
     bundle formulation (section 3) each needs a rebuild of about 13 h. Both
     could go into one rebuild.
   - The alternative is to keep v8 as built and report these as limitations.
2. **Text changes needed either way.**
   - Table 1: Human1 1,186 and Recon3D 0 with a footnote; fix the caption
     (section 1).
   - Replace the cell-membrane explanation, "lacks native pools of water,
     phosphate, protons, ATP and ADP", with "an isolated compartment whose only
     links are 4 PTRs; its flux-capable reactions run in internal loops"
     (section 5).
   - Do not relabel `i` "Mitochondrial inner membrane" (section 4).
   - Note that flux capability includes loop flux. The 50 `i` copies and 78 of
     the 82 membrane reactions carry loop flux only.
3. **Endothelial GPR IDs.** Correct them from `endothelial-genes/genes.csv`, or
   state that the module's GPRs are unverified (section 6).
4. **Supplementary figures.** Use the per-compartment blocked figure (section
   2). The PTR curve (section 3) and the sink budget curve (section 5) could
   also go in the supplement.
