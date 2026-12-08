# Draft v5 results

Status as of 2026-12-07. Plan:
[`docs/plans/2026-12-04-reference-v5-rhea-first.md`](../../../docs/plans/2026-12-04-reference-v5-rhea-first.md).
Reference replay: [`publication/ws1/draft-v5-reference.md`](../../ws1/draft-v5-reference.md).
Every result below was computed on the v5 reference export,
`thg-reference.json` (SHA-256 `ed14dbba…`), unless a row says otherwise. The
manuscript text built on these results is [`../draft-v3.md`](../draft-v3.md).

| Directory | What it holds | Plan step |
|---|---|---|
| [`energy-all-compartments/`](energy-all-compartments/) | Energy assay in every compartment: baseline on v4 and Human-GEM, cycle witnesses, copy ablation, and v5, lung and endothelial (2026-12-08) | Task 1 |
| [`directions/`](directions/) | Direction curation measured on the v4 β1 export; eQuilibrator ΔrG′ of the 60 curated directions (2026-12-08) | Task 1b |
| [`rhea-first/`](rhea-first/README.md) | Rhea placement on the v4 gapfill source, with and without | Task 3 |
| [`endothelial-balance/`](endothelial-balance/) | Moving the endothelial module's `ck` terms to `c` | Task 5 |
| [`quality/`](quality/README.md) | One validation pass, eight models; the biomass drop | Task 7 Step 1 |
| [`tasks/`](tasks/README.md) | VerifyModel, Essential and Full on the reference | Task 7 Step 2 |
| [`transport-arms/`](transport-arms/README.md) | PTR-only (v4) against Rhea-first (v5) | Task 7 Step 3 |
| [`lung-preserved/`](lung-preserved/README.md) | Lung GIMME, 604 samples; bile acid task trace | Task 7 Step 4 |
| [`endothelial/`](endothelial/README.md) | Endothelial model with the glycocalyx module | Task 7 Step 5 |
| [`memote/`](memote/README.md) | MEMOTE paired with patched Human-GEM, v4 and Build B | Task 7 Step 6 |
| [`protons/`](protons/README.md) | Origins of unusual-proton and fractional reactions | Task 7 Step 7 |

**Superseded in part by [`../draft-v6-results/`](../draft-v6-results/README.md):** on 2026-12-08 UniProt directions were dropped and the reference rebuilt as v6 (rules-only direction curation).

## v5 at a glance

| | Human-GEM input | v4 | v5 |
|---|---:|---:|---:|
| Reactions / metabolites / genes | 12,748 / 8,374 / 2,870 | 17,184 / 13,577 / 2,870 | 17,196 / 13,579 / 2,874 |
| Compartments | 9 | 11 | 11 |
| Biomass optimum | 124.87 | 124.94 | 107.09 |
| Copies carrying flux | – | 1,129 of 4,381 | 1,073 of 4,380 |
| Transports added (carrying flux) | – | 55 PTRs (55) | 54 PTRs (54) + 14 Rhea (13) |
| Blocked reactions | 1,257 | 4,379 | 4,448 |
| Energy assay | cytosol | cytosol | 90 pools in 11 compartments, no cycles |
| Full tasks passed | 255 / 257 | 254 / 257 (GLPK) | 254 / 257 (GLPK) |
| MEMOTE total (failed tests) | 0.6490 (88) | 0.6479 (88) | 0.6478 (91) |

- **Directions.** 60 reactions were made one-way before β2. This removes the
  reversible phosphatase routes behind v4's cell-membrane flux and behind the
  higher biomass optimum. The user decided on 2026-12-07 to keep the rule and
  report 107.09.
- **Rhea first.** It adds 14 human transports with experimental evidence and 4
  genes. It connects no blocked copy.
- **Lung.** 16,962 reactions kept. 251 of 255 mapped tasks pass. The four
  failures need the liver enzymes AKR1D1 and AKR1C4.
- **Endothelial.** The glycocalyx module adds 307 reactions, all carrying flux.
  Stoichiometric consistency now passes.
- **MEMOTE.** The score ties the input. The 3 extra failed tests are missing
  or malformed annotations on the 14 Rhea transports and their 4 new genes.
  Fixing them waits for the next rebuild.

## Where the full outputs are

- Reference run: `runs/draft-v5-reference/` (local and on rigs-server).
- Pipeline logs and step outputs: `runs/v5-rigs/` locally, `~/v5/` on
  rigs-server.
- Lung and endothelial run directories (8–9 GB each):
  `~/thg-standalone/runs/draft-v5-lung-preserved` and `draft-v5-endothelial`
  on rigs-server.
- MEMOTE snapshot HTML and logs: `/data/rmui0001/thg-memote-20261125.lAPK5D/`
  on rigs-server. The raw results are in `memote/`.
