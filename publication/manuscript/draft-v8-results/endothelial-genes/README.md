# Genes in the endothelial glycocalyx and cytoskeleton module

Question: does the endothelial module (glycocalyx "GL" and cytoskeleton "CK"
parts) carry gene information, and what is it?

Short answer: yes. 98 of the 307 module reactions carry a GPR, with 60 distinct
gene identifiers. These identifiers explain the +43 genes of the endothelial
model exactly. However, fewer than half of the identifiers point to the gene
that the reaction name implies, and none of the 43 new genes had expression
data in GIMME. Because all 307 reactions were preserved, the module GPRs had no
effect on the final model.

Reproduce: `python endothelial_genes.py` (thg_standalone env, about 2 min).
Outputs:

| File | Content |
|---|---|
| `reactions.csv` | 307 module reactions: class, family, step, lumped/demand, EC, GPR, GPR structure, gene symbols, reference vs new genes, suspect genes, presence and GPR in the endothelial model, GIMME evidence status, GIMME selection fraction, consensus reason, GPR score recomputed from full GTEx |
| `genes.csv` | 60 GPR gene IDs: GTEx v10 (GENCODE v39) symbol, check against reaction, expected gene with its ID and lung CPM, membership in reference, lung and endothelial models, presence in GIMME expression input, lung median CPM, fraction of samples at or above 1 CPM |
| `known-genes.csv` | 101 canonical glycocalyx and cytoskeleton genes: in module GPR, in v8 reference (and number of reactions there), lung median CPM |
| `summary.json` | all counts quoted below |

Inputs: `files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json`;
v8 reference `thg-reference.json` (3,208 genes); lung
`runs/v8-lung-preserved` (3,191) and lung + endothelial `runs/v8-endothelial`
(3,234) exported models, plus that run's `apply-pathways` model (3,251);
GIMME evidence in `runs/v8-endothelial/.../export-cell-specific/attempt-0001`;
the GIMME expression input `runs/draft-v2-expression-prep/expression.csv`
(sha256 e609c557…, equal to the evidence checksum); and the raw GTEx v10 lung
GCT `~/THG_The-Human-GEM-protocol/files/gene_reads_v10_lung.gct` (sha256
d2dc9d44…, equal to `input_sha256` in the expression mapping summary). The
script recomputes CPM from the GCT the same way as the pipeline (reads per
million over all GCT rows). For SDC1 it reproduces the GIMME input exactly
(maximum deviation 3e-14).

## 1. Classification rule

- **CK**: subsystem starts with `Cytoskeleton` (synthesis, regulation,
  dynamics, turnover). 16 reactions, all in the cytosol.
- **Shared transport**: subsystem is one of Amino acid transport, Cofactor
  transport, Ion transport, Solvent transport, Waste export, or GPI anchor
  precursor transport. 57 reactions move amino acids, nucleotide sugars, PAPS,
  water, protons, sulfate and GPI precursors between compartments. None has a
  GPR or EC number.
- **GL**: all other reactions (234). These cover proteoglycan and hyaluronan
  synthesis, trafficking, glycocalyx assembly, editing, shedding, degradation,
  and the demand reactions for fragments and stubs. GL reactions are further
  split by core protein family (from the reaction id or equation) and by step
  (from the id pattern; see `classify()`).

## 2. Gene content per class

| | GL | CK | Shared transport |
|---|---|---|---|
| Reactions | 234 | 16 | 57 |
| Lumped / non-lumped | 98 / 136 | 4 / 12 | 0 / 57 |
| Demand (`DM_`) | 56 | 4 | 0 |
| With GPR | 88 (84 lumped) | 10 (4 lumped) | 0 |
| With EC number | 106 (18 without GPR) | 11 (2 without GPR) | 0 |
| GPR structure | 65 single, 22 OR, 1 AND | 9 single, 1 OR | – |
| Distinct genes | 51 | 10 | – |
| Genes per GPR reaction (mean) | 1.34 | 1.10 | – |
| Genes already in v8 reference / new | 15 / 36 | 3 / 7 | – |

The config has a `gpr` key on 118 reactions, but on 20 of them it is an empty
string. The `ec` key is on 123 reactions, and 117 have a non-empty value. The
two parts share one gene, NME1. In total there are 60 identifiers: 17 already
in the reference and 43 new.

GL GPRs by step: core protein synthesis 13 of 16 (none on betaglycan, GPI
anchor synthesis or GPI attachment); chain elongation 16 of 16; sulfation 20 of
20; editing, shedding and degradation 35 of 35; trafficking and assembly 4 of
91; demand 0 of 56. The only AND rule is
`R_Versican_CS_Sulfation_E = ENSG00000196377 and ENSG00000196468`.

