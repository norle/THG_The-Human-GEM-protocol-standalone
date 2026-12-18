# Sinks that unblock the cell membrane and other compartments (v8 reference)

Status 2026-12-16. The question: what is the smallest number of sink reactions
that unblocks the cell-membrane compartment (`a`)? Part A answers it for the
membrane. Part B repeats the analysis for every compartment. This is an
exploratory analysis. Nothing in `src/` or the drafts was changed.

Model: `runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json`
(sha256 `84f03554…`). It has 19,514 reactions, default bounds, and all 1,654
exchanges at [-1000, 1000].

## Method

**Flux-capable** follows the project's rule: `consistency.blocked_reactions`,
which is COBRA FVA at default bounds with zero cutoff 1e-4 (`FLUX_EPSILON`),
Gurobi, and tolerances of 1e-7. The rule is computed with a faster exact engine
(`sinklib.Network.flux_capable`):

1. iterated structural dead-end pruning;
2. FASTCC-like LP rounds;
3. per-reaction FVA on whatever is left.

`validate_engine.py` compared the engine with `consistency.blocked_reactions`
on rigs. The blocked sets are **identical**: 6,238 = 6,238 on the reference,
and 6,273 = 6,273 with the 710 membrane singleton sinks (`validate-engine.json`).
The reference reproduces S12 ("Selective"): 45 of 546 membrane copies are
flux-capable, and 1,067 of 4,314 copies overall.

**Origins.** Each reaction is classed by its ID:

| Class | Rule |
|---|---|
| Copy | `THG_mar…_<letter>_` |
| Human Database | `THG_RHEA_*` listed in `human-database-placement.json` `added` |
| Rhea transport | other `THG_RHEA_*` (subsystem "Transport reactions") |
| PTR | `GAPFILL_PTR_*` |
| Exchange | boundary reactions |
| Native | everything else |

"Copies" are counted by the ID letter, as in S12. "All reactions" means every
reaction that touches a metabolite of the compartment.

**Sinks** are `SINK_<met>`, reversible at [-1000, 1000]. The consume-only
variant uses [0, 1000].

- **Singletons** are metabolites in exactly one reaction and no boundary
  reaction.
- **Dead ends** are singletons plus metabolites that the bounds let be only
  made or only used (as in `consistency.dead_end_metabolites`).
- The **ceiling** is a sink on every metabolite of the compartment.
- **Targets** are reactions that touch the compartment, are blocked in the
  reference, and are flux-capable at the ceiling.

**Minimum set** (`sinklib.min_sinks`): a Gurobi MILP with one binary per
candidate sink. A single flux vector must give every target |v| ≥ 0.01, and
each reversible target gets a binary for its sign. The bounds are a box around
a cone (no forced fluxes), so activating all targets jointly is the same as
activating each one alone, up to scaling. Every minimum set was re-checked with
the exact engine.

**Budget curve** (`pareto.py`): for k sinks, the MILP maximises the number of
targets unblocked. The counts are validated the same way.

**Energy checks** (`energy.py`):

- the protocol assay `energy_cycles(model, "all")`. It closes all boundaries,
  sinks included;
- a sink-aware assay: the same call, but MEMOTE's `close_boundaries_sensibly`
  is wrapped so the sinks reopen at [-1, 1];
- biomass at default bounds;
- biomass with every exchange closed and the sinks open.

## Part A: cell membrane

The membrane has 1,146 metabolites. They include:

- **710 singletons**;
- 308 metabolites that can only be produced and 271 that can only be consumed;
- **787 dead ends** in all (`part-a-dead-ends.csv`).

Iterating with blocked reactions outside `a` removed exposes **no new dead
ends**.

| Sinks on `a` metabolites | Sinks | Copies flux-capable (of 546) | All `a` reactions flux-capable (of 842) | Human DB (of 292) | PTR (of 4) |
|---|---|---|---|---|---|
| none | 0 | 45 | 82 | 33 | 4 |
| cofactors H2O, Pi, H+, ATP, ADP | 5 | 86 | 127 | 37 | 4 |
| 12 cofactors (+NAD(P)(H), CoA, O2, CO2) | 12 | 88 | 130 | 38 | 4 |
| best 12 of any (budget MILP) | 12 | – | 227 | – | – |
| singletons | 710 | 214 | 406 | 188 | 4 |
| singletons + 12 cofactors | 722 | 285 | 517 | 228 | 4 |
| dead ends | 787 | 433 | 697 | 260 | 4 |
| **minimum set (MILP, optimal, gap 0)** | **821** | **546** | **842** | **292** | **4** |
| ceiling (all 1,146) | 1146 | 546 | 842 | 292 | 4 |
| any of the sets above as consume-only sinks | – | 45 | 82 | 33 | 4 |

