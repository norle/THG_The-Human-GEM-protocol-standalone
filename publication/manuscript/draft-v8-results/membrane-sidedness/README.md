# Which side of the membrane do the enzymes act on?

The question was: "Do any databases say which compartment the metabolites
are in? For example, if a protein is in the cell membrane, does it act on
the c or the e compartment?"

**Short answer.** Yes, for most of our genes. No single source covers all of
them, so a placement rule has to chain several:

- **UniProt** gives the side directly for a few proteins, through
  subcellular-location orientation qualifiers. It gives the side indirectly
  for many more, through topological domains plus the positions of active
  and binding sites, and through lipid anchors.
- **GO** has "side" terms, but they are sparse for enzymes.
- **Reactome** is the only source that gives the compartment of each
  metabolite in a reaction. It is noisy for membrane lipid enzymes.
- **Rhea, HPA, HMDB, MetaNetX, BiGG and Human-GEM** do not give the side of
  an enzyme.

Run from the repo root, in the conda env thg_standalone:

    python publication/manuscript/draft-v8-results/membrane-sidedness/survey_checks.py
    python publication/manuscript/draft-v8-results/membrane-sidedness/membrane_sidedness.py

| File | Content |
|---|---|
| `trace_copies.py` | Traces each v8 `a`/`i`/`v` copy to the GPR genes whose UniProt location placed it ("driver genes"). |
| `fetch.py` | Cached, rate-limited calls to UniProt, QuickGO and Reactome. |
| `membrane_sidedness.py` | Calls a side per gene and per source, then assigns each copy. Writes `genes.csv`, `copies.csv` and `summary.json`. |
| `survey_checks.py` | Proteome-wide counts for the survey table. Writes `survey.json`. |
| `genes.csv` | One row per (gene, membrane compartment): 943 rows covering all 833 genes resolved to `a`, `i` or `v`. The 323 driver genes are flagged. Columns hold the UniProt topology, GO side terms, Reactome compartments, predicted side and the rule that decided it. |
| `copies.csv` | One row per v8 copy in `a` (546), `i` (491) and `v` (386). Columns hold the parent compartments, driver genes, predicted side and compartment, and the fate of the copy. |
| `cache/` | Raw API responses, downloaded 2026-12-18 (43 MB). Kept locally and not tracked; `fetch.py` downloads it again. |

The inputs are archived v8 artifacts:
`runs/v8-reference/artifacts/{generate-expansion-plan,resolve-compartment-evidence,export-beta1,export-reference}`
and the blocked list in `runs/v8-rigs/compare/v8.json`.

The local location evidence (`collect-location-evidence`) holds only
UniProt location strings and GO ids. It has no topology, features or
orientation, so all of those were downloaded.

## 1. Survey of sources

Counts are for reviewed human UniProtKB entries (20,429) and human GOA
annotations in QuickGO, both as of 2026-12-18 (`survey.json`).

