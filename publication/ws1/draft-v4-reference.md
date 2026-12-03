# Draft v4 reference replay

Run `draft-v4-reference` on rigs-server, config
[`draft-v4-reference-rigs.json`](draft-v4-reference-rigs.json) (ck and ci
removed, cytoplasm→c and extracellular→e aliases, 14 allowed connections,
post-gapfill validation with the Essential task suite). It is compared with
the archived v3 replay `draft-v3-sgpr-fix-reference`. Numbers are from
[`draft-v4-reference/result.json`](draft-v4-reference/result.json), written by
[`draft-v4-reference/summarize.py`](draft-v4-reference/summarize.py) from
both run directories.

Code: the run was started at `d6c1f57`; no reference-path source changed
after `826bcfb`, and the exported reference is byte-identical to the
`draft-v4-precheck` run's (`thg-reference.json` SHA-256 `3e4596b7…`).

Run note: the first attempt deadlocked in `validate-gapfill` (COBRApy's
default 64-worker forked pool; all workers blocked on locks for 1 h 50 min,
while the precheck had finished the same stage in 617 s). It was killed, its
dead-owner lock removed with `thg-run unlock`, and the run resumed with
spawned workers (`processes=32`); stages 1–47 were reused and
`validate-gapfill` reran as attempt 2 (1,155 s). Worker count and start method
do not enter fingerprints or results.

## Gates

| check | v3 | v4 |
|---|---|---|
| gate-beta2 | passed | passed |
| gate-gapfill | warning | warning (no blocking findings) |
| energy assay, JSON / XML export | passed / passed | passed / passed |
| Essential tasks (57) | not requested | passed (tolerance 1e-6) |

## β2 compartment copies

| | v3 | v4 |
|---|---:|---:|
| proposed | 5,102 | 4,395 |
| rejected by the expansion energy gate | 17 | 14 |
| retained | 5,085 | 4,381 |
| flux-capable before gapfill | 720 | 1,075 |
| flux-capable after gapfill | 775 | 1,129 |

Proposed / retained / flux-capable after gapfill, by target compartment:

| compartment | v3 | v4 |
|---|---|---|
| a | 776 / 776 / 17 | 549 / 549 / 85 |
| c | 193 / 191 / 72 | 192 / 191 / 84 |
| ci | 58 / 58 / 3 | — |
| ck | 208 / 208 / 3 | — |
| e | — | 366 / 366 / 132 |
| g | 206 / 206 / 13 | 183 / 183 / 48 |
| i | 596 / 596 / 10 | 491 / 491 / 49 |
| l | 119 / 119 / 6 | 100 / 100 / 12 |
| m | 676 / 671 / 161 | 593 / 588 / 180 |
| n | 553 / 553 / 54 | 469 / 469 / 66 |
| r | 792 / 785 / 274 | 756 / 749 / 294 |
| v | 512 / 512 / 0 | 386 / 386 / 12 |
| x | 413 / 410 / 162 | 310 / 309 / 167 |

The lower proposal count comes from the December 2 expansion planner (v3
resolution reproduced on the v3 inputs gives 4,604 with ck and ci, 4,395
without; [ws3/ck-ci-removal](../ws3/ck-ci-removal/README.md)), and the e
alias adds 366 extracellular copies. Flux-capable copies rise by 354 despite
707 fewer proposals.

## Gapfill

| | v3 | v4 |
|---|---:|---:|
| candidates | 10,007 | 4,225 |
| selected and added | 170 | 55 |
| additions blocked in the released model | 92 | 0 |
| inactive additions dropped | 0 | 0 |
| energy-gate rejections | 1 | 1 |
| blocked reactions before gapfill | 5,542 | 4,456 |
| blocked reactions after gapfill | 5,553 | 4,379 |
| reactions unblocked by gapfill | 81 | 77 |

The single energy-gate rejection is the same in both runs:
`GAPFILL_PTR_MAM02530c_MAM02530m`, which closed a cycle charging `MAM01261c`.
In v3 the blocked count rises after gapfill because 92 of the 170 additions
are themselves blocked; in v4 every addition carries flux.

## Energy

The reference report now carries the energy section (Task 5). Requested
16 MNX energy metabolites; 11 cytosolic pools tested, no cycles, no ambiguous
or missing pools. Five requested IDs (MNXM12233, MNXM191, MNXM223, MNXM558,
MNXM7517) are not in the model. The assay covers cytosolic pools only:
84 non-cytosolic pools of the 11 tested metabolites are listed as unassayed.
The expansion gate rejected 14 copies and the gapfill gate 1 transport, as
listed in the report.

## Model and checksums

| | v3 | v4 |
|---|---:|---:|
| reactions | 18,003 | 17,184 |
| metabolites | 15,870 | 13,577 |
| genes | 2,870 | 2,870 |

| file | v3 SHA-256 | v4 SHA-256 |
|---|---|---|
| thg-reference.json | `b32001f94a0db981…` | `3e4596b7c1fa43230786c56a59720ef9d5efc616f6d0303f825522168adeca36` |
| thg-reference.xml | `cd9154003cb45210…` | `c67a510926e0de5ede3eb788287ab1bb0742d4aab87c9c4fbe0d475578c722ed` |
