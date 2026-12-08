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

The `a` and `v` copy compartments contain only copies, so one chemical can have
several pools there, each copied from a different source pool. Every partner is
still a pool in the assayed compartment: the copy with the same source as the
carrier pool, otherwise a native pool, otherwise the compartment's only pool of
that chemical. An equation already assayed under another source counts once, not
as ambiguous.

These results led to two v5 changes:

- `beta2.energy_assay_compartments` and `gapfill.energy_assay_compartments`
  are set to `"all"`, so the β2 and gapfill gates and the export re-assay
  check every compartment.
- Direction curation runs before β2 (`../directions/`). It makes MAR02125 and
  both CYP17A1 lyases irreversible, so the copies inherit the curated
  direction.

**Naming.** In the manuscript, "v4 reference" is the *uncurated-direction THG
build (cytosol-gated)*, the ablation row of Table 1. "v5" is the curated THG
reference.

## Cycle mechanisms and witnesses

`witnesses.py` writes `cycle-witnesses.csv`: one row per reaction carrying flux
in the least-flux (pFBA) witness of each detected cycle, with flux, reversibility,
gene rule and equation. The assay caps internal fluxes at 1, so the maxima below
are in those normalized units. All are far above the `10⁻⁷` cutoff.

```sh
python publication/manuscript/draft-v5-results/energy-all-compartments/witnesses.py \
  OUT_CSV patched=patched.json=runs/human211-patched/Human_211_patched.xml \
  v4=v4.json=runs/draft-v4-reference/artifacts/export-reference/attempt-0001/thg-reference.json
```

| Model | Cycle | Maximum | Witness reactions | Core |
|---|---|---:|---:|---|
| Patched Human-GEM 2.1.1 | `MNXM21@r` (acetyl-CoA, ER) | 0.5 | 35 | `MAR01960` backwards + `MAR07936` forwards |
| v4 (uncurated) | `MNXM21@r` | 0.5 | 36 | `MAR01987` backwards + `MAR07938` forwards |
| v4 (uncurated) | `MNXM3@a` (ATP) | 1.0 | 2 | `MAR02125` copy backwards + `MAR04635` copy |
| v4 (uncurated) | `MNXM63@a`, `MNXM51@a`, `MNXM121@a`, `MNXM423@a` | 1.0 | 3 each | as ATP, plus that nucleotide's NDP kinase copy |

- **ER acetyl-CoA.** CYP17A1 has two lyase reactions per substrate in
  Human-GEM. One forms acetate and is written as reversible (`MAR01960` from
  17α-hydroxypregnenolone, `MAR01987` from 17α-hydroxyprogesterone). The other
  forms acetaldehyde and is irreversible (`MAR07936`, `MAR07938`). The
  reversible acetate lyase runs backwards (acetate + steroid + NADP⁺ + H₂O →
  17α-hydroxysteroid + NADPH + O₂), and the acetaldehyde lyase runs forwards.
  The net effect is acetate → acetaldehyde + ½ O₂, an uphill reduction that
  releases O₂. The acetaldehyde is oxidized again, which makes NADH. The NADH
  drives oxidative phosphorylation in mitochondria, and the ATP recharges
  acetyl-CoA through acetate–CoA ligase. The cycle runs through several
  compartments, but only the ER pool can be dissipated through it, because only
  there does the dissipation product (acetate) feed the backwards lyase. That
  is why the cytosolic acetyl-CoA assay does not detect it. Each pregnenolone
  or progesterone branch alone closes the cycle, so both acetate lyases must
  be curated.
- **Cell membrane.** The membrane copy of dTTP nucleotidohydrolase
  (`MAR02125`) runs backwards, dTDP + Pᵢ + H⁺ → dTTP + H₂O, which phosphorylates
  without an energy source. A membrane copy of an NDP kinase then passes the
  phosphate on to ADP (or CDP, GDP, UDP, IDP). The net effect is NDP + Pᵢ →
  NTP.

## Gate alone versus curation

`copy_ablation.py` (`copy-ablation.json`) reruns the all-compartment assay on
the v4 build with the membrane `MAR02125` copy removed (as an all-compartment
β2 gate would reject it) or restricted to hydrolysis (as pre-expansion curation
does through its parent).

| v4 build variant | Cycles |
|---|---|
| As built | 5 in `a` + `MNXM21@r` |
| `MAR02125` copy removed | `MNXM21@r` |
| `MAR02125` copy irreversible | `MNXM21@r` |

An all-compartment gate alone would have prevented the five membrane cycles,
but by discarding a localization-supported copy. It cannot remove the ER cycle,
which is in the input model. Curating the parent fixes both and keeps the copy.

## Downstream models (`downstream/`)

The same assay on the v5 reference and both downstream models, run locally on
2026-12-08 with pinned Gurobi 12.0.1 (`downstream/summary.json`, per-model
reports alongside):

```sh
python publication/manuscript/draft-v5-results/energy-all-compartments/assay.py OUT_DIR \
  v5=runs/draft-v5-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  lung=<draft-v5-lung-preserved export>/cell-specific-model.json \
  endothelial=<draft-v5-endothelial export>/cell-specific-model.json
```

| Model | SHA-256 | Assays | Unsolved / ambiguous | Cycles |
|---|---|---:|---:|---:|
| THG reference (v5) | `ed14dbba…` | 90 | 0 / 0 | 0 |
| Lung-informed (GIMME) | `6cc68e02…` | 90 | 0 / 0 | 0 |
| Endothelial + lung (GIMME) | `77a85414…` | 90 | 0 / 0 | 0 |

The per-compartment denominators are the same in all three. The glycocalyx `gl`
of the endothelial model holds no energy-carrier pool, so it adds no assay. The
lung and endothelial model files are copied from rigs-server
(`runs/draft-v5-lung-preserved`, `runs/draft-v5-endothelial`) and match the
checksums archived in `../lung-preserved/` and `../endothelial/`.
