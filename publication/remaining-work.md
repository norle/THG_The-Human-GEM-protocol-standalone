# Publication checklist — 26 November 2026

The paired standalone MEMOTE benchmark is complete. Patched Human-GEM 2.1.1 scores 0.6490 and rebuilt B scores 0.6488 on the same 77 test functions. The totals are tied, but blocked-reaction, dead-end and duplicate-metabolite fractions are higher in B. [Results and limits](ws4/matched-refresh/README.md#paired-memote-results)

## Open items

- [ ] **Read the draft once end to end.** The MEMOTE bullet is new in the model-quality subsection and the abstract now carries the tie. Check that the wording fits the rest of the section. [Manuscript](manuscript/draft.md) · [Claim audit](manuscript/evidence-audit.md)
- [ ] **Decide how to treat the thread-count difference.** The patched score in the table is from a local two-thread run and Build B is from a four-thread server run. A server patched run matched the local one on every outcome. The server run is saved in `ws4/matched-refresh/memote-patched-server/` if you prefer a same-machine pair.

## Completed

- **Paired MEMOTE.** Both models scored from their own `result.json`, with SHA-256 checks passing. Build B was run on `rigs-server` after two local attempts failed or were cancelled. The earlier attempts are preserved in `memote-rebuilt-b/local-attempts/`. [Server provenance](ws4/matched-refresh/memote-server-provenance/environment.txt)
- **Rhea comparison audit.** The hybrid and PTR-only arms each recovered the same 49 input reactions under the gapfill flux test. The COBRApy blocked-reaction check counted 47 recoveries in Build B. The matched Build B energy-cycle check remains unevaluable because target identifiers were ambiguous. [Rhea comparison](ws1/rhea/README.md)
- **Build and analyses.** Build B and fresh replay C produced byte-identical final exports and gapfill plans using PTR-only gapfill. The functional task comparison, compartment and HPA analyses, curated quality checks, Figures 1–4 and Table 1 are saved. [Build replay](ws1/replay-b-vs-c/README.md) · [Evidence index](README.md)

## Deferred

The agreed deliverable is an internal bullet draft. Public release and archival await a release decision. Broader historical attribution and a fresh end-to-end replay with hybrid gapfill would support additional claims beyond this draft. [Publication scope](../docs/plans/publication-plan.md) · [November 23 handoff](HANDOFF-2026-11-23.md)
