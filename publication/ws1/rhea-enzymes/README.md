# Frozen UniProt inputs for the Rhea enzyme catalogue (Human Database)

Downloaded on 2026-12-11 (10:36–10:38 UTC) from the UniProt REST API,
release **2026_04** (`X-UniProt-Release`, release date 04-November-2026; API
deployment 10-November-2026).

| File | Query | Records | SHA-256 |
|---|---|---|---|
| `uniprot-human-enzymes-2026-12-11.json.gz` | `https://rest.uniprot.org/uniprotkb/stream`, query `organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*`, fields `accession,gene_primary,cc_catalytic_activity,cc_subcellular_location,xref_ensembl,keyword`, `format=json`, `compressed=true` | 4,872 entries | `59306221593cecbe7167ad95b7b84da531b60bdcbb3c43796a58fdc0f5aa612e` |
| `uniprot-locations-sl-go-2026-12-11.tsv` | `https://rest.uniprot.org/locations/stream?query=*&format=tsv&fields=id,gene_ontologies` (the table `UniProtClient._location_go_terms` reads) | 568 locations | `20bb8cf3653b82a05240c449304169ff3cad7fd5601210dbb1249bdb566988e2` |

The SHA-256 of the gzip file is of the bytes as served (`compressed=true`).
