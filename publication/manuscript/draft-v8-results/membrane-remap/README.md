# Cell membrane (`a`) and vesicle (`v`) placement: remap simulation (v8 reference)

Status 2026-12-18. This is an exploratory analysis. Nothing in `src/`,
`configs/` or the drafts was changed.

**Question.** The v8 reference has a cell-membrane compartment `a` with 546
reaction copies. Only 45 of them are flux-capable, and these run only in
internal loops. Unblocking `a` takes 821 sinks (`../sinks/`) or about 2,000 PTRs
(`../ptr-sweep/`). Hypothesis: a membrane-bound enzyme acts on the cytosolic or
the extracellular face of the membrane, so the isolated `a` pool is a placement
design problem rather than a gap. Neither Human-GEM nor THG-2023 has an `a`
compartment. What would change if plasma-membrane evidence placed the reaction
in `c` or in `e` instead? The vesicle compartment `v` (386 copies, 12
flux-capable) is checked the same way, as a secondary question.

Model: `runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json`
(sha256 `84f03554…`; 19,514 reactions, 13,276 flux-capable, biomass 168.27).

## 1. Where the `a` reactions come from

### Copies (546)

- **Expansion plan.** `generate-expansion-plan` has 776 rows targeting `a`. Of
  these, 546 are `create`. The other 230 are `retain`, because they are
  identical to another `a` copy (`equivalent-existing-reaction`). All rows have
  `location = "cell membrane"` and `reaction_class = internal`. Every copy is a
  one-compartment reaction moved wholesale into `a`.
- **Evidence.** All evidence is **UniProt subcellular location**, release
  2026_02. The v8 resolution file holds 26,725 records, and every one is
  `source = uniprot`. There are no GOA records, although `location_sources`
  lists `goa`, and there are no HPA records. `configs/reference.json` maps `a`
  to **GO:0005886, plasma membrane**. Nineteen UniProt SL terms that resolve
  under GO:0005886 drive copies:

  | UniProt location (SL) | GO | Copies |
  |---|---|---|
  | Cell membrane (SL-0039) | GO:0005886 | 509 |
  | Apical cell membrane (SL-0015) | GO:0016324 | 95 |
  | Membrane, caveola | GO:0005901 | 53 |
  | Cell projection, ruffle membrane | GO:0032587 | 43 |
  | Basolateral cell membrane | GO:0016323 | 27 |
  | Others (sarcolemma, synaptic, cilium, …) | | ≤19 each |

  A copy can have several terms, so the column does not sum to 546. For 353
  copies the only term is plain "Cell membrane".
- **Genes.** 214 located genes drive the copies. The acyl-CoA synthetases
  dominate: SLC27A2 (80), ACSL5 (69), ACSL4 (68) and ACSBG1 (64). Next come
  ALDH3B1 (31), B4GALT1 (27), THEM4 (27), AOC1/2/3 (about 23 each) and COMT
  (20). Some of these genes also have other locations: for 246 copies a driving
  gene is also listed as cytosolic, for 72 as extracellular, for 67 as both,
  and for 161 as neither.
- **Parent compartment.** This is the compartment of the reaction that was
  copied.

  | Parent | c | e | g | l | m | r | x | n |
  |---|---|---|---|---|---|---|---|---|
  | Copies | 377 | 47 | 34 | 31 | 28 | 12 | 11 | 6 |

  The `e` parents are ectoenzymes such as ENTPD1/2/3/8, LPL, NEU3, SI and
  ACE2. The `g` parents are mostly B4GALT1 (keratan sulfate). The `l` parents
  are cathepsins and hyaluronidases.
- **Flux.** 484 of the 546 parents are flux-capable in the reference, but only
  45 of the copies are. The copies are blocked only because they sit in `a`.

### Other reactions touching `a` (296)

- **Human Database: 292 reactions** (`THG_RHEA_*_a`), 33 of them flux-capable.
  The same UniProt cell-membrane evidence placed them; there are 883 records
  with membrane `a`. They brought 351 new pools into `a`: 300 new ChEBI species
  and 51 copied ones.
- **Gap-fill PTRs: 4.** These are the only links out of `a`: MAM00751 to r and
  e, and MAM03146 to r and v.