| Source | What it says about side or metabolite compartment | Human coverage | Programmatic use |
|---|---|---|---|
| **UniProt orientation qualifier** (subcellular location "...; Peripheral membrane protein; Cytoplasmic side") | Gives the side directly: Cytoplasmic side SL-9910, Extracellular side SL-9911, Intermembrane side SL-9912, Matrix side SL-9913, Lumenal side SL-9914. | 502 / 51 / 19 / 69 / 19 entries | REST `cc_subcellular_location` (JSON: `subcellularLocations[].orientation`). Query `cc_scl_term:SL-9913`. |
| **UniProt membrane topology type** | Single-pass type I / II / III, multi-pass, peripheral, lipid-anchor, GPI-anchor (SL-9902). A GPI anchor always means the exoplasmic face. Palmitoyl, myristoyl and prenyl anchors mean the cytoplasmic face. | GPI 142; type II 428; type I 1,165; multi-pass 2,839; peripheral 1,074 | Same field (`topology`); `ft_lipid` |
| **UniProt "Topological domain" features** | Residue ranges labelled Cytoplasmic, Extracellular, Lumenal, Mitochondrial matrix, Mitochondrial intermembrane, Vesicular and so on. An active site or binding site inside a domain gives the catalytic side. | 4,052 entries; 407 have both a topological domain and an active site, 765 have both a topological domain and an EC number | `ft_topo_dom`, `ft_transmem`, `ft_intramem`, `ft_act_site`, `ft_binding`, `ft_signal`, `ft_transit` |
| **GO CC side terms** (GOA) | GO:0009898 cytoplasmic side of PM: 348 gene products. GO:0009897 external side of PM: 544. GO:0098562 cytoplasmic side of membrane: 493. GO:0098553 lumenal side of ER membrane: 1,222. GO:0099617 matrix side of IMM: 8. GO:0005758 IMS: 359. Lumenal side of Golgi membrane: 0. | Sparse for enzymes; mostly receptors and signalling proteins | QuickGO `annotation/search?geneProductId=...&aspect=cellular_component`. Also the `is_active_in` qualifier. |
| **Reactome** | Every physical entity carries a compartment: `ATP [cytosol]`, `AMP [extracellular region]`, `CPT2 [mitochondrial inner membrane]`. Inputs, outputs and catalyst are each compartmentalised. This is the only source that says where the metabolites of an enzyme reaction are. | Of our 323 driver genes, 284 catalyse at least one Reactome reaction | ContentService: `/data/mapping/UniProt/{acc}/reactions`, `POST /data/query/ids` (reaction and CatalystActivity objects), `/data/participants/{id}` (reference entities, to check that the protein is in the catalyst) |
| **Rhea** | Transport reactions mark sides with `(in)` and `(out)`, e.g. `(R)-carnitine(in) = (R)-carnitine(out)`. Enzyme reactions carry no location (NT5E: `AMP + H2O = adenosine + phosphate`). | Transports only | `rhea-db.org/rhea?query=uniprot:...&format=tsv` |
| **OPM** | Spatial orientation of 3D structures in the membrane: membrane type and the N-terminus side (`topology_show_in`). Human DHODH 1D3H is "Mitochon. inner" with the N-terminus out. | Proteins with a PDB structure that includes the membrane part; few of our enzymes. NT5E has none. | `opm-back.cc.lehigh.edu/opm-backend/primary_structures?search=` (search by name; not by UniProt accession) |
| **TOPDB / HTP, PDBTM** | Experimental topology data (TOPDB) and predicted topology for the whole human transmembrane proteome (HTP, CCTOP). | TM proteins only | Bulk downloads |
| **Predictors** (TMHMM, DeepTMHMM, Phobius, CCTOP) | Inside/outside labels for TM segments. Most UniProt topological domains are these predictions: ECO:0000255, 62 of 98 driver-gene rows with domains. | Any sequence with a TM segment; nothing for peripheral or soluble proteins | Local run or web service |
| **HPA** | Location only, no side. NT5E: "Plasma membrane", plus nucleoplasm and cytosol. | ~13k genes | `proteinatlas.org/api/search_download.php?...&columns=g,scl,scml,scal` |
| **HMDB** | Per-metabolite "cellular locations" (Cytoplasm, Extracellular, Membrane, Mitochondria and so on). Not tied to an enzyme or reaction. | Metabolites | XML download |
| **MetaNetX** | Generic compartments MNXD1/MNXD2 ("this side / other side") in reaction equations, and model-specific compartments. No enzyme side. | Reactions | TSV |
| **BiGG, Recon3D, Human-GEM** | Metabolites carry a model compartment suffix. Human-GEM has c, e, g, i, l, m, n, r, x and no membrane compartment. Human-GEM `i` is in practice the IMS proton pool (only H+ and Pi). Membrane enzymes are written into the aqueous compartment where their substrates are. Ectoenzymes go to e (NT5E has 5 e reactions, ALPL 3, ENPP1 1, ACE 1, GGT1 4), matrix-facing enzymes to m (CPT2 65 m), cytosol-facing kinases to c (PIP5K1A 6 c). Human-GEM also gives these genes c reactions, through isoenzyme GPRs. | Model | SBML |

So the "side" that Human-GEM encodes implicitly, by writing the reaction
into c, e or m, is available explicitly in UniProt and Reactome for most
membrane enzymes. THG's separate membrane compartments throw that
information away.

## 2. Rule used here

Each gene is called separately for each membrane compartment it was placed
in. Only sides that exist for that membrane are allowed:

- `a`: cytoplasmic or extracellular.
- `i`: matrix or IMS.
- `v`: cytoplasmic or lumenal.

For example, the ER "Lumenal" domain of a P450 does not count for its
inner-mitochondrial form. The first source that gives a side wins:

1. **UniProt, strong rules.** In order:
   - an orientation qualifier on the matching location;
   - an active site inside a topological domain;
   - a GPI anchor (exoplasmic face);
   - two or more binding sites with at least 75% in one domain;
   - a dominant topological domain (at least 60 aa and at least 3× the
     other side);
   - a cytosolic lipid anchor with no TM segment.
2. **GO side term** (GO:0098562 and its descendants, GO:0009897,
   GO:0098576, GO:0099617). For `i`, a mitochondrial matrix or IMS
   co-annotation also counts.
3. **Reactome**, restricted to reactions where this protein is in the
   catalyst and the catalyst is located in the same membrane (e.g.
   `CPT2 [mitochondrial inner membrane]`). Water and H+ are ignored. The
   side comes from the compartments of the remaining small molecules and
   needs at least 75% of reactions to agree. For `i`, "cytosol" from an
   inner-membrane catalyst means the IMS face, because Reactome writes
   IMS-facing substrates as cytosolic (CKMT, DHODH).
