# Reopened closures in the v7 builds (plan Task 16)

`publication/ws1/release_gates.py` adds the check `no-reopened-closures` to the
v5 release gates: no reaction of the final reference may allow a direction
that the `curate-directions` output (patched Human-GEM 2.1.1 plus the 25
curated directions) forbids for that stoichiometry, up to a factor
(`thg_protocol.analysis.closures.reopened_closures`). Run locally 2026-12-10:

```sh
PYTHONPATH=src python publication/ws1/release_gates.py \
  runs/draft-v7-reference.first-duplicates publication/manuscript/draft-v7-results/closures/first-build.json
PYTHONPATH=src python publication/ws1/release_gates.py \
  runs/draft-v7-reference publication/manuscript/draft-v7-results/closures/v7.json
```

| Build | Rows | Baseline reactions | Flagging reactions |
|---|---:|---:|---|
| First v7 build (duplicates) | 212 | 209 | 147 Rhea transports + the 65 β2 copies below |
| v7 | 65 | 63 | 65 β2 copies (`THG_mar…`), no Rhea transport |

The first build is caught as intended: `THG_RHEA_29303_ec` reopens the closed
MAR20193 (both directions) and `THG_RHEA_71919_ec` the reverse of the
uptake-only MAR04938.

## The 65 β2 copies (all builds)

Every row is a reversible β2 copy of a Human-GEM reaction, placed in a
compartment where Human-GEM already has a one-way reaction with the same
stoichiometry (for example `THG_mar03061_r_…`, a copy of reversible MAR03061,
next to the one-way MAR00227 in the ER). None touches a curated direction or a
closed reaction. The same check finds 71 such rows in v5 and 72 in v6, so the
class predates the Rhea work. All 65 copies carry flux; closing all of them
leaves the biomass optimum at 107.09 (107.09142419157291 against
107.09142419157294).

With these rows the check fails on v7. Whether the release gate should cover
only curated directions and closed reactions, or whether β2 should treat a
one-way Human-GEM duplicate as present (which changes the model), is a
decision for the user before Task 17.
