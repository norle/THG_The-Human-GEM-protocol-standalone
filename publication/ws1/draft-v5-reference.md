# Draft v5 reference replay

Run `draft-v5-reference` on rigs-server, config
[`draft-v5-reference-rigs.json`](draft-v5-reference-rigs.json). It differs
from v4 in three ways: reaction directions are curated before β2
(`reference.direction_curation`), human Rhea transports are placed before
PTR-only gapfill (`gapfill.rhea_before_ptr`, catalogue
`configs/rhea-transports-v2.json`), and the β2 and gapfill energy gates assay
every compartment (`energy_assay_compartments: "all"`). It is compared with
the v4 replay `draft-v4-reference`. Numbers are from
[`draft-v5-reference/result.json`](draft-v5-reference/result.json), written by
[`draft-v5-reference/summarize.py`](draft-v5-reference/summarize.py) from
both run directories. The blocked-reaction comparison is in
[`draft-v5-reference/blocked-diff.json`](draft-v5-reference/blocked-diff.json).

Code: the run started at `a238589` on December 4, 2026 at 15:57 and finished
at 18:32. A first attempt at `81dddac` was stopped after 16 minutes: review
found the oxygenation rule restricting the O2 exchange. `a238589` never
restricts boundary reactions. The aborted run is kept on rigs-server as
`runs/draft-v5-reference.aborted-o2-exchange`.

## Gates

| check | v4 | v5 |
|---|---|---|
| gate-beta2 | passed | passed |
| gate-gapfill | warning (no blocking findings) | warning (no blocking findings) |
| energy assay, JSON / XML export | passed / passed (cytosol) | passed / passed (11 compartments) |
| Essential tasks (57) | passed (tolerance 1e-6) | passed (tolerance 1e-6) |
| Rhea counts equal the Task 3 offline count | — | yes |

## Direction curation (new stage `curate-directions`)

Runs on the β1 export, before β2 expansion. 60 reactions were made
irreversible: 13 by the phosphate-hydrolysis rule, 12 by the oxygenation rule
and 35 by UniProt physiological direction. 20 of them were reoriented
(written against the physiological direction). None was reverted: biomass and
the Essential suite pass before and after. 10 reactions with UniProt evidence
were skipped because the orientation could not be resolved. The energy assay
finds no cycles before or after.

## β2 compartment copies

| | v4 | v5 |
|---|---:|---:|
| proposed | 4,395 | 4,380 |
| rejected by the expansion energy gate | 14 | 0 |
| retained | 4,381 | 4,380 |
| flux-capable before gapfill | 1,075 | 1,021 |
| flux-capable after gapfill | 1,129 | 1,073 |

The expansion gate rejects nothing in v5 even though it now assays all 11
compartments. Of the 14 copies the v4 gate rejected, 2 (MAR02950 in `c` and
`x`) are no longer proposed. The other 12 are created in v5 and close no
cycle. Their own parents were not curated, so the v4 cycles must have run
through reactions that direction curation restricted. 7 of the 14 copies that
exist only in v5 carry flux.

Proposed / retained / flux-capable after gapfill, by target compartment:

| compartment | v4 | v5 |
|---|---|---|
| a | 549 / 549 / 85 | 546 / 546 / 39 |
| c | 192 / 191 / 84 | 189 / 189 / 81 |
| e | 366 / 366 / 132 | 366 / 366 / 132 |
| g | 183 / 183 / 48 | 182 / 182 / 47 |
| i | 491 / 491 / 49 | 491 / 491 / 49 |
| l | 100 / 100 / 12 | 100 / 100 / 12 |
| m | 593 / 588 / 180 | 591 / 591 / 181 |
| n | 469 / 469 / 66 | 468 / 468 / 64 |
| r | 756 / 749 / 294 | 752 / 752 / 289 |
| v | 386 / 386 / 12 | 386 / 386 / 12 |
| x | 310 / 309 / 167 | 309 / 309 / 167 |

### Why the cell membrane lost 46 flux-capable copies

Of the 62 reactions present in both models that carry flux in v4 and are
blocked in v5, 43 are cell-membrane (`a`) copies, 14 are native, and 5 are
copies in `m`, `r`, `c` and `n`. Only 3 of the 43 `a` copies have a
direction-curated parent. The rest lost their supply route.

- `a` has no native H₂O, Pi, H⁺, ATP or ADP pools. The 43 copies share the
  copied pools: 23 use H₂O and Pi, 20 use ATP and ADP.
- In v4 the only way to balance those pools was through phosphatase copies
  that could run backwards, phosphorylating a substrate from Pi without ATP.
  MAR03776 (PIP3 3-phosphatase), MAR02186 (alkaline phosphatase) and MAR02125
  (dTTP nucleotidohydrolase) were reversible in v4. MAR02125 was already
  identified in Task 1 as the source of five cell-membrane energy cycles in v4.
