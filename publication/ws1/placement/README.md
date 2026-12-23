# Compartment placement screen

Four compartment layouts built with the general placement rule
(`src/thg_protocol/curation/placement.py`), up to the Rhea transports and
without gap filling.

**Status (2026-12-23): screening finished, work paused before any full build.**

- [results.md](results.md): what the four runs showed
- [design-and-next-steps.md](design-and-next-steps.md): the placement rule,
  the code review, known limits, and what is left to do
- [results/](results): raw evaluation output, one JSON per run and variant

| Layout | Compartments |
|---|---|
| `run0-baseline` | Human-GEM's nine; `i` is the intermembrane space |
| `run1-vesicle-droplet` | + vesicle, lipid droplet (surface) |
| `run2-cell-membrane` | + cell membrane (surface) |
| `run3-all-candidates` | + endosome, caveola (surface) |

## How a compartment is judged (fixed 2026-12-23, before the server runs)

- Measure: share of a compartment's β2 copies that can carry flux without an
  internal loop. Human Database reactions are listed next to it.
- Cutoff: at least the pooled share of all copies in `run0-baseline` (total
  loop-free over total copies, not the mean of the compartments).
- Main variant: with the declared links, which belong to the layout. The
  variant without links is always reported too.
- Undecided searches are not counted as loops: shares are given as a range.
- Known limits. Surface copies are supplied by the lipid links, so their share
  largely measures those. Vesicle and endosome have no declared link and depend
  on transports that gap filling would add, so failing here is provisional.
  During code review, trial rebuilds of runs 0 and 3 already showed no
  loop-free vesicle or endosome copy without links.

## Reproduce

1. `publication/scripts/freeze_membrane_sides.py`
2. `publication/scripts/make_placement_layouts.py`
3. `publication/scripts/freeze_rhea_enzymes.py --sides ...` and
   `freeze_rhea_transports.py --schema 3 --membranes ...` per layout
4. `screen.sh` on the server (`run_screen.py`, then `evaluate_screen.py`)
