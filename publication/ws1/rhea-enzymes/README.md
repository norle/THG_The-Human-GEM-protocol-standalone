# Frozen UniProt inputs for the Rhea enzyme catalogue (Human Database)

Downloaded on 2026-12-11 (10:36–10:38 UTC) from the UniProt REST API,
release **2026_04** (`X-UniProt-Release`, release date 04-November-2026; API
deployment 10-November-2026).

| File | Query | Records | SHA-256 |
|---|---|---|---|
| `uniprot-human-enzymes-2026-12-11.json.gz` | `https://rest.uniprot.org/uniprotkb/stream`, query `organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*`, fields `accession,gene_primary,cc_catalytic_activity,cc_subcellular_location,xref_ensembl,keyword`, `format=json`, `compressed=true` | 4,872 entries | `59306221593cecbe7167ad95b7b84da531b60bdcbb3c43796a58fdc0f5aa612e` |
| `uniprot-locations-sl-go-2026-12-11.tsv` | `https://rest.uniprot.org/locations/stream?query=*&format=tsv&fields=id,gene_ontologies` (the table `UniProtClient._location_go_terms` reads) | 568 locations | `20bb8cf3653b82a05240c449304169ff3cad7fd5601210dbb1249bdb566988e2` |

The SHA-256 of the gzip file is of the bytes as served (`compressed=true`).

## Frozen catalogue: `configs/rhea-enzymes-v1.json`

Built on 2026-12-11 with `publication/scripts/freeze_rhea_enzymes.py` from
these inputs, Rhea 141 (`~/thg-inputs/141.tar.bz2`), the Rhea 143 ChEBI pH 7.3
mapping, MetaNetX 4.4 `chem_xref`/`chem_prop`, GO `go-basic.obo` 2026-06-19
(SHA-256 `c72fc198…`, the release the builds pin) and the release config's
`beta2.compartment_go_terms` and `compartment_go_aliases`.
SHA-256 `a5d4ee46d99dafd1ee209b1bc2b2ac178b6add7f40663b6dcaba05be59c0a81a`.

| Funnel step | Count |
|---|---:|
| Reviewed human proteins | 4,872 |
| Protein–Rhea activities (Rhea reactions, not `RHEA-COMP` compounds) | 13,591 |
| … with experimental evidence (`ECO:0000269`, PubMed) | 9,505 |
| … distinct Rhea reactions among them | 4,733 |
| … with other evidence only (counted, not added) | 4,086 |
| Skipped: transport (`isTransport`) | 1,921 |
| Skipped: generic or polymer participant (`GENERIC:`/`POLYMER:` compound) | 2,437 |
| Skipped: unbalanced or not approved | 35 |
| Records (protein × Rhea × compartment) | 7,949 (2,774 Rhea reactions) |
| … default cytosol (no location maps) | 351 (4.4%) |
| … one-way (experimental UniProt direction) / reversible | 1,808 / 6,141 |
| … undefined stoichiometry | 0 |

Records per compartment: a 883, c 2,210, e 495, g 445, i 116, l 290, m 830,
n 678, r 1,430, v 267, x 305.
