# Human Database from UniProt and Rhea, v8 weekend build, and draft v6 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Human Database stage that places experimentally supported human enzymatic Rhea reactions. Launch the v8 build and every analysis on rigs-server before the weekend. Restructure the draft as an update paper. On Monday, finish draft v6 from the v8 results.

**Architecture:**
- **Catalogue.** A new freezer turns reviewed human UniProt catalytic activities and Rhea 141 into an enzyme catalogue. Each record says which compartment it goes in, resolved through β2's GO resolver.
- **Placement.** The transport placement engine in `gapfill/rhea.py` is generalized to place single-compartment reactions as well. Transport output stays byte-identical.
- **Stage.** A new `add-human-database` stage runs it between `gate-beta2` and `add-rhea-transports`.
- **Rigs.** Two pipelines run there from separate checkouts: the comparison models (launched first, independent of the new code) and the v8 build with all downstream analyses.

**Tech Stack:** Python 3.12 (conda `thg_standalone`), COBRApy 0.31, optlang with Gurobi 12, pytest, bash pipelines on rigs-server, matplotlib for figures.

**Spec:** `docs/superpowers/specs/2026-12-11-paper-story-design.md` (paper story; "Human Database stage" section at the end).

## Global Constraints

- **Python and tests.**
  - Python: `PY=/home/reinism/miniconda3/envs/thg_standalone/bin/python`. Run scripts from the repo root with `PYTHONPATH=src`.
  - Tests: `conda run -n thg_standalone python -m pytest <path> -q`. Ignore `tests/docs`.
  - Lint: `~/miniconda3/bin/ruff check` and `ruff format`.
- **Evidence rule:** a reaction qualifies only if its UniProt catalytic activity carries `ECO:0000269` with a PubMed source. Other records are counted, never added.
- **Excluded from the Human Database:**
  - Rhea transports (`isTransport`);
  - non-approved or chemically unbalanced Rhea reactions;
  - participants that are not ChEBI (polymers, generic `RHEA-COMP` / `POLYMER:` / `GENERIC:` terms);
  - non-numeric stoichiometry;
  - generic chemicals (the `_specific` rule in `gapfill/rhea.py`).
- **Compartments:** use the β2 config's `compartment_go_terms` and `compartment_go_aliases` with `curation.go.resolve_go_compartment` and the GO 2026-06-19 `go-basic.obo` (same release and hash as the builds). A protein with no location that maps goes to `c`, flagged `"default-cytosol"`.
- **Direction:**
  - A reaction is one-way only where UniProt gives a physiological direction with experimental evidence.
  - Reversible additions get the two rules in `curation.directions.RULES` (`oxygenation`, `phosphate-hydrolysis`) before the energy gate.
  - On a one-way addition, a rule that disagrees is recorded and does not change it.
- **Presence rule:** a candidate whose stoichiometry equals an existing reaction's, up to a non-zero factor, is `present`. The existing reaction gets the bare Rhea number, and its bounds never change.
- **Naming:**
  - Enzyme reactions are `THG_RHEA_<number>_<compartment>`, with SBO `SBO:0000176` and subsystem `Human Database (Rhea)`.
  - Created pools carry `RHEA_POOL` (`thg_rhea_pool`), so PTR candidate generation leaves them out, as it does for Rhea transport pools.
- **Build naming:**
  - config `publication/ws1/v8-reference-rigs.json`;
  - pipeline `publication/ws1/v8_pipeline.sh`;
  - rigs state directory `~/v8`;
  - run `runs/v8-reference`;
  - results in `publication/manuscript/draft-v8-results/`;
  - draft `publication/manuscript/draft-v6.md`;
  - figures script `publication/scripts/plot_draft_v6.py`.
- **rigs-server** (`ssh rigs-server`, 64 cores):
  - check `uptime`;
  - no internet: copy inputs over and check SHA-256;
  - no rsync: use tar over ssh;
  - sync code by `git archive` of a commit into a checkout directory;
  - never sync into a checkout whose run is still running.
  - The comparison pipeline runs from `~/thg-comparison`, and v8 from `~/thg-standalone`.
- **Draft rules:**
  - Banned phrases: "caps flux", "bottlenecked", "permanently blocked", "earlier workflows conflated", "proves", "the clear prerequisite", "100% flux capability".
  - MEMOTE is "equal to" Human-GEM, never "higher than".
  - The bulk-lung limitation for the endothelial model reads: "no endothelial bulk cohort of comparable size with per-sample counts". Never write "endothelial data does not exist".
- **Approvals:**
  - Never push, deposit or make anything public without asking.
  - Steps marked **(user checkpoint)** wait for the user.
- **Commits:**
  - prefix `gapfill:`, `workflow:`, `analysis:` or `publication:`;
  - end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Transport placement changes after the refactor.** Generalizing `place_rhea_transports` must leave its report and model byte-identical on the release β2 export. Task 3 Step 6 checks it against `~/release`'s `rhea-placement.json`.
