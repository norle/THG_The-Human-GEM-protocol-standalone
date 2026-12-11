# Draft v5 on the v7 reference, then one release build — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Write draft v5 of the THG paper on the finished v7 reference, with every number, figure and table from one build. Then make the deferred annotation fixes and run one final release build that differs from v7 only in annotations, MEMOTE score and checksums.

**Architecture:** Part A runs the missing analyses on the v7 artifacts that already exist (no rebuild). Parts B and C write the text, figures and Table 1 from those results. Part D fixes annotations and compartment names, adds a gate that fails when a stage reopens a closed or one-way reaction, and runs the release build on rigs. A comparison script must show that the release build has the same reactions, bounds, stoichiometry and gene rules as v7. Part E swaps in the release MEMOTE score and checksums and prepares the submission package. Part F (optional) runs the all-compartment energy assay on other published models.

**Tech Stack:** Python (conda `thg_standalone`), COBRApy 0.31, optlang with Gurobi 12 (pinned via `publication/ws1/run_build.py` `pin_solver`), MEMOTE 0.17, matplotlib (`publication/scripts/plot_draft_v4.py` style), bash pipelines on rigs-server.

**Spec:** `publication/remaining-work.md` (draft-v5 checklist, "Open items"), the framing memo artifact "THG journal shortlist" (slug `9eeb9469-3551-45fc-9720-be9321800606`), and the review of 2026-12-10, in which the user chose option 2: write on v7 now, rebuild once at the end.

## Global Constraints

- Python: `PY=/home/reinism/miniconda3/envs/thg_standalone/bin/python` (run scripts from the repo root with `PYTHONPATH=src`); tests: `conda run -n thg_standalone python -m pytest <path> -q` (ignore `tests/docs`: mkdocs is only in `base`); lint: `~/miniconda3/bin/ruff check` and `ruff format`.
- Until Task 19, every draft number comes from v7: `runs/draft-v7-reference` (export SHA-256 `8ebe448cd7e8…`), `runs/v7-rigs`, `publication/manuscript/draft-v7-results`. No v5 number may stay in draft v5 unless the sentence names v5 or the uncurated build as a comparison.
- New analysis outputs go in `publication/manuscript/draft-v7-results/<analysis>/` with a `README.md` (command, date, machine, result table) in the style of `draft-v5-results/*/README.md`.
- Do not edit scripts in `draft-v4-results/` or `draft-v5-results/` that hardcode v4/v5 runs; they reproduce archived results. Copy them into `draft-v7-results/<analysis>/` and change the copy, or call them unchanged if they take run paths as arguments.
- Model-scale LPs use the model's optlang solver (Gurobi, pinned); never hand-rolled scipy `linprog`.
- rigs-server (`ssh rigs-server`): at most about 32 cores (check `uptime` first); no internet (copy inputs over, verify SHA-256); no rsync (use tar over ssh); code is synced by `git archive` of HEAD; never sync `src/` while a run is running there.
- Decided, do not reopen: 25 rule-based directions (oxygenation 12, phosphate/PPi hydrolysis 13), no UniProt directions; biomass optimum reported as 107.09 with the backwards-phosphatase explanation; blocked copies stay in the reference and are reported by class; workflow-paper framing with improvement headings; first target PLOS Computational Biology, Research Article.
- Banned in draft v5 (from the draft v4 review): "caps flux", "bottlenecked", "permanently blocked", "earlier workflows conflated", "proves", "the clear prerequisite", "100% flux capability". MEMOTE is "equal to", never "higher than", Human-GEM.
- Never push, publish, deposit or make anything public without asking the user. Ask before any step marked **(user checkpoint)**.
- Commits: prefix `publication:` for paper/evidence, `gapfill:` / `beta2:` / `analysis:` for `src/` changes; end messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Stale v5 numbers left in the draft.** A sentence keeps 17,196 / 1,073 / 4,380 / 2,874 / 0.6478 / 16,962 / 17,269 / "60 directions" / "14 Rhea" without naming v5. Task 12 Step 2 greps for each.
2. **Code that parses `RHEA:` prefixes.** Moving placed reactions to bare Rhea numbers must not change the `thg_rhea_pool` metabolite annotation, the report lists or the presence check (`_annotate_rhea`). Task 15 tests the pool annotation and the placement reports.
3. **The release build drifts from v7.** The compartment-name and annotation fixes must not change reaction IDs, bounds, stoichiometry, gene rules or the PTR selection. Task 18 Step 3 fails on any such difference.
4. **The closure gate flags legitimate reactions.** It must not flag a one-way copy in the allowed direction, a reaction written backwards with mirrored bounds, or a reaction compared with itself under unchanged bounds. Task 16 has a test for each.
5. **Two definitions of "blocked".** `rhea_summary.py` uses FVA at fraction 0 under default bounds; the quality rows use `consistency.blocked_reactions` (cutoff 1e-4). Task 1 Step 3 reconciles both against 167/272 before any text uses them.

---

