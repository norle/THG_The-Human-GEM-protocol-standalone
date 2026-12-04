# Direction curation on the v4 β1 export (v5 plan Task 1b)

`measure.py` runs `thg_protocol.curation.directions.curate_directions` on the
v4 β1 export, outside the workflow. The settings are those of the v5
`curate-directions` stage:

- rules `oxygenation` and `phosphate-hydrolysis`;
- frozen UniProt physiological directions joined to Rhea
  (`configs/direction-evidence.json`, 2,848 Rhea reactions);
- the biomass and Essential-task gate;
- the all-compartment energy assay before and after.

It ran on rigs-server on 2026-12-04 in 257 s, at commit `a238589`. The report is
`beta1-curation.json`.

```sh
python publication/manuscript/draft-v5-results/directions/measure.py \
  runs/draft-v4-reference/artifacts/export-beta1/attempt-0001/thg-beta1-candidate.json \
  configs/direction-evidence.json files/metabolic_tasks/metabolicTasks_Essential.txt OUT_JSON
```

| | Count |
|---|---:|
| Reactions made irreversible | 60 |
| – O2-consuming oxygenation (rule) | 12 |
| – phosphate or pyrophosphate hydrolysis (rule) | 13 |
| – UniProt physiological direction, all proteins agree | 35 |
| of which written backwards and reoriented | 20 |
| Skipped: UniProt orientation could not be matched to the equation | 10 |
| Reverted by the biomass or task gate | 0 |
| Essential tasks failing before / after | 0 / 0 |
| Energy cycles before (all compartments) | `MNXM21@r` |
| Energy cycles after | none |

The rules leave out any reaction that moves H+ or Na+ between compartments,
because a gradient can drive it either way. A UniProt direction is applied only
when every protein in the reaction's gene rule has the same single direction for
that Rhea reaction. Each applied change records its evidence in the report:

- the rule;
- or, for UniProt, each accession with its direction and evidence codes.

**Why direction, not balance.** An energy-generating cycle needs no unbalanced
reaction. Fritzemeier et al. (2017) found most of them in fully balanced models,
where reversible reactions run against their thermodynamic direction. The
`MNXM21@r` cycle runs through two balanced reactions, MAR01960 and MAR01987
(CYP17A1). Both consume O2 and are written as reversible. Fixing their
direction removes the cycle. Mass or charge balancing would not.

MAR02125 (dTTP hydrolysis) is made irreversible here too. In v4 its membrane
copy drove the five cell-membrane cycles (`../energy-all-compartments/`). In
v5, β2 copies inherit the curated direction.

**Correction.** The first measurement (65 applied) restricted the O2 exchange
MAR09048 to secretion, because it has O2 on one side only. That closed O2
uptake. Biomass and the Essential tasks did not catch it: with O2 uptake closed,
the model still reaches the same biomass through superoxide uptake and
oxygenases running backwards. The final code review found it.
Boundary reactions are now never touched.

A UniProt direction now also needs every annotated protein to state that
direction. A protein with the activity but no direction blocks the change.
Both fixes are in commit `a238589`, and the figures above are from the rerun.
The first v5 build was stopped and restarted on the fixed code.