2. **A reaction already in the model, written backwards or with a scaled stoichiometry, is added again.** Expected: `present`, with the Rhea ID annotated. Task 3 has `test_enzyme_reverse_written_existing_is_present`.
3. **Generic or polymer chemistry slips in through an existing generic pool.** Expected: polymer participants never reach the catalogue, and a generic ChEBI with no specific pool is `generic_chemical`. Tasks 2 and 3 test both.
4. **A rule overturns an experimental UniProt direction.** Expected: the one-way bounds stay, and the conflict is listed in `direction_conflicts`. Task 3 has `test_rule_does_not_override_experimental_direction`.
5. **Default-cytosol flood or empty catalogue.** Expected: the funnel reports `default_cytosol` and the count of records per compartment, and the dry run (Task 5) stops for the user before launch.

---

## Friday — before the build

### Task 0: Commit pending work, copy back the release build, launch the comparison pipeline

**Files:**
- Commit: the 7 modified files from 2026-12-10, `docs/superpowers/specs/2026-12-11-paper-story-design.md`, the two plan files.
- Create: `publication/manuscript/release-results/README.md` (copy-back record, SHA-256 table)
- Create: `publication/scripts/measure_connectivity.py`, `tests/unit/test_measure_connectivity.py`
- Create: `publication/ws1/comparison_pipeline.sh`
- Create: `publication/comparison-models/README.md` (sources, download dates, SHA-256)

**Interfaces:**
- Produces: `measure_connectivity.py OUT_JSON label=path [label=path ...]` writes, per label:
  - `components` (count, with at least 2 nodes);
  - `largest_component_reactions`;
  - `largest_component_fraction`;
  - `compartment_links` (sorted compartment pairs joined by at least one reaction);
  - `isolated_subnetworks` (per compartment: components lying entirely in that compartment);
  - `dead_ends` (`thg_protocol.analysis.consistency.dead_end_metabolites`).
  The graph is bipartite metabolite–reaction, with boundary reactions and currency metabolites removed. Task 6 and Monday's Task 9 read it.

- [ ] **Step 1: Commit pending work**

```bash
git add publication/manuscript/draft-v5.md publication/manuscript/draft-v7-results publication/manuscript/evidence-audit.md publication/ws1/release_pipeline.sh docs/superpowers
git commit -m "publication: draft v5 caption and Methods fixes, update-paper design and plans"
```

- [ ] **Step 2: Copy back the release build**

Tar over ssh: `~/release` → `runs/release-rigs/`, and `runs/release-reference`, `runs/release-lung-preserved`, `runs/release-endothelial` → `runs/`. Compare the SHA-256 of `thg-reference.json` with the log value `ca39420beaae…`. Write `release-results/README.md` with the pipeline steps, the times from `pipeline.log`, and every rc (all 0).

- [ ] **Step 3: Download and pin Recon3D locally**

Put it in its own new directory `publication/comparison-models/source/`. Download `http://bigg.ucsd.edu/static/models/Recon3D.json`, record the SHA-256 and date in `publication/comparison-models/README.md`, and load it with COBRApy.
Expected: it loads with about 10,600 reactions. Then count the metabolites that carry `metanetx.chemical` annotations. Without them the energy assay cannot match carriers; record the count in the README.

- [ ] **Step 4: Write the failing connectivity test**

