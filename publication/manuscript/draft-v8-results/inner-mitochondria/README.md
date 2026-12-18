# Why compartment `i` gets 491 reaction copies

Analysis for the question "why are there ~500 reaction copies in inner
mitochondria?" (Supplementary Data S12: 491 copies, 50 flux-capable).
Everything here comes from `inner_mitochondria.py`, which only reads archived files in
`runs/` and `models/`. To reproduce, run from the repo root in the conda env thg_standalone:

    python publication/manuscript/draft-v8-results/inner-mitochondria/inner_mitochondria.py

Outputs: `summary.json` (all numbers and source paths), `model-counts.csv`,
`copies.csv` (one row per v8 `i` copy, with parent, genes, gene locations,
matrix version, flux capability), `genes.csv` (the 179 genes resolved to
`i`), `native-i-reactions.csv` (the 56 Human-GEM reactions), and
`mito-location-resolution.csv`.

## 1. Before and after

| Model | `i` metabolites | Native reactions touching `i` | Reactions entirely in `i` | `i` copies |
|---|---:|---:|---:|---:|
| Human-GEM 2.1.1 (patched) | 2 (H+, Pi) | 56, all transmembrane | 0 | 0 |
| THG-2023 | 2 (H+, Pi) | 59, all transmembrane | 0 | 0 |
| THG draft-v4, v5, v6, v7, release | 663 | 56 | 491 | 491 |
| THG v8 reference | 727 | 56 | 540 (491 copies + 49 Human Database) | 491 |

In Human-GEM, `i` holds only two metabolites, H+ and Pi. They sit on
the outer (intermembrane-space) side of the inner membrane. All 56
reactions that touch `i` cross the membrane:

- 48 are c/i/m transports, mostly proton-coupled carriers.
- 8 are i/m reactions: complexes I, III and IV, ATP synthase,
  H+ and Pi transport, and NADPH:NAD+ transhydrogenase.

By subsystem, 49 are Transport reactions, 5 are Oxidative phosphorylation,
1 is Vitamin E metabolism and 1 is Miscellaneous. So Human-GEM's
"Inner mitochondria" is in practice the proton reservoir of the
intermembrane space. It has no chemistry of its own.

All 56 native reactions remain in v8, and 48 of them can carry flux. The
expansion step never copies them, because transports are excluded by
reaction policy. The number 491 has been the same in every build from
draft-v4 to v8: the plan has 596 `i` rows, 491 `create` and 105 `retain`
as equivalent to another `i` copy.

## 2. What sends reactions to `i`

The compartment registry has `i -> GO:0005743` (mitochondrial inner membrane),
from `configs/reference.json`, `beta2.compartment_go_terms`.
`curation/go.py` resolves each location to the most specific configured
term it reaches. Every `i` placement comes from one UniProt subcellular
location: "Mitochondrion inner membrane" (SL-0168, GO:0005743). That is
1,045 evidence records for 179 genes. GOA and HPA do not contribute.

How each UniProt mitochondrial location resolved:

| UniProt location | GO | Resolved to | Genes |
|---|---|---|---:|
| Mitochondrion inner membrane | GO:0005743 | **i** | 179 |
| Mitochondrion | GO:0005739 | m | 236 |
| Mitochondrion matrix | GO:0005759 | m | 99 |
| Mitochondrion membrane | GO:0031966 | m | 53 |
| Mitochondrion outer membrane | GO:0005741 | m | 47 |
| Mitochondrion intermembrane space | GO:0005758 | **m** | 14 |

This is inverted. Proteins of the true intermembrane space go to the
matrix compartment `m`. Inner-membrane proteins go to `i`, the
compartment that holds the intermembrane-space proton pool. Most of those
inner-membrane proteins have their active site on the matrix face.

## 3. What the copies are

- **Genes.** 54 of the 179 `i` genes produce copies. Six
  β-oxidation and carnitine-shuttle enzymes (HADHA 105, ACADVL 84, CPT2 65,
  CRAT 65, ACAD9 57, HADHB 53) account for 223 copies. Seven P450s
  (CYP1A1 58, CYP2E1 50, CYP27A1 33, CYP2U1 28, CYP11B2/B1/A1) account
  for 117. THEM4 and HIGD2A add 27 each. These groups together cover 394
  of the 491 copies. HIGD2A, a complex IV assembly factor, is in Human-GEM's
  GPR for the cytosolic HACD dehydratases, so that is an inherited GPR quirk.