- **Rhea transports: none.** There are 1,335 Rhea transport records with
  cell-membrane evidence, and all of them were placed as **c↔e** transports
  (271 reactions with sides `ec`). The transport step already treats the
  plasma membrane as the c|e boundary. Only enzyme placement creates the `a`
  compartment.

`copies-a.csv` has one row per copy with the parent, parent compartment, GPR,
located genes, UniProt terms, SL IDs and GO terms. It also gives every
variant's outcome, the reaction the copy merged into, and the flux status after
the remap.

## 2. Method

### Placement variants

`membrane_remap.py` applies the rule `remaplib.plan_variant`. Every reaction
touching the source compartment gets a target compartment.

| Variant | Rule |
|---|---|
| `a_to_c` | every `a` reaction to c |
| `a_to_e` | every `a` reaction to e |
| `a_best` | copy to its parent's side if the parent is in c or e. Other parents (122 copies) are **flagged** and placed in c. Reactions without a parent (Human Database, PTRs) go to whichever of c or e already holds more of their metabolites; ties go to c |
| `a_parent` | reference point: every copy goes back to its parent compartment, which is the same as never expanding into `a`. Other reactions as in `a_best` |
| `v_to_c` | every `v` reaction to c |
| `v_parent` | `v` copies to their parent compartment; other reactions to c |

### Metabolite mapping

Each `a` (or `v`) metabolite is mapped by the model's base-id convention:

- Human-GEM stem `MAMxxxxx` + target letter, either native `MAMxxxxx<T>` or a
  generated pool `THG_mamxxxxx…_<T>_<hash>`. The stem is taken from the ID or
  from `thg_source_metabolite`.
- For Human Database pools: the same ChEBI ID in T.

In both cases formula and charge must agree. A metabolite with no match becomes
a new pool in T.

### Reaction outcomes

Each remapped reaction is compared on its normalized stoichiometry, using
`curation.beta2._stoich_key`:

- **merge-existing**: the same reaction already exists outside the source
  compartment (often the parent itself). Its GPR is OR-ed into the existing
  reaction.
- **merge-existing-narrower**: the same reaction exists, but the moved one
  would open a direction the existing one forbids. As in
  `generate_expansion_plan`, it is not added.
- **duplicate**: the same as an earlier moved reaction. Directions are united
  and GPRs joined.
- **vanishes**: the stoichiometry cancels.
- **new**: a new reaction in the target compartment.

### Checks

`evaluate.py` builds each model (`remaplib.build_variant`) and runs these
checks on it:

- `consistency.blocked_reactions`, which is COBRA FVA at default bounds with
  cutoff 1e-4. The solver is pinned as in `publication/ws1/run_build.py`:
  Gurobi with tolerances 1e-7. The result is cross-checked with the exact fast
  engine in `../sinks/sinklib.py`, and the two **agree in all 7 models**.
- biomass (MAR13082) at default bounds;
- the all-compartment energy-cycle assay `validation.energy_cycles(model, "all")`;
- `analysis.leakage.metabolite_leaks`, run with all boundaries closed.

**Where it ran.** The checks ran on rigs, 2026-12-18, in
`~/analyses-20261218/membrane-remap`. Seven models ran in parallel, each with
2 FVA processes and 2 threads; each took about 13 min. The rigs SHA-256 sums
are in `rigs/SHA256SUMS-rigs.txt`, and the plans run there were identical to
the local ones.

### Terms used in the results

- **Functional after remap**: a moved reaction is functional if it is now
  flux-capable itself (new or duplicate), or if the reaction it merged into is
  flux-capable.
- **Gain outside**: reactions that were not moved and were blocked in the
  reference, but are now flux-capable.

## 3. Results: cell membrane

### Outcome per reaction (842 = 546 copies + 292 Human DB + 4 PTRs)

| Variant | Copies merge (into parent) | Copies dup | Copies new | Human DB merge / new | PTR | Metabolites → existing / new pool |
|---|---|---|---|---|---|---|
| a_to_c | 474 (377) | 0 | 72 | 112 / 180 | 4 new | 919 / 227 (of 1,146) |
| a_to_e | 229 (47) | 6 | 311 | 8 / 284 | 3 new, 1 vanishes | 646 / 500 |
| a_best | 501 (424) | 0 | 45 | 116 / 176 | 4 new | 1,026 / 204 (1,230 metabolite–side pairs) |
| a_parent | 546 (546) | 0 | 0 | 116 / 176 | 4 new | – |

