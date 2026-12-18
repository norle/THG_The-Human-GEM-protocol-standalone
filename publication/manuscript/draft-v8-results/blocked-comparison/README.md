# Blocked reactions across the Table 1 models (supplementary)

Supplementary figure, not for the main text:
[`supplementary-blocked-reactions.svg`](supplementary-blocked-reactions.svg) /
[`.pdf`](supplementary-blocked-reactions.pdf).

Run 2026-12-16 on rigs-server (`~/analyses-20261216/blocked`, 16 jobs × 2
Gurobi threads, all rc 0, 6–26 min per job). The per-run outputs (blocked IDs and the compartment key of
every reaction) are in [`raw/`](raw/) as gzipped JSON.

| File | Content |
|---|---|
| [`blocked_comparison.py`](blocked_comparison.py) | `run LABEL CONDITION OUT_DIR` (one model, one condition); `summarize OUT_DIR` |
| [`run_rigs.py`](run_rigs.py) | the launcher used on rigs (8 models × 2 conditions) |
| [`plot_blocked.py`](plot_blocked.py) | the figure, from `blocked-comparison.json` |
| [`blocked-comparison.json`](blocked-comparison.json) | totals, per-compartment counts, per-membrane-pair transport counts, SHA-256 of each model |
| [`blocked-comparison.csv`](blocked-comparison.csv) | long table: model, condition, compartment, reactions, blocked, percent_blocked |

Reproduce from the repo root (`PYTHONPATH=src`, env `thg_standalone`):

    python publication/manuscript/draft-v8-results/blocked-comparison/blocked_comparison.py summarize publication/manuscript/draft-v8-results/blocked-comparison/raw
    python publication/manuscript/draft-v8-results/blocked-comparison/plot_blocked.py

## Method

**Blocked call.** It is the same call as Table 1. Table 1's numbers come from
`draft-v4-results/quality/compare_versions.py` (v4 run for THG-2023, patched
Human-GEM 2.1.1 and the earlier build; `publication/ws1/v8_pipeline.sh` steps
`quality` and `quality-cell` for v8, lung and endothelial). That script runs
`validate_model(..., "final-standard")`, whose `flux-consistency` check is
`thg_protocol.analysis.consistency.blocked_reactions`. This function is
`cobra.flux_analysis.find_blocked_reactions(model, zero_cutoff=1e-4)`: an FBA
solution first discards reactions that already carry flux, then FVA runs at
`fraction_of_optimum=0` over the rest. A reaction is blocked if both its
minimum and maximum |flux| are below 1e-4. The solver is pinned with
`pin_solver()` from `publication/ws1/run_build.py` (Gurobi via optlang,
tolerance 1e-7, Feasibility/Optimality 1e-7, one process, two threads). Models
are loaded with `thg_protocol.validation.load_model` (COBRApy SBML/JSON
reader).

**Conditions.**

- `default`: bounds as stored in the model file (as in Table 1).
- `open`: every `model.boundary` reaction (exchange, demand, sink) set to
  [-1000, 1000] with MEMOTE's `memote.support.helpers.open_boundaries`. Internal
  bounds are unchanged.

**Compartment classes.** Boundary reactions (`model.boundary`, a single
metabolite) form their own class. A non-boundary reaction whose metabolites
are all in one compartment goes to that compartment (`reaction_compartment` of
`thg_protocol.validation`). A reaction that spans two or more compartments is
"Transport (multi-compartment)". The JSON keeps per-pair counts
(`transport_pairs`, e.g. `c+e`, `c+m`). Human-GEM letters and BiGG suffixes
share IDs: c cytosol, e extracellular, m mitochondria, i inner mitochondria
(Recon3D "inner mitochondrial compartment"), r ER, x peroxisome, l lysosome, g
Golgi, n nucleus. The THG models add a (cell membrane) and v (vesicle), and
the endothelial model adds gl (glycocalyx). In the Table 1 report's
`by_compartment`, boundary reactions fall under `e`. Here they are split off,
so e.g. v8 "Extracellular" 301 + boundary 156 = the report's `e` 457.

## Overall

