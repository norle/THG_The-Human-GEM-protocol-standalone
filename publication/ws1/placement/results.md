# Screening results, 2026-12-23

Four layouts were built up to the Rhea transports (43 steps) and evaluated with
and without the declared links. They are screening builds: no gap filling, and
the links were added only to the evaluated copies. None is a finished model.

## Verdict

The cutoff was fixed before the runs (see [README](README.md)): the pooled
loop-free share of all β2 copies in run 0, which came out at 28.4% with links
(643/2,262) and 25.9% without (586/2,262).

| Compartment | Runs | Loop-free copies, with links | Without links | Verdict |
|---|---|---|---|---|
| Cell membrane `a` | 2, 3 | 106/123 (86%) | 48/123 (39%) | passes |
| Lipid droplet `d` | 1, 2, 3 | 35/41 (85%) | 11/41 (27%) | passes |
| Caveola `k` | 3 | 29/34 (85%) | 2/34 (6%) | passes, only because of the links |
| Intermembrane space `i` | all | 57/75 (76%) | 0/75 | passes, only because of the links |
| Vesicle `v` | 1, 2 | 0/162 | 0/162 | fails, provisional |
| Vesicle `v` | 3 | 0/141 | 0/141 | fails, provisional |
| Endosome `o` | 3 | 0/46 | 0/46 | fails, provisional |

- Each compartment that passes has the same numbers in every run that includes it.
- Vesicle copies are mostly blocked, not looping: 4 of 141 can carry flux in
  run 3. Missing supply routes are the likely cause, and gap filling may add some.
- For comparison, sampling found no loop-free copy in v8's cell membrane (45
  flux-carrying copies), inner mitochondria (50) or vesicle (12).

## Runs

| Run | Copies loop-free, with links | Without links | Reactions, with / without links |
|---|---|---|---|
| `run0-baseline` | 643/2,262 (28.4%) | 586/2,262 (25.9%) | 16,848 / 16,700 |
| `run1-vesicle-droplet` | 678/2,467 (27.5%) | 597/2,467 (24.2%) | 17,312 / 17,073 |
| `run2-cell-membrane` | 789/2,571 (30.7%) | 634/2,571 (24.7%) | 17,629 / 17,221 |
| `run3-all-candidates` | 818/2,630 (31.1%) | 636/2,630 (24.2%) | 17,745 / 17,296 |

Every run, with and without links: 57/57 essential tasks, no energy-generating
cycle, 31.5 ATP per glucose, biomass 187.35. v8's biomass of 168.27 is not a
like-for-like comparison, because v8 includes gap filling.

Human Database reactions in the new compartments, loop-free with links (run 3):
cell membrane 20/58, lipid droplet 34/36, vesicle 0/39, endosome 0/19. Caveola
has none.

## Limits

- Surface copies get their lipids through the declared links, so their share
  largely measures those links.
- Vesicle and endosome have no declared links, so their result is provisional
  until gap filling.
- Some transport searches ran out of time (10 minutes per direction) and count
  as undecided: 27 to 29 in runs 1 and 2, 5 or 6 in run 3, none in run 0. No
  β2 copy is undecided, so the cutoff is not affected.
- No loop-free vesicle or endosome transport was found in any run.