```python
def test_two_compartments_linked_by_transport_form_one_component(tmp_path): ...
    assert out["toy"]["components"] == 1
    assert out["toy"]["compartment_links"] == [["c", "m"]]
def test_currency_metabolites_do_not_connect_components(tmp_path): ...
    # two pathways sharing only ATP/ADP/H2O/H+ stay two components
    assert out["toy"]["components"] == 2
def test_isolated_compartment_subnetwork_is_reported(tmp_path): ...
    assert out["toy"]["isolated_subnetworks"] == {"r": 1}
```

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_measure_connectivity.py -q`
Expected: FAIL (module missing).

- [ ] **Step 5: Implement `main(out: str, models: list[str]) -> None` in `publication/scripts/measure_connectivity.py`**

The currency metabolites are MetaNetX `MNXM1`, `MNXM2`, `MNXM3`, `MNXM4`, `MNXM5`, `MNXM6`, `MNXM7`, `MNXM8`, `MNXM9`, `MNXM10`, `MNXM11`, `MNXM12`, `MNXM13`. That should be H⁺, H₂O, ATP, O₂, NADP⁺, NADPH, ADP, NAD⁺, Pᵢ, NADH, PPᵢ, CoA and CO₂.
- On the first run, check each name in `~/thg-inputs/chem_prop.tsv.gz` and fix any wrong ID before committing.
- A metabolite counts as currency if its `metanetx.chemical`, or its BiGG base ID for Recon3D (`h`, `h2o`, `atp`, `o2`, `nadp`, `nadph`, `adp`, `nad`, `pi`, `nadh`, `ppi`, `coa`, `co2`), is in that set.
- Use `networkx` connected components on the bipartite graph.

- [ ] **Step 6: Run the tests until they pass, then commit**

```bash
git add publication/scripts/measure_connectivity.py tests/unit/test_measure_connectivity.py publication/comparison-models/README.md
git commit -m "analysis: graph connectivity per compartment for comparison models"
```

- [ ] **Step 7: Write and launch `comparison_pipeline.sh` (rigs, `~/thg-comparison`)**

Use the step/log/rc pattern of `release_pipeline.sh` with state `~/comparison`. Copy every model into `~/thg-comparison/inputs/` and check its SHA-256 there; the pipeline reads only that folder. Models (`label=inputs/<file>`), from these local sources:
- `humangem211`: `runs/human211-patched/Human_211_patched.xml`
- `human1_2022`: `models/Human-GEM_2022-06-21.xml`
- `thg2023`: `models/THG-2023-02-25.xml`
- `legacy2025`: `models/THG-beta-batch_251106_canonical_compartments_with_glycocalyx_cytoskeleton.json`
- `legacy2025ptr`: `models/THG-beta-batch_251106_connected_minptr_canonical_compartments_with_glycocalyx_cytoskeleton.json`
- `recon3d`: `publication/comparison-models/source/Recon3D.json`
- `release`: `runs/release-reference/artifacts/export-reference/attempt-0001/thg-reference.json`

Steps:
1. `connectivity`: `measure_connectivity.py` over all models.
2. `energy`: `draft-v5-results/energy-all-compartments/assay.py ~/comparison/energy` over all models.
3. `hpa`: `publication/scripts/measure_hpa_agreement.py --model …` over the Ensembl-gene models only (`humangem211`, `human1_2022`, `thg2023`, `release`). Recon3D uses Entrez gene IDs, so it is left out and the README says so.
4. `pipeline.done`.

Sync with `git archive HEAD | ssh rigs-server 'mkdir -p ~/thg-comparison && tar -x -C ~/thg-comparison'`. Launch with `nohup`.
Expected: `~/comparison/pipeline.log` shows `START connectivity`.

### Task 1: Freeze the UniProt inputs for the enzyme catalogue

**Files:**
- Create: `publication/ws1/rhea-enzymes/uniprot-human-enzymes-2026-12-11.json.gz`
- Create: `publication/ws1/rhea-enzymes/uniprot-locations-sl-go-2026-12-11.tsv`
- Create: `publication/ws1/rhea-enzymes/README.md` (queries, dates, SHA-256)

- [ ] **Step 1: Download the enzyme entries**

Query `organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*`, fields `accession,gene_primary,cc_catalytic_activity,cc_subcellular_location,xref_ensembl,keyword`, format JSON, compressed, from `https://rest.uniprot.org/uniprotkb/stream`. Note the release from the `X-UniProt-Release` header.
Expected: 4,872 entries (count on 2026-12-11).

- [ ] **Step 2: Download the SL→GO table**

From `https://rest.uniprot.org/locations/stream?query=*&format=tsv&fields=id,gene_ontologies`, the table `UniProtClient._location_go_terms` reads.

- [ ] **Step 3: Record SHA-256 and the release in the README, commit**

```bash
git add publication/ws1/rhea-enzymes
git commit -m "gapfill: frozen UniProt human enzyme and location inputs for the Rhea enzyme catalogue"
```

### Task 2: Enzyme catalogue freezer

**Files:**
- Create: `src/thg_protocol/gapfill/rhea_enzyme_catalogue.py`
- Create: `publication/scripts/freeze_rhea_enzymes.py` (CLI)
- Create: `configs/rhea-enzymes-v1.json` (frozen output)
- Test: `tests/unit/test_rhea_enzyme_catalogue.py`

**Interfaces:**
- Consumes from `gapfill/rhea_catalogue.py`:
  - `_payload`;
  - `_experimental`;
  - `_ensembl_genes` (it reads Ensembl cross-references from the same UniProt JSON);
  - `_metanetx`.
- Consumes `curation.go.parse_obo(text) -> dict` and `curation.go.resolve_go_compartment(raw_location, go_id, graph, compartment_go_terms, compartments=None, compartment_go_aliases=None) -> dict`.
- Produces: `freeze_enzymes(archive: Path, proteins: Path, sl_to_go: Path, go_obo: Path, compartment_go_terms: Mapping[str, str], compartment_go_aliases: Mapping[str, str], ph_mapping: Path, metanetx: tuple[Path, Path], *, release: str = "141") -> dict[str, Any]`. It returns a catalogue with these fields:
  - `schema_version` 3 and `kind` `"enzyme"`;
  - `taxon` 9606, `rhea_release`;
  - input SHA-256s, `aliases`, `chemicals`;
  - `records`;
  - `funnel`.
- Each record carries:
  - `rhea` (`"RHEA:<n>"`), `uniprot`, `genes`, `symbol` (if any), `reference` (`"PMID:<min>"`);
  - `location`: the compartment letter, or `"default-cytosol"`;
  - `membrane`: the compartment letter, so per-record report code keeps working;
  - `equation`;
  - `direction`: `"forward"` or `"both"`;
  - `stoichiometry`: `"defined"` or `"undefined"`;
  - `terms`: `[[chebi, compartment, coefficient], …]`, oriented so that forward is the physiological direction.
- `funnel` keys:
  - `proteins`, `activities`, `experimental_activities`, `other_evidence_activities`;
  - `transport_skipped`, `non_chebi_participant`, `unbalanced_or_unapproved`;
  - `default_cytosol`, `records`, `records_per_compartment`, `undefined_stoichiometry`.

- [ ] **Step 1: Write the failing tests**