4. **UniProt heuristics.** These are biophysical:
   - no TM segment and no signal peptide → cytoplasmic face (`a`, `v`);
   - a signal peptide and no TM segment → lumenal or extracellular face
     (`a`, `v`);
   - no TM segment plus a mitochondrial transit peptide → matrix (`i`).
5. Reactome reactions whose catalyst is located elsewhere.

The side then maps to a compartment:

| Membrane | Cytoplasmic side | Exoplasmic side | Matrix | IMS |
|---|---|---|---|---|
| `a` | c | e | – | – |
| `v` | c | `v` lumen | – | – |
| `i` | – | – | m | IMS (≈ Human-GEM `i`, or c for small molecules) |

## 3. Coverage on our genes (driver genes = genes that placed copies)

| | `a` | `i` | `v` |
|---|---:|---:|---:|
| Driver genes | 214 | 54 | 93 |
| Reviewed UniProt entry | 213 | 54 | 93 |
| UniProt orientation qualifier | 32 | 20 | 9 |
| UniProt topological domains | 70 | 7 | 21 |
| Active site inside a topological domain | 38 | 3 | 12 |
| UniProt strong call (rules in step 1) | 121 | 21 | 32 |
| UniProt call incl. heuristics | 199 | 37 | 90 |
| GO side call | 25 | 27 (1 side term, 26 matrix/IMS co-annotation) | 6 |
| Reactome: catalyses ≥1 reaction | 190 | 50 | 78 |
| Reactome side call | 158 | 40 | 61 |
| **Final side assigned** | **208 (97%)** | **46 (85%)** | **91 (98%)** |
| Predicted side | cyto 131, exo 77, unknown 6 | matrix 36, IMS 10, unknown 8 | cyto 50, lumen 41, unknown 2 |

Over all genes resolved to these compartments (547 `a`, 179 `i`, 217 `v`,
including genes that drive no copy), 369, 112 and 169 get a side. Most of
the unknowns are multi-pass transporters, for which "side" is not the
right question.

**Agreement.** Driver genes with calls from two or more sources:

- `a`: 136 agree, 18 disagree.
- `i`: 38 agree, 1 disagrees.
- `v`: 53 agree, 8 disagree.

Pairwise, over all driver rows:

- UniProt vs Reactome: 218 agree, 25 disagree.
- UniProt vs GO: 49 agree, 2 disagree.
- GO vs Reactome: 42 agree, 6 disagree.

Most disagreements are membrane lipid enzymes. Reactome writes their
co-substrates in the cytosol, while UniProt puts the active site outside:

- PLPP1/2/3/5, lipid phosphate phosphatases. They are ectoenzymes by
  topology; Reactome writes their small molecules in the cytosol.
- COMT (membrane-bound form), ASAH2, ENPP7, PNPLA2. UniProt puts the
  active site or orientation outside; Reactome says cytosol (mixed for
  PNPLA2).
- NEU3. GO says external side (IEA); the UniProt heuristic and Reactome
  say cytosol.
- DUOX1/2 are genuinely vectorial. NADPH binds in the cytoplasm and H2O2 is
  made outside.

## 4. What it would do to the copies

| Copies | `a` (546) | `i` (491) | `v` (386) |
|---|---:|---:|---:|
| Same compartment as the parent reaction, so the copy is redundant and not needed | 292 | 274 | 202 |
| Goes to an existing aqueous compartment that differs from the parent (c, e or m) | 225 (e 175, c 50) | 83 (m) | 10 (c) |
| Stays in a new pool (IMS, vesicle lumen) | – | 18 | 109 |
| Split: the driver isoenzymes act on different sides | 26 | – | 62 |
| Unresolved | 3 | 116 | 3 |

For `a`: 517 of 546 copies (95%) would leave the isolated membrane
compartment. 292 duplicate an existing reaction and 225 become new
reactions in c or e, where exchange and transport already exist. The
largest groups:

- Acyl-CoA synthetases ACSL4/ACSL5/ACSBG1/SLC27A2: 83 copies on the
  cytoplasmic face. 72 duplicate an existing c reaction; 11 are new in c.
- Amine oxidases AOC1/2/3: 24 copies, 23 move to e.
- Cathepsins B/K/L: 15 copies → e.
- Ecto-nucleotidases ENTPD1/3/8 and NT5E: 24 copies. 14 move to e; 9 are
  already e reactions.
- B4GALT1: 27 copies → e.