## Part A — analyses on v7 (no rebuild)

### Task 1: Rhea transport flux status, blocked reasons and dead ends

**Files:**
- Run: `publication/manuscript/draft-v7-results/rhea_summary.py` (unchanged)
- Create: `publication/manuscript/draft-v7-results/rhea/deadends.py`, `.../rhea/README.md`, `.../rhea/summary.json`, `.../rhea/deadends.json`

**Interfaces:**
- Consumes: `thg_protocol.analysis.consistency.dead_end_metabolites(model) -> list[str]`, `thg_protocol.gapfill.rhea.RHEA_POOL`
- Produces: `rhea/summary.json` (the `summarize()` output for v6 and v7), `rhea/deadends.json` with keys `v6`, `v7`, `resolved` (v6 dead ends that are not dead ends in v7), `new_native` (v7 dead ends that are not created pools and not in v6), `created` (v7 dead ends that are created pools). Tasks 10, 11 and 14 read both files.

- [ ] **Step 1: Run the summary locally on both references**

Run: `PYTHONPATH=src $PY publication/manuscript/draft-v7-results/rhea_summary.py runs/draft-v6-reference runs/draft-v7-reference --state v6=runs/v6-rigs --state v7=runs/v7-rigs --processes 8 > publication/manuscript/draft-v7-results/rhea/summary.json`
Expected: v7 `rhea_reactions` 272, `ptr_touching_created_pools` 0, `objective_default_bounds` ≈ 107.09.

- [ ] **Step 2: Write `deadends.py`**

`main(v6_model: str, v7_model: str, out: str) -> None`, using `dead_end_metabolites` on each export-reference model. A created pool is a metabolite with `RHEA_POOL` in its annotation. Usage line in the docstring, as in the other scripts. Run it and write `rhea/deadends.json`.

- [ ] **Step 3: Reconcile the counts**

Check that `rhea_flux_capable` is 167 and that the v6/v7 dead-end totals are 3,863/3,847 (`quality/rows.json`). If FVA gives a different flux-capable count, rerun the flux status of `THG_RHEA_*` with `consistency.blocked_reactions` and report both in the README. The text uses the validation's call.

- [ ] **Step 4: Write `rhea/README.md`**

Tables: Rhea transports by outcome (flux-capable; blocked and touching a created pool; blocked on native pools only), by membrane and by mechanism (uniport/symport/antiport from the equation), and the dead-end decomposition (`resolved`, `new_native`, `created`). Name the five largest blocked groups with the reason for each.

- [ ] **Step 5: Commit**

```bash
git add publication/manuscript/draft-v7-results/rhea
git commit -m "publication: v7 Rhea flux status, blocked reasons and dead-end decomposition"
```

### Task 2: PTR ceiling and Rhea-first on v7 (rigs)

**Files:**
- Create: `publication/manuscript/draft-v7-results/ptr-ceiling/measure.py` (copy of `draft-v4-results/ptr-ceiling/measure.py`), `.../ptr-ceiling/README.md`, `.../ptr-ceiling/result.json`
- Create: `publication/manuscript/draft-v7-results/rhea-first/measure.py` (copy of `draft-v5-results/rhea-first/measure.py`), `.../rhea-first/README.md`, `.../rhea-first/result.json`
- Create: `publication/ws1/v7_analyses.sh` (step/log/rc pattern of `v7_pipeline.sh`, state in `~/v7-analyses`)

**Interfaces:**
- Produces: `ptr-ceiling/result.json` with arms `source` (v7 gapfill source, β2 + Rhea), `selected` (+ the 55 PTRs v7 kept), `all` (+ every candidate), each with blocked count, flux-capable copies per compartment, flux-capable native reactions, and the energy assay for `all`. `rhea-first/result.json` with arms `beta2` (v7 `export-beta2`) and `rhea` (`add-rhea-transports/rhea-augmented.json`), same counts. Tasks 9, 10, 13 and 14 read them.

- [ ] **Step 1: Adapt the copies to v7**

In `ptr-ceiling/measure.py` take `RUN_DIR OUT_JSON`, read the v7 gapfill source and plan, and change only the docstring numbers. In `rhea-first/measure.py` compare the two existing v7 artifacts named above instead of re-placing the schema 2 catalogue, so the Rhea arm is exactly what the build placed (`RUN_DIR OUT_JSON`).

- [ ] **Step 2: Write `v7_analyses.sh`**

Steps: `ptr-ceiling`, `rhea-first`, `transport-arms` (Task 3), `biomass-reopen` (Task 4), `protons` (Task 5), `lung-trace` (Task 6). Each step is independent: a failure is recorded and the next step runs. Ends with `~/v7-analyses/pipeline.done`.

- [ ] **Step 3: Sync and launch on rigs**

Check `uptime`, sync code by `git archive` of HEAD into the rigs checkout (no build may be running), confirm `runs/draft-v7-reference` on rigs has the same export SHA-256 (`8ebe448cd7e8…`), launch with `nohup`.
Expected: `~/v7-analyses/pipeline.log` shows `START ptr-ceiling`.

