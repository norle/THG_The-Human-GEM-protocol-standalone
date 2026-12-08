# Rhea Transport Expansion (Reference v7) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Place far more experimentally supported human Rhea transports in the THG reference (v7) by widening the catalogue rules, matching chemicals through MetaNetX, and creating the pools documented transports need, leaving those pools blocked.

**Architecture:** A schema 3 catalogue (`freeze(..., schema=3)`) changes which records are kept and how they are oriented, and carries a frozen MetaNetX `chemicals` table. `place_rhea_transports` uses that table, only for schema 3, to match pools by MetaNetX identity and to create missing pools tagged `thg_rhea_pool`. PTR candidate generation skips tagged pools. Schema 1/2 behaviour is untouched so v5/v6 replay stays byte-identical.

**Tech Stack:** Python 3, COBRApy, pytest; conda env `thg_standalone`; Gurobi on rigs for builds.

**Spec:** `docs/superpowers/specs/2026-12-08-rhea-transport-expansion-design.md`

## Global Constraints

- Run Python and tests with `conda run -n thg_standalone python -m pytest ...`; ruff only in base: `ruff check src tests`.
- Evidence: activities need `ECO:0000269` with source PubMed (unchanged); inferred codes `ECO:0000250`/`ECO:0000305` never set a direction or admit an activity.
- Direction (schema 3): one-way only from a physiological reaction with `ECO:0000269` PubMed evidence; otherwise `both`. No `EFFLUX` exceptions in schema 3.
- Pinned inputs: Rhea 141 archive SHA-256 `c2ebc7364ef8090a32e2885525afe80aa7d7760bbcd67b89d81f34579382a737`; UniProt, Ensembl and pH 7.3 mapping files already in `publication/ws1/rhea/`; MetaNetX 4.4 `chem_xref.tsv` and `chem_prop.tsv` (SHA-256 recorded in the catalogue).
- `configs/rhea-transports-v2.json` must still be reproduced byte-for-byte by `freeze(..., schema=2)`.
- Created pools carry annotation `thg_rhea_pool` (list of Rhea IDs); compartment copies also carry `thg_source_metabolite`.
- No change to gap filling except skipping `thg_rhea_pool` metabolites in PTR candidate generation.
- Work on branch `rhea-v7` from `publication/thg-update`. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push.

## Review Focus

- Two records needing the same missing pool (e.g. lysosomal Na⁺ for two transporters): one pool created, both reactions use it, no ID collision. Test in Task 5.
- The energy gate rejects a transport that created pools: the pools it alone needed are removed again, not left as orphans. Test in Task 5.
- ChEBI and MetaNetX together match two different pools in one compartment: `ambiguous`, never a guess. Test in Task 4.
- A chemical present in two compartments with different formula or charge needs a copy: `ambiguous`, no copy. Test in Task 5.
- A schema 2 catalogue (v5/v6 replay) places exactly as before: no MetaNetX matching, no pool creation. Test in Task 4; byte check of v2 in Task 3.

---

### Task 1: Schema 3 catalogue rules (directions, membranes, stoichiometry, funnel)

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea_catalogue.py`
- Test: `tests/unit/test_rhea_catalogue.py`

**Interfaces:**
- Produces: `freeze(archive, proteins, ensembl=None, ph_mapping=None, *, release="141", schema=2, metanetx=None) -> dict`. With `schema=3`: `schema_version` 3; each record gains `"stoichiometry": "defined" | "undefined"`; top-level `"funnel"` dict. `MEMBRANES_V3: dict[str, tuple[str, str]]` = `MEMBRANES` plus the six subtypes below. `metanetx` is used in Task 2.

- [ ] **Step 1: Write the failing tests**

Extend the fixture: `_activity(rid, directions, *, evidences=EXPERIMENTAL, physiological_evidences=EXPERIMENTAL)`, a reaction `"70016"` with DEFINITION `"L-histidine(out) + n H(+)(out) = L-histidine(in) + n H(+)(in)"`, EQUATION `"CHEBI:57595 + CHEBI:15378 = CHEBI:57595 + CHEBI:15378"`, and proteins:
`P00006` 70004 `["left-to-right"]` with physiological evidence `ECO:0000305` at "Apical cell membrane";
`P00007` 70004 `[]` at "Basolateral cell membrane";
`P00008` 70016 `["left-to-right"]` at "Lysosome membrane";
`P00009` 70000 `["left-to-right"]` at "Endosome membrane".
Add a `frozen3` fixture calling `freeze(..., schema=3)`.

```python
def test_schema_3_header(frozen3):
    assert frozen3["schema_version"] == 3