Build a tiny Rhea tarball and UniProt JSON in `tmp_path`, as `tests/unit/test_rhea_catalogue.py` already does.

```python
def test_experimental_enzyme_activity_becomes_record_in_resolved_compartment(...):
    assert rec["rhea"] == "RHEA:1000" and rec["location"] == "m"
    assert rec["terms"] == [["CHEBI:1", "m", -1], ["CHEBI:2", "m", 1]]
def test_non_experimental_activity_is_counted_not_recorded(...):
    assert cat["records"] == [] and cat["funnel"]["other_evidence_activities"] == 1
def test_transport_reaction_is_skipped(...):
    assert cat["funnel"]["transport_skipped"] == 1
def test_polymer_participant_is_skipped(...):        # EQUATION contains POLYMER:/GENERIC:
    assert cat["funnel"]["non_chebi_participant"] == 1
def test_unmapped_location_defaults_to_cytosol(...):
    assert rec["location"] == "default-cytosol" and rec["terms"][0][1] == "c"
def test_experimental_right_to_left_direction_orients_terms(...):
    assert rec["direction"] == "forward" and rec["terms"][0] == ["CHEBI:2", "m", -1]
def test_two_locations_give_two_records(...):
    assert sorted(r["location"] for r in cat["records"]) == ["m", "r"]
```

- [ ] **Step 2: Run them to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_enzyme_catalogue.py -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implement**

`_enzymatic(tar, release) -> set[str]`: approved, `isChemicallyBalanced` true, `isTransport` false, from `rhea.rdf.gz` (pattern of `_transports`).

`_enzyme_equations(tar, release, wanted) -> dict`: parse `rhea-reactions.txt.gz` like `_equations`, but terms take no `(in)`/`(out)`. An equation whose `EQUATION` has a non-`CHEBI:` participant is dropped and counted as `non_chebi_participant`. `n`-coefficients set `undefined`.

The location of a protein comes from:
1. every `SUBCELLULAR LOCATION` value's `id` (`SL-xxxx`);
2. GO IDs from the SL→GO table;
3. `resolve_go_compartment` for each GO ID;
4. the union of `target_compartment_id`s, or every target if the result lists several.

Physiological direction uses `_experimental` on `physiologicalReactions` evidences:
- one direction → `forward` after orienting;
- both or none → `both`.

The CLI arguments mirror `freeze_rhea_transports.py`, plus `--sl-go`, `--go-obo` and `--config` (to read `beta2.compartment_go_terms` and `compartment_go_aliases`).

- [ ] **Step 4: Run tests until they pass**

- [ ] **Step 5: Freeze the real catalogue**

```bash
PYTHONPATH=src $PY publication/scripts/freeze_rhea_enzymes.py ~/thg-inputs/141.tar.bz2 \
  publication/ws1/rhea-enzymes/uniprot-human-enzymes-2026-12-11.json.gz \
  --sl-go publication/ws1/rhea-enzymes/uniprot-locations-sl-go-2026-12-11.tsv \
  --go-obo publication/ws2/hpa/go/go-basic.obo --config publication/ws1/release-reference-rigs.json \
  --ph-mapping publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz \
  --chem-xref ~/thg-inputs/chem_xref.tsv.gz --chem-prop ~/thg-inputs/chem_prop.tsv.gz \
  > configs/rhea-enzymes-v1.json
```

Expected: `funnel.experimental_activities` is close to 4,736 Rhea reactions, counted per protein. Record the funnel in the README. If `records` is 0 or `default_cytosol` is over half of `records`, stop and report.

- [ ] **Step 6: Commit**

```bash
git add src/thg_protocol/gapfill/rhea_enzyme_catalogue.py publication/scripts/freeze_rhea_enzymes.py configs/rhea-enzymes-v1.json tests/unit/test_rhea_enzyme_catalogue.py publication/ws1/rhea-enzymes/README.md
git commit -m "gapfill: freeze experimentally supported human Rhea enzyme catalogue"
```

### Task 3: Place enzyme reactions with the shared Rhea placement engine

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea.py`
  - `place_rhea_transports` becomes a wrapper around a new `_place_rhea`.
  - Add `place_rhea_reactions`.
  - `per_record` reads `record.get("membrane")`.
- Modify: `src/thg_protocol/curation/directions.py` (public `rule_orientation`)
- Test: `tests/unit/test_gapfill_rhea_enzymes.py`, existing `tests/unit/test_gapfill_rhea_stage.py`

**Interfaces:**
- Produces: `place_rhea_reactions(model, catalogue, *, energy_compartments="all") -> dict`. It requires `catalogue["kind"] == "enzyme"`, so a transport catalogue raises `ValueError`. The report has the same keys as `place_rhea_transports`, plus:
  - `direction_rules`: reaction ID → rule;
  - `direction_conflicts`: reaction ID → rule;
  - `default_cytosol`: reaction IDs.
- Produces: `rule_orientation(reaction, rule: str) -> int | None` in `curation/directions.py`. It is today's `_rule_orientation` made public; keep the private name as an alias.
- `place_rhea_transports(model, catalogue, *, energy_compartments="all")` keeps its signature and output.

- [ ] **Step 1: Write the failing tests**

```python
def test_enzyme_reaction_added_in_its_compartment():
    assert "THG_RHEA_1000_m" in model.reactions
    r = model.reactions.THG_RHEA_1000_m
    assert r.annotation["rhea"] == ["1000"] and r.annotation["sbo"] == "SBO:0000176"
    assert r.subsystem == "Human Database (Rhea)"
