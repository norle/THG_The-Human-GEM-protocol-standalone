# Energy-carrier transports into `a` and `v`: measured, not adopted

`gapfill.carrier_compartments` (commit `826bcfb`) lets gapfill pair the excluded energy carriers (ATP, NAD(P)H, H⁺ and relatives) across a membrane when one side is a listed compartment. The energy-cycle gate then rejects any such transport that charges a carrier for free.

**Measurement.** December 3, 2026, rigs-server. The gapfill workflow ran twice on the same β2 export, `runs/draft-v4-precheck/.../export-beta2/attempt-0001/thg-beta2-candidate.json`, with the draft v4 gapfill settings ([config](../ws1/draft-v4-reference-rigs.json)). The two runs differed only in `carrier_compartments`: `[]` (`runs/carrier-none`) and `["a", "v"]` (`runs/carrier-av`). [compare.py](carrier-transports/compare.py) · [result.json](carrier-transports/result.json)

| | `[]` | `["a", "v"]` |
|---|---:|---:|
| PTR candidates | 4,225 | 4,257 |
| Transports added | 55 | 55 (same IDs) |
| Inactive selections dropped | 0 | 0 |
| Rejected by the energy gate | 1 (`GAPFILL_PTR_MAM02530c_MAM02530m`, charges `MAM01261c`) | the same 1 |
| β2 copies blocked before → after gapfill | 3,306 → 3,252 | 3,306 → 3,252 |
| Blocked after, `a` / `v` | 464 / 374 | 464 / 374 |
| Gate | `warning`, energy gate `checked` | the same |
| Final energy assay | passed, 11 cytosolic pools tested, no cycles | the same |
| Exported model SHA-256 | `0ed2a0846d41587f…` | identical |

The 32 extra candidates are all type C: neither side is a dead end, so the pair only joins network components. They cover H⁺ (`MAM02039`) and four other carrier species between `a` or `v` and `c`, `e` or `r`. The sink-MILP selected none of them. The copies blocked in `a` and `v` are not blocked for want of a carrier pool. Their carrier metabolites already sit in the main network component, and what blocks them lies elsewhere.

The final assay still covers only the cytosol. `unassayed_pools` lists the carrier pools in other compartments, for example 10 ATP pools (`MNXM3`) and 10 NADPH pools (`MNXM6`). See `result.json`.

**Decision.** `carrier_compartments` is not set in the draft v4 config. The setting passes the plan's condition (gate `checked`, no remaining cycles), but it changes nothing in the model. Leaving it out keeps the published configuration free of an inert option. The option stays available with default `[]`.