CK GPRs: ACTB (actin synthesis), RAB7A or TUBB (tubulin), VIM, CD40 (myosin
light chain), ITGB1 (PIP2 synthesis), NME1 (NDPK), RMDN2 (vimentin and actin
O-GlcNAcylation), MYLK (myosin contraction), and SH3GL2 (myosin
dephosphorylation). `R_Actin_Remodel`, `R_Tubulin_Remodel` and the four CK
demand reactions have no GPR.

## 3. New versus existing genes, namespace and resolution

- **+43 explained exactly.** The 43 module genes absent from the v8 reference
  are exactly the endothelial-minus-lung gene set. Reference 3,208 + 43 =
  3,251 genes in the pathway model; lung 3,191 + 43 = 3,234 in the endothelial
  model. No lung gene is lost.
- **Already in Human-GEM/v8 reference (17):** SDC1, ACTB, MYLK, NME1, HYAL2,
  HAS1, HAS2, HAS3, HPSE, HS2ST1, HS6ST1, CSGALNACT1, B4GALT1, GLB1, SLC29A1,
  ST6GAL2, WWP1. The last four are attached to the wrong reactions (see below).
- **New (43):** DCN, VIM, VCAN, SDC4, HSPG2, BGN, LUM, FMOD, SRGN, ACAN, TUBB,
  SULF2, ADAM17, MMP7, MMP13, COPA, and 27 more identifiers that do not fit
  their reactions or are not valid genes.
- **Namespace:** all GPRs use Ensembl gene IDs, the model namespace, with no
  symbols. One identifier, `ENSG000001XXXXXX`, is a literal placeholder. It
  sits on the five NG2 CS sulfation and shedding reactions and was added to
  the model as a gene object. Five syntactically valid IDs are not in GENCODE
  v39 (GTEx v10) and could not be checked offline: ENSG00000196377 (7 CS
  sulfation reactions), ENSG00000163747, ENSG00000178738, ENSG00000072986 and
  ENSG00000278139.
- **Resolution:** all 307 reactions are in the endothelial model. All 98 GPRs
  are identical to the config, and every GPR gene resolves to a gene object.
  None of the 43 new gene objects has a name or `hgnc.symbol` annotation,
  unlike the reference genes.
- **Identity check (GTEx/GENCODE v39 symbol against reaction):** 24 fit, 4 are
  plausible but loosely matched (COPA, NME1 on vesicle activation, MMP13 as
  syndecan sheddase, B4GALT1 for KS), 26 are real genes unrelated to the
  reaction, 5 cannot be found, and 1 is the placeholder. Examples:
  SDC2→CDKN2B, GPC1→GOLM1, CSPG4/NG2→SEZ6L2, EXT1/EXT2→TRAPPC5/RFC4 (also
  used for CS elongation), NDST1→NEXN, CHSY1→ST6GAL2, CHST15→FGF16,
  ADAMTS4→ADIPOR1 (9 reactions), aggrecanase→WWP1, hyaluronan synthase→IRF2BP2
  (the real HAS3 ID appears in HS elongation instead), hyaluronidase→GLB1,
  EFEMP1 and TFE3, tubulin→RAB7A, MYL9→CD40, PIP5K1C→ITGB1, OGT→RMDN2,
  PPP1R12A→SH3GL2. Of the 98 GPR reactions, 35 have only plausible genes, 13
  mix plausible and wrong genes, and 50 have only wrong, missing or placeholder
  genes (GL 45, CK 5). The expected gene for each wrong ID is in `genes.csv`
  (`expected_symbol`, `expected_gene_id`). This mapping is a manual annotation.
- **Correct core-protein genes:** SDC1, SDC4, HSPG2, VCAN, BGN, DCN, LUM, FMOD,
  SRGN and ACAN, plus ACTB, TUBB, VIM, MYLK, SULF2, HPSE, HS2ST1, HS6ST1,
  CSGALNACT1, HAS1, HAS2, HYAL2 and ADAM17.

## 4. GIMME expression scoring

- GIMME took expression from `expression.csv`. That file has 2,861 genes, the
  draft-v2 reference genes mapped to GTEx. **None of the 43 new genes is in
  it.** ACTB is also absent, although it is in the v8 reference. Separately,
  347 of the 3,208 v8 reference genes are missing from the input, and 248 of
  those are in the GTEx GCT. This is a pipeline-wide gap, not specific to the
  module.