def test_enzyme_reverse_written_existing_is_present():
    assert report["present"] == ["RHEA:1000"] and "THG_RHEA_1000_m" not in model.reactions
    assert model.reactions.EXIST.annotation["rhea"] == ["1000"]
    assert model.reactions.EXIST.bounds == before
def test_phosphate_rule_restricts_reversible_enzyme_addition():
    assert model.reactions.THG_RHEA_2000_c.bounds == (0, 1000)
    assert report["direction_rules"] == {"THG_RHEA_2000_c": "phosphate-hydrolysis"}
def test_rule_does_not_override_experimental_direction():
    assert model.reactions.THG_RHEA_3000_c.bounds == (0, 1000)   # UniProt forward kept
    assert report["direction_conflicts"] == {"THG_RHEA_3000_c": "oxygenation"}
def test_generic_chemical_without_pool_is_not_added():
    assert report["generic_chemical"] == ["RHEA:4000"]
def test_default_cytosol_reactions_are_listed():
    assert report["default_cytosol"] == ["THG_RHEA_5000_c"]
def test_transport_catalogue_rejected_by_enzyme_placement():
    with pytest.raises(ValueError): place_rhea_reactions(model, transport_catalogue)
```

- [ ] **Step 2: Run them to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_enzymes.py -q`
Expected: FAIL (`place_rhea_reactions` missing).

- [ ] **Step 3: Implement**

`_place_rhea(model, catalogue, *, kind, energy_compartments)` holds today's body. Where `kind == "enzyme"`:
- the reaction ID is `f"THG_RHEA_{n}_{group['outside']}"`;
- subsystem and SBO follow the Global Constraints;
- before the energy gate, every added reaction whose group direction is `both` goes through `rule_orientation` over `RULES`:
  - `1` → bounds `(0, 1000)`;
  - `-1` → negate the stoichiometry, then `(0, 1000)`;
  - the first rule that fires wins, and is recorded.
- One-way additions where a rule returns `-1` go to `direction_conflicts`, and their bounds stay.

For `kind == "transport"`, nothing else changes.

- [ ] **Step 4: Run the new and the existing Rhea tests**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_enzymes.py tests/unit/test_gapfill_rhea_stage.py tests/unit/test_rhea_catalogue.py tests/unit/test_closures.py -q`
Expected: all pass.

- [ ] **Step 5: Run the full suite**

Run: `conda run -n thg_standalone python -m pytest tests --ignore=tests/docs -q`
Expected: all pass.

- [ ] **Step 6: Regression on the release transport placement**

Load `runs/release-reference/artifacts/export-beta2/attempt-0001/` (its model). Apply `add_chebi_crossrefs` with `configs/rhea-chebi-additions-v1.json`, then call `place_rhea_transports` with `configs/rhea-transports-v4.json`. Compare `json.dumps(report, sort_keys=True)` against `runs/release-reference/artifacts/add-rhea-transports/attempt-0001/rhea-placement.json`. Ignore the keys the stage adds (`source`, `catalogue`, `chebi_additions`) and the energy-gate timing fields.
Expected: identical. Any other difference: stop and fix.

- [ ] **Step 7: Commit**

```bash
git add src/thg_protocol/gapfill/rhea.py src/thg_protocol/curation/directions.py tests/unit/test_gapfill_rhea_enzymes.py
git commit -m "gapfill: place experimentally supported Rhea enzyme reactions with the shared Rhea engine"
```

### Task 4: `add-human-database` stage and wiring

**Files:**
- Create: `src/thg_protocol/workflow/human_database_rhea.py` (`HumanDatabaseRheaStage`)
- Modify: `src/thg_protocol/workflow/reference.py` (insert the stage before `RheaTransportStage()`)
- Modify: `src/thg_protocol/workflow/rhea_transports.py`
  - dependency `"add-human-database"`;
  - source order `add-human-database` → `integrate-human-database` → `export-beta2`;
  - skip `add_chebi_crossrefs` when the source is `add-human-database`, recording `report["chebi_additions"] = {"applied_in": "add-human-database"}`;
  - `implementation_version = 2`.
- Modify: `src/thg_protocol/workflow/gapfill.py`
  - `_SOURCE_STAGES = ("add-rhea-transports", "add-human-database", "integrate-human-database", "export-beta2")`;
  - add `"add-human-database"` to `load-gapfill-source` dependencies;
  - exclude `rhea_enzyme_catalogue` from the gapfill fingerprint keys at line 333, as `rhea_catalogue` is.
- Modify: `src/thg_protocol/workflow/config.py:197` (allow `gapfill.rhea_enzyme_catalogue`)
- Modify: `src/thg_protocol/workflow/reference_reporting.py:233` (row `("human-database", "add-human-database", None)`)
- Test: `tests/unit/test_human_database_rhea_stage.py`

**Interfaces:**
- Stage `id = "add-human-database"`, `dependencies = ("gate-beta2",)`, `kind = "mutation"`.
  - It is enabled when `gapfill.rhea_enzyme_catalogue` is set.
  - Outputs: `("model", "human-database.json")`, `("report", "human-database-placement.json")`.
  - Summary: `report["counts"]`.
  - It applies `gapfill.rhea_chebi_additions` first, then `place_rhea_reactions(model, catalogue, energy_compartments=gapfill.energy_assay_compartments or "all")`.

- [ ] **Step 1: Write the failing tests**

```python
def test_stage_disabled_without_catalogue(): assert not stage.enabled(config_without)
def test_rhea_transports_take_human_database_model_when_completed(...):
    assert report["source"]["stage"] == "add-human-database"
    assert report["chebi_additions"] == {"applied_in": "add-human-database"}
