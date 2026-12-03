# Gap-filling with sink-MILP

*Technical note, 2026-10-12, branch `refactoring-cleanup` (head `41d28d2`).
Code: `src/thg_protocol/gapfill/ptr.py`. User docs: `docs/workflows/gapfill.md`.*

## The problem

After β2 has copied reactions into compartments, many reactions are
**blocked**: they cannot carry flux at steady state under the model's bounds.
Usually this is because a metabolite is made in one compartment and needed in
another, with no transport between them. Some parts of the network are not
connected to the main network at all.

`sink-milp` fixes this by adding **putative transport reactions (PTRs)**. A
PTR is a reaction `X[c1] -> X[c2]` that moves the same metabolite between two
compartments. It is irreversible (bounds 0 to 1000) when the dead ends say
which way flux must go (type A: drain the product-only metabolite into the
substrate-only one), and reversible (bounds ±1000) when they do not. It tries to unblock as many
reactions as possible while adding as few PTRs as possible. It is the default
gap-filling method of the reference workflow (`configs/reference.json`).

## Before and after

The method comes from the legacy `gapfill/` scripts (strategy `sink_milp` in
`gapfill.py`, mainly `phase3_sink_milp_original.py`).

| | Legacy | Now |
| --- | --- | --- |
| Strategies | greedy, hybrid, tiered MILP, component MILP, sink MILP, chosen by CLI flag | `sink-milp` only for the putative-transport pipeline (`greedy` and `deadends` remain as simpler methods) |
| How it runs | Three scripts passing CSV/JSON files between them; components picked by hand (`--components 4,5,6,7`) | Four resumable stages in the reference workflow; every component of ≥ 4 nodes is processed |
| MILP | One per component, solved with PuLP or SciPy | One for the whole model, solved with the model's own solver (Gurobi/CPLEX/GLPK through optlang) and with a global budget |
| Blocked-reaction test | Two LPs per reaction, parallelised with a process pool | LPs over batches of reactions (FASTCC LP7 and a random-direction LP pair), in a process pool for large models |
| "Carries flux" threshold | `10 × solver tolerance` (≈ 1e-5 with Gurobi) | `1e-4` |
| Credit for the temporary sinks | Included in candidate coverage | Excluded (`sink_only`) |
| Caching | Pickle files keyed by a hash of the model file | Per-component JSONL lines in the run directory, reused when a retry has the same inputs |
| Checks | None | Rejects PTR IDs that clash with existing reactions; checks the result without sinks afterwards |

## How it works

### Stage 1 – candidates (`generate-gapfill-candidates`)

1. Build the undirected reaction–metabolite graph and number its connected
   components by size (1 = main component).
2. Group metabolites by **base ID**, i.e. the ID with its compartment suffix
   removed (`MAM01234c`, `MAM01234m` → `MAM01234`).
3. Within a group, every pair of metabolites in an **allowed compartment
   pair** is a possible PTR. The allowed pairs are the curated
   `allowed_connections` list in the config (20 pairs in the reference config).
   Most follow the legacy adjacency matrix (`ListOfCompartments_sept2024.xlsx`,
   sheets EndoB and EndoA); a–r, r–v and e–l come from the hardcoded list in
   the legacy gapfill scripts. Inner mitochondria (`i`) connects to
   mitochondria (`m`) only, as in the matrix. The hardcoded list paired `i`
   with the Golgi and `m` with the nucleus instead; those two pairs are dropped.
4. Each pair gets a type from the dead-end status of its two ends:
   - **A**: a dead-end product and a dead-end substrate (the best fit: one
     side makes what the other side needs);
   - **B**: two dead ends of the same kind;
   - **C**: anything else.
5. A pair is kept if its two ends are in **different components** (any type),
   or both are in the main component **and** it is type A or B.
6. Pairs that an existing transport already covers are kept for the record
   as `already-present` but are never added.

Output: `ptr-candidates.jsonl`, `ptr-components.json`.

### Stage 2 – connectors (`select-gapfill-connectors`)

