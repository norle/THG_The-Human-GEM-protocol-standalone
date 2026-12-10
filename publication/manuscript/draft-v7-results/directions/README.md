# The 25 rule-based directions on v7: biomass reopening and Gibbs energies (plan Task 4)

The v7 `curate-directions` stage applied the exact same 25 rule-based
directions as v6 (12 O₂ oxygenation: 7 restricted, 5 reoriented; 13
phosphate/PPi hydrolysis: all 13 restricted; 0 reverted; no UniProt directions).

## Single-reaction biomass reopening

Run on rigs-server (2026-12-10, step `biomass-reopen` of `v7_analyses.sh`) via
[`biomass_reopen.py`](biomass_reopen.py) on `runs/draft-v7-reference`. Result in
[`biomass-reopen.json`](biomass-reopen.json).

- v7 default-bounds biomass optimum: **107.09** (`107.091424`)
- All 25 curated directions reopened: **124.94** (`124.939995`)
- Reopening any one of **four phosphatases** (`MAR02124`, `MAR02125`,
  `MAR02186`, `MAR04390`) immediately restores **124.94** (`124.939995`).
- Reopening any of the other 21 reactions leaves the optimum at **107.09**
  (`107.091424`).

## Gibbs energies (component contribution)

[`curated-deltag.csv`](curated-deltag.csv) filters the eQuilibrator 3.0
estimates from `draft-v5-results/directions/curated-deltag.csv` to the 25
rule-curated reactions (same β1 model and equations). Twelve of the 25 are
estimable and **all 12 are strongly favourable** (ΔrG′m from −31.8 to
−512.3 kJ/mol at 1 mM), including both CYP17A1 lyases (`MAR01960` −512.3,
`MAR01987` −510.7 kJ/mol) and all four biomass-restoring phosphatases
(`MAR02186` −130.6, `MAR02125` −46.9, `MAR02124` −45.1, `MAR04390`
−31.8 kJ/mol).
