# Unusual-proton and fractional-coefficient reactions by origin (v5 plan Task 7 Step 7)

v4 problem 3 asked whether these validation flags come from THG itself or are
inherited. `measure.py` runs the validation's own `unusual_protons` and
`fractional_coefficients` checks, with no reference model, as in
`../quality/`. It then sorts each flagged reaction by origin (categories in
the script's docstring). Patched Human-GEM 2.1.1
(`runs/human211-patched/Human_211_patched.xml`) is the parent model. It ran
locally on 2026-12-07 on the v4 and v5 references.

```sh
python publication/manuscript/draft-v5-results/protons/measure.py \
  runs/draft-v5-reference/artifacts/export-reference/attempt-0001/thg-reference.json \
  runs/human211-patched/Human_211_patched.xml result-v5.json
```

| | v4 | v5 |
|---|---:|---:|
| Unusual protons, flagged | 158 | 158 |
| – native, inherited unchanged from Human-GEM | 61 | 61 |
| – β2 copy with its parent's stoichiometry | 97 | 97 |
| – not inherited | 0 | 0 |
| Fractional coefficients, flagged | 22 | 22 |
| – native, inherited unchanged | 20 | 20 |
| – β2 copy with its parent's stoichiometry | 2 | 2 |
| – not inherited | 0 | 0 |

Every flagged reaction is inherited. 61 unusual-proton and 20 fractional
reactions are Human-GEM's own (Human-GEM flags 61 and 20, `../quality/`). The
rise to 158 and 22 consists of β2 copies of those reactions in other
compartments. No gapfill, Rhea or THG-specific reaction is flagged. Direction
curation does not change the counts.

Per-reaction categories and parents are in `result-v4.json` and
`result-v5.json`.