- [ ] **Step 4: Copy back and write both READMEs when `pipeline.done` appears**

Same table layout as `draft-v4-results/ptr-ceiling/README.md` and `draft-v5-results/rhea-first/README.md`. State how many blocked reactions and copies the 272 Rhea transports unblock on the β2 export, and how many copies stay blocked whatever PTRs are added.

- [ ] **Step 5: Commit**

```bash
git add publication/ws1/v7_analyses.sh publication/manuscript/draft-v7-results/ptr-ceiling publication/manuscript/draft-v7-results/rhea-first
git commit -m "publication: PTR ceiling and Rhea-first comparison on the v7 build"
```

### Task 3: Per-compartment flux capability, v6 against v7

**Files:**
- Run: `publication/manuscript/draft-v5-results/transport-arms/measure.py runs/draft-v6-reference runs/draft-v7-reference OUT` (takes run paths; unchanged), as step `transport-arms` of `v7_analyses.sh`
- Create: `publication/manuscript/draft-v7-results/transport-arms/README.md`, `.../result.json`

- [ ] **Step 1: Copy back the result and write the README**

v6 and v7 differ only in Rhea transports, so this table is the Rhea effect per compartment. Columns: flux-capable / total copies per compartment for v6 and v7, plus native reactions unblocked and newly blocked.
Expected: totals 1,074/4,379 (v6) and 1,090/4,379 (v7), as in `quality/rows.json`.

- [ ] **Step 2: Commit**

```bash
git add publication/manuscript/draft-v7-results/transport-arms
git commit -m "publication: per-compartment flux capability, v6 against v7"
```

### Task 4: The 25 curated directions on v7 (biomass reopening and ΔG)

**Files:**
- Create: `publication/manuscript/draft-v7-results/directions/biomass_reopen.py` (from `draft-v5-results/quality/biomass_drop.py`, taking `RUN OUT_JSON`), `.../directions/biomass-reopen.json`, `.../directions/curated-deltag.csv`, `.../directions/README.md`

- [ ] **Step 1: Check the curated set is the same 25 as v6**

Read the v7 `curate-directions` report. Expected: 25 reactions (12 oxygenation, 13 hydrolysis), 0 reverted, the same IDs as `runs/draft-v6-reference`.

- [ ] **Step 2: Reopen each of the 25 on v7 (rigs step `biomass-reopen`)**

Expected: reopening any of MAR02124, MAR02125, MAR02186 or MAR04390 gives about 124.9; reopening any of the other 21 leaves 107.09. If not, stop and report.

- [ ] **Step 3: Filter the ΔG table**

Write `curated-deltag.csv` as the rows of `draft-v5-results/directions/curated-deltag.csv` whose reaction is in the 25. Nothing is recomputed: the β1 model and equations are the same. Expected: 12 estimable, all favourable.

- [ ] **Step 4: README and commit**

```bash
git add publication/manuscript/draft-v7-results/directions
git commit -m "publication: biomass reopening and Gibbs energies of the 25 rule directions on v7"
```

### Task 5: Proton and fractional-coefficient origins on v7

**Files:**
- Run: `publication/manuscript/draft-v5-results/protons/measure.py <v7 export> runs/human211-patched/Human_211_patched.xml OUT` (unchanged), as step `protons`
- Create: `publication/manuscript/draft-v7-results/protons/README.md`, `.../result.json`

- [ ] **Step 1: Copy back, write the README with v5 and v7 side by side**

Expected: every flag is `native-inherited`, `copy-inherits-parent` or `new`. List each `new` flag that is a Rhea transport, with its equation.

- [ ] **Step 2: Commit**

```bash
git add publication/manuscript/draft-v7-results/protons
git commit -m "publication: proton and fractional-coefficient origins on v7"
```

### Task 6: Lung and endothelial results on v7

**Files:**
- Run: `publication/manuscript/draft-v5-results/lung-preserved/trace_tasks.py <v7 reference> runs/v7-rigs/lung-model/<model> <suite> <mapping> OUT 241 242 243 244` (step `lung-trace`)
- Create: `publication/manuscript/draft-v7-results/lung/README.md`, `.../lung/trace.json`, `.../lung/removed.json`; `publication/manuscript/draft-v7-results/endothelial/README.md`

- [ ] **Step 1: Classify the 243 removed reactions**

From `runs/v7-rigs/lung-preserved/removed-reactions.json`, list by origin (expected 205 Human-GEM, 30 copies, 8 Rhea) and by subsystem. List the 8 Rhea transports with gene, membrane and lung expression (CPM median from `per-sample-activity.json`) and the one extra Human-GEM reaction against v5.

- [ ] **Step 2: Copy back the trace**

Expected: tasks 241–244 each need AKR1D1 (MAR01768/69) and AKR1C4 (MAR01770/71), as in v5. Any other result goes to the user before writing.

