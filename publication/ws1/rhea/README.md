# Human transport evidence for Build B

This comparison starts from the checksum-verified Build B gapfill input. It uses
the saved PTR-only result and independently selects connectors, measures sink
coverage, solves the MILP and verifies the Rhea-only and hybrid plans.
`newly_unblocked` counts original input reactions that become flux-capable at
1e-4 without temporary sinks. The within-stage MILP coverage count includes
temporary sinks and answers a different question.

## Catalogue

The [frozen catalogue](../../../configs/rhea-transports.json) has 33 records.
Generation joins approved, chemically balanced transport equations from Rhea
141 to its Swiss-Prot cross-references and reviewed human UniProtKB release
2026_04 annotations. The catalogue uses exact reaction text, participants,
experimental literature references and membrane localization associated with
the same protein or isoform. It includes experimental records for simple
uniports annotated in both directions and manually oriented lysosomal efflux
records for CTNS and SLC38A9. CTNS requires the complete proton-coupled
equation. UniProt protein associations remain hypotheses for genes at a
specific placement. This initial catalogue covers a subset of human transport.

The automated placement maps cell membrane to cytosol/extracellular, lysosome
membrane to lysosome/cytosol and similarly for ER, Golgi and peroxisome.
The frozen Build B compartment rules omit cytosol/extracellular, which
excludes 26 of the 33 catalogue records from that comparison. The other seven
specify lysosome or ER membrane. Distinct model copies remain distinct during
gapfill. An ambiguous accessory substrate prevents placement of a coupled
reaction.

## Reproduction

