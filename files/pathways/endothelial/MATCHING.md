# Pathway metabolite matching against the THG reference

`config_glycocalyx_cytoskeleton_contractile.corrected.json` with `metabolite_id_database.json`, applied by `thg_protocol.pathway.implement_pathway`.

| Reference | Status | Compartments added | Metabolites added | Reactions added | Unmatched names |
|---|---|---|---:|---:|---|
| draft v3 (`runs/draft-v3-sgpr-fix-reference`) | validated | `gl` (`ck` already present as a β2 compartment) | 256 | 338 | none |
| draft v4 (`runs/draft-v4-reference`, `thg-reference.json` SHA-256 `3e4596b7…`) | validated | `ck`, `gl` (v4 has no `ck`) | 256 | 338 | none |

The legacy `endoA_250917_3.json` input fails on `PAPS[c]`, which it does not name. That model is not a target.

A name that does not match fails the run and is listed in `errors`. It is never created as a new species (`tests/unit/test_pathway_configs.py`).
