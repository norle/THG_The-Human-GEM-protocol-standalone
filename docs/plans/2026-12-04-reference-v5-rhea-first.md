# Reference v5: Rhea transports before PTR gapfill — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce the publication reference (draft v5). It adds every realistic human Rhea transport before PTR gapfill. The energy assay covers every compartment with carrier pools, not only the cytosol. Then the downstream results, figures and draft text are refreshed on v5.

**Architecture:** A new `add-rhea-transports` stage sits between `gate-beta2` and `load-gapfill-source`. It places reactions from an expanded, frozen Rhea catalogue into the model. Each reaction keeps its UniProt gene rule. The stage runs the energy gate on its additions. When the stage completed, `load-gapfill-source` takes its model, the same way it already prefers `integrate-human-database`. PTR gapfill (`transport_mode: ptr-only`) then fills only what Rhea left. The existing `merge_transport_evidence` hybrid path is unchanged.

**Tech Stack:** Python 3.12 (conda `thg_standalone`), COBRApy 0.31, optlang/Gurobi for model-scale LPs, scipy HiGHS for the per-reaction balancing MILP, pytest. Full runs on `rigs-server`.

**Spec:** decisions of December 4, 2026, in conversation: add all realistic Rhea transports before PTR gapfill; adjust the plan before executing. Status and open problems: [draft v4 results](../../publication/manuscript/draft-v4-results/README.md). Predecessor: [v4 plan](2026-12-03-reference-v4-energy-gate-pathways.md). Its Task 11 Steps 4–5 move here.

## Definition of a realistic Rhea transport

A catalogue record is placed only if all of these hold:

1. **Rhea reaction.** It is approved, chemically balanced and flagged `isTransport`.
2. **Protein.** It is linked to a reviewed (Swiss-Prot) human protein.
3. **Experimental activity.** The UniProt catalytic-activity entry for this reaction has PubMed evidence `ECO:0000269`.
4. **Experimental location.** That protein has an `ECO:0000269` subcellular location on one of the membranes in the table below.
5. **Direction.** It comes from UniProt `physiologicalReactions`:
   - both directions listed → the reaction is reversible;
   - one direction listed → the reaction is irreversible in that direction;
   - none listed → the record is skipped. The current `EFFLUX` exceptions stay.
6. **Model fit.** Every participant, coupled ions included, maps to exactly one model pool on its side. The equation is mass- and charge-balanced on the model's microspecies.
7. **Duplicates.** No existing model reaction already covers the equation and direction (`_covers`).
8. **Energy gate.** The addition creates no energy-generating cycle in any assayed compartment.

| UniProt membrane | in-side | out-side |
|---|---|---|
| Cell membrane | `c` | `e` |
| Lysosome membrane | `c` | `l` |
| Endoplasmic reticulum membrane | `c` | `r` |
| Golgi apparatus membrane | `c` | `g` |
| Peroxisome membrane | `c` | `x` |
| Mitochondrion inner membrane | `c` | `m` |
| Cytoplasmic vesicle membrane | `c` | `v` |

These are new compared with the 33-record catalogue:
- coupled symport and antiport, where any number of terms each sit on the in- or out-side;
- one-way transports;
- the last two membranes in the table;
- gene lists.

Lipid flips between leaflets stay excluded (`phospho` filter).

## Global Constraints