def test_gapfill_source_prefers_rhea_then_human_database(...):
    assert _gapfill_source_stage(manifest_hd_only) == "add-human-database"
def test_config_accepts_rhea_enzyme_catalogue(): load_workflow_config(path)  # no ConfigError
```

- [ ] **Step 2: Run them to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_human_database_rhea_stage.py -q`
Expected: FAIL (import error).

- [ ] **Step 3: Implement**

Copy the structure of `RheaTransportStage`. Fingerprint: catalogue SHA-256, ChEBI additions SHA-256, `energy_assay_compartments`, solver, dependency hashes.

- [ ] **Step 4: Run the Rhea, workflow and full suites**

Run: `conda run -n thg_standalone python -m pytest tests --ignore=tests/docs -q`, then `ruff check src tests` and `ruff format --check src tests`.
Expected: all pass, clean.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/workflow tests/unit/test_human_database_rhea_stage.py
git commit -m "workflow: add-human-database stage before Rhea transports"
```

### Task 5: Dry run, v8 config and the user checkpoint

**Files:**
- Create: `publication/manuscript/draft-v8-results/human-database/dry_run.py`, `.../human-database/dry-run.json`, `.../human-database/README.md`
- Create: `publication/ws1/v8-reference-rigs.json` (release config with `run.name` `v8-reference`, `run.output_dir` `/home/rmui0001/thg-standalone/runs/v8-reference`, `gapfill.rhea_enzyme_catalogue` `/home/rmui0001/thg-standalone/configs/rhea-enzymes-v1.json`)

- [ ] **Step 1: Write `dry_run.py RUN_DIR OUT_JSON`**

It takes the release `export-beta2` model and applies the ChEBI additions. It runs `place_rhea_reactions` (with the energy gate), then `place_rhea_transports` on the result. It writes:
- both reports' `counts`;
- the enzyme funnel;
- `records_per_compartment`;
- the transport counts against the release (272 / 254 / 63);
- the wall time of each placement.

- [ ] **Step 2: Run it on rigs**

Use `~/thg-dryrun` (a `git archive` of HEAD), because the energy gate over thousands of additions may be slow.
Expected: it finishes. If the enzyme placement takes over 2 h, stop and report.

- [ ] **Step 3: Validate the v8 config locally**

Use `thg_protocol.workflow.config.load_workflow_config`.
Expected: no `ConfigError`.

- [ ] **Step 4: (user checkpoint) Show the dry-run numbers**

Show the user:
- enzyme reactions added, present and annotated;
- created pools and new genes;
- default-cytosol records;
- energy-gate rejections;
- the changes in transport outcomes.

Launch Task 6 only after the user says go.

- [ ] **Step 5: Commit**

```bash
git add publication/manuscript/draft-v8-results/human-database publication/ws1/v8-reference-rigs.json
git commit -m "publication: Human Database dry run on the release β2 export and v8 config"
```

### Task 6: v8 pipeline on rigs (launch Friday evening)

**Files:**
- Create: `publication/ws1/v8_pipeline.sh` (copy of `release_pipeline.sh`)
- Create: `publication/manuscript/v8-results/lung-config.json`, `.../endothelial-config.json` (release configs with `input_model` → `runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json`, `output_dir` → `runs/v8-lung-preserved` / `runs/v8-endothelial`)
- Create: `publication/manuscript/draft-v8-results/human_database_flux.py` (pattern of `draft-v7-results/rhea_summary.py`)

**Interfaces:**
- Consumes: `measure_connectivity.py` (Task 0), `release_gates.py`, `compare_builds.py`, `v7_analyses.sh` (env `V7_ANALYSES`, `ANALYSES_RUN`).
- `human_database_flux.py RUN_DIR OUT_JSON` produces flux status for every `THG_RHEA_*` reaction with SBO `SBO:0000176`, using `consistency.blocked_reactions` (cutoff 1e-4). The classes are:
  - flux-capable and reaching the native network;
  - flux-capable on created pools only;
  - blocked, touching a created pool;
  - blocked on native pools only.
  It also gives counts per compartment and per subsystem neighbourhood.

- [ ] **Step 1: Write the pipeline**

`STATE=$HOME/v8`, `RUN=runs/v8-reference`, `CONFIGS=publication/manuscript/v8-results`. The steps are the release steps, in order:
1. reference, gates, tasks-gurobi, tasks-glpk, quality;
2. lung with archive and activity;
3. endothelial with archive;
4. energy-all, quality-cell, memote, analyses.

Then add:
5. `hd-flux` (`human_database_flux.py`);
6. `connectivity` (`measure_connectivity.py ~/v8/connectivity.json v8=$REF release=<release ref>`);
7. `hpa` (`measure_hpa_agreement.py --model v8=$REF`);
8. `compare-release` (`compare_builds.py <release ref> $REF ~/v8/compare-release.json`, informational: expected exit 1, because reactions were added).

A failed build or failed gates stop the pipeline. Any other failure is recorded, and the next step runs.

- [ ] **Step 2: Sync and launch**

1. Check `uptime`.
2. Confirm no run is active in `~/thg-standalone`.
3. Sync `git archive HEAD` into `~/thg-standalone`.
4. Copy `configs/rhea-enzymes-v1.json` and check its SHA-256.
5. Run `mkdir -p ~/v8 && nohup bash publication/ws1/v8_pipeline.sh > ~/v8/pipeline.out 2>&1 < /dev/null &`.

Expected: `~/v8/pipeline.log` shows `START reference`. Record the start time and commit in `publication/remaining-work.md`.

- [ ] **Step 3: Commit**

```bash
git add publication/ws1/v8_pipeline.sh publication/manuscript/v8-results publication/manuscript/draft-v8-results/human_database_flux.py publication/remaining-work.md
git commit -m "publication: v8 pipeline with the Human Database stage, launched on rigs"
```

### Task 7: Draft v6 text that needs no v8 numbers (Friday evening, while v8 runs)

**Files:**
- Create: `publication/manuscript/draft-v6.md` (from `draft-v5.md`)

Every number that v8 will change becomes `⟦v8:<key>⟧`, where `<key>` names its source file and field, for example `⟦v8:quality.blocked⟧`. Comparison-model numbers become `⟦cmp:<key>⟧`. Monday's Task 10 fills them.

- [ ] **Step 0: Literature check (spec L1)**

Search for three things and write the results, with DOIs, to `publication/manuscript/draft-v8-results/literature/README.md`:
- per-sample context-specific models and their consensus rules (frequency threshold, union);
- GEMs with a glycocalyx compartment (iEC2812 is the closest found so far);
- recent work on energy-generating cycles outside the cytosol.

R6 calls the union consensus new only if nothing is found, and never calls per-sample reduction itself new.

- [ ] **Step 1: Header and title block**

Header note: built on v8, with the SHA-256 left as a placeholder. Under `# [Title TBD]`, list the three candidate titles from the spec for the user to choose from.

