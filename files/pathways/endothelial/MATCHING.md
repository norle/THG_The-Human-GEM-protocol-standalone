# Pathway metabolite matching against the THG reference

`config_glycocalyx_cytoskeleton_contractile.corrected.json` with `metabolite_id_database.json`, applied by `thg_protocol.pathway.implement_pathway`.

| Reference | Status | Compartments added | Metabolites added | Reactions added | Unmatched names |
|---|---|---|---:|---:|---|
| draft v3 (`runs/draft-v3-sgpr-fix-reference`) | validated | `gl` (`ck` already present as a β2 compartment) | 256 | 338 | none |
| draft v4 (`runs/draft-v4-reference`, `thg-reference.json` SHA-256 `3e4596b7…`) | validated | `ck`, `gl` (v4 has no `ck`) | 256 | 338 | none |
| draft v4, config after the v5 changes below | validated | `gl` | 220 | 307 | none |

The legacy `endoA_250917_3.json` input fails on `PAPS[c]`, which it does not name. That model is not a target.

A name that does not match fails the run and is listed in `errors`. It is never created as a new species (`tests/unit/test_pathway_configs.py`).

## v5 changes: proton balance and `ck` (2026-12-04)

`implement_pathway` now refuses a pathway reaction that is not mass- and
charge-balanced on the model's metabolites, and lists it in `imbalanced` with
its element and charge residual (products minus substrates). Applied to the v4
reference, the config had 142 imbalanced reactions, and MEMOTE's stoichiometric
consistency check left H+ unconserved in all 11 compartments.

Changes to `config_glycocalyx_cytoskeleton_contractile.corrected.json`:

1. **`ck` moved to `c`**, matching the v4 decision to drop `ck` from β2
   expansion. The `ck` compartment is removed and every `[ck]` term reads `[c]`.
   The 31 `T_*_c_ck` transports become `X[c] <=> X[c]` and are removed.
   The config's own `ck` definitions of the 20 amino acids, UDP-GlcNAc, PI4P
   and PIP2 are removed. Those definitions had different protonation from the
   Human-GEM pools: their `c`↔`ck` transports were each 1–2 H out, which was the
   source of the unconserved H+. The equations now use the model's cytosolic
   pools. PIP2 is named `phosphatidylinositol-4,5-bisphosphate` (MAM02736c). The
   seven protein placeholders (actin, tubulin, vimentin, myosin light chain and
   their modified forms) are kept, now in `c`. The full list is in
   `publication/manuscript/draft-v5-results/endothelial-balance/ck-move.json`.
2. **Myosin light chain phosphorylation balanced.** The phosphorylated form
   is `C771H1358N207O262PS7` (charge −16): R-OH → R-OPO3²⁻ loses one H.
   `R_Myosin_Contract` now produces 151 H+ (150 hydrolyses plus one kinase
   step), and its `Ca2+[c] → Ca2+[ck]` term, which netted to zero, is dropped.
3. **Twenty `*_Vesicle_Activation` reactions** (ATP + GTP → ADP + GDP + 2 Pi)
   gain 2 H2O on the left and 2 H+ on the right.
4. **102 lumped reactions are marked `"balance": "lumped"`.** These assemble
   or turn over glycocalyx and cytoskeleton macromolecules on placeholder
   polymer formulas (for example `HS_Chain_100`, chain fragments, fractional
   amino-acid sums), so they cannot balance element by element without
   redesigning those placeholders. They are reported in `imbalanced_lumped`
   and are not refused. Any imbalance without this marker fails the run.

Result on the v4 reference (Gurobi, MEMOTE stoichiometric consistency):

- Original config: inconsistent; H+ unconserved in 11 compartments.
- Changed config: consistent; no unconserved metabolites.