| Model | Reactions | Boundary (uptake open by default) | Blocked, default | Blocked, all boundaries open | Table 1 |
|---|---:|---:|---:|---:|---:|
| THG-2023 | 20,677 | 1,665 (1,665) | 5,022 (24.3%) | 5,022 | 5,022 ✓ |
| Human1 2022-06-21 | 13,070 | 1,665 (1,665) | 1,186 (9.1%) | 1,186 | — |
| Patched Human-GEM 2.1.1 | 12,748 | 1,654 (1,654) | 1,257 (9.9%) | 1,257 | 1,257 ✓ |
| Recon3D (BiGG) | 10,600 | 1,806 (1,655) | 0 (0.0%) | 0 | — |
| Earlier THG build, uncurated directions (v4) | 17,184 | 1,654 (1,654) | 4,379 (25.5%) | 4,379 | 4,379 ✓ |
| THG reference (updated, v8) | 19,514 | 1,654 (1,654) | 6,238 (32.0%) | 6,238 | 6,238 ✓ |
| Lung (THG) | 19,209 | 1,654 (1,654) | 6,578 (34.2%) | 6,578 | 6,578 ✓ |
| Lung + endothelial module (THG) | 19,516 | 1,714 (1,654) | 6,571 (33.7%) | 6,571 | 6,571 ✓ |

All six Table 1 values are reproduced. For v8, lung and endothelial, the
blocked ID sets are identical to the `flux-consistency` lists in
`runs/v8-rigs/compare*/`. The earlier uncurated build is v4
(`runs/draft-v4-reference/.../thg-reference.json`, SHA-256 `3e4596b7…`, 17,184
reactions), as in `draft-v4-results/quality/version-comparison.json`.

**The two conditions give identical blocked sets for every model** (0
reactions unblocked by opening, 0 newly blocked). Every Human-GEM-derived model
already has all its exchange reactions open ([-1000, 1000]) by default. In
Recon3D (BiGG), all 1,560 `EX_` exchanges and 92 of 101 `SK_` sinks are open
for uptake. Opening the remaining demands and sinks (151 in Recon3D; the 60
endothelial pathway demands) adds no flux-capable reaction. The difference to
Recon3D is therefore not a medium effect under this test. FVA at
`fraction_of_optimum=0` does not enforce the biomass objective, so the
different biomass reaction does not matter either. The optimum under default
bounds is 755.0 in Recon3D (823.2 with all boundaries open), 124.87 in patched
Human-GEM 2.1.1 and 168.27 in v8.

**Recon3D sensitivity check (not in the figure).** Recon3D has 0 blocked
reactions. Its 101 `SK_` sink reactions supply or remove metabolites that would
otherwise be dead ends. With those sinks closed ([0, 0]; local run, Gurobi,
four FVA processes, `raw/recon3d.sinks-closed.blocked.json`), 183 reactions are
blocked: the 101 closed sinks and 82 others (26 ER, 21 transports, 15
boundary, 15 cytosol, 5 mitochondria). This fits with the BiGG Recon3D model
being a flux-consistent network, but that was not checked against the
Recon3D paper here. The Human-GEM models have no sink reactions.

## Per compartment (default bounds = open; blocked / reactions, % blocked)

| Compartment | THG-2023 | Human1 2022 | HG 2.1.1 patched | Recon3D | Earlier THG (v4) | THG ref. (v8) | Lung | Lung + endo |
|---|---|---|---|---|---|---|---|---|
| Cytosol | 1,174/5,873 (20.0%) | 498/3,329 (15.0%) | 497/3,269 (15.2%) | 0/2,241 | 581/3,460 (16.8%) | 843/3,788 (22.2%) | 975/3,734 (26.1%) | 975/3,746 (26.0%) |
| Extracellular | 635/1,368 (46.4%) | 0/165 | 0/162 | 0/242 | 234/528 (44.3%) | 301/599 (50.2%) | 298/591 (50.4%) | 298/591 (50.4%) |
| Mitochondria | 528/1,813 (29.1%) | 93/983 (9.5%) | 95/925 (10.3%) | 0/757 | 488/1,513 (32.2%) | 596/1,640 (36.3%) | 646/1,637 (39.5%) | 646/1,637 (39.5%) |
| Inner mitochondria | — | — | — | — | 442/491 (90.0%) | 488/540 (90.4%) | 488/540 (90.4%) | 488/540 (90.4%) |
| Endoplasmic reticulum | 581/1,601 (36.3%) | 107/842 (12.7%) | 142/860 (16.5%) | 0/532 | 559/1,609 (34.7%) | 918/2,076 (44.2%) | 960/2,028 (47.3%) | 957/2,044 (46.8%) |
| Peroxisome | 282/965 (29.2%) | 71/490 (14.5%) | 69/473 (14.6%) | 0/314 | 195/782 (24.9%) | 297/900 (33.0%) | 358/895 (40.0%) | 358/895 (40.0%) |
| Lysosome | 141/463 (30.4%) | 27/320 (8.4%) | 25/314 (8.0%) | 0/203 | 111/414 (26.8%) | 222/543 (40.9%) | 223/540 (41.3%) | 223/540 (41.3%) |
| Golgi | 436/773 (56.4%) | 24/286 (8.4%) | 35/293 (11.9%) | 0/194 | 163/476 (34.2%) | 260/588 (44.2%) | 262/585 (44.8%) | 262/620 (42.3%) |
| Nucleus | 930/1,307 (71.2%) | 29/139 (20.9%) | 42/152 (27.6%) | 0/81 | 440/621 (70.8%) | 671/896 (74.9%) | 680/892 (76.2%) | 680/892 (76.2%) |
| Cell membrane | — | — | — | — | 464/549 (84.5%) | 760/838 (90.7%) | 745/823 (90.5%) | 745/823 (90.5%) |
| Vesicle | — | — | — | — | 374/386 (96.9%) | 465/477 (97.5%) | 454/466 (97.4%) | 454/466 (97.4%) |
| Glycocalyx | — | — | — | — | — | — | — | 0/5 |
| Transport (multi-compartment) | 156/4,849 (3.2%) | 172/4,851 (3.5%) | 189/4,646 (4.1%) | 0/4,230 | 168/4,701 (3.6%) | 261/4,975 (5.2%) | 317/4,824 (6.6%) | 314/5,003 (6.3%) |
| Boundary | 159/1,665 (9.6%) | 165/1,665 (9.9%) | 163/1,654 (9.8%) | 0/1,806 | 160/1,654 (9.7%) | 156/1,654 (9.4%) | 172/1,654 (10.4%) | 171/1,714 (10.0%) |