"Merge" includes merge-existing-narrower: 12, 1, 6 and 0 copies in the four
rows. In `a_to_c`, all 377 c-parent copies fold back into their parent. The
47 e-parent and 122 other copies either merge into an existing c version
(97) or become new in c (72).

### Flux, energy and biomass

The reference has 19,514 reactions, 13,276 of them flux-capable.

| Model | Reactions | Flux-capable (Δ) | Blocked | Moved functional / 842 | Copies functional / 546 | New reactions flux-capable | Gain outside | Biomass | Energy (all comp.) | Leaks |
|---|---|---|---|---|---|---|---|---|---|---|
| reference | 19,514 | 13,276 | 6,238 | 82 | 45 | – | – | 168.272 | pass (99 assays) | 0 / 0 |
| a_to_c | 18,928 | 13,316 (+40) | 5,612 | 529 | 427 | 95 / 256 | 27 | 168.272 | pass (89) | 0 / 0 |
| a_to_e | 19,270 | 13,463 (+187) | 5,807 | 403 | 316 | 237 / 598 | 32 | 168.272 | pass (89) | 0 / 0 |
| a_best | 18,897 | 13,303 (+27) | 5,594 | 547 | 444 | 76 / 225 | 33 | 168.272 | pass (89) | 0 / 0 |
| a_parent | 18,852 | 13,293 (+17) | 5,559 | 590 | 487 | 66 / 180 | 33 | 168.272 | pass (89) | 0 / 0 |

Notes on the table:

- There are 10 fewer energy assays because compartment `a` and its assays no
  longer exist.
- No reaction outside the moved set became blocked in any variant.
- No gene is lost: all 3,208 genes still have reactions, because the GPRs of
  merged reactions are OR-ed into the reaction they merged into.
- No remap creates an energy-generating cycle or a metabolite leak, and biomass
  is unchanged.

**Per-copy functional counts.**

- `a_best`: 375 of the 424 copies with a c or e parent are functional (49 are
  blocked because their parent is). Of the 122 flagged copies, 69 are
  functional; the other 53 are not. For example, 26 B4GALT1 keratan-sulfate
  copies are new in c and blocked.
- `a_to_c`: 328 of 377 c-parent copies and 30 of 47 e-parent copies are
  functional.

**`a_to_e` gains the most flux, but for the wrong reason.**

- 269 cytosolic-parent copies, chiefly acyl-CoA synthetases and THEM4, become
  new **extracellular** reactions.
- 204 of its 311 new copies use extracellular ATP, ADP, AMP, CoA or NAD(P)(H).
  These run on the model's extracellular cofactor exchanges.
- Those cofactor-using copies account for 106 of the 154 new extracellular
  copies that are flux-capable.
- It also creates 500 new extracellular pools.

### What moving the copies does

Moving them does not add new chemistry. **What it removes** is 586–662
redundant reactions under `a_to_c`, `a_best` and `a_parent` (the drop in
reactions in the table; 244 under `a_to_e`). What it changes is that 427–487
copies become functional, or rather that their chemistry is represented by a
flux-capable reaction. Today that number is 45.

The Human Database reactions of `a` gain least:

- 98–99 of 292 are functional after the c-side or best-side remap. 62–63 of
  these are new flux-capable reactions in c.
- About 114–117 new Human Database reactions in c stay blocked. They use the
  198–227 new c pools (ChEBI species not otherwise in the model).

Their blockage is a pool-coverage problem, not a placement problem.

**Compared with sinks and PTRs:**

- Remapping gives 444–487 functional copies with **no** added sinks or PTRs.
- Sinks need 821 to make all 546 copies flux-capable, and the copies then
  carry flux only through the sinks.
- PTRs need about 2,000 to reach 465 copies.

## 4. Results: vesicle (secondary)

`v` has 767 metabolites and 489 reactions. These are 386 copies, 91 Human
Database reactions, 10 Rhea transports and 2 PTRs; 17 of the reactions are
flux-capable.

- **Parents:** c 268, l 80, e 21, r 8, and 9 others.
- **Driving UniProt terms:** Melanosome (116 copies), Cytoplasmic vesicle (74),
  Extracellular vesicle (59), Cortical granule (57) and Early endosome membrane
  (55), all under GO:0031982.
