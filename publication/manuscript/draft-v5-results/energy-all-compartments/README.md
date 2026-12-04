# Energy-generating cycles in every compartment (v5 plan Task 1)

`assay.py` runs the energy-cycle assay
(`thg_protocol.analysis.leakage.energy_generating_cycles`, MEMOTE's energy
couples) with `compartments="all"`. Each energy metabolite is assayed in each
compartment, using that compartment's own coupled pools and dissipation partners.
MEMOTE assays only the cytosol. It ran on rigs-server on 2026-12-04, with pinned
Gurobi and one process per model. The results are in `summary.json`.

```sh
python publication/manuscript/draft-v5-results/energy-all-compartments/assay.py \
  OUT_DIR v4=runs/draft-v4-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  patched=runs/human211-patched/Human_211_patched.xml
```

| | Patched Human-GEM 2.1.1 | v4 reference |
|---|---:|---:|
| SHA-256 | `04cb9de9…` | `3e4596b7…` |
| Assays (target × compartment) | 53 | 90 |
| Unsolved or ambiguous | 0 | 0 |
| Cycles, cytosol | 0 | 0 |
| Cycles, other compartments | 1 (`MNXM21@r`) | 6 (`MNXM3`, `MNXM63`, `MNXM51`, `MNXM121`, `MNXM423` in `a`; `MNXM21@r`) |

Tested targets and cycles per compartment, v4:

| Compartment | c | a | e | g | i | l | m | n | r | v | x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tested | 11 | 10 | 10 | 6 | 10 | 5 | 10 | 10 | 8 | 4 | 6 |
| Cycles | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |

**What the cycles are.**

- **The five `a` (cell membrane) cycles are β2 copies.** All of them use
  `THG_mar02125_a_3c0b92b481e2` and `THG_mar04635_a_688b6ada734f`. These are
  membrane copies of MAR02125, a reversible dTTP hydrolysis, and MAR04635. The
  v4 β2 expansion gate assayed only the cytosol, so it did not see them.
- **`MNXM21@r` (acetyl-CoA, ER) is inherited from Human-GEM.** The patched
  model has it too. A greedy search showed that two reversible CYP17A1 lyases,
  MAR01960 and MAR01987, are both needed. Each is an O2-consuming
  oxygenation written as reversible.

The `a` and `v` copy compartments contain only copies. Their pool partners come
from each metabolite's source compartment, and when a species has a single pool
in the compartment, that pool is used. Repeated origins count as one assay, not
as ambiguous.

These results led to two v5 changes:

- `beta2.energy_assay_compartments` and `gapfill.energy_assay_compartments`
  are set to `"all"`, so the β2 and gapfill gates and the export re-assay
  check every compartment.
- Direction curation runs before β2 (`../directions/`). It makes MAR02125 and
  both CYP17A1 lyases irreversible, so the copies inherit the curated
  direction.
