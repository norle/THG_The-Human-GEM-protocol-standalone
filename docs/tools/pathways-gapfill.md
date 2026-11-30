# Pathways and gap filling

## Pathway implementation

Use the standalone command to apply an explicit pathway configuration to a
model. Keep source configuration and output paths under caller control.

```bash
thg-pathway \
  --model model.json \
  --config pathway-config.json \
  --database metabolite-ids.json \
  --output runs/pathway/enriched-model.json
```

## Standalone gapfill

Standalone gapfill is not a β1/β2 stage and can be run independently with any
COBRA JSON or SBML model; it copies the input and writes a self-contained
result directory. In the canonical THG pipeline, however, gapfill is required
after β2 and any optional Human Database integration.

```bash
thg-gapfill --model external-model.xml --method deadends --output-dir runs/gapfill
thg-gapfill --model runs/beta2/artifacts/export-beta2/attempt-0001/thg-beta2-candidate.json --method greedy --output-dir runs/beta2-gapfill
```

Methods are `greedy` (largest measured improvement first), `deadends`
(targetable dead-end coverage), and `milp` (COBRApy's MILP gap filler).
Transport methods accept `max_additions`, `allowed_connections`, and
`candidate_types` (`A`, `B`, `C`); their defaults are respectively 500 with
`c:e,c:m` and all types for greedy, or 1000 with `c:e` and `A,B` for deadends.
MILP requires `universal_model` and `objective`, and accepts `minimum_flux`
(0.05), `penalties`, and `max_additions` (100). Exchange and demand generation
are deliberately unsupported. The putative-transport method `sink-milp`, the
reference workflow default described in [gapfill workflows](../workflows/gapfill.md),
is available through `gapfill_model(method="sink-milp")` and the `gapfill`
workflow; it requires `allowed_connections` and accepts `candidate_types`,
`tradeoff_lambda` (0.01), `min_component_size` (4), `connection_costs` and
`max_additions` (1000). The `gapfill` workflow also accepts `coverage_workers` and `solver` (`gurobi`, `highs`, `glpk` or `auto`). All three transport methods also accept
`excluded_metabolites` (default: energy cofactors and H⁺) and
`energy_cycle_gate` (default `true`); see
[sink-MILP gap-filling](../workflows/gapfill-sink-milp.md). For canonical construction, select parameters
that satisfy the configured post-gapfill checks and preserve them as release
evidence.

Pass values directly with `--max-additions` and repeated
`--allowed-connection c:e`, or through an optional JSON `--parameters` file.
Direct flags override that file; its `method` key is invalid because
`--method` is authoritative.

Every result directory contains `gapfilled-model.json`, `gapfilled-model.xml`,
`gapfill-report.json`, and `gapfill-selected-reactions.jsonl`. Reports include
resolved parameters, input checksum, metrics, solver metadata, selected and
already-present routes, and `solved`, `partial`, or `failed` status. A
standalone caller chooses whether downstream work uses the original or
gapfilled model; the canonical pipeline uses the gapfilled model as its THG
candidate input.

The corresponding Python APIs are documented under [workflow APIs](../api/workflows.md).

Canonical APIs: [`implement_pathway_files`][thg_protocol.pathway.workflow.implement_pathway_files],
[`implement_pathway`][thg_protocol.pathway.workflow.implement_pathway],
[`gapfill_model`][thg_protocol.gapfill.core.gapfill_model], and
[`GapfillResult`][thg_protocol.gapfill.core.GapfillResult].

For sink-MILP transport evidence, pass `transport_mode` and
`rhea_transport_file` in the parameters JSON. The standalone command resolves
the catalogue path relative to that file. See [human transport evidence](../workflows/gapfill-sink-milp.md#human-transport-evidence).