- In v5 the phosphate-hydrolysis rule makes all three hydrolysis-only.
- β2 also no longer creates the `a` copies of MAR04390, MAR04816 and MAR06558.
  It finds them equivalent to the now irreversible copies of MAR00068,
  MAR02186 and MAR03776 (`equivalent-existing-reaction`). Once the reversible
  reaction becomes one-way, it matches the one-way duplicate. All 15 copies
  that exist only in v4 are dropped this way. The sixteenth v4-only reaction
  is a PTR.

The v4 flux in `a` therefore relied on reversible phosphate transfer that the
v5 rules exclude. The drop is part of the open question of where β2 may place
copies that need energy carriers ([remaining work](../remaining-work.md)).

Of the 14 native reactions blocked only in v5, 6 were curated directly
(3 oxygenation, 3 UniProt) and 8 are downstream of curated reactions. One
native reaction, MAR09586, is unblocked in v5.

## Rhea transports (new stage `add-rhea-transports`)

The 127 catalogue records group into 100 Rhea reactions per compartment pair
(proteins merged). Of these, 14 were placed, 49 were already present, 36 had a
missing pool, 1 was ambiguous (RHEA:28747), 0 were unbalanced and 0 were
rejected by the energy gate. Four
new genes were created (ENSG00000151475, ENSG00000152128, ENSG00000161091,
ENSG00000164073). 13 of the 14 placed reactions carry flux. The blocked one is
the lysosomal chloride import `THG_RHEA_29823_lc`.

| reaction | equation | direction |
|---|---|---|
| THG_RHEA_29351_ec | zinc c ⇌ e | both |
| THG_RHEA_29655_lc | cysteine c → l | one-way |
| THG_RHEA_29823_lc | chloride l → c | one-way (blocked) |
| THG_RHEA_60368_ec | urate e ⇌ c | both |
| THG_RHEA_66324_ec | iodide e ⇌ c | both |
| THG_RHEA_66616_ec | Mg²⁺ c → e with 2 Na⁺ e → c | one-way |
| THG_RHEA_71059_ec | arginine c → e with leucine e → c | one-way |
| THG_RHEA_71067_ec | arginine c → e with phenylalanine e → c | one-way |
| THG_RHEA_71071_ec | arginine c → e with cysteine e → c | one-way |
| THG_RHEA_71075_ec | arginine c → e with cystine e → c | one-way |
| THG_RHEA_72855_mc | dADP c ⇌ m against ADP | both |
| THG_RHEA_73699_mc | ADP c ⇌ m against dATP | both |
| THG_RHEA_73703_rc | UDP-GlcNAc c → r against UDP-glucuronate | one-way |
| THG_RHEA_76339_ec | urate e → c with 2 Na⁺ | one-way |

Rhea placement unblocked no compartment copy. See the
[transport-arms comparison](../manuscript/draft-v5-results/transport-arms/README.md).

## Gapfill

| | v4 | v5 |
|---|---:|---:|
| candidates | 4,225 | 4,221 |
| selected and added | 55 | 54 |
| additions blocked in the released model | 0 | 0 |
| inactive additions dropped | 0 | 0 |
| energy-gate rejections | 1 | 1 (in 4 compartments) |
| blocked reactions before gapfill | 4,456 | 4,521 |
| blocked reactions after gapfill | 4,379 | 4,448 |
| reactions unblocked by gapfill | 77 | 73 |

The energy gate rejects the same transport in both runs,
`GAPFILL_PTR_MAM02530c_MAM02530m`. In v5 the all-compartment assay finds it
charging `MAM01261` in `c`, `g`, `m` and `x`. v5 does not select v4's nuclear
transport `GAPFILL_PTR_MAM02128c_THG_mam02128_n_…`.

## Energy

The reference report assays 16 requested MNX energy metabolites in all 11
compartments. 90 compartment pools were tested, with no cycles and no
ambiguous or missing pools. No pool is left unassayed. Pools not found are
requested metabolites with no pool in that compartment.

| compartment | tested | not found | cycles |
|---|---:|---:|---:|
| a | 10 | 6 | 0 |
| c | 11 | 5 | 0 |
| e | 10 | 6 | 0 |
| g | 6 | 10 | 0 |
| i | 10 | 6 | 0 |
| l | 5 | 11 | 0 |
| m | 10 | 6 | 0 |
| n | 10 | 6 | 0 |
| r | 8 | 8 | 0 |
| v | 4 | 12 | 0 |
| x | 6 | 10 | 0 |

## Model and checksums

| | v4 | v5 |
|---|---:|---:|
| reactions | 17,184 | 17,196 |
| metabolites | 13,577 | 13,579 |
| genes | 2,870 | 2,874 |

| file | v4 SHA-256 | v5 SHA-256 |
|---|---|---|
| thg-reference.json | `3e4596b7c1fa43230786c56a59720ef9d5efc616f6d0303f825522168adeca36` | `ed14dbba57b575f7050ad989be306c1293ea27ce299a728746d74fa38b1d0819` |
| thg-reference.xml | `c67a510926e0de5ede3eb788287ab1bb0742d4aab87c9c4fbe0d475578c722ed` | `827df9828816e2ad6b40a111279bfdbb3f019321be85985e18215b06e3c57400` |

The compartments `a` and `v` have empty names in the export.
