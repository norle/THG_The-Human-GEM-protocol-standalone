# Source of the endothelial pathway configs

Copied unchanged from MarindeMasLab/THG_The-Human-GEM-protocol, branch `repo-organization-2025_update`, commit `fea162edcce8a746114ccfe0f8a3632e0e02c509`:

- `implement_pathway/config/*.json`: the 3 combined configs
- `implement_pathway/config/pathway-specific/*.json`: 17 pathway-specific configs
- `implement_pathway/data/metabolite_id_database.json`

Each file's SHA-256 was checked against `git show` of that commit on December 3, 2026. The `model.base` and `model.output` paths inside the configs point to legacy files. `implement_pathway` ignores them, because the caller supplies the model.

## One corrected file

`config_glycocalyx_cytoskeleton_contractile.corrected.json` is the contractile config with one character change. In `R_Myosin_Contract`, a `+` is inserted between `151 ATP[ck]` and `150 H2O[ck]`. This is the endothelial default.

The legacy parser (`functions/pathway_builder.py`, `parse_universal_reaction`) read `151 ATP[ck] 150 H2O[ck]` as one species named `ATP[ck] 150 H2O`. It found no such metabolite and skipped the term with a warning. So the legacy endothelial models carry `R_Myosin_Contract` without ATP or H2O: myosin light chain[ck] + Ca2+[c] → phosphorylated myosin light chain[ck] + 151 ADP[ck] + 150 phosphate[ck] + 150 H+[ck] + Ca2+[ck]. That reaction creates ADP, phosphate and protons from nothing. This was checked in `endoA_251210_transcriptomics.json` and `endoA_251219.json`. The standalone parser rejects the uncorrected equation (`tests/unit/test_pathway_configs.py`).

## Legacy lineage

Measured from the model files in `endothelial_gem/models/`:

1. THG β → gapfill → `after_phase3_251208` (24,042 reactions). Its `ck` and `cj` reactions are β2 GO-based copies, not pathway reactions. None of its reaction IDs appear in any pathway config.
2. `01_merge_compartments.py` merges `ck`→`c` and `cj`→`a`, giving `after_phase3_251208_combined_compartments` (23,974 reactions, no `ck`).
3. `config_glycocalyx_cytoskeleton_contractile.json` is applied. `endoA_251210_transcriptomics` (14,971 reactions) and `endoA_251219` (14,722) contain 337 of its 338 reactions, all except `R_Actin_Remodel`, and its `ck` and `gl` compartments. They contain no reaction from the notebooks that is not in that config.
4. 115 further `TRANS_` transports appear. None touch `ck` or `gl`. The pathway connects through its own 103 `T_` transports and 60 `DM_` demands.
5. GIMME on GTEx lung → 14,971 reactions → EC bounds.

**`R_Actin_Remodel`:** ATP[ck] + H2O[ck] → ADP[ck] + phosphate[ck] + H+[ck], no GPR. It is absent from both legacy models. Neither model contains a reaction with that signature in `ck` under another ID. The legacy builder skips a configured reaction only when its exact ID already exists. Both available models are post-GIMME, and no pre-GIMME pathway model is kept, so whether GIMME removed it or it was never added cannot be settled from these files.

## SHA-256

```
affecaa197eff5b6a006c23d5ba6dbca3023496de31c7afad3be7beed38b3fe0  config_glycocalyx_cytoskeleton.json
6932ae386975ec990f3f456197fa9a9c0d64349e81edd96e51337b4d12dbc1b0  config_glycocalyx_cytoskeleton_contractile.corrected.json
b8435a8e3605120b6c45aa3c2504d4115f3d146c685fc60f0138ef271e3a5586  config_glycocalyx_cytoskeleton_contractile.json
cdc2f487b6e80d2ce90defc74eb6651aca04ac8dde78339502315753e9e6f951  config_glycocalyx_pg.json
6968483eb82e359a0b97d4476ed334e615ab9a0cce6c2ec64b5af586682830b5  metabolite_id_database.json
82eb4d378db24722cdc3d16e4b172e007ed385c7e9ab8641ea3e46dd0f34bade  pathway-specific/config_aggrecan_cs.json
eeb02dace227f6f463d974dfa4dcf104ac3af87401b255421e1138a2838e8e58  pathway-specific/config_betaglycan_hs.json
a2e5f7d90d3d40738a51e9e2650897c47fe6d0fcd205ed7cd44ccef1b9511593  pathway-specific/config_biglycan_cs.json
beb0d4af8629710798032b9c20a339eaa12caeb4d48bd1de352ab9ab776ec7f3  pathway-specific/config_cytoskeleton.json
be887b2a0e02c91f4bfa656a65a14ab8af568fa2dc09e092a2f9a8b1cbfc2d02  pathway-specific/config_decorin_cs.json
28b5657d7ef40a6552ebb6544da610f1ab5804d7c0e86ac9f687f4d683878d02  pathway-specific/config_fibromodulin_ks.json
3b5de52d7ea55cf0e58e020b2e381edc3308e87c102e0b9004261557569c4ca0  pathway-specific/config_glypican1_hs.json
3ff0f7a99959c083c98f535b9396f95a87e10370632076098b0d378807403bcd  pathway-specific/config_hyaluronan.json
b8696609b1da0976f452cc031d8b88f7e4f06e5057a0c4764cc25115ea108bd4  pathway-specific/config_lumican_ks.json
f1ab3166215c290426ff713648405904c4ae8eb2144cdfbc4e64d18f823c1e0a  pathway-specific/config_ng2_cs.json
094cc102909ed4ae5e1603cfda41e4c075daca6f60b1d93a5d0669db86d53523  pathway-specific/config_perlecan_hs.json
28eb25becc2eb57db377055ac9ada29a8528914397b43effa73c2fd51072b563  pathway-specific/config_serglycin_cs.json
b3f0eb54ae6692b429eb55e65680337a43d62ab0a3eff814551a4c82070bf69c  pathway-specific/config_syndecan1_cs.json
27e34932b455564966523660b17b4f253331e7e932a106c4560ff4a77b10b133  pathway-specific/config_syndecan1_hs.json
b4f61f7797f946cf1d53ce43ace925c3867637aa8a92840a4a1f2c242d712994  pathway-specific/config_syndecan2_hs.json
f09be0fa8674e09cb681d77a99e9ffff6af00e3381e8e9b3a1735a067f5fcdc7  pathway-specific/config_syndecan4_hs.json
8cdba57e88b89791bc36237264077756e4fbeb77e3f9a86fb93e25dcae16a9f0  pathway-specific/config_versican_cs.json
```