Notes on the table:

- There are no native or Rhea-transport reactions in `a`.
- "Best 12" is 82 + 145 validated. It is not proven optimal; the bound is 163.
- Full details are in `part-a-variants.csv` and `part-a.json`.

**Minimum: 821 sinks** unblock all 760 targets, so every membrane reaction
becomes flux-capable (`part-a-minimum-set.csv`).

- The set contains all 787 dead ends.
- It adds 34 metabolites that sit in short chains with no source, for example
  GSH/GSSG, CTP, dTTP, choline, VLDL remnant and fatty acids.
- Among the 12 cofactors, only Pi and O2 are in the set. Both are dead ends in
  `a`.

**Budget curve** (`pareto-a.json`; panel B of `sinks-figure.svg`):

| k sinks | 5 | 12 | 25 | 50 | 100 | 200 | 400 | 600 | 800 | 821 |
|---|---|---|---|---|---|---|---|---|---|---|
| Targets unblocked | 117 | 145 | 184 | 241 | 320 | 420 | 568 | 668 | 759 | 760 |

The last target costs about 35 sinks on its own. It is
`THG_mar05164_a_f8da913fe90f`, a lumped protein-synthesis reaction with 46
metabolites, most of them charged tRNAs.

**Why the membrane is blocked.**

- 838 of the 842 reactions in `a` use only `a` metabolites.
- Only 4 reactions link `a` to another compartment. All four are gap-fill PTRs:
  a bile-acid aldehyde (r↔a↔e) and VLDL remnant (r↔a↔v).
- When those 4 are closed, 78 of the 82 flux-capable `a` reactions **stay
  flux-capable**: 45 copies and 33 Human Database reactions
  (`part-a-island-flux-capable.txt`). In a closed subnetwork, flux of that kind
  can only be internal cycles.
  - Thirteen of these cycles are pairs of the same equation, written once
    irreversible and once reversible.
  - The rest are nucleotide-kinase and creatine-kinase loops.
- So the membrane is an island. Its 8.2% "flux-capable" share is loop flux, and
  real throughput is limited to the 4 PTRs.
- Consume-only sinks unblock nothing, even on all 1,146 metabolites, because
  nothing flows into `a`.
- Cofactor pools are not the bottleneck. The 12 cofactor sinks add 48 reactions.
  Each copied reaction needs its own substrates and products, so the minimum is
  close to one sink per blocked reaction.

## Energy and leaks (`energy/*.json`)

| Sink set | Biomass, default bounds | Biomass, exchanges closed + sinks | Protocol assay (all compartments) | Sink-aware assay: charged couples |
|---|---|---|---|---|
| none | 168.27 | 0 | pass (99 tested) | – |
| cofactors 5 | 168.27 | 0 | pass | ATP, CTP, GTP, UTP, ITP, all @a |
| cofactors 12 | 168.27 | 0 | pass | the above + NADH, NADPH @a |
| singletons | 168.27 | 0 | pass | NADH, NADPH, acetyl-CoA @a |
| dead ends / minimum | 168.27 | 0 | pass | ATP, CTP, GTP, UTP, ITP, NADH, NADPH, FADH2, acetyl-CoA, glutamate, all @a |

- The sinks do not change biomass and do not feed it from nothing.
- The protocol assay passes, as it must, because it closes the sinks.
- With the sinks open, membrane energy metabolites can be charged for free, but
  only **in `a`**. No other compartment's couple turns positive, because the
  island has no route out.
- If the membrane were later connected to the rest of the network by transports,
  these sinks would become real energy leaks.

## Part B: per compartment (`part-b-compartments.csv`, `part-b-origins.csv`)

Sinks are placed only on metabolites of the compartment. "All" means every
reaction touching the compartment; the split by origin is in
`part-b-origins.csv`. All minimum MILPs were solved to optimality (gap 0) and
validated: every target was unblocked.