- Evidence status of the 98 module GPR reactions over 604 samples: 66 were
  `unknown` in every sample (unpenalized), 9 were `partial` (lower bound, not
  exact, so unpenalized), and 23 were `measured` exactly. The exact ones use
  only reference genes (SDC1, HPSE, HS2ST1, HS6ST1, CSGALNACT1, ST6GAL2,
  B4GALT1, MYLK, NME1, WWP1, SLC29A1, HYAL2 and others). Only the 9 HPSE
  reactions fell below 1 CPM, in 2 samples. The 209 reactions without a GPR are
  `no-gpr`.
- GIMME selected 295 of the 307 module reactions in every sample, and the
  minimum was 93% of samples (`R_Hyaluronan_Synthesis`). The consensus reason
  is `policy-preserved` for all 307. **The module GPRs therefore had no effect
  on which reactions the final model contains.** At most they added small
  penalties to the per-sample GIMME problems.
- Lung GTEx (604 samples, recomputed from the GCT) for the 54 identifiers
  found in GENCODE v39: 51 have a median of at least 1 CPM. Below threshold are
  MMP13 (0.03), NKX6-2 (0.03) and FGF16 (0.00), and the last two are wrong
  IDs. The correct core-protein genes are highly expressed: DCN 1,520, BGN 794,
  VIM 795, LUM 616, HSPG2 262, SDC4 234, VCAN 212, FMOD 150, SDC1 103 and
  ACTB 4,455 CPM; ACAN is low at 1.8. Some intended genes that the wrong IDs
  replaced are also expressed: SDC2 80, GPC1 62, CSPG4 104, EXT1 73, EXT2 80,
  NDST1 169, ADAMTS4 77, MYL9 552, OGT 411, PPP1R12A 96 CPM.
- Recomputed with full GTEx (AND=min, OR=max), 82 of 98 GPRs would have a
  median score of at least 1 CPM. Three would fall below: SDC2 and SDC4
  shedding (MMP13 only) and Versican CS-E sulfation (AND with FGF16 = 0).
  Thirteen could not be scored because all their IDs are invalid or the
  placeholder. If the expression input is ever extended to the new genes,
  these wrong IDs would start to drive penalties.

## 5. Gaps

- **Core proteins and anchors without GPR:** `R_Synth_Betaglycan_Core`
  (TGFBR3 at 140 CPM), `R_Synth_GPI_Anchor` and `R_Attach_GPI_to_GPC1` (the
  PIG/GPAA1 genes are in the reference, but not here). SDC2, GPC1 and CSPG4
  have GPRs, but with wrong IDs.
- **Trafficking and assembly:** 87 of the 91 trafficking and assembly
  reactions have no GPR. Of the 4 that do, COPA and NME1 are loose matches.
  This is expected for lumped steps.
- **Canonical genes absent from both the module and the reference (35):** SDC2,
  SDC3, GPC1, GPC3, GPC4, GPC6, TGFBR3, CSPG4, CD44, SULF1, DSEL, CEMIP,
  CEMIP2, ADAM10, MMP2, MMP9, MMP14, ADAMTS1, ADAMTS4, ADAMTS5, NOTUM, ACTG1,
  TUBA1B, MYH9, MYH10, MYL6, MYL9, MYL12A, MYL12B, ROCK1, ROCK2, PPP1R12A,
  PPP1CB, RHOA and OGT. Most are expressed in lung at 10 to 2,400 CPM.
- **Canonical genes in the reference but not used by the module (38):** the
  GAG linkage enzymes (XYLT1/2, B4GALT7, B3GALT6, B3GAT3, FAM20B), EXT1, EXT2,
  EXTL1-3, NDST1/2, GLCE, HS3ST1, HS6ST2, CHSY1/3, CHPF/CHPF2, CSGALNACT2,
  CHST3/11/12/13/14/15, DSE, UST, B4GALT4, B3GNT7, CHST1, CHST6, HYAL1, HYAL3,
  GPLD1, PIP5K1A and PIP5K1C. The correct IDs for most of the wrong GPR genes
  are therefore already in Human-GEM, where they catalyse its own GAG
  reactions.
- **No GAG linkage tetrasaccharide step:** the module elongates chains
  directly on the core protein, without the xylose-galactose-galactose-
  glucuronate linker or its enzymes. CS chains on SDC1 and NG2 use the HS
  polymerase GPR (the EXT1/2 slot, itself wrong).
- **Myosin heavy chain, ROCK and RhoA** are absent. Contraction is modelled
  only as an MLCK reaction with ATP cost; its phosphatase GPR is wrong.
