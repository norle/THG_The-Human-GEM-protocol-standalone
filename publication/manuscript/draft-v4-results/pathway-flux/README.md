# Endothelial pathway flux on the v4 reference

`measure.py` applies the corrected contractile config
(`files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json`)
to `runs/draft-v4-reference/.../thg-reference.json` (SHA-256 `3e4596b7…`) and
runs `find_blocked_reactions` (zero cutoff 1e-4, Gurobi) over the 338 added
reactions. Result in `result.json`:

| kind | added | flux-capable |
|---|---:|---:|
| demands (`DM_`) | 60 | 60 |
| transports (`T_`) | 103 | 103 |
| other reactions | 175 | 175 |

The config connects itself on v4: no pathway gapfill stage is needed (plan
Task 10 Step 5). The legacy README reported 4 of 4 cytoskeleton demands
functional; all four (`DM_Actin_Complex`, `DM_MyosinLC`, `DM_Tubulin`,
`DM_Vimentin_GlcNAc`) carry flux here too.