Download [Rhea release 141](https://ftp.expasy.org/databases/rhea/old_releases/141.tar.bz2)
(SHA-256 `c2ebc7364ef8090a32e2885525afe80aa7d7760bbcd67b89d81f34579382a737`).
The [frozen UniProt response](uniprot-human-transport-2026_04.json.gz) comes
from the reviewed human transport keyword query
`organism_id:9606 AND reviewed:true AND keyword:KW-0813` with accession,
gene_names, cc_catalytic_activity and cc_subcellular_location fields. An
independent taxon-field query confirmed all 2,054 accessions were human.
Run from the repository root with the publication solver environment.

```bash
python publication/scripts/freeze_rhea_transports.py 141.tar.bz2 publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz /tmp/catalog.json
cmp /tmp/catalog.json configs/rhea-transports.json
python publication/scripts/check_transport_identities.py runs/thg-ws1-b/artifacts/load-gapfill-source/attempt-0001/source.json configs/rhea-transports.json
python publication/scripts/compare_rhea_transports.py
```

## Existing reaction identities

Equation matching without reading reaction Rhea annotations found 25 existing
model reactions with the same normalized chemistry and compartment pair.
Revealing the annotations gave 22 shared IDs, one missing annotation and two
disagreements. MAR08676 carries the S-carnitine reaction while its participant
annotations match R-carnitine in this catalogue. MAR04882's two annotated IDs
differ from the catalogue's uracil transport ID. Both merit curation. This
check measures agreement conditional on finding an equation match. It does
not estimate recall across the human transportome. [Audit records](masked-identities.json)

## Build B results

| Candidate pool | Retained transports | Retained with Rhea support | Retained connectors | Newly flux-capable input reactions |
|---|---:|---:|---:|---:|
| PTR-only | 178 | 0 | 16 | 49 |
| Rhea-only | 0 | 0 | 0 | 0 |
| Hybrid | 178 | 0 | 16 | 49 |

The hybrid pool contained 11,383 putative candidates plus four directional
Rhea placements for lysosomal glutamine, leucine and tyrosine transport. Two
supported placements changed the initial connector selection. After coverage
optimization and final flux verification, all retained transports were
putative. Hybrid and PTR-only recovered the same set of 49 input reactions.
This result applies to the 33-record catalogue and Build B's compartment
rules. It does not establish the coverage of a larger human transporter
catalogue. [Per-mode results and reaction IDs](../gapfill-change/rhea-comparison.json)

All three modes recorded a skipped energy-cycle gate. The existing Build B
report gives the reason as failure to identify an energy metabolite. This
comparison used the gapfill flux test on 3,391 blocked input reactions. The
separate publication-wide COBRApy blocked-reaction analysis counted 3,393
blocked inputs and 47 recoveries. Those counts belong to their respective
assays. [Publication-wide flux analysis](../../ws4/coverage-rebuilt-b/flux_coverage.json)

## Catalogue v2 (schema 2, draft v5)

[`configs/rhea-transports-v2.json`](../../../configs/rhea-transports-v2.json)
is the expanded catalogue used by the v5 `add-rhea-transports` stage. The
archived 33-record catalogue above stays unchanged for the earlier runs. Rules:
`thg_protocol.gapfill.rhea_catalogue` (plan:
[`2026-12-04-reference-v5-rhea-first.md`](../../../docs/plans/2026-12-04-reference-v5-rhea-first.md)).

Compared with schema 1, it adds coupled symport and antiport (all terms kept),
one-way transports (direction from UniProt `physiologicalReactions`; records
with no direction are dropped, except the four lysosomal efflux exceptions),
the inner mitochondrial (`c`/`m`) and cytoplasmic vesicle (`c`/`v`) membranes,
and Ensembl gene IDs per protein. Rhea `(in)` is the cytosolic side for every
membrane.

| | Count |
|---|---:|
| Records (Rhea × protein × membrane) | 127 |
| Rhea reactions | 94 |
| Proteins | 53 |
| Cell membrane / lysosome / ER / inner mitochondrion / vesicle | 89 / 29 / 5 / 4 / 0 |
| Uniport / symport / antiport | 71 / 38 / 18 |
| Both directions / out-to-in / in-to-out | 37 / 68 / 22 |
| Records without an Ensembl gene | 0 |

Inputs (all retrieved or checked 2026-12-04):

- Rhea release 141 archive, SHA-256 `c2ebc7364ef8090a32e2885525afe80aa7d7760bbcd67b89d81f34579382a737`
  (approval, balance and transport flags from `rdf/rhea.rdf.gz`, equations from
  `txt/rhea-reactions.txt.gz`; this archive has no `tsv/` folder).
- The frozen UniProt 2026_04 transport response above (activities, locations, directions).
- [UniProt Ensembl gene cross-references](uniprot-human-transport-ensembl-2026-12-04.json.gz)
  for the same query (`fields=accession,xref_ensembl`).
- [ChEBI pH 7.3 mapping](chebi_pH7_3_mapping-rhea143.tsv.gz) from Rhea release 143
  `tsv/`, used only for the `aliases` table.

```bash
python publication/scripts/freeze_rhea_transports.py 141.tar.bz2 \
  publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz \
  publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz \
  publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz /tmp/catalog.json
cmp /tmp/catalog.json configs/rhea-transports-v2.json
```

## Schema 3 catalogue (reference v7)

[`configs/rhea-transports-v3.json`](../../../configs/rhea-transports-v3.json)
is the catalogue for the v7 reference (spec:
[`2026-12-08-rhea-transport-expansion-design.md`](../../../docs/superpowers/specs/2026-12-08-rhea-transport-expansion-design.md)).
Same Rhea, UniProt, Ensembl and pH 7.3 inputs as schema 2, plus MetaNetX 4.4.
Rules changed from schema 2:

- Direction no longer required. A record is one-way only if its UniProt
  physiological reaction has `ECO:0000269` PubMed evidence; otherwise `both`.
  The four `EFFLUX` exceptions are not used.
- Membrane subtypes mapped: apical, basolateral and basal cell membrane
  (`c`/`e`), Golgi stack and trans-Golgi network membrane (`c`/`g`),
  sarcoplasmic reticulum membrane (`c`/`r`).
- Terms with a non-numeric coefficient (`n H(+)`) mark the record
  `"stoichiometry": "undefined"`; it is never placed.
- A `chemicals` table gives, for every ChEBI ID in a record, the MetaNetX 4.4
  chemical, name, formula and charge (`null` when MetaNetX has no entry).

Funnel (`funnel` in the catalogue; counts per protein × Rhea activity after the
transport, approval and balance filters):

| Step | Count |
|---|---:|
| Experimental activities (`ECO:0000269`, PubMed) | 1,642 |
| ... lipid flips excluded | 75 |
| ... with an experimental location on a mapped membrane | 1,092 |
| ... no experimental location at all | 372 |
| ... only unmapped locations (Membrane 25, Mitochondrion membrane 20, Cytoplasm 17, ...) | see `skipped_locations` |
| Records (Rhea × protein × membrane) | 1,653 |
| Rhea reactions / proteins | 475 / 372 |
| Rhea reaction × membrane pairs / Rhea reaction × compartment pairs | 976 / 644 |
| Both directions / out-to-in / in-to-out | 1,629 / 19 / 5 |
| Uniport / symport / antiport | 1,051 / 242 / 360 |
| Undefined stoichiometry | 26 |
| Records without an Ensembl gene | 0 |
| Chemicals / without a MetaNetX 4.4 entry | 281 / 27 |

The spec's 1,967 counts UniProt catalytic-activity comments; the funnel counts
protein × Rhea activities after Rhea's approval and balance filters.

MetaNetX inputs (retrieved 2026-12-08 from `https://www.metanetx.org/ftp/4.4/`,
compressed with `gzip -9n` so the archive bytes do not depend on file times;
the catalogue records the SHA-256 of the gzipped files):

| File | SHA-256 (plain) | SHA-256 (`gzip -9n`) |
|---|---|---|
| `chem_xref.tsv` | `161412f9b23b64179eccafb77b052acdb7d8a7a6da1885d276d57bdb00a1462c` | `6cdd1ac1f36c60370ed98077ac93eacff31bc816ff033471db5777cf48c85efa` |
| `chem_prop.tsv` | `08fe10affdf3219d2d2b6ab5244e18f098bc5e5c71c25ed634c8aa95f42b5af8` | `19d269c686d3b2a81b2c4854001969b9fc4eba143f1e29b7d2da2e49cf313aa8` |

```bash
python publication/scripts/freeze_rhea_transports.py 141.tar.bz2 \
  publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz \
  publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz \
  publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz /tmp/catalog.json \
  --schema 3 --chem-xref chem_xref.tsv.gz --chem-prop chem_prop.tsv.gz
cmp /tmp/catalog.json configs/rhea-transports-v3.json
```

Two runs give identical bytes; the schema 2 command above still reproduces
`configs/rhea-transports-v2.json` byte-for-byte.

## Schema 3 catalogue v4 (release build)

[`configs/rhea-transports-v4.json`](../../../configs/rhea-transports-v4.json)
(SHA-256 `642e9474…`) is v3 with one optional field per record, `symbol`: the
UniProt gene name (`genes[0].geneName.value`), omitted when UniProt has none.
`add-rhea-transports` uses it to name and annotate the genes it adds
(Ensembl ID, UniProt accession, HGNC symbol, `SBO:0000243`). Same command and
inputs as v3, refrozen 2026-12-10 (Rhea 141 and the MetaNetX files downloaded
again; their SHA-256 match the values above):

```bash
python publication/scripts/freeze_rhea_transports.py 141.tar.bz2 \
  publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz \
  publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz \
  publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz /tmp/catalog.json \
  --schema 3 --chem-xref chem_xref.tsv.gz --chem-prop chem_prop.tsv.gz
cmp /tmp/catalog.json configs/rhea-transports-v4.json
```

Checked: after dropping `symbol`, the 1,653 records equal v3's record for
record, and every other top-level field (funnel, chemicals, aliases,
checksums) is identical. All 1,653 records have a symbol. Two runs give
identical bytes. The current code no longer reproduces v3 (it writes
`symbol`); v3 stays as the catalogue of the v7 build.
