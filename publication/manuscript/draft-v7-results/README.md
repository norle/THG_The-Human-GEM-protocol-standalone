# Draft v7 results: v6 with the schema 3 Rhea transport catalogue

Status as of 2026-12-09 13:45: **second v7 build running** on rigs-server
(`~/v7`, started 11:31, code `0bcd87b`; `pipeline.log` says `a238589` because
code is synced by `git archive`). Expected: reference about 14:15, quality step
about 15:10, then lung, endothelial, energy assay and MEMOTE. The first build is
superseded (see [First build: duplicates](#first-build-duplicates)).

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

## First build: duplicates

The first build (2026-12-08 16:04–19:27) passed gates and tasks, but its
downstream steps failed on a temporarily full `/home`. Rerunning them showed
a defect, so it was stopped:

- 146 of its 418 Rhea transports repeated the stoichiometry of an existing
  Human-GEM reaction. The presence check required the existing bounds to
  cover the Rhea direction. Most v7 transports are reversible (no
  experimental direction), so every one-way original got a reversible copy.
- One copy (`RHEA:29303`) reopened MAR20193, the succinate/H⁺ efflux closed
  in the patched Human-GEM. With `RHEA:71919` (a reversible copy of the
  uptake-only MAR04938), the model could export succinate and the biomass
  optimum rose from 107.09 to 118.78. Either copy alone restores 118.78; with
  all Rhea transports off it is 107.09
  ([`quality/rhea-biomass-first-v7-build.json`](quality/rhea-biomass-first-v7-build.json)).
- Fix (`36f3b85`, user-approved 2026-12-09): an existing reaction with the
  same stoichiometry, whatever its bounds, makes the transport present. The
  model's reaction and bounds win, and the Rhea ID is added to its annotation
  (report key `annotated`). Dry run on the same `export-beta2` input: 272
  added, 63 existing reactions annotated, 87 new genes, no duplicate
  stoichiometries.

The first build is kept as `runs/draft-v7-reference.first-duplicates` (local
and rigs) with state in `~/v7-first-duplicates` (local copy:
`runs/v7-rigs-first-duplicates`). Its quality rows are in
[`quality/rows-first-v7-build.json`](quality/rows-first-v7-build.json).

## Build

```bash
# on rigs-server, repo root
mkdir -p ~/v7 && nohup bash publication/ws1/v7_pipeline.sh > ~/v7/pipeline.out 2>&1 < /dev/null &
```

Results (gates, v6 vs v7 comparison, flux status of every Rhea transport) are
added here when the pipeline finishes.