"—": the model has no single-compartment reaction there. In Human-GEM, `i`
holds only two metabolites, which are used by transports. The largest blocked
transport pair is `c+e` in every model with blocked transports (36–83). In v8
it is followed by `c+l` (40/243) and `c+m` (37/544), and in lung and
endothelial by `c+m` (51) and `c+r` (50).

## Interpretation

- **Blocked reactions sit in the compartments that compartment expansion
  creates or enlarges.** Patched Human-GEM 2.1.1 has 8–17% blocked in most
  organelles (nucleus 28%) and 0% in the extracellular space. The THG builds (v4, v8, lung,
  endothelial) have 90% blocked in the new inner-mitochondria reactions, 85–91%
  in cell membrane and about 97% in vesicle. They also have 71–76% in nucleus,
  42–47% in ER and Golgi, and 44–50% extracellular. In THG-2023, the share is
  also high in nucleus (71%), Golgi (56%) and extracellular (46%). Most reaction
  copies placed in a new compartment lack transport routes for their substrates
  or products. This agrees with the copy flux-capability numbers in the
  evidence audit (1,067/4,314 copies flux-capable in v8).
- **Native-like compartments change much less.** Cytosol is 15% in Human-GEM
  and 22% in v8, and transports are 4.1% and 5.2%. The boundary share stays
  at about 10% in all Human-GEM-derived models.
- **v4 → v8 (+1,859 blocked):** largest increases in ER (+359), cell membrane
  (+296), cytosol (+262) and nucleus (+231). The increase is largely from the
  Human Database reactions on created pools (1,731 of 2,123 blocked, per the
  evidence audit). Those reactions are counted in their compartments here.
- **Lung/endothelial vs. v8 (+340/+333):** extraction removes reactions that
  had kept others flux-capable. The increase is in cytosol (+132), peroxisome
  (+61), transports (+56), mitochondria (+50) and ER (+42).
- **Recon3D (0) is not a like-for-like comparison.** It carries 101 sink
  reactions (92 open for uptake), and it is likely distributed as a
  flux-consistent network (not verified). Closing the sinks
  leaves 82 internal or exchange reactions blocked (0.8%).
- The THG builds keep blocked copies rather than pruning them, which raises
  their counts relative to curated, pruned networks. The flux test does not penalise loop-only flux, so a reaction that
  only cycles counts as flux-capable (the energy-cycle assay covers this
  separately).

## Discrepancies with Table 1

None in the counts: all six reported values are reproduced exactly. Two notes
for the Table 1 text:

1. The caption says that "—" for Recon3D reflects "a different biomass
   objective and default medium". For blocked reactions, neither applies.
   Recon3D's exchanges are open by default as in Human-GEM, and the test does
   not use the objective. Recon3D could take the value **0** (with the sink
   caveat above), and Human1 2022-06-21 could take **1,186**.
2. Opening all boundaries changes nothing for any model, so a single Blocked
   column is sufficient.