Treat each component as a node and each candidate between two components as
an edge. Build a **minimum spanning tree** (Kruskal's algorithm) in which edges
are ranked by type (A < B < C) and then by base ID. This links every component
to the network with as few PTRs as possible. These PTRs are the
**connectors**. Stages 2 and 3 treat them as present. The final plan keeps a
connector only if it carries flux without the temporary sinks (see
stage 4).

Output: `ptr-connectors.jsonl`.

### Stage 3 – coverage (`compute-gapfill-coverage`)

This is the expensive step. It runs on the model with the connectors added.

1. For each original component of at least `min_component_size` (4) nodes,
   the **targets** are its reactions that are still blocked.
2. Add a temporary **source** for every dead-end substrate and a temporary
   **sink** for every dead-end product. This simulates "the rest of the
   network can supply or remove this metabolite". Without it, a single PTR
   rarely unblocks anything on its own, because the pathway behind it is
   still a dead end.
3. Targets that the sinks/sources unblock without any PTR are recorded as
   `sink_only`. No candidate gets credit for them.
4. For each remaining candidate PTR that touches the component: add it, test
   which remaining targets are now unblocked, then remove it. This gives a
   coverage list `candidate → {targets it unblocks}`. A candidate between two
   components is tested once, against the targets of both.

A reaction counts as unblocked if it can carry |v| ≥ 1e-4
(`thg_protocol.analysis.consistency.FLUX_EPSILON`, which validation's
blocked-reaction counts use as well). The test does not
run two LPs per reaction:

- **Irreversible reactions** use FASTCC's LP7, which maximises the number of
  reactions that carry at least ε in one LP. Any reaction at ≥ ε in the
  solution is unblocked. If the optimum is below ε, none of the rest can be
  unblocked.
- **Reversible reactions** are pushed in both directions along one random
  weight vector `c` (max and min of `c·v`). If `c·v` cannot vary, none of
  them can carry flux.
- If neither LP gives a new answer, the remaining reactions are tested one at
  a time, so the result is the same as the per-reaction test (up to solver
  tolerance).
- Before LP7, one LP maximises the plain sum of the fluxes of the irreversible
  reactions whose direction is fixed by their bounds. A maximum below ε proves
  that none of them can reach it, and LP7 is skipped. The pre-check is not
  used when one of those bounds is infinite, since the sum could be unbounded.

The candidate tests are independent, so they can run in a process pool. The
`coverage_workers` setting gives the number of processes. When it is not set,
one process is started per 64 tests, up to 8 and up to the CPU count, so small
models stay in one process. Each worker holds its own copy of the model
(about 560 MB for 14,888 reactions). Results do not depend on the number of
workers, and the setting is not part of any stage fingerprint.

Each finished component is written as one line of `ptr-coverage.jsonl`. If
the stage fails or is interrupted, a retry with the same inputs reuses those
lines.

### Stage 4 – selection (`generate-gapfill-plan`)

One MILP over all components:

```
variables   y_p ∈ {0,1}    1 if candidate PTR p is selected
            z_r ∈ [0,1]    1 if target reaction r is covered

maximise    Σ_r z_r  −  λ · Σ_p cost_p · y_p

subject to  z_r ≤ Σ_{p covers r} y_p     for every coverable target r
            Σ_p y_p ≤ max_additions − (number of connectors)
```

`λ` (`tradeoff_lambda`, default 0.01, must be between 0 and 1) is the cost of
one PTR relative to one unblocked reaction. Because λ < 1, a PTR is chosen
whenever it covers at least one target that is not covered yet. Among
solutions that cover the same number of targets, the one with the fewest PTRs
wins. The `z_r` do not need to be integer: at the optimum each one is pushed
to 0 or 1.

The MILP is solved exactly (`MIPGap = 0` on Gurobi). Several selections can
share the same number of covered targets and the same cost, so a second solve
fixes both values and minimises the summed preference position of the chosen
PTRs (type A before B before C, then by reaction ID). The same inputs
therefore give the same plan. An exact tie in that sum is not detected.

`tradeoff_lambda` is multiplied by a per-candidate cost, 1 by default. The
optional `connection_costs` setting (for example `{"c:m": 3}`; compartment
order does not matter) makes transports between some compartment pairs
dearer, so they are chosen only when they unblock proportionally more.

### Keeping transports plausible

A free transport can do harm: moving ATP, NADH or a proton between
compartments at no cost lets a model charge them from nothing. These settings
limit that, for `sink-milp`, `greedy` and `deadends` alike:

- `excluded_metabolites` lists identifiers that are never paired into a
  transport. An entry matches a metabolite ID, its compartment-free base ID or
  a cross-reference such as a MetaNetX ID. The default is the MEMOTE energy
  couples (ATP/ADP, NAD(P)H/NAD(P)⁺, FADH₂/FAD and relatives) and H⁺
  (`thg_protocol.gapfill.exclusions`). Pass `[]` to turn it off.
- `carrier_compartments` (default `[]`) lifts that exclusion for any pair with
  at least one compartment on the list. Use it for compartments with no energy
  metabolism of their own, such as the plasma membrane (`a`) or vesicles (`v`),
  whose β2 copies can only get ATP, NAD(P)H or H⁺ by transport. Legacy gapfill
  had no exclusion at all and added such transports into every compartment.
  Leave out `i`: the `i`–`m` pair is the inner mitochondrial membrane, where a
  free proton runs ATP synthase. The energy-cycle gate below rejects any
  carrier transport that charges a carrier for free.
- Type A transports are irreversible and run from the product-only to the
  substrate-only dead end. The coverage test and the final model use the same
  definition of every transport.
- `energy_cycle_gate` (default `true`) compares closed-boundary energy
  dissipation on the source and selected model. It removes added transports
  that participate in an increased dissipation witness and rechecks the
  retained model. The report records the reaction IDs, carrier pools, and
  witness fluxes. Established source cycles remain available for curator
  review. The assay requires `memote` and sufficient chemical cross-references.
  Missing partners and non-optimal solves appear in the report.
- `require_energy_cycle_gate` makes an unevaluable gate or a cycle in the
  retained model release-blocking. It also verifies the serialized JSON and
  SBML. A plan reduced solely by energy-cycle rejection can pass release
  after the retained model passes validation. A binding addition budget still
  blocks release.

The result is a **plan**, not a changed model: connectors (`phase: 2`) and the
selected PTRs (`phase: 3`), with IDs `GAPFILL_PTR_<met1>_<met2>`. Status is:

- `solved`: everything coverable was covered;
- `partial`: the budget ran out while coverable targets remained;
- `failed`: the MILP did not reach an optimal solution.

Finally, `verify_selection` checks the model with the connectors and selected
PTRs but **without** the temporary sinks. It reports which targets really carry
flux (`verified_unblocked`) and which connectors carry none
(`inactive_connectors`) and which selected PTRs carry none
(`inactive_selected`). Both are removed from the plan, and the model is
verified again after each removal, so `verification` describes the final
model. The removed IDs stay in `verification` and their candidate status is
`connector-inactive` or `selected-inactive`. The plan status stays `solved`:
dropping a blocked reaction changes no flux, so it is not a partial result.
Targets that fail verification are only reported. The selection is not
re-solved after the removals.

## Why the two legacy fixes matter

- **Credit for sink-only targets.** Legacy counted targets that the temporary
  sinks unblocked on their own as covered by whichever candidate was
  tested. The MILP then "paid" for PTRs that did nothing real.
- **Flux threshold.** Legacy used `10 × model.tolerance`. With Gurobi this
  equals the solver's feasibility tolerance, so forcing that much flux
  through a fully blocked reaction could still succeed numerically. Blocked
  reactions were reported as unblocked. 1e-4 is clearly above solver noise.

## A test run

One run on an older β2 candidate (12,877 reactions, with no location evidence)
with Gurobi:

| Step | Result | Time |
| --- | --- | --- |
| Candidates | 61 components (25 with ≥ 4 nodes); 240 candidates (97 A, 132 B, 11 C), 66 already present | 3.7 s |
| Connectors | 7 | – |
| Coverage | 1,195 blocked targets; 638 unblocked by the sinks alone; 39 coverable by a candidate | 174 s (170 s in the main component) |
| MILP | Optimal; 24 PTRs (7 A, 15 B, 2 C) cover all 39 | 0.06 s |
| Verification without sinks | 32 targets carry flux; 4 of the 7 connectors carry none | – |

Points to note from this run:

- Most of the time goes to the coverage step in the main component. The MILP
  itself is trivial.
- Only 39 of the 1,195 blocked reactions can be fixed by a single same-base
  transport. Most blocked reactions need something else, such as missing
  reactions or other metabolites, so this method can only ever be part of the
  answer.
- Verification found 32 of the 39 targets carrying flux without the sinks. The
  other 7 depended on a sink that the final model does not have.
- Connectors join components topologically, but 4 of the 7 carry no flux.
  The current code drops such connectors from the plan; this run predates that
  change.

## Timing of the coverage step

On run `thg-ws1-a` (14,888 reactions, Gurobi, 22,470 candidate tests), the
earlier single-process code needed about 0.4 s per test, roughly 2.5 hours in
all. Of the 0.44 s measured for one test, 0.125 s was LP solving; the rest was
Python and optlang overhead. With the lower overhead, one test per
cross-component candidate and eight workers, the whole step took 536 s. For
components 1–4 the coverage sets, targets and `sink_only` sets are identical
to those of the earlier serial run (117, 63, 35 and 37 candidates with
coverage).

In that run 1 of 152 connectors carried flux without the temporary sinks, and
1,227 of 3,328 blocked reactions were `sink_only`.

## Solver

The `gapfill.solver` setting chooses the LP/MILP solver for every gapfill
stage that solves (all except loading the source, generating candidates and
choosing connectors):

| Value | Solver |
| --- | --- |
| not set | cobra's configured default (Gurobi when installed) |
| `gurobi` | Gurobi; fails if its license cannot start |
| `highs` | HiGHS through optlang's `hybrid` interface (`pip install highspy osqp`) |
| `glpk` | GLPK |
| `auto` | Gurobi if it can start, otherwise HiGHS |

The run never changes solver silently. The resolved solver is part of the
fingerprint of every solving gapfill stage, so a resumed run cannot mix stages
solved with different solvers, and the plan header records the MILP interface
(`solver.interface`) and the gap in force (`solver.mip_gap`). With HiGHS the
MILP is also solved with a relative gap of 0. Worker processes of the coverage
step build their model on the parent's solver, not on cobra's default.

Results can differ slightly between solvers: whether a reaction reaches the
1e-4 flux threshold depends on the solver's numerics near that value. Runs
that are compared with each other must use the same solver.

HiGHS is much slower here. optlang's `hybrid` interface rebuilds the whole
matrix and starts HiGHS from scratch for every LP. On the β2 model of
`thg-ws1-b` (14,888 reactions) one LP took about 1.8 s with HiGHS, of which
0.35 s was the matrix rebuild, against about 0.04 s with Gurobi. The full
coverage step (about 22,000 candidate tests of a few LPs each) is therefore
impractical on HiGHS at this model size; the small and medium models in the
tests and the selection MILP are fine. A faster HiGHS path would call
`highspy` directly and warm-start from the previous basis.

## Open points

- The full reference run has not been repeated with `sink-milp` and the
  current β2 output (which now has location evidence). Numbers will change.
- `allowed_connections` contains no c–e (cytosol–extracellular) pair; such
  transports go through the cell membrane (`a`). Whether that is intended
  needs a decision.
- Selected PTRs that carry no flux are dropped, but the MILP is not re-solved
  on what remains, so targets they were meant to cover are not offered to
  other candidates.
- Targets that fail verification are only reported. Nothing acts on them.
- Connectors are still chosen and counted against `max_additions` before the
  inactive ones are dropped. Removing the connector stage altogether, or
  choosing connectors by flux, is part of the deferred method discussion.
- A prefilter that skips candidates unable to carry flux alone was not
  implemented; its gain after the overhead cut is expected to be small.

## Human transport evidence

The reference configuration selects `transport_mode` = `hybrid` and points
`rhea_transport_file` at a versioned JSON catalogue. Older configurations
default to `ptr-only`. The third mode, `rhea-only`, restricts the candidate
pool to supported placements. All three use the same allowed compartment
pairs, source-metabolite matching, cargo exclusions, dead-end typing and
network-component rules. Rhea evidence is considered for those eligible pairs.

A catalogue declares schema version 1 and human taxon 9606. Each record carries
a Rhea accession, reviewed human UniProt accession, literature reference,
reversibility and stoichiometry. The first two terms move the cargo from one
named model compartment to the other. Subsequent terms specify every additional
participant, compartment and signed coefficient. The workflow resolves ChEBI
IDs through the catalogue's optional pH 7.3 mapping and checks elemental and
charge balance in the actual model. Missing or ambiguous coupling partners
prevent that placement. The full equation receives its own flux test. A match
with the same equation and bounds shares the PTR candidate. An irreversible
mechanism can compete alongside a reversible putative alternative. Opposite
directions to a type-A requirement are ineligible.

Connector selection gives supported placements first priority among eligible
edges. The MILP optimizes the existing coverage and cost objective, fixes the
achieved coverage count and cost, then minimizes the number of unsupported
additions before applying the type and ID tie-break. Final verification uses
the combined model without temporary sinks. The plan records evidence
accessions and the workflow records the catalogue checksum. Protein accessions
are candidate gene evidence. Assigning a Boolean gene rule requires separate
curation of isoforms and complex membership.

The [catalogue, validation and Build B comparison](../../publication/ws1/rhea/README.md)
describe the human proteins, membrane placements and limitations of this release.