- [ ] **Step 3: Endothelial README**

From `runs/v7-rigs/endothelial`: 17,761 → 17,518 reactions, 307/307 module reactions flux-capable and retained, conservation passes, tasks 251/255. Verify each against the files; do not copy from this plan.

- [ ] **Step 4: Commit**

```bash
git add publication/manuscript/draft-v7-results/lung publication/manuscript/draft-v7-results/endothelial
git commit -m "publication: v7 lung removals, bile acid trace and endothelial model"
```

### Task 7: Open diagnostics: ATP synthase in lung and Task 179 (time-boxed, 2 hours)

**Files:**
- Create: `publication/manuscript/draft-v7-results/diagnostics/README.md`

- [ ] **Step 1: MAR06916**

In the unadjusted lung run (`draft-v2-results/lung/task-failure-diagnosis.json`) find why MAR06916 was removed although it was active in 48 samples (union consensus should keep it). Record the cause, or "not traced" with what was checked.

- [ ] **Step 2: Task 179**

Rerun Full task 179 on the v7 reference under GLPK and Gurobi with `publication/scripts/measure_task_numerics.py` and record the residuals. Expected: Gurobi passes, GLPK residual about 2.2e-7.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/draft-v7-results/diagnostics
git commit -m "publication: ATP synthase lung removal and task 179 residual"
```

### Task 8: MEMOTE comparison, Table 1 data and the claim audit for v7

**Files:**
- Run: `publication/manuscript/draft-v5-results/memote/compare.py` with `v7=publication/manuscript/draft-v7-results/memote/memote-draft-v7` added
- Create: `publication/manuscript/draft-v7-results/memote/README.md`, `.../memote/comparison.json`, `publication/manuscript/table1-v5.csv`
- Modify: `publication/manuscript/evidence-audit.md` (new section "Draft v5 (v7 reference)")

**Interfaces:**
- Produces: `table1-v5.csv` with the columns of `table1-v4.csv` and rows THG-2023, patched Human-GEM 2.1.1, uncurated THG (v4 code; footnote says so), THG reference (v7), lung (v7), endothelial (v7). The audit section maps each number used in draft v5 to its source file. Tasks 9–14 add a row for every number they use; Task 19 rechecks them.

- [ ] **Step 1: MEMOTE comparison**

Run `compare.py` and list the tests that fail in v7 but pass in patched Human-GEM, with the cause of each (expected: the Rhea-prefix and gene-annotation tests from `draft-v5-results/memote/README.md`, now covering 87 genes).

- [ ] **Step 2: Write `table1-v5.csv`**

Every value from `quality/rows.json`, `runs/v7-rigs/tasks`, `runs/v7-rigs/energy-all` and `memote/comparison.json`.

- [ ] **Step 3: Start the audit section and commit**

```bash
git add publication/manuscript/draft-v7-results/memote publication/manuscript/table1-v5.csv publication/manuscript/evidence-audit.md
git commit -m "publication: v7 MEMOTE comparison, Table 1 source and claim audit"
```

---

## Part B — draft v5 text

Write `publication/manuscript/draft-v5.md` from `draft-v4.md`. Start Task 9 by copying draft v4 and replacing the header note with: reference v7, export SHA-256 `8ebe448cd7e8…`, figures from `plot_draft_v5.py`. Each section task ends by adding its numbers to the evidence-audit section (Task 8).

### Task 9: Results and Methods that need only v7 numbers

**Files:**
- Create: `publication/manuscript/draft-v5.md`

- [ ] **Step 1: Opening Results section: before/after against Human-GEM 2.1.1**

Replace the "deterministic, gated workflow" section with: the workflow in one paragraph (Fig 1), then a compact before/after table of the six improvements (journal memo, "What the THG reference does better"), with v7 values. Define β1, β2, PTR, copy and export in plain words where they first appear.

- [ ] **Step 2: Energy cycles and directions section, 25 rule directions**

Delete the UniProt material: the Fig 2B split, the ΔG paragraph on UniProt directions and the MTHFD1/CBR1/CRAT text. Keep the two rules, the 12 estimable favourable ΔG values, the reopening result (Task 4) and the gating-versus-curation paragraph. Heading names the improvement (no cycles in any compartment; biomass without ATP-free phosphorylation).

- [ ] **Step 3: Placement section**

v7 per-compartment numbers (Task 3), PTR ceiling (Task 2). Heading states the improvement (placements traced to evidence, flux capability reported by class); replace "permanently blocked" with "blocked whatever PTRs are added".

- [ ] **Step 4: Quality and tissue sections**

Quality: Table 1 v5, MEMOTE as "equal within 0.005" until Task 19 gives the release value; tasks; protons (Task 5). Tissue: 243 removed including 8 Rhea transports (Task 6), bile acid trace, endothelial numbers; move the COX7B detail to one sentence plus a supplement pointer.

- [ ] **Step 5: Methods**

Remove the UniProt directions paragraph. Add: gate definitions and thresholds (from `v5_gates.py` and the stage gate reports), the sink-MILP gap-filling formulation (from `docs/workflows/gapfill-sink-milp.md`), Rhea schema 3 rules (experimental direction only, membrane subtypes, MetaNetX/ChEBI matching, created pools left blocked, ChEBI additions), the stoichiometric presence rule with the first v7 build as its rationale (MAR20193 reopened, biomass 118.78), determinism and checksums, installation and runtime (v7 pipeline: reference 11:31–14:13; full pipeline 9 h 15 min on rigs).

- [ ] **Step 6: Commit**

```bash
git add publication/manuscript/draft-v5.md publication/manuscript/evidence-audit.md
git commit -m "publication: draft v5 Results and Methods on the v7 reference"
```

### Task 10: Rhea transport section

**Files:**
- Modify: `publication/manuscript/draft-v5.md` (Rhea section)

- [ ] **Step 1: Write the section from Tasks 1 and 2 (user checkpoint before committing)**

Content, in this order: the catalogue funnel (1,653 records → outcomes in `rhea-placement.json`: 272 added, 254 present of which 63 Human-GEM reactions gained a Rhea ID, 3 ambiguous, 45 generic, 18 undefined stoichiometry, 0 energy rejections); 87 new genes; 167 of 272 carry flux; why the rest are blocked (Task 1 classes); what the transports change in connectivity (Task 2 Rhea-first, Task 1 dead ends); created pools as a list of metabolites the model lacks per compartment. Heading states the improvement (experimentally supported transports). Show the user the section before committing, because it replaces the draft-v4 conclusion that Rhea adds specificity but not connectivity.

- [ ] **Step 2: Commit**

```bash
git add publication/manuscript/draft-v5.md publication/manuscript/evidence-audit.md
git commit -m "publication: draft v5 Rhea section on the v7 catalogue"
```

### Task 11: Introduction and Discussion

**Files:**
- Modify: `publication/manuscript/draft-v5.md`

- [ ] **Step 1: Introduction**

Thesis from the three questions (location, direction, flux support). Motivation: THG-2023 defects (10/11 cytosolic cycles, 7,331 unconserved, 9 leaks, biomass 187.35). Related work, one paragraph each, with references: compartment assignment in GEMs (e.g. Human-GEM, Recon3D, localization-based compartmentalization tools), gap filling (GapFill/fastGapFill/MILP methods), energy-generating-cycle and loop detection (Fritzemeier 2017, loopless FBA, TFA). Target about 40 references in total; every new reference gets a DOI, checked on doi.org.

- [ ] **Step 2: Discussion**

Fold the Limitations into it. Add what other modellers can reuse: the two direction rules, the all-compartment assay, the stoichiometric presence rule, the AND-paralog GPR screen. Remove the overclaims listed in Global Constraints.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/draft-v5.md
git commit -m "publication: draft v5 Introduction and Discussion"
```