| Compartment | Metabolites | Singletons / dead ends | Copies: fc base → singleton → dead-end → ceiling (of n) | All: fc base → singleton → dead-end → ceiling (of n) | Targets | **Min. sinks** | Top min. sinks (degree) |
|---|---|---|---|---|---|---|---|
| Cell membrane | 1146 | 710 / 787 | 45 → 214 → 433 → 546 (546) | 82 → 406 → 697 → 842 (842) | 760 | **821** | Pi, O2, UDP-galactose, H2O2 |
| Vesicle | 767 | 459 / 575 | 12 → 116 → 302 → 386 (386) | 17 → 194 → 400 → 489 (489) | 472 | **581** | Pi, ADP, GlcNAc, sulfate |
| Inner mitochondria | 727 | 467 / 500 | 50 → 183 → 200 → 491 (491) | 100 → 269 → 289 → 589 (596) | 489 | **518** | O2, ADP, glutamate, H2O2 |
| Nucleus | 1193 | 742 / 832 | 70 → 284 → 432 → 467 (467) | 309 → 736 → 949 → 995 (998) | 686 | **844** | GlcNAc, GalNAc, amino acids |
| Lysosome | 793 | 306 / 318 | 14 → 87 → 98 → 100 (100) | 586 → 806 → 842 → 845 (851) | 259 | **314** | NH3, PIP2, ethanolamine |
| Golgi | 777 | 351 / 372 | 55 → 148 → 174 → 180 (180) | 467 → 697 → 735 → 748 (758) | 281 | **373** | CMP, NAD+, NADP+ |
| Cytosol | 3869 | 896 / 959 | 59 → 109 → 164 → 166 (166) | 7532 → 8240 → 8383 → 8425 (8628) | 893 | **970** | tRNA(met), nitrate, cGAMP |
| Mitochondria | 1707 | 631 / 675 | 164 → 431 → 563 → 572 (572) | 1609 → 2050 → 2219 → 2239 (2251) | 630 | **683** | FADH2, Neu5Ac, thioredoxin |
| Extracellular | 2152 | 378 / 423 | 132 → 311 → 366 → 366 (366) | 4847 → 5093 → 5149 → 5310 (5384) | 463 | **551** | Na+, GS-conjugates, K+ |
| Endoplasmic reticulum | 2251 | 1015 / 1084 | 306 → 597 → 707 → 738 (738) | 1670 → 2395 → 2568 → 2612 (2626) | 942 | **1085** | amino acids (15 each) |
| Peroxisome | 917 | 304 / 328 | 160 → 274 → 292 → 302 (302) | 822 → 1051 → 1102 → 1123 (1125) | 301 | **341** | acetamidopropanal, C18:1-CoA |

What the per-compartment results show:

- Singletons make up most of every minimum set. For example, they are 878 of
  970 in the cytosol and 1009 of 1085 in the ER. The extracellular space has the
  fewest: 351 of 551, plus 155 metabolites that are not dead ends.
- In every compartment the minimum is 1.06–1.33 sinks per unblocked target.
- With the best 5 / 12 / 25 sinks, 15–117 / 30–148 / 50–184 targets are
  unblocked (`budget` in `part-b/<c>.json`; not proven optimal at 300 s).

**Global run** (`part-b-global.csv`, `part-b/global.json`):

| Sinks | Sinks added | Copies flux-capable (of 4,314) | Model flux-capable reactions, excl. sinks (of 19,514) |
|---|---|---|---|
| none | 0 | 1,067 | 13,276 |
| all singleton sinks | 6,259 | 2,763 | 17,287 |
| all dead-end sinks | 6,853 | 3,737 | 18,696 |

The membrane numbers in the global run are identical to the membrane-only run,
which again shows that the membrane is isolated.

## Caveats

- Sinks are a diagnostic, not a fix. Each one supplies or drains a metabolite
  without stoichiometric cost, so "flux-capable with sinks" means only that the
  reaction is not structurally isolated.
- The minimum counts a sink per metabolite. Missing transports are the
  biological reading. A single transport per metabolite (for example a↔e or
  a↔c) would need about the same number of reactions.
- Joint activation in the MILPs uses |v| ≥ 0.01. Two of the budget points
  (k = 400, 600) claimed 2 more targets than the exact check confirms. The
  validated counts are reported.
- For the dead-end-only candidate pool in Part A, one target could not be
  activated jointly at 0.01, and that MILP was solved in its soft form
  (`part-a.json` `minimum.dead_ends`).
- In `e`, sinks act like extra exchanges, and many `e` metabolites already have
  exchanges.
- The budget MILPs for small k hit their time limit (300–900 s). Their bounds
  are in the JSON.

## Files

| File | Contents |
|---|---|
| `sinklib.py` | Engine, origins, dead ends, MILPs |
| `part_a.py` | Part A, membrane, run locally (~8 min) → `part-a.json`, `part-a-*.csv/txt` |
| `part_b.py` | Part B, per compartment + global, run on rigs with 8 workers (~15 min) → `part-b/`, `part-b-*.csv` |
| `pareto.py` | Membrane budget curve → `pareto-a.json` |
| `energy.py` | Energy and leak checks → `energy/<set>.json` |
| `validate_engine.py` | Comparison with `consistency.blocked_reactions` → `validate-engine.json` |
| `plot_sinks.py` | `sinks-figure.svg`, `sinks-figure.pdf` |
| `logs/` | MILP and rigs logs |

The rigs runs were made in `~/analyses-20261216/sinks`. The inputs and src were
copied by tar, and their SHA-256 checksums were verified.
