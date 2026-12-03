# Reference v4: compartments, energy gate and endothelial pathways — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce the final publication reference (draft v4) with `ck`/`ci` out of β2 expansion and a completed energy-cycle gate. Separately, bring the legacy glycocalyx/cytoskeleton pathway configs into the endothelial (cell-specific) workflow only, before GIMME, as the legacy lineage did.

**Architecture:** The compartment change lives only in the publication run config; the shipped `configs/` stay as they are. The energy work closes the two open items of [draft-v2 work plan §1](../../publication/manuscript/draft-v2-work-plan.md#1-integrate-energy-cycle-diagnosis-and-correction-into-thg). Then one full reference replay runs on rigs-server. The pathway configs become an optional `apply-pathways` stage at the start of the `cell-specific` workflow, before GIMME, with the added reactions preserved. The `reference` workflow never reads them.

**Tech Stack:** Python 3.12 (conda `thg_standalone`), COBRApy 0.31, optlang/Gurobi for model-scale LPs, scipy HiGHS for the per-reaction balancing MILP, pytest.

**Spec:** this conversation's decisions (December 3, 2026), [remaining-work.md](../../publication/remaining-work.md), [sgpr-location-fix.md](../../publication/ws3/sgpr-location-fix.md), legacy `implement_pathway/` on branch `repo-organization-2025_update` of MarindeMasLab/THG_The-Human-GEM-protocol (read-only copy in the session scratchpad; re-fetch with `git fetch --depth 1 https://github.com/MarindeMasLab/THG_The-Human-GEM-protocol repo-organization-2025_update`).

## Global Constraints

- The shipped `configs/beta2.json` and `configs/reference.json` must stay in step (existing test). Change neither for `ck`/`ci`. The change is publication-run-only.
- The reference workflow must not apply pathway configs. No pathway reaction or `gl` compartment may appear in `thg-reference.json`.
- Flux threshold 1e-4 (`thg_protocol.analysis.consistency.FLUX_EPSILON`). Energy assay tolerance 1e-7.
- Model-scale LPs use optlang/Gurobi. Full runs go on `rigs-server` (64 cores).
- A claim of zero energy cycles needs successful assays for the stated targets. Report the target denominator, not-found targets and missing pools.
- The archived runs (`runs/draft-v2-*`, `runs/draft-v3-sgpr-fix-reference`) and their publication evidence stay unchanged. New outputs go in new directories.

## Review Focus

1. **A required energy gate that cannot evaluate** (solver failure, no targets found) must block release in the registered `reference` workflow, not just in the unit-level gate. Test in Task 4.
2. **When the last remaining gapfill candidate is rejected**, the exported model is still re-assayed, and the exported reaction list equals the retained plan. Test in Task 4.
3. **Resume after a stopped `gate-gapfill`** must reuse the saved plan and not re-select different transports. Test in Task 4.
4. **A pathway config naming a metabolite absent from the v4 reference** (legacy configs were matched against `THG-beta-batch_251106` models) must fail the stage and list the unmatched names, not add an orphan species. Test in Task 9.
5. **Energy-carrier pools outside the cytosol** (generated ATP/NAD(P)H pools in `a`, `v`, `r`, …) are not in the final assay's `tested` list today. The report must say which carrier pools went unassayed. Test in Task 5.

---

### Task 1: Commit the December 2 work as it stands

The uncommitted changes from December 2 are shared pools, gapfill pairs, inactive-PTR removal, the extracellular alias, the validation threshold and the post-gapfill profile. The touched tests pass (124). Committing now keeps the energy-gate diffs reviewable on their own.

**Files:** everything in `git status` except `publication/manuscript/draft-v2-results/pool-reuse-gated/` (check it is referenced from `beta2-rebuild-comparison.md` and commit it with that note if so).

- [ ] **Step 1:** Run `conda run -n thg_standalone python -m pytest -q tests/unit`. Expected: all pass.
- [ ] **Step 2:** Run `ruff check src tests` in base. Expected: no errors.
- [ ] **Step 3: Commit in two commits.** First the code with its docs and tests: `beta2: share generated pools per metabolite and compartment; gapfill: drop inactive selected PTRs and follow the legacy compartment matrix`. Then the publication notes: `publication: measure shared pools and classify copies blocked after gapfill`.

### Task 2: Publication run config without `ck` and `ci`

Removing `ck`/`ci` from the registry and aliasing their GO terms to `c` are not the same. `resolve_go_compartment` applies an alias only when an annotation names exactly that term. Its upward walk never uses aliases (`src/thg_protocol/curation/go.py:178-226`).

- **Removal:** a gene annotated only to cytoskeleton or cilium terms gets no location from them, so no copy is made.
- **Alias** (`GO:0005856 → c`, `GO:0005929 → c`): exact-term records map to cytosol. Child terms such as "actin cytoskeleton" still resolve to nothing.

Measure both offline, then pick.

**Files:**
- Create: `publication/ws1/draft-v4-reference-rigs.json` (copy of `publication/ws1/sgpr-fix-reference-rigs.json`)
- Create: `publication/ws3/ck-ci-removal/measure.py`, `publication/ws3/ck-ci-removal/README.md`

**Config changes from the v3 config:**
- `run.name` `draft-v4-reference`, `run.output_dir` `/home/rmui0001/thg-standalone/runs/draft-v4-reference`.
- Remove `ck` and `ci` from `beta2.compartments` and `beta2.compartment_go_terms`.
- `beta2.compartment_go_aliases`: `{"GO:0005737": "c", "GO:0005576": "e"}`, plus the `ck`/`ci` aliases only if Step 2 chooses aliasing.
- `gapfill.allowed_connections`: the 20 pairs of the current `configs/reference.json` minus every pair containing `ck` or `ci`. That leaves `a–c, a–e, a–r, a–v, c–g, c–l, c–m, c–n, c–r, c–v, c–x, e–l, i–m, r–v` (14 pairs).
- `gapfill.validation_profile` `post-gapfill`, `gapfill.task_suite` the Essential suite (as in the current shipped reference config).

- [ ] **Step 1:** Write `measure.py`. It reruns β2 planning (`generate_expansion_plan`, `reuse_pools=True`) on the frozen v3 inputs, the same inputs `publication/ws3/sgpr-location-fix/fixed_beta2.py` reads. It runs three registries: current, `ck`/`ci` removed, `ck`/`ci` aliased to `c`. For each it writes copies proposed, copies retained after `energy_gate_expansion`, flux-capable copies per compartment, and the genes whose location changed.
- [ ] **Step 2:** Run it on rigs-server. Record the three-column table in `README.md` and choose. The default is removal unless aliasing adds flux-capable `c` copies that removal loses.
- [ ] **Step 3:** Write `draft-v4-reference-rigs.json` with the choice. Validate it: `thg-run validate-config publication/ws1/draft-v4-reference-rigs.json`, or load it with `thg_protocol.workflow.config.load_config`. Expected: it loads without errors.
- [ ] **Step 4:** Commit with message `publication: draft v4 run config without cytoskeleton and cilium compartments`.

### Task 3: Let gapfill move energy carriers into non-energized compartments

**Why.** Copies in `a`, `v` and `i` cannot get H⁺, ATP, NAD(P)H and similar carriers today because gapfill never pairs them (`thg_protocol.gapfill.exclusions`, commit `db45570`, November 3). That blanket rule predates the energy-cycle gate. Legacy gapfill had no such rule. Its gapfilled `THG-beta-batch_251106_connected_minptr_combined_compartments` added 7,035 transports, including ATP, ADP, H⁺, NADH and NADPH transports into every compartment (12 ATP transports). That is how legacy copies got their carriers. Now that the gate rejects transports that take part in an energy cycle, the exclusion can be narrowed to the membranes where a free carrier is a known cycle: H⁺ across the mitochondrial inner membrane drives ATP synthase, and H⁺ into `l` and `g` reverses V-ATPase.

**Files:**
- Modify: `src/thg_protocol/gapfill/exclusions.py`, `src/thg_protocol/gapfill/ptr.py` (candidate generation)
- Modify: `configs/reference.json` (key absent = current behaviour), `publication/ws1/draft-v4-reference-rigs.json`
- Test: `tests/unit/test_gapfill_ptr.py`, `tests/unit/test_gapfill_energy_gate.py`
- Docs: `docs/workflows/gapfill-sink-milp.md` (the "free transport can do harm" section)

**Interfaces:**
- Produces: `gapfill.carrier_compartments: list[str]`. For a pair with at least one compartment in this list, `excluded_metabolites` does not apply, so carriers can be paired there. Default `[]`, which keeps today's behaviour. v4 run value: `["a", "v"]`. `i` stays excluded because the i–m pair is the inner mitochondrial membrane. `is_excluded(metabolite, pair, exclusions, carrier_compartments)` replaces the two-argument check inside candidate generation.

- [ ] **Step 1: Write the failing tests.**
  - `test_carriers_pair_into_carrier_compartments`: a toy model with ATP in `c` as a dead-end-free pool and a generated ATP pool in `a` that is a dead-end substrate. With `carrier_compartments=["a"]`, an `a–c` ATP candidate is generated. With `[]`, it is not.
  - `test_carriers_stay_excluded_on_other_pairs`: with `carrier_compartments=["a"]`, no H⁺ candidate is generated on `c–m`.
  - `test_gate_rejects_a_proton_transport_that_closes_a_cycle`: a toy model where a free H⁺ `a–c` transport plus an existing H⁺-coupled ATP synthase-like reaction charges ATP. The candidate is generated, selected, then rejected by the gate with `energy_metabolite` ATP.
- [ ] **Step 2:** Run `pytest tests/unit/test_gapfill_ptr.py tests/unit/test_gapfill_energy_gate.py -v`. Expected: the first fails and the other two pass or fail on the missing parameter.
- [ ] **Step 3:** Implement it.
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS.
- [ ] **Step 5: Measure before committing to the setting.** On rigs-server, run the gapfill stage alone on the Task 7 β2 export twice, with `carrier_compartments` `[]` and `["a","v"]`. Compare:
  - blocked copies per compartment;
  - transports added;
  - gate rejections and their carriers;
  - the final energy assay, including `unassayed_pools` from Task 5.

  Write the result to `publication/ws3/carrier-transports.md`. Use `["a","v"]` in the v4 config only if the gate result is `checked` with no remaining cycles.
- [ ] **Step 6:** Commit with message `gapfill: allow energy-carrier transports into configured non-energized compartments`.

### Task 4: Carry gate outcomes through the registered workflow

These are open items 1 and 2 of work plan §1. Already in place: the gate blocks on `status != "checked"` (`workflow/gapfill.py:985-990`), `export-reference` re-assays the JSON and SBML (`validation.verify_exported_energy`), and the β2 expansion gate counts its rejections (`workflow/beta2/_stages.py:2077-2098`). Missing: registered-level tests of the failure paths, and a resume guarantee.

**Files:**
- Test: `tests/unit/test_gapfill_energy_gate.py`
- Modify only if a test fails: `src/thg_protocol/workflow/gapfill.py`, `src/thg_protocol/workflow/reference_reporting.py`

- [ ] **Step 1: Write the tests.** Use the toy registered run already built in `test_registered_gapfill_verifies_retained_model_after_rejection`.
  - `test_registered_gapfill_blocks_release_when_required_gate_is_unevaluable`: monkeypatch `energy_generating_cycles` to return `status: "unevaluable"`. Assert `gapfill-gate.json` `status == "blocked"` and that `"required energy-cycle gate was unevaluable"` is in `blocking_findings`.
  - `test_export_rechecks_energy_when_the_last_candidate_was_rejected`: every candidate closes a cycle. Assert the plan retains 0 additions, `reference-energy-validation.json` exists with `json.passed is True`, and the exported reaction IDs equal the source reaction IDs.
  - `test_resumed_gapfill_reuses_the_saved_plan`: run to `gate-gapfill`, delete that stage's attempt, and resume. Assert the selected reaction IDs and `gapfill-selected-reactions.jsonl` checksum are unchanged, and that `generate-gapfill-plan` was not re-executed (attempt count 1).
  - `test_exported_reactions_match_retained_plan`: the exported model's `GAPFILL_*` IDs equal the plan's retained IDs, minus `inactive_selected` and `inactive_connectors`.
- [ ] **Step 2:** Run `pytest tests/unit/test_gapfill_energy_gate.py -v`. Expected: new tests either pass, which confirms the existing behaviour, or fail at a named assertion.
- [ ] **Step 3:** Fix each failing path where it occurs. No new options.
- [ ] **Step 4:** Rerun Step 2. Expected: all pass. Then run the full `pytest -q tests/unit`.
- [ ] **Step 5:** Commit with message `gapfill: test release blocking, export recheck and resume of the energy gate`.

### Task 5: Report the energy outcome and its denominator

The v3 replay's `reference-report.md` has no energy section. `gapfill-gate.json` says "energy-cycle additions rejected" without naming them. The final assay's `tested` list contains only cytosolic pools (11 assays in v3).

**Files:**
- Modify: `src/thg_protocol/workflow/reference_reporting.py`
- Modify: `src/thg_protocol/analysis/leakage.py` (add the unassayed-pool listing)
- Modify: `src/thg_protocol/workflow/gapfill.py` (put rejected IDs in the gate JSON)
- Test: `tests/unit/test_leakage.py`, `tests/unit/test_gapfill_energy_gate.py`

**Interfaces:**
- Produces: `energy_generating_cycles(model)` result gains `unassayed_pools: dict[str, list[str]]`, mapping each requested MetaNetX target to model metabolite IDs of that species outside the assayed compartment. `gapfill-gate.json` gains `energy_rejected: list[{"reaction": str, "energy_metabolite": str}]`. `reference-report.json` gains an `energy` object with these keys: `requested`, `tested`, `not_found`, `missing_pools`, `ambiguous`, `unassayed_pools`, `cycles`, `expansion_rejected` (count + IDs from β2), `gapfill_rejected` (from the gate JSON), `export_passed` (`json` and `xml`). `reference-report.md` renders it as one table plus a list.

- [ ] **Step 1: Write the tests.**
  - `test_energy_assay_lists_carrier_pools_outside_the_cytosol`: a toy model with ATP in `c` and `a`. `unassayed_pools["MNXM3"] == ["atp_a"]`.
  - `test_gapfill_gate_names_rejected_additions`: the rejected ID and its energy metabolite appear in `energy_rejected`.
  - `test_reference_report_carries_energy_section`: build the report from canned stage outputs. Every key above is present and the markdown contains "Energy-generating cycles".
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. The report reads the existing artifacts (`beta2` expansion-gate output, `gapfill-gate.json`, `reference-energy-validation.json`) and computes nothing new.
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS.
- [ ] **Step 5:** Update `docs/workflows/reference.md` and `docs/workflows/gapfill.md` with the new report fields. Commit with message `reference: report the energy assay denominator, rejections and unassayed pools`.

### Task 6: Resolve the `metabolite-leaks` discrepancy

This is open in `draft-v2-results/README.md`. The workflow reported no leaks on the reference, while a direct call on the same reference reports 17. Use superpowers:systematic-debugging.

**Files:** `src/thg_protocol/analysis/leakage.py`, `src/thg_protocol/validation.py`, `tests/unit/test_leakage.py`

- [ ] **Step 1:** Reproduce on `runs/draft-v3-sgpr-fix-reference/artifacts/export-reference/attempt-0001/thg-reference.json`. Run the workflow's validation call and the direct `metabolite_leaks(model)` call side by side, and log solver, tolerances, boundary closure and objective for both.
- [ ] **Step 2:** Write a failing test, `test_metabolite_leaks_agree_between_validation_and_direct_call`, on the smallest toy model that shows the difference.
- [ ] **Step 3:** Fix it so there is one code path, and make that test pass.
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS. Commit with message `validation: one metabolite-leak assay for workflow and direct calls`.

### Task 7: Pre-replay check on rigs-server

- [ ] **Step 1:** Sync the branch to rigs-server. Run `pytest -q tests/unit` in `thg_standalone` there. Expected: PASS.
- [ ] **Step 2:** Run the reference workflow on rigs-server with the v4 config up to `gate-beta2` only (stop after that stage). Check that the β2 counts match the Task 2 and Task 3 offline measurement exactly. If they don't, stop and investigate before the full run.

### Task 8: Full reference replay (draft v4)

- [ ] **Step 1:** On rigs-server, run `thg-run reference publication/ws1/draft-v4-reference-rigs.json` in the background, logging to `runs/draft-v4-reference.log`.
- [ ] **Step 2:** Check the gates. `gate-beta2` and `gate-gapfill` should have `status` `passed` or `warning`, `reference-energy-validation.json` `json.passed` and `xml.passed` should be true, and the Essential tasks should pass. If not, stop and report before any downstream work.
- [ ] **Step 3:** Copy the run back to `runs/draft-v4-reference`. Write `publication/ws1/draft-v4-reference.md` with:
  - copies proposed, retained and flux-capable per compartment;
  - gapfill additions and inactive drops;
  - blocked reactions before and after gapfill;
  - the energy section from Task 5;
  - the Essential task results;
  - checksums.
  Compare each number against the v3 replay.
- [ ] **Step 4:** Commit with message `publication: add the draft v4 reference replay`.

### Task 9: Bring over the legacy pathway configs (endothelial only)

**Legacy lineage, measured from the model files in `endothelial_gem/models/`:**
1. THG β → gapfill → `after_phase3_251208` (24,042 reactions). Its `ck` and `cj` reactions are β2 GO-based copies, not pathway reactions. None of its reaction IDs appear in any pathway config.
2. `01_merge_compartments.py` merges `ck`→`c` and `cj`→`a`, giving `after_phase3_251208_combined_compartments` (23,974 reactions).
3. **`config_glycocalyx_cytoskeleton_contractile.json` is applied.** `endoA_251210_transcriptomics` and `endoA_251219` contain 337 of its 338 reactions (all but `R_Actin_Remodel`) and its `ck` and `gl` compartments. They contain no reaction from the notebooks that is not in that config.
4. 115 further `TRANS_` transports appear. None touch `ck` or `gl`. The pathway connects through its own 103 `T_` transports and 60 `DM_` demands.
5. GIMME on GTEx lung → 14,971 reactions → EC bounds.

So the `implement_pathway` contractile config is the source. Its `ck` and `gl` stay as separate compartments in the final model. The `endothelial_gem/docs/methods.md` overview, which puts the pathways before gapfill and the merge, is wrong on this point. Fix it there separately, outside this plan.

**Files:**
- Create: `files/pathways/endothelial/` with all 3 combined configs, the 16 `pathway-specific/` configs and `metabolite_id_database.json`, copied unchanged, plus `SOURCE.md` (repo, branch, commit `fea162edcce8a746114ccfe0f8a3632e0e02c509`, SHA-256s, and the lineage above). The endothelial default is `config_glycocalyx_cytoskeleton_contractile.json`.
- Test: `tests/unit/test_pathway_configs.py`

The legacy configs carry `model.base`/`model.output` paths to legacy files. The standalone `implement_pathway` ignores them, because the model comes from the caller.

- [ ] **Step 1: Write the tests.**
  - `test_shipped_pathway_configs_load`: every JSON loads and has `compartments` (list), `metabolites` (dict) and `reactions` (list).
  - `test_contractile_config_reproduces_legacy_reaction_set`: applying the contractile config to a fixture yields the 338 config reaction IDs, with compartments `ck` and `gl` added.
  - `test_pathway_metabolites_resolve_against_reference`: on the v4 reference, `implement_pathway(...)["status"] == "validated"`. Skip with a reason when the reference is absent.
  - `test_unmatched_pathway_metabolite_fails_with_its_name`: an unknown species gives `status == "failed"` and its name in `errors`.
- [ ] **Step 2:** Run them. If the last fails because the code silently creates the species, fix `src/thg_protocol/pathway/core.py` (`find_metabolite_robust` / `create_compartment_metabolites`) to report it.
- [ ] **Step 3:** On the v4 reference, list metabolites that no longer match in `files/pathways/endothelial/MATCHING.md`. Fix mismatches only through ID-database entries. Also check the legacy `endoA_251210_transcriptomics.json` for why `R_Actin_Remodel` is missing (duplicate ATP-hydrolysis signature in `ck`, or removed), and record it.
- [ ] **Step 4:** Commit with message `pathway: add the legacy endothelial glycocalyx and cytoskeleton configs`.

### Task 10: Pathway stage before GIMME in the cell-specific workflow

Follow the legacy order: pathways go onto the reference, then GIMME runs. There is no merge, because `ck` and `gl` stay as pathway compartments, and the v4 reference has no β2 `ck` to clash with. There is no pathway gapfill by default, because the config connects itself. Measure whether that still holds on the v4 reference (Step 5). Add a gapfill stage only if the pathway is blocked there.

**Files:**
- Modify: `src/thg_protocol/workflow/_scientific.py` (`cell_specific_stages`, around line 1096), `src/thg_protocol/workflow/cell_specific.py`, `src/thg_protocol/workflow/config.py` (allow `cell_specific.pathways`)
- Modify: `docs/workflows/cell-specific.md`
- Test: `tests/unit/test_cell_specific_api.py`

**Interfaces:**
- Consumes: `implement_pathway(model: dict, config: dict, id_database: dict) -> dict`.
- Produces: optional config `cell_specific.pathways: {"configs": [path, ...], "id_database": path, "preserve": true}`. Stage `apply-pathways` sits between `load-source-model` and every stage that reads the model (`map-expression-to-model`, `compute-reaction-expression`, `run-gimme`, `evaluate-gpr-activity`, `apply-reduction`, `validate-cell-specific`). They take the pathway-augmented model in place of the source.
  - With `preserve: true` (default), the added reaction IDs join `preserve_reactions` in `build_cell_specific_model`. This matches legacy, where GIMME kept every pathway reaction it was given.
  - The stage writes `pathway-report.json` with, per config: added compartments, metabolites and reactions, status, errors, and the number of added reactions that can carry flux (|v| ≥ 1e-4).
  - With `pathways` absent, the stage passes the source through with `status: "not-configured"`. A config with `status != "validated"` fails the run.

- [ ] **Step 1: Write the tests.**
  - `test_cell_specific_without_pathways_is_unchanged`: `apply-pathways` is present and the model GIMME receives equals the source.
  - `test_pathway_reactions_reach_gimme`: a toy pathway adds `ck` and one reaction with a GPR whose gene has zero expression. The reaction is in GIMME's input model and, with `preserve: true`, in the exported model.
  - `test_pathway_reactions_can_be_dropped_when_not_preserved`: same toy with `preserve: false`. The reaction is removed.
  - `test_reference_workflow_has_no_pathway_stage`: no `reference` stage contains `pathway`, and `config.py` rejects `reference.pathways`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement it. The model passes between stages as COBRA JSON (`model_to_dict`/`model_from_dict` around `implement_pathway`).
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS.
- [ ] **Step 5:** Apply the contractile config to the v4 reference offline. Report how many of the 60 `DM_` reactions and the other added reactions can carry flux. The legacy README reported 4 of 4 cytoskeleton demands functional. If a material share is blocked, stop and ask whether to add a targeted pathway gapfill stage.
- [ ] **Step 6:** Add `publication/manuscript/draft-v4-results/endothelial-config.json`: the lung config plus `pathways` with the contractile config. It runs in Task 11. Commit with message `cell-specific: add pathways before GIMME`.

### Task 11: Refresh downstream results on the v4 reference

Each item writes to a new `draft-v4-results/` path and leaves the v2/v3 evidence in place.

- [ ] **Step 1:** Lung-informed GIMME, 604 samples, on rigs-server. Use the preserved-reactions config from `draft-v2-results/lung-preserved`, re-pinned to the v4 checksum. Record reactions kept, tasks and the energy check.
- [ ] **Step 2:** Endothelial model with pathways (Task 10 config). Record what the pathways add and whether their demand reactions carry flux.
- [ ] **Step 3:** PTR/Rhea comparison (`publication/ws1/rhea/`) on the v4 gapfill, if the selection changed.
- [ ] **Step 4:** MEMOTE on the v4 reference on rigs-server. Pair it with the server patched run in `ws4/matched-refresh/memote-patched-server/`, which also settles the thread-count item.
- [ ] **Step 5:** Regenerate Figures 1–4 and Table 1. Update the numbers in `publication/manuscript/draft-v2.md` (or a `draft-v3.md`) and `evidence-audit.md`. Tick the items in `remaining-work.md` and `draft-v2-work-plan.md` §1.
- [ ] **Step 6:** Commit each refreshed result separately.

## Order and dependencies

Run in this order:
- Task 1 first.
- Then Task 2 and Tasks 4–6 in parallel.
- Then Task 3 Steps 1–4, then Task 7, then Task 3 Step 5 (it needs Task 7's β2 export), then Task 8.

Tasks 9 and 10 depend only on Task 1 and can run alongside, but Task 9 Step 3 needs the Task 8 reference. Task 11 needs Tasks 8 and 10.
