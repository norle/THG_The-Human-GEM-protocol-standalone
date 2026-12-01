# Matched β2 metabolite-pool reuse experiment

The control is the completed November 30 corrected reference replay. The experimental arm starts from its checksum-verified GPR-resolved input and frozen expansion proposals. Reapplying the original plan must reproduce the archived pre-gapfill reaction IDs, stoichiometry and bounds. Inputs and their checksums, pool substitutions, exact duplicate reaction IDs and flux-capable copy IDs are recorded in [comparison.json](comparison.json).

For each planned metabolite copy, the experimental arm looks for the native Human-GEM ID with the same MAM stem and the destination compartment suffix. Reuse requires the same compartment, name, formula, known charge and standard InChI. ChEBI, KEGG compound and MetaNetX chemical annotations must agree when present on both entries. This retains the curated base pool identity and limits reuse to existing metabolites. It excludes structurally unresolved matches. It does not infer a transport reaction from chemical identity.

There were 1,014 substitutions affecting 1,250 of the 2,140 proposed reaction copies. After substitution, 29 proposed copies had the exact stoichiometry and bounds of another proposed copy, leaving 2,111 distinct new reactions. All 29 pairs were distinct in the original build. Seven pairs have differing gene rules in the archived proposals. The experiment counts each equivalent equation once for flux analysis. Gene-rule reconciliation is required before using this experimental model for transcriptomic reduction.

Gapfill uses the corrected reference's saved PTR parameters and the same Gurobi settings. The blocked-reaction check uses COBRApy with inherited exchange bounds, one process, and the publication tolerance of 1e-7. The experimental assay restricts the queried reactions to the retained β2 copies, while the full network constrains every optimization. Energy dissipation is tested under closed boundaries both before gapfill and on the reopened experimental export.

## Before gapfill

Four distinct copies were flux-capable in the corrected control and 243 in the experimental model. The closed-boundary assay found positive energy dissipation in all 11 testable targets in the experimental model, versus zero in the control. Both arms tested 11 of the 16 requested targets. The control tested 25 pool-specific equations and the experimental arm tested 11 after pool reuse. These counts describe target-level outcomes, not independent cycle mechanisms. [Experimental assays and witnesses](before-energy.json) · [Control assays](../energy/beta2.json)

The experimental ATP witness contains 24 reactions. Its only β2 copy is the endoplasmic reticulum placement of acetaldehyde:NAD+ oxidoreductase (parent MAR08357). It combines with 23 inherited reactions to sustain an ATP dissipation flux of 1.0 at closed boundaries. The maximum absolute stoichiometric residual of this recorded witness, including the ATP dissipation equation, is below 4 × 10⁻¹⁶. This identifies one sufficient route and leaves open the existence of alternative routes.

## Final comparison

| Measurement | Corrected control | Pool reuse |
|---|---:|---:|
| Distinct β2 copies | 2,140 | 2,111 |
| Flux-capable copies before gapfill | 4 | 243 |
| Flux-capable copies after gapfill | 9 (0.42%) | 252 (11.94%) |
| Previously blocked copies rescued by gapfill | 5 | 9 |
| Retained putative transfers | 177 | 88 |
| Energy targets with positive dissipation after gapfill | 0/11 tested | 11/11 tested |

The experimental gapfill gate rejected three transfers and returned a partial plan. All 243 copies capable of flux before gapfill remained capable after gapfill. Five energy targets lacked participants in both arms. Positive dissipation persisted for all 11 testable targets in the reopened experimental JSON. Keep the corrected control as the reference. Attribution of individual copy flux to productive metabolism requires further testing after the energy cycles are resolved. [Final energy assay](after-energy.json) · [Gate decisions](energy-gate.json) · [Control export audit](../energy/final-reference-validation.json)

Regenerate from the repository root in the publication solver environment:

```bash
PYTHONPATH=src OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 python publication/scripts/compare_beta2_pool_reuse.py
```
