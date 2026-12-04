# THG reference construction

Construct the reference model with one command:

```bash
thg-run reference configs/reference.json
```

The workflow runs THGβ1, THGβ2, an optional Human Database reconstruction and
merge, and required gapfill. It writes `thg-reference.json`, `thg-reference.xml`,
`reference-report.json`, `reference-report.md`, provenance, and checksums.

When `gapfill.require_energy_cycle_gate` is set, `export-reference` re-assays the
exported JSON and SBML for energy-generating cycles
(`reference-energy-validation.json`) and adds an `energy` section to the report.
It reads the artifacts the run already wrote and computes nothing new:

| Key | Meaning |
|---|---|
| `requested`, `tested` | MEMOTE energy targets asked for, and the cytosolic pools actually assayed |
| `not_found`, `missing_pools`, `ambiguous` | Targets that could not be assayed, and why |
| `unassayed_pools` | Per target, pools of that species in other compartments; the assay covers only the cytosol |
| `cycles` | Cycles found in the exported JSON model |
| `expansion_rejected` | Count and IDs of β2 copies the expansion gate removed |
| `gapfill_rejected` | Gapfill additions the gate removed, with the energy metabolite each charged (from `gapfill-gate.json`) |
| `export_passed` | Whether the JSON and SBML re-assays passed |

A claim of no energy cycles holds only for the `tested` pools. Report
`unassayed_pools` alongside it.

`gapfill.energy_assay_compartments` (`"all"` or a list of compartment IDs)
extends the gapfill gate, `validate-gapfill` and this export re-assay from the
cytosol to each named compartment, with that compartment's own coupled and
dissipation partners. Keys of `tested`, `cycles`, `not_found` and
`missing_pools` then read `<target>@<compartment>`, `unassayed_pools` lists
only compartments that were not requested, and `by_compartment` gives the
denominator per compartment. `beta2.energy_assay_compartments` does the same
for the β2 expansion gate. Absent keys keep the cytosol-only assay.

## Optional stages

Both are off unless configured, and absent keys keep the earlier behaviour.

- **`curate-directions`** runs on the β1 export (boundary reactions are never
  touched), so β2 copies inherit its
  directions. Configure `reference.direction_curation`:
  `rules` (`oxygenation`: O2-consuming reactions run in that direction;
  `phosphate-hydrolysis`: water-consuming, phosphate-releasing reactions run
  as hydrolyses; H+/Na+ gradient-coupled reactions are left alone),
  `evidence_file` (frozen UniProt physiological directions joined to Rhea,
  `configs/direction-evidence.json`; a reaction follows it when every
  gene-rule protein annotated with that Rhea reaction gives the same single
  direction; a protein with the activity but no direction blocks it), `task_suite`/`task_mapping`
  and `energy_assay` (default true: assay all compartments before and after).
  Reactions written against their physiological direction are reoriented.
  Biomass and every task that passed before gate each change; a change that
  breaks one is reverted. Report: `direction-curation.json`.
- **`add-rhea-transports`** runs after `gate-beta2` and the optional Human
  Database merge when `gapfill.rhea_before_ptr` is true. It places
  `gapfill.rhea_catalogue` (schema 2, `configs/rhea-transports-v2.json`): one
  reaction `THG_RHEA_<number>_<out><in>` per Rhea reaction and membrane, with an
  OR rule over every protein's Ensembl genes, subsystem `Transport reactions`,
  and bounds from the catalogue direction. A record is placed only when every
  term maps to exactly one model pool, the equation balances and no reaction
  already covers it; the energy gate then runs over
  `gapfill.energy_assay_compartments` (default `"all"`). Report:
  `rhea-placement.json`. The reference report's stage table gives each of these
  stages its own row when it ran. `load-gapfill-source` takes the first completed of
  `add-rhea-transports`, `integrate-human-database` and `export-beta2`.

The `beta2` section must name an evidence source: `gene_locations`, an
`evidence_file`, or `live`/`snapshot` `location_sources`. It should carry the same
evidence settings as `configs/beta2.json`, and a test keeps the two shipped
configs in step. `gate-beta2` blocks the run when β2 exports no gene-location
evidence, because β2 would otherwise hand gapfill an unchanged β1 model.

Add `human_database` to the configuration to enable reconstruction and merge.
Its absence makes gapfill consume the immutable β2 export. When present, gapfill
consumes the integrated model. `reference.human_database_integration` accepts the
same merge policies as `final-thg`.

Construction is not validation. Validate any exported reference or cell-specific
model independently:

```bash
thg-run validate configs/reference-validation.json
thg-run validate configs/cell-validation.json
```

`final-thg` remains available as a compatibility workflow.
