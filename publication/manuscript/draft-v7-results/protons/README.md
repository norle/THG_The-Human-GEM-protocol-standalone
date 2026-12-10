# Proton and fractional-coefficient origins on v7 (plan Task 5)

Run on rigs-server (2026-12-10, step `protons` of `v7_analyses.sh`) via
`publication/manuscript/draft-v5-results/protons/measure.py` on the v7
reference export (`8ebe448cd7e8…`) against `runs/human211-patched/Human_211_patched.xml`.
Result in [`result.json`](result.json).

| Check | Category | v5 | v7 |
|---|---|---:|---:|
| Unusual protons | `native-inherited` | 61 | 61 |
| Unusual protons | `copy-inherits-parent` | 97 | 97 |
| Unusual protons | `new` (incl. Rhea) | 0 | **0** |
| **Unusual protons total** | | **158** | **158** |
| Fractional coefficients | `native-inherited` | 20 | 20 |
| Fractional coefficients | `copy-inherits-parent` | 2 | 2 |
| Fractional coefficients | `new` (incl. Rhea) | 0 | **0** |
| **Fractional coefficients total** | | **22** | **22** |

Every unusual-proton (158) and fractional-coefficient (22) flag in v7 traces
exclusively to native Human-GEM reactions or β2 copies inheriting their
parent's stoichiometry. None of the 272 added Rhea transports introduces a new
flag.
