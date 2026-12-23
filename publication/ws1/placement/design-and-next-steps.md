# Compartment placement: design, checks and next steps

Written 2026-12-23, when the work was paused after screening.

## Why

v8 declared membranes as enclosed volumes with private metabolite pools. Its
cell membrane was 91% blocked and its vesicle 97%, and `i` was mapped to the
inner membrane (`GO:0005743`), so its copies mostly repeated matrix chemistry.

Decisions:

- Keep adding compartments. They are the point of the pipeline, so `a` and `v`
  were not simply dropped.
- Resolve the inner mitochondria by general rules, not by a special case.
- Screen several layouts first, then fully build only the best one or two.

## The rule

1. GO decides what is a membrane (everything under `GO:0016020`).
2. A compartment is a `volume` (default) or a `surface`. Declaring a membrane as
   a volume, or using a term missing from GO, is an error when
   `beta2.membrane_sides` is set and a warning in older configs.
3. A membrane enzyme goes to the volume its active site faces, using UniProt
   topology. If the side is unknown, no copy is made.
4. A surface holds only resident lipids. Soluble species come from the volume
   the enzyme faces.
5. If the reaction already exists at the target, the gene joins its GPR.

`i` is now the intermembrane space (`GO:0005758`). Mitochondrial carriers stay
`c` to `m`, as in Human-GEM. The Rhea transporter membranes are derived per
layout instead of coming from a fixed table. Configs without
`beta2.membrane_sides` give the same results as before.

## Links

Each layout declares links in `links.json`: porins between `c` and `i`, and lipid
supply from the ER, Golgi and cytosol to each surface. `drop_energy_links`
removes the fewest links that stop energy being made from nothing. In every run
that was 5, all between `c` and `i`: CoA, NADPH, creatine phosphate,
phosphopantetheine and (R)-4-phosphopantothenoyl-cysteine. Leaving H+ out of the
porin links is not enough, because other reactions carry the protons across.

## Code review before the runs

| Finding | Fix |
|---|---|
| Porin links leaked protons, and the first check rejected 93 of 153 links | Smallest-set selection, confirmed by the full energy assay |
| Searches that timed out counted as loops | Reported as undecided |
| Lipid links could start from pools the build had created | Human-GEM's own pools come first |
| An interrupted run could not be resumed | Start and resume both tested |
| Enzymes facing the nuclear envelope lumen went to the nucleus | They go to the ER |
| Peroxisome side, lipid name patterns, artifact lookup | Fixed |

The link selection was rewritten after the review, so no second reviewer has
seen it. It was checked on trial rebuilds of runs 0 and 3, and in all four runs.

Known limit: a complex with one subunit on `a/e` and one in `e` does not meet, so
one reaction is lost (`MAR06884`).

## Recommendation, not yet approved

1. **Main model:** the nine compartments plus cell membrane, lipid droplet and
   caveola. This follows the cutoff. State that caveola depends on the links.
2. **Vesicle and endosome test:** continue run 3 through gap filling. If both are
   still at zero, drop them.

## To do

- [ ] Decide on one or both full builds.
- [ ] Make the links a pipeline step. Today only `evaluate_screen.py` adds them,
      so a full build would leave them out.
- [ ] Create the layout for the main model; no screening run has that combination.
- [ ] Check whether run 3's 43 finished steps can be reused.
- [ ] Decide on the revised gap filling (151 reactions recovered with 57
      transfers, against 90 now).
- [ ] Correct the endothelial gene IDs.
- [ ] Update the manuscript, see
      [the draft v9 review](../../manuscript/draft-v9-review.md).

## Where things are

- Branch `compartment-placement`, started from `rhea-v7` at `aa16673`.
- Server: `~/thg-placement`, with the four builds in `runs/run*` and the
  evaluated models in `runs/screen/*.model.json`. Neither is in git.
- Code: `src/thg_protocol/curation/placement.py`,
  `src/thg_protocol/gapfill/links.py`, `src/thg_protocol/analysis/loopless.py`.