- Flux threshold 1e-4 (`FLUX_EPSILON`). Energy assay tolerance 1e-7.
- Model-scale LPs use optlang/Gurobi. Full runs go on `rigs-server` (64 cores). Memory-heavy validation runs one at a time.
- A claim of zero energy cycles needs successful assays for the stated targets and compartments. Report the denominator, the targets that were not found and the missing pools.
- Archived runs (`runs/draft-v2-*`, `runs/draft-v3-*`, `runs/draft-v4-*`) and their publication evidence stay unchanged. New outputs go in new directories (`draft-v5-*`).
- The shipped `configs/beta2.json` and `configs/reference.json` stay in step. The new stage is off unless the config enables it (key absent means today's behaviour).
- The reference workflow never applies pathway configs.
- Rhea-placed reactions use the subsystem `Transport reactions`, so SBML and JSON curated checks apply the same exclusions.

## Review Focus

1. **A catalogue chemical that matches two pools in one compartment** must be reported as `ambiguous` and skipped, never placed on an arbitrary pool. The test goes in Task 4.
2. **A Rhea transporter whose gene is not in the model.** The reaction is added with its gene rule, the new gene is created, and the report lists it under `new_genes`. Task 7 counts these genes for Table 1. The test goes in Task 4.
3. **Organelle orientation.** For organelle membranes, Rhea `(in)` is the cytosolic side. Cystinosin `RHEA:66172` must come out as lumen `l` → cytosol `c` with one H⁺ moving the same way. The test goes in Task 2.
4. **One Rhea reaction catalysed by several proteins** becomes one model reaction, with an OR gene rule and all references kept. It is not one reaction per protein. The test goes in Task 4.
5. **A stage rerun after the catalogue file changes** must not reuse the old additions. The fingerprint includes the catalogue SHA-256. The test goes in Task 4.

---

### Task 0: Close the v4 plan

**Files:** Modify: `docs/plans/2026-12-03-reference-v4-energy-gate-pathways.md` (Task 11). Modify: `publication/manuscript/draft-v4-results/README.md` (Next steps).

- [ ] **Step 1:** In v4 Task 11, tick Steps 1–3. Replace Steps 4–5 with "Moved to [v5 plan](2026-12-04-reference-v5-rhea-first.md) Tasks 7–8". In the v4 results README, point Next steps to the v5 plan.
- [ ] **Step 2:** Commit `plans: close v4 plan and hand remaining steps to v5`. Leave `publication/scripts/plot_draft_v3.py` uncommitted. Task 8 finishes it on v5 numbers.

### Task 1: Energy assay in every compartment with carrier pools

v4 problem 2: today `energy_generating_cycles` assays the cytosol only and lists the other pools as `unassayed_pools`.

**Files:**
- Modify: `src/thg_protocol/analysis/leakage.py` (`energy_generating_cycles`)
- Modify: `src/thg_protocol/gapfill/gate.py`, `src/thg_protocol/validation.py:702`. Both pass the new argument through.
- Modify: `src/thg_protocol/workflow/gapfill.py`, the reference energy report. It reads `gapfill.energy_assay_compartments`.
- Test: `tests/unit/test_leakage.py`, `tests/unit/test_gapfill_energy_gate.py`, `tests/unit/test_reference_energy_report.py`

**Interfaces:**
- Produces: `energy_generating_cycles(model, couples=None, compartments: Sequence[str] | None = None) -> dict`.
  - `None` keeps today's behaviour: cytosol only, MEMOTE parity.
  - `"all"` or a list assays each listed compartment with its own pools. The coupled and dissipation partners are taken from the same compartment.
  - Result keys stay the same. Each `tested`, `cycles`, `not_found` and `missing_pools` key becomes `"<charged>@<compartment>"`.
  - `unassayed_pools` lists only compartments that were not requested.
- Produces: `apply_energy_cycle_gate(model, added, *, source=None, compartments=None)`.
- Config: `gapfill.energy_assay_compartments` takes `"all"` or a list. Absent means cytosol.

- [ ] **Step 1: Write the failing tests.**
  - `test_energy_cycle_found_outside_cytosol`: a toy model with an ATP-charging cycle only in `m` gives an empty `cycles` with default arguments. With `compartments=["c","m"]` it gives `cycles` containing `"MNXM3@m"`.
  - `test_unassayed_pools_exclude_requested_compartments`.
  - `test_gate_rejects_addition_cycling_in_mitochondria`: the gate with `compartments="all"` rejects an addition that only cycles in `m`.
- [ ] **Step 2:** Run `pytest tests/unit/test_leakage.py tests/unit/test_gapfill_energy_gate.py -v`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement the change. Generalise the cytosol block into a per-compartment loop over the same `_pool` and MetaNetX shortlist logic.
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS.
- [ ] **Step 5: Baseline on v4.** On rigs-server, assay the v4 reference (`runs/draft-v4-reference/.../thg-reference.json`, SHA `3e4596b7…`) with `compartments="all"`. Do the same for Human-GEM patched. Save the results to `publication/manuscript/draft-v5-results/energy-all-compartments/` with a README listing tested, cycles, not_found and missing pools per compartment. If v4 has cycles outside the cytosol, stop and report them before Task 3.
- [ ] **Step 6:** Commit `analysis: assay energy cycles in every requested compartment`.

### Task 1b: Curate reaction directions before β2 (added 2026-12-04)

Task 1 found five cell-membrane cycles in v4, all running through β2 copies of
the reversible dTTP hydrolysis MAR02125. It also found `MNXM21@r`, inherited
from Human-GEM through two reversible O2-consuming CYP17A1 lyases. The user
approved automatic curation of physiological directions in place of
per-reaction fixes.

**Files:** `src/thg_protocol/curation/directions.py`,
`src/thg_protocol/workflow/directions.py`, `configs/direction-evidence.json`,
`publication/scripts/freeze_direction_evidence.py`,
`tests/unit/test_direction_curation.py`.

- [x] Stage `curate-directions` runs on the β1 export, before β2 expansion. It
  is off unless `reference.direction_curation` is set. β2 loads its model when
  it completed.
- [x] Rules: O2-consuming oxygenations, and phosphate/PPi hydrolyses, become
  irreversible in that direction. Reactions moving H+ or Na+ across a
  membrane are left alone.
- [x] UniProt physiological direction via Rhea (frozen evidence file). Applied
  only when every protein of the gene rule gives the same single direction.
  Reactions written against it are reoriented.
- [x] Gate: biomass plus the configured task suite. A change that breaks a
  check is found by bisection and reverted. The report lists the evidence for
  every change.
- [x] `beta2.energy_assay_compartments: "all"` in v5 as a safety net.
- [x] Measured on the v4 β1 export: 65 applied, 0 reverted, Essential tasks
  unchanged, `MNXM21@r` removed (`draft-v5-results/directions/`).

### Task 2: Expanded Rhea catalogue (schema 2)

**Files:**
- Create: `src/thg_protocol/gapfill/rhea_catalogue.py`. Move `freeze`/`match` here from `publication/scripts/freeze_rhea_transports.py`, which becomes a thin CLI wrapper.
- Modify: `src/thg_protocol/gapfill/rhea.py`. `merge_transport_evidence` accepts `schema_version` 1 or 2.
- Create: `configs/rhea-transports-v2.json` (frozen output). Keep `configs/rhea-transports.json` unchanged for the archived runs.
- Test: `tests/unit/test_rhea_catalogue.py`

**Interfaces:**
- Produces: `freeze(archive: Path, proteins: Path) -> dict`. Schema 2 records carry the keys `rhea, uniprot, genes: list[str] (Ensembl ENSG from UniProt cross-references), reference, membrane, equation, direction: "both" | "in-to-out" | "out-to-in", terms: [[chebi, compartment, coefficient], ...]`.
  - `reversible` is dropped in schema 2. The stage reads `direction`.
  - The first two terms are no longer required to be the cargo.
- Inputs: the Rhea release archive and the human UniProt JSON already used for the 33-record catalogue. Record both SHA-256s in the output. If the release is no longer at hand, re-download Rhea 141 and the matching UniProt query and record the date.

- [ ] **Step 1: Write the failing tests** on small fixture TSV/RDF/JSON in `tests/fixtures/rhea_catalogue/`.
  - `test_symport_keeps_all_terms`: a proton-coupled amino-acid symporter yields 4 terms, with cargo and H⁺ on the same side.
  - `test_cystinosin_orientation`: RHEA:66172 with O60931 yields terms `l → c` for cystine and H⁺.
  - `test_one_way_direction`: one physiological direction yields `direction == "in-to-out"`.
  - `test_no_physiological_direction_skipped`
  - `test_inner_mitochondrial_membrane_maps_c_m`
  - `test_genes_from_ensembl_xrefs`
  - `test_lipid_flip_excluded`
- [ ] **Step 2:** Run `pytest tests/unit/test_rhea_catalogue.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement the rules in "Definition of a realistic Rhea transport", items 1–5, and the membrane table.
- [ ] **Step 4:** Run `pytest -q tests/unit`. Expected: PASS. The archived 33-record catalogue still loads.
- [ ] **Step 5:** Freeze `configs/rhea-transports-v2.json`. Record in its README section: record count per membrane, uniport/symport/antiport counts, and one-way vs both.
- [ ] **Step 6:** Commit `gapfill: freeze an expanded human Rhea transport catalogue`.

### Task 3: Offline count on the v4 β2 export (go/no-go)

Measure before building the stage.

**Files:** Create: `publication/manuscript/draft-v5-results/rhea-first/measure.py` and `README.md`.

- [ ] **Step 1:** Write `measure.py`. It loads the v4 gapfill source (`source.json`, SHA `5ccc624a…`) and classifies each catalogue record as: placed, ambiguous pool, missing pool, unbalanced, already present, or rejected by the energy gate. The gate runs with `compartments="all"`.
- [ ] **Step 2:** In the same script, add the placed reactions and count:
  - blocked reactions;
  - flux-capable copies per compartment (compare with v4's 1,075 before gapfill);
  - native reactions unblocked;
  - then a PTR-only gapfill plan on the Rhea-augmented model: selected PTRs, against 55.
- [ ] **Step 3:** Run it on rigs-server and write the tables to `README.md`.
- [ ] **Step 4: Decision point.** Report the counts to the user. If fewer than about 20 reactions are placed, or none unblocks a copy, ask whether to proceed with Tasks 4–7 or to report Rhea as a negative control instead.
- [ ] **Step 5:** Commit `publication: count Rhea-first placements on the v4 β2 export`.

### Task 4: `add-rhea-transports` stage

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea.py`. Add `place_rhea_transports`.
- Modify: `src/thg_protocol/workflow/gapfill.py`:
  - add a new stage class `RheaTransportStage`;
  - `load-gapfill-source` source selection becomes `add-rhea-transports` → `integrate-human-database` → `export-beta2`, first completed wins;
  - add the catalogue SHA to the fingerprint.
- Modify: `src/thg_protocol/workflow/reference.py`. Insert the stage after `integrate-human-database` and add it to `load-gapfill-source` dependencies.
- Modify: `src/thg_protocol/workflow/config.py`. Add the keys `gapfill.rhea_before_ptr: bool` (default false) and `gapfill.rhea_catalogue: path`.
- Docs: `docs/workflows/gapfill.md`, `docs/workflows/reference.md`.
- Test: `tests/unit/test_gapfill_rhea_stage.py`

**Interfaces:**
- Produces: `place_rhea_transports(model, catalogue: Mapping, *, energy_compartments="all") -> dict`. The returned report has:
  - `added: list[str]`, `rejected_energy: dict[str, list[str]]`, `present: list[str]`, `ambiguous: list[str]`, `missing_pool: list[str]`, `unbalanced: list[str]`, `new_genes: list[str]`;
  - `per_record`: one row per catalogue record with its outcome.
- Reaction IDs are `THG_RHEA_<number>_<out><in>`, for example `THG_RHEA_66172_lc`. Each reaction carries:
  - the gene rule, an OR over genes;
  - annotation `rhea`, `uniprot`, `pubmed`;
  - `subsystem = "Transport reactions"`;
  - bounds from `direction`.
- Stage artifacts: `model` (JSON), `rhea-placement.json` (the report).

- [ ] **Step 1: Write the failing tests** on a toy model.
  - `test_places_balanced_symport_with_gene_rule`
  - `test_skips_equation_already_present`
  - `test_ambiguous_pool_is_reported_not_placed` (Review Focus 1)
  - `test_new_gene_is_created_and_listed` (Review Focus 2)
  - `test_one_reaction_per_rhea_id_with_or_rule` (Review Focus 4)
  - `test_energy_cycle_addition_rejected_and_model_reassayed`
  - `test_stage_disabled_load_source_uses_export_beta2`
  - `test_catalogue_change_invalidates_stage_fingerprint` (Review Focus 5)
- [ ] **Step 2:** Run `pytest tests/unit/test_gapfill_rhea_stage.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement it. Reuse `_balanced` and `_covers` from `rhea.py`, and run `apply_energy_cycle_gate(model, added, source=input_model, compartments=...)`.
- [ ] **Step 4:** Run `pytest -q tests/unit` and `ruff check src tests` (base env). Expected: PASS, no errors.
- [ ] **Step 5:** Commit `gapfill: add Rhea transports before PTR gapfill`.

### Task 5: Endothelial pathway proton balance and `ck`

v4 problem 4. With the contractile config applied, H⁺ is unconserved in all 11 compartments, and the config re-adds `ck`.

**Files:**
- Modify: `src/thg_protocol/pathway/core.py`. Refuse mass- or charge-imbalanced pathway reactions and list them.
- Modify: `files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json` and `MATCHING.md`.
- Test: `tests/unit/test_pathway_api.py`

- [ ] **Step 1:** Write the failing test `test_apply_pathway_rejects_imbalanced_reaction`. It asserts the stage fails and names the reaction and its element/charge residual.
- [ ] **Step 2:** Run the test. Expected: FAIL.
- [ ] **Step 3:** Implement the check.
- [ ] **Step 4:** Run the check on the v4 reference with the contractile config. Fix each listed reaction's H⁺ in the config. Move the pathway's `ck` reactions to `c`, matching the v4 compartment decision. Record each change in `MATCHING.md`.
- [ ] **Step 5:** Run `pytest -q tests/unit`. Expected: PASS. Commit `pathway: refuse imbalanced pathway reactions; fix endothelial proton balance`.

### Task 6: v5 reference replay

**Files:** Create: `publication/ws1/draft-v5-reference-rigs.json`, `publication/ws1/draft-v5-reference.md`.

- [x] **Step 1:** Copy `draft-v4-reference-rigs.json` and change:
  - `run.name` `draft-v5-reference` and the matching `run.output_dir`;
  - `gapfill.rhea_before_ptr` true and `gapfill.rhea_catalogue` `configs/rhea-transports-v2.json`;
  - `gapfill.transport_mode` `ptr-only`;
  - `gapfill.energy_assay_compartments` `"all"`;
  - `beta2.energy_assay_compartments` `"all"` and `reference.direction_curation` (Task 1b).
  Validate it with `load_config`.
- [x] **Step 2:** Sync to rigs-server and run `pytest -q tests/unit` there. Expected: PASS.
- [x] **Step 3:** Run `thg-run reference publication/ws1/draft-v5-reference-rigs.json` in the background, logging to `runs/draft-v5-reference.log`.
- [x] **Step 4:** Check the gates.
  - `gate-beta2` and `gate-gapfill`: `passed` or `warning`.
  - Energy validation on JSON and XML: passed, in all compartments.
  - Essential tasks: pass.
  - The `add-rhea-transports` counts equal Task 3's. If any check fails, stop and report.
- [x] **Step 5:** Copy the run back to `runs/draft-v5-reference` and write `draft-v5-reference.md`:
  - checksums;
  - stage table;
  - Rhea added, rejected and present;
  - PTRs selected;
  - flux-capable copies per compartment;
  - energy assay denominator per compartment.
- [x] **Step 6:** Commit `publication: add the draft v5 reference replay`.

### Task 7: Downstream results on v5

Each item writes to `publication/manuscript/draft-v5-results/<name>/` with a README, as in draft v4.

- [x] **Step 1: `quality/`.** Rerun `compare_versions.py` with v5 added, the same seven models plus v5.
- [x] **Step 2: `tasks/`.** Run VerifyModel with pinned Gurobi, and Essential and Full with GLPK, as in v4. Report numerical flags as unresolved.
- [x] **Step 3: `transport-arms/`.** Compare PTR-only (the v4 run) with Rhea-first (v5) on the same β2 export: transports added, of which Rhea, flux-capable copies, native reactions unblocked, and energy gate rejections. This replaces the three-arm Rhea table.
- [x] **Step 4: `lung-preserved/`.** Run lung GIMME on 604 samples with the config re-pinned to the v5 checksum. Trace the bile-acid tasks 241–244 (v4 problem 5): list the reactions each task needs that GIMME removed.
- [x] **Step 5: `endothelial/`.** Rerun the endothelial model with the Task 5 config. Expected: stoichiometric consistency passes.
- [ ] **Step 6: `memote/`.** (Held back on 2026-12-07 at the user's request. The pipeline already ran it; results unread on rigs-server.) Run MEMOTE on v5 on rigs-server, paired with `ws4/matched-refresh/memote-patched-server/`.
- [x] **Step 7: `protons/`.** Check v4 problem 3: are the unusual-proton and fractional-coefficient reactions copies that inherit their parent's stoichiometry? List those that aren't.
- [ ] **Step 8:** Commit each result separately: `publication: <result> on the v5 reference`.

### Task 8: Figures, Table 1 and draft v3 text

- [x] **Step 1: Blocked copies decision.** Default: keep the copies and report flux capability by class, as the PTR ceiling shows 2,282 copies no transfer can unblock. Confirm with the user before writing Results. (Confirmed 2026-12-07: keep them.)
- [x] **Step 2:** Finish `publication/scripts/plot_draft_v3.py` on v5 numbers from `draft-v5-results/quality/version-comparison.json`. Rework Figure 3 around the Rhea-first vs PTR-only comparison (Task 7 Step 3). Regenerate Figures 1–4 and Table 1.
- [x] **Step 3:** Write `publication/manuscript/draft-v3.md` in paragraphs, following the review in `draft-v2-review.md`. State the energy-assay scope with its per-compartment denominator. Update `evidence-audit.md` and tick `remaining-work.md`.
- [x] **Step 4:** Commit `publication: draft v3 text, figures and Table 1 on the v5 reference`.

## Order and dependencies

- Task 0 first.
- Tasks 1, 2 and 5 are independent and can run in parallel.
- Task 3 needs Tasks 1 and 2. It is a go/no-go point, so wait for the user's answer.
- Task 4 needs Task 3's go. Task 6 needs Tasks 4 and 5.
- Task 7 needs Task 6. Steps 1–7 are independent of each other, but run memory-heavy jobs one at a time on rigs-server.
- Task 8 needs Task 7.
