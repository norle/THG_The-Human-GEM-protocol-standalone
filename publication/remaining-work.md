# Publication checklist — 16 December 2026

Current manuscript: [draft 8](manuscript/draft-v8.md), draft 7 with the text
corrections of the [draft 7 review](manuscript/draft-v7-review.md) applied
(interpretation of the Human Database flux classes, GIMME "selected" wording,
module counts, earlier-build comparisons kept descriptive, benchmark solver and
thresholds, placement/transport/gap-filling accounting, Methods details,
references 35–37). Five main figures, Table 1 and S11–S12. Built on the v8
reference: 0/99 positive energy tests, 255/255 mapped tasks, biomass 168.27
(107.09 without the Human Database).
[v8 results](manuscript/draft-v8-results/README.md) ·
[Claim audit](manuscript/evidence-audit.md#draft-v6-v8-reference)

## Open items

- [ ] **Figures (review, Visual review).** Relabel Figure 5B "selected" and
  Figure 5C "Non-lumped"/"Lumped"; Figure 1 input "Patched Human-GEM 2.1.1",
  numbered stages, outputs "Lung, 19,209" and "Lung + endothelial module,
  19,516"; Figure 2A gray = "No complete assay"; "Mitochondrial inner
  membrane" in Figures 2–3 and S12; Figure 4C labels outside the bars, +54 and
  +860; Figure 5 core/union beside the medians, +1/+2. TIFF/EPS copies in PLOS
  fonts at 8–12 pt.
- [ ] **Tables.** Split Table 1 (main: size, blocked, energy tests, biomass,
  tasks; companion: chemistry and software scores); move Table 2 to Methods or
  the supplement.
- [ ] **Flow edits (review, Wording and flow).** Merge Introduction paragraphs
  on evidence resources, move the algorithm inventory to Methods, compress the
  two catalogue sections, gather the italic 2023 comparisons into one paragraph.
- [ ] **Three new citations** `[REF PMID 20097752]`, `[REF PMID 22031603]`,
  `[REF PMID 30417250]` to complete from PubMed.

- [ ] **Title.** Pick one of the three candidates under `# [Title TBD]` in
  draft 8, or another.
- [ ] **Thesis reference.** Author, title and year for `[REF thesis]` (R6 and
  Methods); then renumber references 1–42 by first citation.
- [ ] **Supplement S1–S12** (list at the end of draft 8) and the **cover
  letter**.
- [ ] **Release decisions:** public repository and Zenodo deposit (the
  `[TODO before submission]` in Data and Code Availability); nothing is public
  yet.
- [ ] **Full legacy gap-filling rerun on the same input (spec N2).** Draft v6
  reports only the `sink_only` summary (2,593 of 6,263 targets).

- [x] **Draft v6 on v8 (Tasks 8–12, 2026-12-15).** v8 results copied back and
  verified (`e0c34bd`), gap-filling and comparison tables (`c9b33ff`),
  numbers, Table 1 and claim audit (`def7a1a`), figures (`8798072`), Abstract
  299 words and Author Summary 189 words; no banned phrases.

- [x] **Endothelial pathway names fixed (2026-12-14); rerun endothelial and
  energy-all on rigs (done 2026-12-14 11:59, all rc 0).** v8 `endothelial` failed (rc 2): `T_Lglycine_c_r`
  imbalanced, C +18 H +28. Cause: the pathway loader's substring fallback
  (`find_metabolite_robust`) resolved names the model does not use to the first
  metabolite *containing* them: `L-glycine` → Acetyl-Glycine[c] and, in v8,
  N-arachidonoyl-glycine[r] (created by the Human Database stage);
  `phosphatidylinositol` → glucosaminyl-acylphosphatidylinositol[c,r].
  **The release endothelial model is affected too:** its 15 ER core-protein
  synthesis reactions consume Acetyl-Glycine[r] instead of glycine, and
  `T_PI_c_r` / `R_Synth_GPI_Anchor` use the wrong PI species; it passed only
  because acetylglycine ⇌ acetylglycine balances. `energy-all` (rc 1) failed
  only because the endothelial model was missing.
  Fix: config renamed `L-glycine` → `glycine` (16 terms) and
  `phosphatidylinositol` → `PI pool` (3 terms); the loader now matches only
  exact, annotation, or bracket-stripped names (`myosin light chain` ↔
  `[myosin light chain]`) and refuses ambiguous ones, never a substring.
  Checked with `implement_pathway` on both the v8 and release source models:
  validated, glycine = MAM01986, PI pool = MAM02750. Do not use release
  endothelial numbers; draft v6 has none (all `⟦v8:endothelial.*⟧`).
  `compare-release` (rc 1) still to be read in Task 8.

- [x] **v8 build on rigs-server (started 2026-12-11T15:02:55+01:00; finished, copied back 2026-12-15).**
  Release config plus the Human Database (`configs/rhea-enzymes-v1.json`, SHA-256 `a5d4ee46…`).
  Code `3378231` synced into `~/thg-standalone` by `git archive`; state `~/v8`,
  run `runs/v8-reference`, `publication/ws1/v8_pipeline.sh`. Dry run on the
  release β2 export: 2,123 enzyme reactions added, 2,581 created pools,
  transports unchanged (`manuscript/draft-v8-results/human-database/`).
  When `~/v8/pipeline.done` appears: Monday Tasks 8–12 of
  `docs/superpowers/plans/2026-12-11-human-database-v8-weekend.md`.

- [x] **Comparison models (2026-12-11).** Connectivity, all-compartment
  energy and HPA for Human-GEM 2.1.1, Human1 2022, THG-2023, the 2025 legacy
  builds, Recon3D and the release: `manuscript/comparison-results/README.md`.

- [x] **Release build (Task 18, 2026-12-10T13:59:53 → 2026-12-11T01:16:01, all rc 0).**
  Copied back: `manuscript/release-results/README.md`.
  State directory: `~/release` on `rigs-server` (PID `253039`, `publication/ws1/release_pipeline.sh`).
  Code synced via `git archive` of `b1d3b2b` (includes bare Rhea IDs, annotated 87 new genes, `SBO:0000247` on 97 new Rhea metabolites, `configs/rhea-transports-v4.json` SHA-256 `642e9474…`, names for compartments `a` and `v`, and Option B β2 deduplication so `no-reopened-closures` passes on the full baseline).
  When `~/release/pipeline.done` appears (~9–10 h): copy back `runs/release-reference` and `~/release`, verify SHA-256 checksums, run `compare_builds.py` against v7, then complete Tasks 19–20 (swap release values into `draft-v5.md`, `table1-v5.csv`, `evidence-audit.md`, rerender figures, build supplement S1–S10 and cover letter).

- [x] **Draft v5 on the v7 reference (Tasks 1–14, completed 2026-12-10).**
  `publication/manuscript/draft-v5.md`, `table1-v5.csv`, `evidence-audit.md`, and `publication/figures/draft-v5-fig{1..5}-*.svg|pdf` are built on v7 (`56b269d`, title placeholder `# [Title TBD]`). Target: PLOS Computational Biology, Research Article.
  Line numbers below refer to [draft v4](manuscript/draft-v4.md).

  Can be written now (no new numbers needed):
  - [ ] Title: one of the three working titles in the journal memo
    ("THG journal shortlist" artifact).
  - [ ] Abstract at most 300 words (v4 has 382): problem, workflow, one
    sentence per improvement, the limit, availability.
  - [ ] Author Summary, 150–200 words, first person, non-technical.
  - [ ] Introduction: use the three questions from the Discussion opening
    (location, direction, flux support) as the thesis; give THG-2023's defects
    (10/11 cytosolic cycles, 7,331 unconserved, 9 leaks, biomass 187) as the
    motivation; add related work on compartment assignment, gap filling and
    energy-cycle detection, and more references (v4 has 23).
  - [ ] Results open with the before/after comparison against Human-GEM 2.1.1
    (compact Table 1); headings state improvements (no "caps flux" or
    "bottlenecked").
  - [ ] Remove the UniProt direction material (Fig 2B split, ΔG paragraph,
    Limitation 2, Methods paragraph); 25 rule directions.
  - [ ] Move lab history and reaction-level detail to the supplement (lines
    515, 535, 547); define or replace β1, β2, PTR, copies and export in Results.
  - [ ] Tone down overclaims: "permanently blocked" (343), "earlier workflows
    conflated" (561), "proves" (586), "the clear prerequisite" (599), "100% flux
    capability" (608).
  - [ ] Discussion: add what other modellers can reuse (the two rules, the
    all-compartment assay, the stoichiometric presence rule, the AND-paralog
    screen); fold Limitations into it.
  - [ ] Methods: gate definitions and thresholds, gap-filling MILP formulation,
    Rhea pool matching and created pools, the presence rule (first v7 build as
    rationale), determinism and checksums, installation and runtime.
  - [ ] Replace internal `../ws1/` links with S1–Sn supplementary files.

  Waits for the v7 downstream results or the final release build:
  - [ ] Rewrite the Rhea section and Fig 4 for v7 (272 added, 167 carry flux,
    63 Human-GEM reactions annotated, 87 new genes, 55 putative transports
    either way); give the reason each blocked transport is blocked.
  - [ ] Rerun the PTR ceiling and the Rhea-first comparison on v7's
    `export-beta2`, so Fig 3C and the Rhea section use one build.
  - [ ] Table 1, Figs 2–3 and flux-capable copies from v7; lung, endothelial
    and MEMOTE numbers. The v7 pipeline finished 2026-12-09 and its results are
    copied back ([v7 results](manuscript/draft-v7-results/README.md#results)).
  - [ ] Final numbers and Data Availability DOIs from the release build (after
    the Rhea annotation fix below).

  Optional: run the all-compartment assay on other models (Recon3D, earlier
  Human-GEM, Mouse-GEM) for PLOS CB's broad-utility criterion; add a gate that
  fails when a stage reopens a curated or patched closure.
- [ ] **Rhea annotations (deferred, 2026-12-09).** `add-rhea-transports` still
  writes `RHEA:<n>` on placed transports instead of the bare number used by
  Human-GEM and MEMOTE (`src/thg_protocol/gapfill/rhea.py`, reaction
  annotation), and new genes get no name, UniProt accession or other
  annotation. In v5 this caused 3 extra MEMOTE failures with 4 new genes; v7
  adds 87 new genes, so the MEMOTE gap may grow. Not fixed in the v7 build. The
  user chose to wait; fix it before the final release build (the fix changes
  the reference checksum). [MEMOTE](manuscript/draft-v5-results/memote/README.md)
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