- [ ] **Step 2: Introduction**

Rewrite in the four-part structure in the spec:
1. THG 2023, citing ref 5;
2. why update, with the audit of the published model written as "what the update had to fix", and the connectivity of the 2025 builds as `⟦cmp:…⟧`;
3. related work, kept;
4. this paper: the three questions, the comparison models, the Human Database in scope.

No sentence may present the workflow as new.

- [ ] **Step 3: Results**

Reorder into the spec's sections:
- R1: workflow only, Fig 1, Table 1;
- R2: GO search;
- **R2b: more human reactions, the Human Database (new)**;
- R3: directions and energy, with the comparison models;
- R4a/b/c: Rhea transports, gap filling against the 2025 builds, and placement against capability;
- R5: nothing lost;
- R6: per-sample tissue models and the glycocalyx module, with the thesis cited as `[REF thesis]`.

The 2023 context goes in only where it explains a change.

- [ ] **Step 4: Discussion and Methods**

- Discussion:
  - what the update means for THG-2023 users;
  - lessons for anyone expanding compartments;
  - Limitations: the bulk-lung wording from the Global Constraints, no complexes in Human Database GPRs, created pools.
- Methods additions:
  - the Human Database stage (evidence rule, exclusions, compartments, directions, presence);
  - the β2 rule from `b1d3b2b`;
  - connectivity;
  - the comparison models with SHA-256.

- [ ] **Step 5: Banned-phrase check and commit**

Run: `grep -nE 'caps flux|bottleneck|permanently blocked|conflated|\bproves\b|clear prerequisite|100% flux|we present a deterministic' publication/manuscript/draft-v6.md`
Expected: no hits.

```bash
git add publication/manuscript/draft-v6.md
git commit -m "publication: draft v6 restructured as an update paper (numbers pending v8)"
```

---

## Monday — finish the draft

### Task 8: Copy back v8 and the comparison results, check them

**Files:**
- Create: `publication/manuscript/draft-v8-results/README.md` (steps, times, rc, SHA-256), `publication/manuscript/comparison-results/README.md`

- [ ] **Step 1: Copy back**

Tar over ssh: `~/v8` → `runs/v8-rigs`, plus `runs/v8-reference`, `runs/v8-lung-preserved` and `runs/v8-endothelial`. Also `~/comparison` → `runs/comparison-rigs`. Check every SHA-256 against rigs.

- [ ] **Step 2: Check the build against expectations**

Expected:
- gates passed;
- 0/90 energy cycles;
- VerifyModel 21/21 and Essential 57/57;
- biomass recorded (state the value; do not assume 107.09);
- transport counts as in the dry run;
- `compare-release.json` lists only `THG_RHEA_*` enzyme additions, Rhea annotations on existing reactions, created metabolites, new genes, and any PTR selection change.

