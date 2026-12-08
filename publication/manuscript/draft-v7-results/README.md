# Draft v7 results: v6 with the schema 3 Rhea transport catalogue

Status as of 2026-12-08: build running on rigs-server (`~/v7`).

## Decision

v7 is v6 with more experimentally supported human Rhea transports (spec:
[`2026-12-08-rhea-transport-expansion-design.md`](../../../docs/superpowers/specs/2026-12-08-rhea-transport-expansion-design.md)).
The only config changes from v6 are `gapfill.rhea_catalogue` →
[`configs/rhea-transports-v3.json`](../../../configs/rhea-transports-v3.json)
(schema 3; funnel in [`publication/ws1/rhea/README.md`](../../ws1/rhea/README.md))
and `gapfill.rhea_chebi_additions` →
[`configs/rhea-chebi-additions-v1.json`](../../../configs/rhea-chebi-additions-v1.json).

- Direction: one-way only with experimental (`ECO:0000269`) UniProt evidence,
  otherwise reversible; the all-compartment energy gate decides.
- Membrane subtypes mapped (apical/basolateral/basal, Golgi stack/TGN, SR).
- Pools are matched by ChEBI (with Rhea's pH 7.3 aliases) or MetaNetX 4.4
  identity. Missing pools are created (a compartment copy, or a new metabolite
  from MetaNetX formula and charge) and left blocked; PTR gap filling never
  pairs them.
- ChEBI additions: 11 model species whose ChEBI ID names a less specific or
  differently charged entity than Rhea's (UDP-glucose, UDP-GalNAc, sialate,
  fructose, galactose, pantothenate, dehydroascorbate, reverse T3, Leu-Pro,
  propanoylcarnitine, malate) get Rhea's ID added, originals kept. Without
  them the dry run created duplicate pools for these species (and a neutral
  malic acid).

## Dry run on the v6 gapfill source (before the build)

`publication/scripts/rhea_placement_dry_run.py` on the v6 `export-beta2`
model (the stage's source), energy gate over all compartments:

| Outcome (Rhea reaction × compartment pair) | v6 build | v7 dry run, no additions | v7 dry run, with additions |
|---|---:|---:|---:|
| Added | 14 | 426 | 418 |
| ... of which need created pools | – | 108 | 95 |
| Already present | 49 | 121 | 129 |
| Missing pool | 36 | – | – |
| Ambiguous | 1 | 3 | 3 |
| Generic chemical / undefined stoichiometry | – | 45 / 18 | 45 / 18 |
| Rejected by the energy gate | 0 | 0 | 0 |
| Created pools (copies / new) | – | 171 (51 / 120) | 148 (51 / 97) |
| New genes | 4 | 161 | 161 |

All 14 v6 transports are among the v7 additions.

## Build

```bash
# on rigs-server, repo root
mkdir -p ~/v7 && nohup bash publication/ws1/v7_pipeline.sh > ~/v7/pipeline.out 2>&1 < /dev/null &
```

Results (gates, v6 vs v7 comparison, flux status of every Rhea transport) are
added here when the pipeline finishes.