def test_schema_3_keeps_activity_without_direction_as_reversible(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00003")
    assert record["direction"] == "both"

def test_schema_3_inferred_direction_is_reversible(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00006")
    assert record["direction"] == "both"
    assert record["membrane"] == "Apical cell membrane"
    assert {t[1] for t in record["terms"]} == {"c", "e"}

def test_schema_3_experimental_direction_kept(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00002")
    assert record["direction"] == "in-to-out"

def test_schema_3_basolateral_maps_to_cell_membrane_pools(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00007")
    assert {t[1] for t in record["terms"]} == {"c", "e"}

def test_schema_3_no_efflux_exception(frozen3):
    (record,) = _records(frozen3, "RHEA:66172", "O60931")
    assert record["direction"] == "out-to-in"  # experimental in fixture
    # with physiological_evidences=ECO:0000305 the same protein would be "both"

def test_schema_3_n_protons_flagged_undefined(frozen3):
    (record,) = _records(frozen3, "RHEA:70016", "P00008")
    assert record["stoichiometry"] == "undefined"

def test_schema_3_endosome_skipped_and_counted(frozen3):
    assert _records(frozen3, "RHEA:70000", "P00009") == []
    assert frozen3["funnel"]["skipped_locations"]["Endosome membrane"] == 1

def test_schema_2_unchanged(frozen):
    assert frozen["schema_version"] == 2
    assert _records(frozen, "RHEA:70004", "P00003") == []
    assert "stoichiometry" not in frozen["records"][0]
```

Make `test_schema_3_no_efflux_exception` concrete with a second protein `P00010` for 66172 at "Lysosome membrane" with `physiological_evidences=[{"evidenceCode": "ECO:0000305"}]` and assert its record is `"both"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_catalogue.py -v`
Expected: new schema 3 tests FAIL (`unexpected keyword argument 'schema'`); existing tests PASS.

- [ ] **Step 3: Implement**

In `rhea_catalogue.py`: `MEMBRANES_V3` adds `"Apical cell membrane"`, `"Basolateral cell membrane"`, `"Basal cell membrane"` → `("c", "e")`; `"Golgi apparatus, Golgi stack membrane"`, `"Golgi apparatus, trans-Golgi network membrane"` → `("c", "g")`; `"Sarcoplasmic reticulum membrane"` → `("c", "r")`. For schema 3, `_activities` yields only physiological directions whose `evidences` pass `_experimental`; empty → `"both"`; skip `EFFLUX`. `_equations` gains a flag that, for schema 3, marks a term name starting with a non-digit coefficient token (`n `, `2n `, …) as undefined instead of coefficient 1; schema 2 keeps today's parse exactly. `funnel` keys: `experimental_activities`, `with_mapped_location`, `records`, `undefined_stoichiometry`, `skipped_locations` (UniProt location name → count of experimental activities whose experimental locations include no mapped membrane).

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_catalogue.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/gapfill/rhea_catalogue.py tests/unit/test_rhea_catalogue.py
git commit -m "gapfill: schema 3 Rhea catalogue rules (experimental directions, membrane subtypes, undefined stoichiometry)"
```

### Task 2: MetaNetX chemicals table in the schema 3 catalogue

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea_catalogue.py`
- Test: `tests/unit/test_rhea_catalogue.py`

**Interfaces:**
- Consumes: `freeze(..., schema=3, metanetx=(chem_xref_path, chem_prop_path))` from Task 1.
- Produces: catalogue keys `"metanetx_release": "4.4"`, `"chem_xref_sha256"`, `"chem_prop_sha256"`, and `"chemicals": {chebi: {"mnx": str | None, "name": str | None, "formula": str | None, "charge": int | None}}` for every ChEBI ID in any record's terms. Both files may be gzipped (`_payload` handles it).

- [ ] **Step 1: Write the failing tests**

Fixture files: `chem_xref.tsv` with comment lines starting `#` and rows `chebi:15378\tMNXM1\thydron`, `chebi:35491\tMNXM1234\tL-cystine`; `chem_prop.tsv` rows `MNXM1\tH(+)\tchebi:15378\tH\t1\t...` and `MNXM1234\tL-cystine\tchebi:35491\tC6H12N2O4S2\t0\t...`.

```python
def test_chemicals_table_from_metanetx(frozen3):
    assert frozen3["chemicals"]["CHEBI:15378"] == {
        "mnx": "MNXM1", "name": "H(+)", "formula": "H", "charge": 1}
    assert frozen3["chemicals"]["CHEBI:35491"]["mnx"] == "MNXM1234"

def test_chemical_without_metanetx_entry_has_nulls(frozen3):
    assert frozen3["chemicals"]["CHEBI:17775"] == {
        "mnx": None, "name": None, "formula": None, "charge": None}

def test_metanetx_checksums_recorded(frozen3):
    assert frozen3["metanetx_release"] == "4.4"
    assert len(frozen3["chem_xref_sha256"]) == 64
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_catalogue.py -k metanetx -v`
Expected: FAIL (`KeyError: 'chemicals'`).

- [ ] **Step 3: Implement `_metanetx(chem_xref, chem_prop, wanted: set[str]) -> dict[str, dict]`**

Stream both files, keep only `wanted` ChEBI IDs (case-insensitive `chebi:` prefix), skip `#` lines; `charge` as `int` or `None` when empty. A ChEBI ID mapping to several MNX IDs takes the lexicographically smallest (deterministic) and is listed in `funnel["metanetx_multiple"]`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_rhea_catalogue.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/gapfill/rhea_catalogue.py tests/unit/test_rhea_catalogue.py
git commit -m "gapfill: freeze MetaNetX identities, formulas and charges into the schema 3 catalogue"
```

### Task 3: Fetch pinned inputs and freeze `configs/rhea-transports-v3.json`

**Files:**
- Modify: `publication/scripts/freeze_rhea_transports.py`
- Create: `configs/rhea-transports-v3.json`
- Modify: `publication/ws1/rhea/README.md` (schema 3 section: inputs, SHA-256s, funnel numbers, reproduction command)

**Interfaces:**
- Consumes: `freeze(..., schema=3, metanetx=...)`.
- Produces: `configs/rhea-transports-v3.json`, used by Tasks 7–8.

- [ ] **Step 1: Fetch inputs into `~/thg-inputs/` (not committed)**

```bash
mkdir -p ~/thg-inputs && cd ~/thg-inputs
curl -fLO https://ftp.expasy.org/databases/rhea/old_releases/141.tar.bz2
echo "c2ebc7364ef8090a32e2885525afe80aa7d7760bbcd67b89d81f34579382a737  141.tar.bz2" | sha256sum -c
curl -fLO https://www.metanetx.org/ftp/4.4/chem_xref.tsv
curl -fLO https://www.metanetx.org/ftp/4.4/chem_prop.tsv
gzip -9 chem_xref.tsv chem_prop.tsv && sha256sum chem_*.tsv.gz
```
Expected: `141.tar.bz2: OK`; two SHA-256 lines (copy them into the README).

- [ ] **Step 2: Add `--schema {2,3}` (default 2), `--chem-xref`, `--chem-prop` to the freeze script**

Positional arguments unchanged so the v2 command still works.

- [ ] **Step 3: Verify v2 still reproduces byte-for-byte**

```bash
conda run -n thg_standalone python publication/scripts/freeze_rhea_transports.py ~/thg-inputs/141.tar.bz2 publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz /tmp/claude-1000/v2.json
cmp /tmp/claude-1000/v2.json configs/rhea-transports-v2.json && echo SAME
```
Expected: `SAME`.

- [ ] **Step 4: Freeze v3 twice and compare**

Same command with `--schema 3 --chem-xref ~/thg-inputs/chem_xref.tsv.gz --chem-prop ~/thg-inputs/chem_prop.tsv.gz`, output `configs/rhea-transports-v3.json`, then again to a scratch file; `cmp` → identical. Print `funnel`, record count, and the number of records per direction (`both`, one-way); put them in the README.

- [ ] **Step 5: Commit**

```bash
git add publication/scripts/freeze_rhea_transports.py configs/rhea-transports-v3.json publication/ws1/rhea/README.md
git commit -m "gapfill: freeze schema 3 human Rhea transport catalogue"
```

### Task 4: Placement accepts schema 3, matches by MetaNetX, reports undefined stoichiometry

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea.py` (`_pools`, `place_rhea_transports`)
- Test: `tests/unit/test_gapfill_rhea_stage.py`

**Interfaces:**
- Consumes: catalogue schema 3 keys `chemicals`, record `stoichiometry`.
- Produces: `place_rhea_transports(model, catalogue, *, energy_compartments="all") -> dict` (signature unchanged) accepting schema 2 or 3. Report gains lists `undefined_stoichiometry` and per-record outcome `"undefined-stoichiometry"`; `counts` gains that key. Constant `RHEA_POOL = "thg_rhea_pool"` in `rhea.py` (used by Tasks 5–6).

- [ ] **Step 1: Write the failing tests**

Add `catalogue3(*records, chemicals=None)` helper (schema 3, `chemicals` default `{}`), and give toy pools a `metanetx.chemical` annotation option.

```python
def test_metanetx_matches_pool_with_other_chebi():
    model = toy()
    for m in model.metabolites:
        if m.annotation["chebi"] == "CHEBI:15378":
            m.annotation = {"chebi": "CHEBI:24636", "metanetx.chemical": "MNXM1"}
    cat = catalogue3(record(), chemicals={"CHEBI:15378": {"mnx": "MNXM1", "name": "H(+)", "formula": "H", "charge": 1}})
    report = place_rhea_transports(model, cat, energy_compartments=None)
    assert report["added"] == ["THG_RHEA_66172_lc"]

def test_schema_2_ignores_metanetx():
    model = toy()
    for m in model.metabolites:
        if m.annotation["chebi"] == "CHEBI:15378":
            m.annotation = {"chebi": "CHEBI:24636", "metanetx.chemical": "MNXM1"}
    report = place_rhea_transports(model, catalogue(record()), energy_compartments=None)
    assert report["missing_pool"] == ["RHEA:66172"]

def test_chebi_and_metanetx_hitting_two_pools_is_ambiguous():
    extra = pool("CHEBI:15378", "l", suffix="b")
    extra.annotation = {"chebi": "CHEBI:24636", "metanetx.chemical": "MNXM1"}
    model = toy(extra)
    cat = catalogue3(record(), chemicals={"CHEBI:15378": {"mnx": "MNXM1", "name": "H(+)", "formula": "H", "charge": 1}})
    report = place_rhea_transports(model, cat, energy_compartments=None)
    assert report["ambiguous"] == ["RHEA:66172"]

def test_undefined_stoichiometry_not_placed():
    model = toy()
    report = place_rhea_transports(model, catalogue3(record(stoichiometry="undefined")), energy_compartments=None)
    assert report["added"] == []
    assert report["undefined_stoichiometry"] == ["RHEA:66172"]
    assert report["per_record"][0]["outcome"] == "undefined-stoichiometry"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_stage.py -v`
Expected: the four new tests FAIL (schema 3 rejected); existing tests PASS.

- [ ] **Step 3: Implement**

`_pools(model, aliases, chemicals=None)`: when `chemicals` is given, also index each metabolite under every catalogue ChEBI whose `mnx` equals the metabolite's `metanetx.chemical` (string or list). Match sets are unions, so a second distinct pool makes the term ambiguous. Pass `chemicals` only for schema 3. Check `stoichiometry == "undefined"` (any record in the group) before pool matching.

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_stage.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/gapfill/rhea.py tests/unit/test_gapfill_rhea_stage.py
git commit -m "gapfill: match Rhea chemicals by MetaNetX for schema 3 catalogues"
```

### Task 5: Create missing pools for schema 3 placements

**Files:**
- Modify: `src/thg_protocol/gapfill/rhea.py`
- Test: `tests/unit/test_gapfill_rhea_stage.py`

**Interfaces:**
- Consumes: Task 4's `_pools`, `RHEA_POOL`.
- Produces: report keys `created_pools: {metabolite_id: {"chebi": str, "compartment": str, "kind": "copy" | "new", "source": str | None, "rhea": [str]}}`, lists `added_new_pool` and `generic_chemical`; per-record outcomes `"added-new-pool"` and `"generic-chemical"`; `counts` gains `added_new_pool`, `generic_chemical`, `created_pools`. Created metabolites: annotation `RHEA_POOL: [rhea ids]`; copies also `thg_source_metabolite: <source id>` plus the source's other annotations; new ones `chebi` and `metanetx.chemical`. IDs from `DeterministicIdRegistry().generate(object_type="metabolite", source_id=<source metabolite id or ChEBI id>, compartment=<side>, prefix="THG")` (as in `curation/beta2.py:611`).

- [ ] **Step 1: Write the failing tests**

```python
def test_compartment_copy_created_for_missing_side():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    report = place_rhea_transports(model, catalogue3(record()), energy_compartments=None)
    (created,) = report["created_pools"]
    info = report["created_pools"][created]
    assert info["kind"] == "copy" and info["compartment"] == "l" and info["source"] == "m35491_c"
    met = model.metabolites.get_by_id(created)
    assert (met.formula, met.charge) == ("C6H12N2O4S2", 0)
    assert met.annotation["thg_rhea_pool"] == ["RHEA:66172"]
    assert report["per_record"][0]["outcome"] == "added-new-pool"

def test_new_metabolite_created_from_catalogue_chemical():
    model = toy()
    chem = {"CHEBI:9": {"mnx": "MNXM9", "name": "fluoride", "formula": "F", "charge": -1}}
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]], direction="both")
    report = place_rhea_transports(model, catalogue3(rec, chemicals=chem), energy_compartments=None)
    kinds = sorted(v["kind"] for v in report["created_pools"].values())
    assert kinds == ["new", "new"]
    assert model.reactions.THG_RHEA_9_lc.bounds == (-1000, 1000)

def test_generic_formula_not_created():
    model = toy()
    chem = {"CHEBI:9": {"mnx": "MNXM9", "name": "a dipeptide", "formula": "C4H7N2O3R2", "charge": 0}}
    rec = record(rhea="RHEA:9", terms=[["CHEBI:9", "l", -1], ["CHEBI:9", "c", 1]])
    report = place_rhea_transports(model, catalogue3(rec, chemicals=chem), energy_compartments=None)
    assert report["generic_chemical"] == ["RHEA:9"] and report["created_pools"] == {}

def test_copy_sources_disagreeing_is_ambiguous():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    model.metabolites.m35491_e.charge = -2
    report = place_rhea_transports(model, catalogue3(record()), energy_compartments=None)
    assert report["ambiguous"] == ["RHEA:66172"] and report["created_pools"] == {}

def test_two_records_share_one_created_pool():
    model = toy()
    model.metabolites.m35491_l.remove_from_model()
    second = record(rhea="RHEA:77", terms=[["CHEBI:35491", "l", -1], ["CHEBI:35491", "c", 1]], direction="both")
    report = place_rhea_transports(model, catalogue3(record(), second), energy_compartments=None)
    (created,) = report["created_pools"]
    assert report["created_pools"][created]["rhea"] == ["RHEA:66172", "RHEA:77"]
    assert len(report["added"]) == 2

def test_pools_removed_when_energy_gate_rejects():
    pytest.importorskip("memote")
    # setup as in test_energy_cycle_addition_rejected_and_model_reassayed, then
    # remove x_e and place with catalogue3(rule) and energy_compartments="all"
    assert report["rejected_energy"] == {"THG_RHEA_12_ec": ["atp_c"]}
    assert report["created_pools"] == {}
    assert not [m for m in model.metabolites if "thg_rhea_pool" in m.annotation]
```

For the last test, removing `x_e` means the transport needs a created `e` pool (a copy of `x_c`). If removing `x_e` also removes the cycle, give the copy a route back instead (for example keep the fixture's exchange on a renamed `x_e`), so that the gate still rejects it; the assertions stay as written.

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_stage.py -v`
Expected: the six new tests FAIL.

- [ ] **Step 3: Implement pool creation**

For schema 3 only, replace the `missing-pool` outcome: per missing (chemical, side), reuse a pool created earlier in this call; else copy when the chemical has pools elsewhere (all sharing formula and charge; source = sorted first ID; otherwise `ambiguous`); else create new from `chemicals` (`generic-chemical` when formula is `None` or contains `R`, `*` or `n`, or charge is `None`). Decide outcome (balance, present) before touching the model; create pools only for placements that pass. After the energy gate, delete created metabolites left with no reactions and drop them from `created_pools`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_rhea_stage.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/gapfill/rhea.py tests/unit/test_gapfill_rhea_stage.py
git commit -m "gapfill: create pools for documented Rhea transports and leave them blocked"
```

### Task 6: PTR candidate generation skips created pools

**Files:**
- Modify: `src/thg_protocol/gapfill/ptr.py` (`generate_ptr_candidates`, ~line 204)
- Test: `tests/unit/test_gapfill_ptr.py`

**Interfaces:**
- Consumes: `RHEA_POOL` from `thg_protocol.gapfill.rhea`.

- [ ] **Step 1: Write the failing test**

Using the file's existing model helpers, build a pair that today yields a candidate, then tag one side:

```python
def test_rhea_created_pool_never_paired():
    model, components = ...  # existing two-component fixture with metabolite pair A_c / A_l
    model.metabolites.A_l.annotation["thg_rhea_pool"] = ["RHEA:1"]
    candidates = generate_ptr_candidates(model, [("c", "l")], ["A", "B", "C"], components)
    assert not [c for c in candidates if "A_l" in (c.met1, c.met2)]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_ptr.py::test_rhea_created_pool_never_paired -v`
Expected: FAIL.

- [ ] **Step 3: Skip metabolites whose annotation has `RHEA_POOL` before bucketing**

- [ ] **Step 4: Run the gapfill test files**

Run: `conda run -n thg_standalone python -m pytest tests/unit/test_gapfill_ptr.py tests/unit/test_gapfill_rhea_stage.py tests/unit/test_rhea_catalogue.py -v && ruff check src tests`
Expected: all PASS, ruff clean.

- [ ] **Step 5: Commit**

```bash
git add src/thg_protocol/gapfill/ptr.py tests/unit/test_gapfill_ptr.py
git commit -m "gapfill: keep Rhea-created pools out of PTR candidates"
```

### Task 7: Dry-run placement on the v6 gapfill source (checkpoint with the user)

**Files:**
- Create: `publication/scripts/rhea_placement_dry_run.py` (args: source model, catalogue, output JSON; runs `place_rhea_transports` with `energy_compartments="all"` and writes the report)

- [ ] **Step 1: Sync and run on rigs**

Sync `src/`, `configs/rhea-transports-v3.json` and the script to rigs (`~/thg-standalone`, v6 is stopped). Source: the latest attempt of `runs/draft-v6-reference/artifacts/integrate-human-database/` (else `export-beta2`), file `model` output as read by `workflow/rhea_transports.py`.

Run: `PYTHONPATH=src $HOME/thg_standalone_run/env/bin/python publication/scripts/rhea_placement_dry_run.py <source> configs/rhea-transports-v3.json ~/v7/dry-run.json`
Expected: exits 0; `counts` printed.

- [ ] **Step 2: Report to the user before building**

Summarize v6 (14 added) vs dry run: added, added with new pools, created pools (copies vs new), present, ambiguous, unbalanced, undefined stoichiometry, generic, energy rejections, new genes. Wait for the user's go-ahead before Task 8.

### Task 8: v7 build on rigs

**Files:**
- Create: `publication/ws1/draft-v7-reference-rigs.json` (copy of v6 config; `rhea_catalogue` → `/home/rmui0001/thg-standalone/configs/rhea-transports-v3.json`; name and output dir `draft-v7-reference`)
- Create: `publication/ws1/v7_pipeline.sh` (copy of `v6_pipeline.sh` with `v6`→`v7`, state in `~/v7`)
- Create: `publication/manuscript/draft-v7-results/README.md`, `lung-config.json`, `endothelial-config.json` (v6 configs pointed at v7)

- [ ] **Step 1: Validate the config locally**

Run: `PYTHONPATH=src conda run -n thg_standalone python -c "from thg_protocol.workflow.config import load_workflow_config; load_workflow_config('publication/ws1/draft-v7-reference-rigs.json')"`
Expected: no `ConfigError`. (Paths in the config point at rigs; if the loader checks that files exist, run this step on rigs instead.)

- [ ] **Step 2: Commit, sync, launch**

```bash
git add publication/ws1/draft-v7-reference-rigs.json publication/ws1/v7_pipeline.sh publication/manuscript/draft-v7-results
git commit -m "publication: v7 reference build with the schema 3 Rhea catalogue"
```
Sync to rigs; launch as v6 was: `cd ~/thg-standalone && mkdir -p ~/v7 && nohup bash publication/ws1/v7_pipeline.sh > ~/v7/pipeline.out 2>&1 < /dev/null &`. Check `~/v7/pipeline.log` shows `START reference`. Save a memory note (state dir, expected finish).

- [ ] **Step 3: Confirm gates**

When `END gates` appears: `~/v7/gates.json` has `"passed": true` (0 energy cycles in JSON and SBML, all compartments, Essential tasks passed).

### Task 9: v6 → v7 comparison and Rhea flux status

**Files:**
- Create: `publication/manuscript/draft-v7-results/rhea_summary.py` (args: v6 run dir, v7 run dir; writes `rhea-summary.json`)
- Modify: `publication/manuscript/draft-v7-results/README.md`

- [ ] **Step 1: Write the summary script**

Outputs: placement counts for both runs; for each v7 `THG_RHEA_*` reaction in the final reference, flux-capable or blocked (FVA, Gurobi, threshold 1e-4 as in `summarize.py`), and for blocked ones whether it touches a `thg_rhea_pool` metabolite; PTR transfers selected (v6 vs v7); blocked reaction counts; default-bounds biomass; Essential/Full tasks; and a check that no `GAPFILL_PTR_*` reaction touches a `thg_rhea_pool` metabolite (must be 0).

- [ ] **Step 2: Run on rigs after the pipeline finishes and copy results back**

Run: `PYTHONPATH=src $HOME/thg_standalone_run/env/bin/python publication/manuscript/draft-v7-results/rhea_summary.py runs/draft-v6-reference runs/draft-v7-reference > publication/manuscript/draft-v7-results/rhea-summary.json`
Expected: exits 0; PTR-touching-created-pool count is 0.

- [ ] **Step 3: Write the README table (v6 vs v7) and commit**

```bash
git add publication/manuscript/draft-v7-results
git commit -m "publication: v7 Rhea transport results against the v6 baseline"
```