### Task 12: Title, Abstract, Author Summary and the stale-number check

**Files:**
- Modify: `publication/manuscript/draft-v5.md`

- [ ] **Step 1: Front matter**

Title: one of the three working titles in the journal memo (user picks; offer the memo's three). Abstract at most 300 words: problem, workflow, one sentence per improvement, the limit, availability. Author Summary 150–200 words, first person plural, non-technical.

- [ ] **Step 2: Check for stale numbers and banned phrases**

Run: `grep -nE '17,196|1,073|4,380|2,874|0\.6478|16,962|17,269|\b60 (curated |reaction )?directions|\b14 (new |placed |experimentally )?(human )?(Rhea )?transports|caps flux|bottleneck|permanently blocked|conflated|proves|clear prerequisite|100% flux' publication/manuscript/draft-v5.md`
Expected: only hits in sentences that name v5 or the uncurated build as a comparison.

Run: abstract and author-summary word counts (`awk` between the headings).
Expected: ≤300 and 150–200.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/draft-v5.md
git commit -m "publication: draft v5 title, abstract and author summary"
```

---

## Part C — figures and Table 1

### Task 13: Figures 1, 2, 3 and 5 and Table 1 from v7

**Files:**
- Create: `publication/scripts/plot_draft_v5.py` (copy of `plot_draft_v4.py`; keep palette and helpers)
- Output: `publication/figures/draft-v5-fig{1..5}-*.svg|pdf`

- [ ] **Step 1: Switch data sources**

`REPLAY` and every `load()` path point at `draft-v7-results` and `runs/draft-v7-reference`. Fig 1: v7 counts. Fig 2B: two rules only (12 oxygenation: 7 restricted, 5 reoriented; 13 hydrolysis restricted); keep 2A and 2C. Fig 3B: Task 3 counts; Fig 3C: Task 2 arms. Fig 5: Task 6. `write_table1` reads `table1-v5.csv`.

- [ ] **Step 2: Render and check**

Run: `$PY publication/scripts/plot_draft_v5.py`
Expected: no exception; each figure caption in `draft-v5.md` matches its numbers; no text below 8 pt (`MIN_PT`).

- [ ] **Step 3: Commit**

```bash
git add publication/scripts/plot_draft_v5.py publication/figures/draft-v5-*
git commit -m "publication: draft v5 Figures 1-3 and 5 and Table 1 on v7"
```

### Task 14: Figure 4 redesigned for 272 transports

**Files:**
- Modify: `publication/scripts/plot_draft_v5.py` (`fig4_rhea_transports`)

- [ ] **Step 1: New panels**

(A) Keep the PTR versus SLC41A1 contrast. (B) Catalogue funnel from records to outcomes (Task 1/placement report). (C) Added transports by membrane and mechanism, split flux-capable / blocked by reason. (D) Created pools per compartment (metabolites the model lacks). Follow the `dataviz` skill for colours and labels.

- [ ] **Step 2: Render, check caption numbers, commit**

```bash
git add publication/scripts/plot_draft_v5.py publication/figures/draft-v5-fig4-*
git commit -m "publication: draft v5 Figure 4 for the v7 Rhea catalogue"
```

---

## Part D — code fixes and the release build

Do Tasks 15–17 at any time; run Task 18 only after Parts B and C are done (user's option 2: one build at the end, carrying any other change made while writing).

### Task 15: Bare Rhea IDs and annotated new genes

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea_catalogue.py` (record builder near line 370: add `symbol`)
- Modify: `src/thg_protocol/gapfill/rhea.py` (`_annotate_rhea`, the placed-reaction annotation near line 523, the created-pool user list near line 572, new-gene annotation near line 600)
- Create: `configs/rhea-transports-v4.json` (refrozen catalogue)
- Test: `tests/unit/test_rhea_catalogue.py`, `tests/unit/test_gapfill_rhea_stage.py`

**Interfaces:**
- Produces: schema 3 records gain an optional `"symbol": str` (UniProt `genes[0].geneName.value`; key omitted when UniProt has none). Placed `THG_RHEA_*` reactions carry `annotation["rhea"] == ["<n>"]`. Report lists and `met.annotation["thg_rhea_pool"]` keep `RHEA:<n>`. New genes carry `name` = symbol and `annotation = {"ensembl": [gene_id], "uniprot": <accession, or sorted list if several>, "hgnc.symbol": symbol, "sbo": "SBO:0000243"}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_schema3_record_carries_gene_symbol(...):      # test_rhea_catalogue.py
    assert record["symbol"] == "SLC43A1"
def test_schema3_record_without_gene_name_has_no_symbol(...):
    assert "symbol" not in record

def test_placed_transport_uses_bare_rhea_number(...):   # test_gapfill_rhea_stage.py
    assert model.reactions.get_by_id(added_id).annotation["rhea"] == ["66172"]
    assert report["added_new_pool"] == ["RHEA:66172"]
    assert met.annotation["thg_rhea_pool"] == ["RHEA:66172"]
def test_new_genes_are_annotated_from_catalogue(...):
    gene = model.genes.get_by_id("ENSG_NEW")
    assert gene.name == "SYM1"
    assert gene.annotation == {"ensembl": ["ENSG_NEW"], "uniprot": "O60931",
                               "hgnc.symbol": "SYM1", "sbo": "SBO:0000243"}
def test_existing_gene_annotation_is_untouched(...):
    assert model.genes.get_by_id("ENSG_OLD").annotation == before
```

Update the existing assertions that expect `RHEA:` on placed reactions' `annotation["rhea"]`. Assertions on report lists and `thg_rhea_pool` stay.

- [ ] **Step 2: Run them to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_catalogue.py tests/unit/test_gapfill_rhea_stage.py -q`
Expected: the five new tests FAIL.

- [ ] **Step 3: Implement**

`_annotate_rhea` always stores the bare number. Build the created-pool user list from the placement's reaction-ID → `RHEA:<n>` map, not from `reaction.annotation["rhea"]`. Annotate only genes in `report["new_genes"]`.

- [ ] **Step 4: Run the Rhea, PTR and catalogue tests, then the full suite**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_ptr.py tests/unit/test_gapfill_rhea_stage.py tests/unit/test_rhea_catalogue.py -q`, then `conda run -n thg_standalone python -m pytest tests --ignore=tests/docs -q`
Expected: all pass.

- [ ] **Step 5: Refreeze the catalogue as v4**

Download Rhea 141 locally and check its SHA-256 (`c2ebc736…`). Run the schema 3 command from `publication/ws1/rhea/README.md` with output `configs/rhea-transports-v4.json`. Then check: the records equal `rhea-transports-v3.json` record-for-record after dropping `symbol`, and every other top-level field is identical. Add a v4 paragraph to `publication/ws1/rhea/README.md`.

- [ ] **Step 6: Commit**

```bash
git add src/thg_protocol/gapfill tests/unit configs/rhea-transports-v4.json publication/ws1/rhea/README.md
git commit -m "gapfill: bare Rhea IDs on placed transports and annotated new genes"
```

### Task 16: Names for compartments a and v; gate for reopened closures

**Files:**
- Modify: `src/thg_protocol/workflow/beta2/_stages.py` (`export-beta2` branch, near line 2169)
- Create: `src/thg_protocol/analysis/closures.py`
- Create: `publication/ws1/release_gates.py` (from `v5_gates.py` without the Rhea-first argument, plus the closure check)
- Test: `tests/unit/test_beta2_structure.py` (or the module that tests export-beta2), `tests/unit/test_closures.py`

**Interfaces:**
- Produces: `fill_compartment_names(compartments: dict[str, str], names: Mapping[str, str]) -> list[str]` (in `src/thg_protocol/curation/beta2.py`, next to `normalize_compartment_registry`): fills only missing or empty names with the config name, first letter upper-cased ("cell membrane" → "Cell membrane"), returns the IDs filled.
- Produces: `reopened_closures(baseline, model) -> list[dict]` with keys `baseline_reaction`, `reaction`, `direction` (`"forward"` or `"reverse"`, the excluded direction now allowed). A baseline reaction counts if it is closed or one-way; a model reaction reopens it if its stoichiometry equals the baseline's up to a non-zero factor and its bounds allow flux in a direction the baseline forbids. Index reactions by normalized stoichiometry (one pass, not pairwise).
- `release_gates.py RUN_DIR OUT_JSON`: baseline = the `curate-directions` output model (patched MAR20193 and the 25 curated directions included), model = the export-reference JSON; the check passes when the list is empty.

- [ ] **Step 1: Write the failing tests**

```python
def test_fill_compartment_names_fills_only_empty():
    names = {"a": "", "c": "Cytosol"}
    assert fill_compartment_names(names, {"a": "cell membrane", "c": "cytosol"}) == ["a"]
    assert names == {"a": "Cell membrane", "c": "Cytosol"}

def test_reversible_copy_of_closed_reaction_is_flagged(): ...      # MAR20193-like
    assert [r["reaction"] for r in found] == ["COPY"]
def test_reversible_copy_of_one_way_reaction_is_flagged(): ...     # MAR04938-like
    assert found[0]["direction"] == "reverse"
def test_one_way_copy_in_allowed_direction_is_not_flagged(): ...
    assert found == []
def test_backwards_written_copy_with_mirrored_bounds_is_not_flagged(): ...
    assert found == []
def test_unchanged_reaction_is_not_flagged(): ...
    assert found == []
def test_reaction_reopened_in_place_is_flagged(): ...
    assert found[0]["reaction"] == found[0]["baseline_reaction"]
```

Plus an export-beta2 test: a model whose `a` compartment has an empty name comes out of the stage with "Cell membrane" in both the JSON and the SBML.

- [ ] **Step 2: Run them to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_closures.py tests/unit/test_beta2_structure.py -q`
Expected: new tests FAIL (import errors for the new functions).

- [ ] **Step 3: Implement**

In `export-beta2`, read the consolidated JSON, call `fill_compartment_names` with `section["compartments"]`, write the JSON with the same `json.dumps` settings the stage already uses, and write the SBML from the loaded model with the filled names. Implement `reopened_closures` and `release_gates.py`.

- [ ] **Step 4: Run the tests, the full suite, then the gate on both v7 builds**

Run: `$PY publication/ws1/release_gates.py runs/draft-v7-reference.first-duplicates publication/manuscript/draft-v7-results/closures/first-build.json` and the same on `runs/draft-v7-reference` (output `.../closures/v7.json`).
Expected: the first-duplicates build fails and the list includes `THG_RHEA_29303_*` and `THG_RHEA_71919_*` (record the total; about 146 expected). The v7 build: record the result. If it flags anything, stop and show the user the list before going on.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol tests/unit publication/ws1/release_gates.py publication/manuscript/draft-v7-results/closures
git commit -m "beta2: name new compartments; analysis: gate for reopened closures"
```

### Task 17: Release config and pipeline

**Files:**
- Create: `publication/ws1/release-reference-rigs.json` (v7 config with `gapfill.rhea_catalogue` → `configs/rhea-transports-v4.json`, run `runs/release-reference`)
- Create: `publication/ws1/release_pipeline.sh` (from `v7_pipeline.sh`; state in `~/release`; gates via `release_gates.py`; then tasks Gurobi and GLPK, quality, lung, endothelial, energy-all, MEMOTE, then the `v7_analyses.sh` steps against the release run)
- Create: `publication/scripts/compare_builds.py`

**Interfaces:**
- Produces: `compare_builds.py A_MODEL B_MODEL OUT_JSON`, exit 1 when any reaction ID, bound, stoichiometry, gene rule, metabolite ID, formula or charge differs. Annotation, gene and compartment-name differences are listed in the output but do not fail it.

- [ ] **Step 1: Write `compare_builds.py` with a test**

`tests/unit/test_compare_builds.py`: identical models → exit 0; one changed bound → exit 1; one changed gene annotation → exit 0 with the difference listed.

- [ ] **Step 2: Validate the config locally**

Run the config validation the build runs first (as in `run_build.py`) on `release-reference-rigs.json`.
Expected: no error.

- [ ] **Step 3: Commit**

```bash
git add publication/ws1/release-reference-rigs.json publication/ws1/release_pipeline.sh publication/scripts/compare_builds.py tests/unit/test_compare_builds.py
git commit -m "publication: release reference config, pipeline and build comparison"
```

### Task 18: Run the release build (user checkpoint before launch)

- [ ] **Step 1: Ask the user to launch**

Show the commit to be synced and the expected runtime (about 9–10 h for the v7 steps plus the analysis steps).

- [ ] **Step 2: Sync and launch on rigs**

`uptime`, sync via `git archive` of HEAD, copy `configs/rhea-transports-v4.json`, launch `release_pipeline.sh` with `nohup`. Record the state directory and start time in `publication/remaining-work.md`.

- [ ] **Step 3: Copy back and compare with v7**

When `~/release/pipeline.done` appears: copy back to `runs/release-reference` and `runs/release-rigs`, check SHA-256 of every file against rigs, then
Run: `$PY publication/scripts/compare_builds.py runs/draft-v7-reference/.../thg-reference.json runs/release-reference/.../thg-reference.json publication/manuscript/release-results/compare-v7.json`
Expected: exit 0; differences only in Rhea annotations, the 87 genes and the names of `a` and `v`. Gates, tasks, energy (0/90) and every analysis output equal the v7 results. Any other difference: stop and report.

- [ ] **Step 4: Commit the results**

```bash
git add publication/manuscript/release-results publication/remaining-work.md
git commit -m "publication: release build results and comparison with v7"
```

---

## Part E — final numbers and submission package

### Task 19: Swap in release values

**Files:**
- Modify: `publication/manuscript/draft-v5.md`, `publication/manuscript/table1-v5.csv`, `publication/manuscript/evidence-audit.md`, `publication/scripts/plot_draft_v5.py`

- [ ] **Step 1: Replace MEMOTE score and failures, SHA-256 checksums and run paths with the release values**

Everything else should be unchanged (Task 18 Step 3). Remove "missing annotations" from the limitations if MEMOTE now matches Human-GEM on the annotation tests.

- [ ] **Step 2: Recheck every audit row against its source and rerender the figures**

Expected: every number in `draft-v5.md` has an audit row whose source gives the same value.

- [ ] **Step 3: Commit**

```bash
git add publication
git commit -m "publication: draft v5 on the release build"
```

### Task 20: Supplement, availability and cover letter

**Files:**
- Create: `publication/manuscript/supplement/S1…Sn` (one file or folder per item), `publication/manuscript/cover-letter.md`
- Modify: `publication/manuscript/draft-v5.md` (links → S-numbers; Data Availability)

- [ ] **Step 1: Build the supplement**

S1 replay and stage checksums; S2 direction ledger with ΔG (25 rows); S3 energy-cycle witnesses and copy ablation; S4 per-compartment placements and flux status; S5 Rhea placement table (all 1,653 records with outcome and, for added transports, flux status and blocked reason); S6 PTR ceiling; S7 tasks; S8 MEMOTE; S9 lung and endothelial results; S10 lab history and reaction-level detail moved out of the main text. Replace every `../ws1/`, `../ws3/` and `draft-v*-results/` link in the draft.

- [ ] **Step 2: Release decisions (user checkpoint)**

Ask: repository visibility, licence, Zenodo deposit (reference, lung and endothelial SBML/JSON with SHA-256), and whether to push `rhea-v7` and merge it into `publication/thg-update`. Do nothing public without an answer.

- [ ] **Step 3: Cover letter**

One page: problem, the six improvements, why PLOS Computational Biology (Fritzemeier 2017), availability.

- [ ] **Step 4: Commit**

```bash
git add publication/manuscript
git commit -m "publication: supplement, data availability and cover letter"
```

---

## Part F (optional, user decides) — all-compartment assay on other models

### Task 21: Feasibility check, then the survey

- [ ] **Step 1: Feasibility (1 hour)**

Download Recon3D (BiGG/VMH), Human-GEM 1.x releases (GitHub tags) and Mouse-GEM locally into their own new directory, record SHA-256. Load each and count, per compartment, the carrier pools the assay can match through MetaNetX annotations (`energy_generating_cycles` candidate step). Report the counts to the user. A model without MetaNetX annotations needs a mapping step first; ask before building one.

- [ ] **Step 2: Run the assay**

Run: `$PY publication/manuscript/draft-v5-results/energy-all-compartments/assay.py publication/manuscript/survey/ label=path ...` (rigs if slow; copy the models over first).
Then: `witnesses.py` for every flagged cycle, and a README listing cycles per model and compartment, and whether the two direction rules remove them.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/survey
git commit -m "publication: all-compartment energy assay on other published models"
```