- **Parent compartment.** 279 copies come from matrix (`m`) reactions, 188
  from `c`, 21 from `r`, and 1 each from `x`, `l` and `e`.
- **Duplication.** 456 of 491 copies (93%) duplicate chemistry that the
  model already has in `m`. Either the parent is an `m` reaction (279), or
  the same gene's "Mitochondrion" or "matrix" evidence also plans an `m`
  copy (177). Only 35 have no matrix version.
- **Subsystems.** The leading subsystems are Fatty acid oxidation 55,
  Carnitine shuttle (mitochondrial) 53, β-oxidation of even-chain fatty
  acids 38, Xenobiotics 31, Bile acid biosynthesis 29, Acyl-CoA hydrolysis
  27 and Arachidonic acid 25.

The native `i` reactions are membrane energetics and carriers. The copies
are soluble or matrix-face enzymology moved onto the proton side.

Examples (UniProt evidence SL-0168 for all of them):

| Copy | Parent (compartment) | Gene | Comment |
|---|---|---|---|
| THG_mar01556_i_fcb4bdd8cc4d | MAR01556 carnitine transferase (m) | CPT2 | Matrix-face enzyme; flux only in a loop |
| THG_mar03108_i_65bde6d2fe55 | MAR03108 HADHA trifunctional enzyme (m) | HADHA | β-oxidation duplicated in `i` |
| THG_mar03107_i_00f697364049 | MAR03107 acyl-CoA dehydrogenase (m) | ACADVL or ACAD9 | Blocked |
| THG_mar20029_i_6a63b51e74b4 | MAR20029 myristate ω-1 hydroxylase (r) | CYP2E1 | ER P450 with a minor UniProt inner-membrane entry |
| THG_mar00931_i_ff814a31c4fd | MAR00931 arachidonate monooxygenase (c) | CYP2E1, CYP1A1, CYP2U1 | Blocked |
| THG_mar02193_i_c521964d3f89 | MAR02193 HACD dehydratase (c) | HIGD2A | GPR quirk; flux only in a loop |

## 4. Why only 50 carry flux, and why even those don't count

Each copy gets new `i` pools: 725 `THG_*_i_*` metabolites. No reaction
links any of them to another compartment. The only `i` pools that are
linked elsewhere are the native H+ and Pi. 243 copies reuse H+[i].

FVA on the 540 reactions that lie entirely in `i`, with free H+[i] and
Pi[i] exchange, finds the same 52 flux-capable reactions as the reference
flux-consistency check: 50 copies and 2 Human Database reactions. With
loopless FVA (cycleFreeFlux, Gurobi), **none** can carry flux. The 50 are
flux-capable only through thermodynamically infeasible internal cycles.
The 49 Human Database reactions in `i` are the same kind of thing, placed
by the same SL-0168 evidence: CPT2, CRAT, HADHA/B, CYP1A1, AGK and THEM4
Rhea reactions.

## 5. Recommendation

1. **Mapping.** The UniProt "Mitochondrion inner membrane" location
   (GO:0005743) should not create internal copies in `i`. There are two
   possible fixes, each needing a rebuild:
   - resolve GO:0005743 to `m`, or
   - point `i` at GO:0005758 (intermembrane space) and exclude it from
     internal expansion, keeping its native transmembrane role.

   Remapping removes the 491 copies (and the 49 Human Database `i`
   reactions). 456 of the copies are already covered by `m`, and at most
   35 would become new `m` copies.
2. **If v8 stays as built**, which matches the v8 decision:
   - Say in the text that 491 `i` copies come from one UniProt location,
     that 93% duplicate matrix chemistry, and that none can carry loopless
     flux.
   - Do **not** relabel `i` "Mitochondrial inner membrane". In the model
     chemistry, `i` is the intermembrane-space proton pool.
   - Suggested label: "Inner mitochondria (i; Human-GEM intermembrane-space
     proton compartment)". Or keep "Inner mitochondria" and add a legend
     footnote. Methods should state that THG maps `i` to GO:0005743.
