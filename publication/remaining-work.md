# Publication checklist — 7 December 2026

Draft v3 is written on the v5 reference: text, Figures 1–4 and Table 1. The v5
reference passes conservation, leak and all-compartment energy checks, all
VerifyModel and Essential tasks, and 254 of 257 Full tasks.
[Draft v3](manuscript/draft-v3.md) · [v5 results](manuscript/draft-v5-results/README.md) ·
[Claim audit](manuscript/evidence-audit.md#draft-v3-v5-reference)

## Open items

- [ ] **Read draft v3 once end to end.** Check the new sections (direction
  curation, Rhea first, endothelial module) against the rest. Check the
  figures at print size. [Draft v3](manuscript/draft-v3.md) · [Figures](figures/README.md)
- [ ] **Rhea annotations.** `add-rhea-transports` writes `RHEA:<n>`
  instead of the bare number used by Human-GEM and MEMOTE. The 4 new genes get
  no name, UniProt accession or other annotation. These cause v5's 3 extra
  MEMOTE failures. Fix the stage and apply it in the next rebuild; the fix
  changes the reference checksum. [MEMOTE](manuscript/draft-v5-results/memote/README.md)
- [ ] **Compartment names.** `a` and `v` have empty names in the v5 export.
  Fill them in (cell membrane, vesicle) before release.
- [ ] **Unexplained details to state or trace.** Why ATP synthase (MAR06916) is
  removed in lung without preservation. Task 179's numerical flag (GLPK,
  2.2e-7).

## Decided

- **Blocked copies stay** in the reference and are reported by class:
  1,073 of 4,380 copies carry flux (user, 2026-12-07).
- **Biomass optimum.** Keep the phosphate-hydrolysis rule and report 107.09
  with the backwards-phosphatase explanation (user, 2026-12-07).
- **Energy carriers in compartments without native pools.** Closed by v5:
  the energy gates assay all 11 compartments, and direction curation removed
  the reversible phosphatase routes. The remaining blocked copies in `a`,
  `v` and `i` are reported, not moved.
- **Thread-count difference in the draft v2 MEMOTE pair.** Superseded: the v3
  draft does not use the Build B MEMOTE pair.

## Completed

- **v5 reference.** Built unattended on rigs-server (2026-12-04, `a238589`).
  It passed every gate. [Replay](ws1/draft-v5-reference.md)
- **Downstream results.** Tasks, quality, transport arms, Rhea first, lung with
  the bile acid trace, endothelial and proton origins.
  [v5 results](manuscript/draft-v5-results/README.md)
- **MEMOTE on v5.** 0.6478 against 0.6490 for the input, with 91 tests
  failed, 46 passed and 10 skipped. It is in draft v3 and Table 1.
  [MEMOTE](manuscript/draft-v5-results/memote/README.md)
- **Figures and Table 1.** `python publication/scripts/plot_draft_v3.py`.
  [Figure index](figures/README.md) · [Table 1](manuscript/table1-v3.csv)

## Deferred

The agreed deliverable is an internal draft. Public release and archival await
a release decision. [Publication scope](../docs/plans/publication-plan.md)