- **Genes:** FASN (69), ACSBG1 (64), HEXB/HEXD (56 each), TPP1 and cathepsins.
  These are typical proteomics hits in exosomes and melanosomes, not vesicle
  enzymes.

| Model | Copies merge (into parent) / new | Human DB merge / new | Rhea transports | Flux-capable (Δ) | Copies functional / 386 | Biomass | Energy | Leaks |
|---|---|---|---|---|---|---|---|---|
| reference | – | – | – | 13,276 | 12 | 168.272 | pass (99) | 0 |
| v_to_c | 364 (268) / 22 | 16 / 75 | 10 vanish (v↔c) | 13,311 (+35) | 295 | 168.272 | pass (92) | 0 |
| v_parent | 386 (386) / 0 | 16 / 75 | 10 vanish | 13,295 (+19) | 358 | 168.272 | pass (92) | 0 |

Two transporter genes lose their only reaction: ENSG00000053918 and
ENSG00000165915. Their v↔c Rhea transports vanish. `v` is the same design
problem as `a`: under `v_to_c`, 364 of its 386 copies (94%) are identical to a
reaction that already exists in c.

## 5. Recommendation

**Do not create a separate plasma-membrane compartment.** Treat plasma-membrane
evidence (GO:0005886 and its descendants) as evidence for the side the reaction
already occupies, that is, the `a_best` rule:

- **c or e parent (424 of 546 copies).** No copy. The evidence confirms the
  existing c or e reaction; its gene goes into that reaction's GPR. This
  matches how the protocol already places Rhea transports with cell-membrane
  evidence (c↔e) and how Human-GEM and THG-2023 treat these enzymes. The result
  is identical to `a_parent` for these copies.
- **Any other parent (122 copies).** Report it as a location conflict, not an
  automatic copy. Putting them in c gave 45 new reactions, of which 10 are
  flux-capable. Dropping them (`a_parent`) loses no genes. If a default is
  needed, c is the safer side, because the evidence carries no membrane
  topology.
- **Human Database reactions with plasma-membrane evidence.** Place them in c,
  or on the side that already holds their metabolites. About 40% of them merge
  into an existing reaction.

`a_to_e` is not recommended. Its larger flux gain comes from cytosolic
chemistry running on extracellular cofactor exchanges.

**Vesicle.** The same rule, `v_parent`, removes 386 duplicate copies with no
loss in function: 358 of the copies are then represented by a flux-capable
parent, against 12 today. "Extracellular vesicle", "Melanosome" and similar
terms arguably should not create copies at all.

**Caveats:**

- This is a post-hoc remap of the final reference. A rebuild with the rule
  inside `generate_expansion_plan` would also change gap-filling. The 4 `a`
  PTRs were remapped, not re-selected.
- No topology data was used, so "side" means the parent's compartment. UniProt
  "Topological domain" features and the GO terms GO:0009897 (external side of
  plasma membrane) and GO:0009898 (cytoplasmic side of plasma membrane) were
  not collected by the protocol.
- The rules `a_best`, `a_parent` and `v_parent` were not run together in one
  model.

## Files

| File | Content |
|---|---|
| `remaplib.py` | metabolite mapping, outcome classification, model builder |
| `membrane_remap.py` | provenance and plans → `copies-{a,v}.csv`, `reactions-{a,v}.csv`, `metabolite-maps.csv`, `plans/*.json`, `provenance.json` |
| `evaluate.py` | builds and checks one variant → `evaluations/<variant>.json`, `-blocked.json`, `-status.json` |
| `summarize.py` | `summary.json`, `variants.csv`; adds the post-remap flux status to the CSVs |
| `rigs/` | run logs and SHA-256 sums from rigs |

Reproduce from the repo root, in the conda env `thg_standalone` with
`PYTHONPATH=src`:

```
python publication/manuscript/draft-v8-results/membrane-remap/membrane_remap.py
for v in reference a_to_c a_to_e a_best a_parent v_to_c v_parent; do
  python publication/manuscript/draft-v8-results/membrane-remap/evaluate.py $v 2; done
python publication/manuscript/draft-v8-results/membrane-remap/summarize.py
```
