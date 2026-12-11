# Comparison models

Models the paper compares against that are not already pinned in `models/`.

## Recon3D (BiGG)

- Source: `http://bigg.ucsd.edu/static/models/Recon3D.json`
- Downloaded: 2026-12-11T10:28:58Z
- File: `source/Recon3D.json`, 7,839,114 bytes
- SHA-256: `aba925f17547a42f9fdb4c1f685d89364cbf4979bbe7862e9f793af7169b26d5`
- Loads with COBRApy 0.31: 10,600 reactions, 5,835 metabolites, 2,248 genes,
  compartments c, e, g, i, l, m, n, r, x.
- 3,703 of the 5,835 metabolites carry a `metanetx.chemical` annotation. The
  energy assay matches carriers by MetaNetX ID, so its Recon3D numbers cover
  only those metabolites.
- Recon3D's genes are Entrez IDs, so the HPA agreement analysis (Ensembl
  genes) leaves it out.

## Currency metabolites for `measure_connectivity.py`

H⁺, H₂O, ATP, O₂, NADP⁺, NADPH, ADP, NAD⁺, Pᵢ, NADH, PPᵢ, CoA and CO₂.
Checked against MetaNetX 4.4 `chem_prop.tsv` on 2026-12-11: MNX 4.4 calls
water `WATER`, O₂ `MNXM735438`, ADP `MNXM40333`, NADPH `MNXM738702` and CoA
`MNXM727276`. The script also accepts the pre-4.x IDs (`MNXM2`, `MNXM4`,
`MNXM6`, `MNXM7`, `MNXM12`), the O₂ ID the THG models carry (`MNXM735437`), and
BiGG base IDs, so models annotated from older releases are treated alike.