Anything else goes to the user before writing.

- [ ] **Step 3: Write both READMEs and commit**

```bash
git add publication/manuscript/draft-v8-results publication/manuscript/comparison-results
git commit -m "publication: v8 build and comparison-model results"
```

### Task 9: Gap-filling evidence and the comparison tables

**Files:**
- Create: `publication/manuscript/draft-v8-results/gapfill/README.md`, `.../gapfill/summary.json`

- [ ] **Step 1: Summarize the v8 gap-filling report**

Take from `generate-gapfill-plan` and `select-gapfill-connectors`:
- targets, coverable targets and `sink_only` targets;
- connectors proposed and kept;
- PTRs selected, active after the recheck without sinks, and rejected by the energy gate.

`sink_only` is the credit the 2025 scripts counted and the update does not.

- [ ] **Step 2: Comparison tables**

From `runs/comparison-rigs` and `~/v8/connectivity.json`, write one table per analysis:
- connectivity: components, largest-component fraction, compartment links, isolated subnetworks, dead ends;
- energy cycles per compartment;
- HPA agreement.

The rows are Human-GEM 2.1.1, Human1 2022, THG-2023, the 2025 legacy builds before and after PTRs, Recon3D, release and v8.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/draft-v8-results/gapfill
git commit -m "publication: v8 gap-filling summary and comparison-model tables"
```

### Task 10: Fill the numbers, Table 1 and the evidence audit

**Files:**
- Modify: `publication/manuscript/draft-v6.md`
- Create: `publication/manuscript/table1-v6.csv` (rows: THG-2023, Human1 2022, patched Human-GEM 2.1.1, Recon3D where checks apply, uncurated ablation, THG reference v8, lung v8, endothelial v8)
- Modify: `publication/manuscript/evidence-audit.md` (new section "Draft v6 (v8 reference)")

- [ ] **Step 1: Replace every `⟦v8:…⟧` and `⟦cmp:…⟧` with the value from its source file, and add one audit row per number**

- [ ] **Step 2: Check that no placeholders or stale numbers remain**

Run: `grep -nE '⟦|17,454|4,379|1,090|4,518|17,211|17,518|0\.6443' publication/manuscript/draft-v6.md`
Expected: hits only in sentences that name v7 or the release as a comparison.

- [ ] **Step 3: Commit**

```bash
git add publication/manuscript/draft-v6.md publication/manuscript/table1-v6.csv publication/manuscript/evidence-audit.md
git commit -m "publication: draft v6 numbers, Table 1 and claim audit from v8"
```

### Task 11: Figures 1–7

**Files:**
- Create: `publication/scripts/plot_draft_v6.py` (copy of `plot_draft_v5.py`; keep palette and helpers)
- Output: `publication/figures/draft-v6-fig{1..7}-*.svg|pdf`

- [ ] **Step 1: Switch the data sources and add the new panels**

| Fig | Content |
|---|---|
| 1 | Workflow only, with the `add-human-database` stage and the per-sample tissue branch |
| 2 | GO search (CES1), copies and flux per compartment, HPA agreement |
| 3 | Energy cycles across all compartments for v8 and the comparison models, the two rules, biomass |
| 4 | Rhea transports (v5 Fig 4 panels, v8 numbers) |
| 5 | Human Database: catalogue funnel, added per compartment, flux classes |
| 6 | Gap filling (connectivity of the 2025 builds and v8, sink-only credit, ceiling) |
| 7 | Per-sample lung reduction and the endothelial module |

The spec's six figures plus Fig 5 for the Human Database. Follow the dataviz skill.

- [ ] **Step 2: Render and check**

Run: `$PY publication/scripts/plot_draft_v6.py`
Expected: no exception; every caption number matches the audit; no text below 8 pt.

- [ ] **Step 3: Commit**

```bash
git add publication/scripts/plot_draft_v6.py publication/figures/draft-v6-*
git commit -m "publication: draft v6 figures on v8"
```

### Task 12: Front matter and final checks (user checkpoint)

**Files:**
- Modify: `publication/manuscript/draft-v6.md`, `publication/remaining-work.md`

- [ ] **Step 1: (user checkpoint) Title and thesis**

The user picks a title and gives the thesis reference (author, title, year). Replace `[REF thesis]` and renumber the references by first citation.

- [ ] **Step 2: Abstract and Author Summary**

Abstract at most 300 words, in the spec's seven-part order. Author Summary 150–200 words. One energy cycle is in Human-GEM; five appear only without the rules.

- [ ] **Step 3: Word counts and banned phrases**

Run: the `awk` word counts between headings, and the grep from Task 7 Step 5.
Expected: at most 300 and 150–200; no hits.

- [ ] **Step 4: Update the checklist and commit**

Update `remaining-work.md` with done items and open items:
- supplement S1–Sn;
- cover letter;
- release decisions;
- the full legacy gap-filling rerun on the same input (spec N2), which this plan reduces to the `sink_only` summary in Task 9.

```bash
git add publication/manuscript/draft-v6.md publication/remaining-work.md
git commit -m "publication: draft v6 front matter and checklist"
```