For `i`, 357 of 491 copies go to m. 274 of them only duplicate a matrix
reaction, so they disappear. This matches the inner-mitochondria analysis:
CPT2, CRAT, HADHA/B, ACADVL, ACAD9, CYP27A1 and CYP11A1 are all
matrix-facing. 18 copies are IMS-facing: CKMT1A/1B/2, DHODH, PISD, PPOX, GATM, AGK, CNP
and RDH13. The 116 unresolved copies come from the mitochondrial forms of
CYP1A1, CYP2E1 and CYP2U1 (no database gives their mitochondrial side), and
from HIGD2A, a complex IV assembly factor that sits in a Human-GEM GPR and
has no catalytic side.

For `v`, about half go back to c (202 of them redundant). 109 stay in a
vesicle lumen (TPP1, cathepsins B/D/E/L/S, GGH, MPO and others). That lumen is topologically
extracellular or lysosomal, so it may be better merged into e or l. 56 of the 62
split copies are HEXB (lumenal) together with HEXD (cytosolic).

### Examples

| Gene | Membrane | Predicted | Decided by |
|---|---|---|---|
| NT5E (CD73) | a | exo → e | GPI anchor (GO external side and Reactome `extracellular region` agree) |
| ENPP1 | a | exo → e | Active site in the "Extracellular" topological domain (single-pass type II) |
| ENPP3 | a | exo → e | Active site in the extracellular domain; GO and Reactome agree |
| ALPL, ALPI | a | exo → e | GPI anchor |
| ACE | a | exo → e | Active site in the extracellular domain; GO external side |
| GGT1 | a | exo → e | Active site in the extracellular domain; Reactome agrees |
| ENTPD1/3/8 | a | exo → e | Active site in the extracellular domain |
| CD38 | a | exo → e | Active site in the extracellular domain (type II) |
| PIP5K1A | a | cyto → c | Reactome `cytosol`, no TM segment |
| ACSL4/5 | a | cyto → c | Dominant "Cytoplasmic" domain |
| CPT2 | i | matrix → m | UniProt "Peripheral membrane protein; Matrix side"; GO and Reactome agree |
| HADHA, HADHB, ACADVL | i | matrix → m | GO matrix co-annotation (HADHA/B: GO:0016507 mitochondrial fatty acid β-oxidation multienzyme complex; ACADVL: GO:0005759), Reactome `mitochondrial matrix` |
| CKMT2, DHODH | i | IMS | UniProt "Intermembrane side" / active site in the "Mitochondrial intermembrane" domain; Reactome agrees |

## 5. Caveats

- **Predicted topology.** 62 of 98 driver rows with UniProt topological
  domains have only ECO:0000255 (sequence analysis) evidence, so they are
  predictor output. These predictions are occasionally wrong for monotopic
  or lipid-droplet enzymes. PNPLA2 (ATGL) gets an "extracellular" active
  site from the predicted topology, although it acts on lipid droplets in
  the cytosol.
- **Reactome compartments for membrane lipids.** Reactome writes lipid
  substrates in the membrane (e.g. `[plasma membrane]`) and often writes
  water and Pi in the cytosol by default. It is reliable for the
  mitochondrion and for soluble substrates, and weaker for lipid enzymes.
  This is why it comes after UniProt in the rule.
- **Several locations per gene.** Many driver genes are mostly cytosolic or
  mitochondrial and have only a minor "Cell membrane" annotation (THEM4,
  ALDH7A1, GOT2). The side call is right, but the membrane placement itself
  is questionable.
- **Split copies.** When isoenzymes in one GPR act on different sides, a
  side-aware placement must split the GPR. That means one c copy and one e
  copy, each with its own genes.

## 6. Recommendation for placement

Treat membrane GO terms (GO:0005886, GO:0005743, vesicle membranes) as
"membrane of X, side to be determined", not as compartments. Then resolve
the side in this order:

1. UniProt orientation qualifier → active site in a topological domain →
   GPI anchor → binding sites or dominant domain → cytosolic lipid anchor.
2. GO side terms (for `i`, matrix or IMS co-annotation).
3. Reactome reactions catalysed by the membrane-located form of the protein
   (small-molecule compartments, ignoring water and H+).
4. Biophysical fallback: no TM and no signal peptide → cytoplasmic face;
   signal peptide and no TM → exoplasmic face; transit peptide → matrix.
5. Otherwise keep the parent compartment. Do not create a membrane pool.

Map the cytoplasmic side to c, the extracellular side to e, the matrix to m
and the IMS to Human-GEM `i` (or c). This removes the isolated `a` and `i`
pools almost completely. It places 97% of `a` driver genes and 85% of `i`
driver genes. It turns 292 `a` and 274 `i` copies into duplicates of
existing reactions, and moves 225 `a` and 83 `i` copies into compartments
that already connect to the rest of the network.
