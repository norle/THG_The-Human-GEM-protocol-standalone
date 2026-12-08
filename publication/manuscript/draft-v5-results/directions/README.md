# Direction curation on the v4 β1 export (v5 plan Task 1b)

`measure.py` runs `thg_protocol.curation.directions.curate_directions` on the
v4 β1 export, outside the workflow. The settings are those of the v5
`curate-directions` stage:

- rules `oxygenation` and `phosphate-hydrolysis`;
- frozen UniProt physiological directions joined to Rhea
  (`configs/direction-evidence.json`, 2,848 Rhea reactions);
- the biomass and Essential-task gate;
- the all-compartment energy assay before and after.

It ran on rigs-server on 2026-12-04 in 257 s, at commit `a238589`. The report is
`beta1-curation.json`.

```sh
python publication/manuscript/draft-v5-results/directions/measure.py \
  runs/draft-v4-reference/artifacts/export-beta1/attempt-0001/thg-beta1-candidate.json \
  configs/direction-evidence.json files/metabolic_tasks/metabolicTasks_Essential.txt OUT_JSON
```

| | Count |
|---|---:|
| Reactions made irreversible | 60 |
| – O2-consuming oxygenation (rule) | 12 |
| – phosphate or pyrophosphate hydrolysis (rule) | 13 |
| – UniProt physiological direction, all proteins agree | 35 |
| of which written backwards and reoriented | 20 |
| Skipped: UniProt orientation could not be matched to the equation | 10 |
| Reverted by the biomass or task gate | 0 |
| Essential tasks failing before / after | 0 / 0 |
| Energy cycles before (all compartments) | `MNXM21@r` |
| Energy cycles after | none |

The rules leave out any reaction that moves H+ or Na+ between compartments,
because a gradient can drive it either way. A UniProt direction is applied only
when every protein in the reaction's gene rule has the same single direction for
that Rhea reaction. Each applied change records its evidence in the report:

- the rule;
- or, for UniProt, each accession with its direction and evidence codes.

**Why direction, not balance.** An energy-generating cycle needs no unbalanced
reaction. Fritzemeier et al. (2017) found most of them in fully balanced models,
where reversible reactions run against their thermodynamic direction. The
`MNXM21@r` cycle runs through two balanced reactions, MAR01960 and MAR01987
(CYP17A1). Both consume O2 and are written as reversible. Fixing their
direction removes the cycle. Mass or charge balancing would not.

MAR02125 (dTTP hydrolysis) is made irreversible here too. In v4 its membrane
copy drove the five cell-membrane cycles (`../energy-all-compartments/`). In
v5, β2 copies inherit the curated direction.

**Correction.** The first measurement (65 applied) restricted the O2 exchange
MAR09048 to secretion, because it has O2 on one side only. That closed O2
uptake. Biomass and the Essential tasks did not catch it: with O2 uptake closed,
the model still reaches the same biomass through superoxide uptake and
oxygenases running backwards. The final code review found it.
Boundary reactions are now never touched.

A UniProt direction now also needs every annotated protein to state that
direction. A protein with the activity but no direction blocks the change.
Both fixes are in commit `a238589`, and the figures above are from the rerun.
The first v5 build was stopped and restarted on the fixed code.

## Thermodynamic check of the curated directions

`deltag.py` estimates ΔrG'° and ΔrG'm (1 mM reactants) in the curated direction
for all 60 reactions, using component contribution (equilibrator-api 0.8.1,
equilibrator-cache 0.8.1.post1; pH 7.5, ionic strength 0.25 M, pMg 3,
298.15 K). Metabolites are mapped through their MetaNetX, ChEBI or KEGG
annotation. The verdict uses ΔrG'm ± 1.96σ. It runs in a separate conda env
(`equilibrator`) because thg_standalone has no equilibrator-api. The output is
`curated-deltag.csv`.

```sh
python publication/manuscript/draft-v5-results/directions/deltag.py \
  publication/manuscript/draft-v5-results/directions/beta1-curation.json \
  runs/draft-v4-reference/artifacts/export-beta1/attempt-0001/thg-beta1-candidate.json OUT_CSV
```

| Source | Favourable | Uncertain | Unfavourable at 1 mM | Not estimable |
|---|---:|---:|---:|---:|
| O2-consuming oxygenation (12) | 5 | 0 | 0 | 7 |
| Phosphate/PPi hydrolysis (13) | 7 | 0 | 0 | 6 |
| UniProt via Rhea (35) | 12 | 6 | 6 | 11 |
| **All (60)** | **24** | **6** | **6** | **24** |

- **Every estimable rule-based direction is favourable.** ΔrG'm ranges from
  −31.8 to −512.3 kJ/mol. This includes the four biomass phosphatases
  (`MAR02124` −45.1, `MAR02125` −46.9, `MAR02186` −130.6 and `MAR04390` −31.8)
  and both CYP17A1 acetate lyases (`MAR01960` −512.3 and `MAR01987` −510.7).
- **Not estimable (24).** Reasons are an unmapped metabolite, a mapped equation
  that does not balance (generic lipids, proteins and cobalamin cofactors), two
  isomers that component contribution cannot tell apart (the two enoyl-CoA
  isomerases), or σ above 1000 kJ/mol. That last value is eQuilibrator's marker
  for a group it cannot decompose. `MAR03481` is the only transmembrane
  reaction (ATP-driven phytanoyl-CoA import into the peroxisome). It is among
  these, because of phytanoyl-CoA.
- **Near equilibrium or uphill at 1 mM (12, all UniProt).** Six have a
  confidence interval spanning zero: three carnitine O-acetyltransferase
  reactions (−0.8), uridine phosphorylase (+1.2), a pregnanedione 5α-reductase
  (−14.3 ± 8.0) and a prostaglandin 15-oxidoreductase (−2.4). Six are uphill
  by +4.1 to +13.1 kJ/mol: PGD2 and DHT aldo-keto reductases (`MAR01329` and
  `MAR01978`, +4.1), MTHFD NADP⁺ dehydrogenase (`MAR04442` and `MAR04444`,
  +6.5), thymidine phosphorylase on deoxyuridine (`MAR04680`, +4.8) and AIR
  carboxylase (`MAR04804`, +13.1). A 5- to 200-fold concentration ratio is
  enough to drive any of these. UniProt states that physiological direction,
  but in vivo these reactions are set by mass action, and some (MTHFD1,
  carnitine acetyltransferase) are known to run either way depending on cell
  state. None closes a cycle, and none fails the biomass or Essential gate.

## Why UniProt gives these directions (near-equilibrium and uphill set)

**Evidence behind the 35 UniProt directions.** In the frozen evidence, only 7
directions have experimental support (`ECO:0000269`). The other 28 rest on
curator inference (`ECO:0000305`) or on similarity to another protein
(`ECO:0000250`). The curation takes any of these codes.

For the 12 reactions that `deltag.py` calls uncertain or unfavourable, the
UniProt entries (fetched 2026-12-08) all have the same structure:

- The catalytic activity is experimental (`ECO:0000269`), almost always an in
  vitro enzyme assay.
- The physiological direction is `ECO:0000305` and cites the same papers. In
  effect it records the direction that was assayed, or the pathway the curator
  places the enzyme in. No cited paper measured the direction of flux in cells.

PAICS is the exception: its direction is experimental (Pelet et al. 2019,
PMID 31600779).

**Cellular redox ratios.** At 1 mM the NAD(P)⁺:NAD(P)H ratio is 1:1. In cells
it is far from that. `near_equilibrium.py` (`near-equilibrium.csv`) recomputes
ΔrG' with literature free-cofactor ratios: cytosolic NADPH/NADP⁺ 100 and
NAD⁺/NADH 700; mitochondrial NAD⁺/NADH 8 (Veech et al. 1969; Williamson et al.
1967). ER and peroxisome take the cytosolic values.

| Reaction(s) | Enzyme (UniProt) | Curated direction | ΔrG'm (1 mM) | ΔrG' (cellular) | Cited for direction | Assessment |
|---|---|---|---:|---:|---|---|
| `MAR01329` (c) | AKR1C3 (P42330) | PGD2 + NADPH → 11β-PGF2α | +4.1 | **−13.0** | in vitro PGF synthase (Suzuki-Yamamoto 1999 and four others) | Correct. The 1 mM flag is an artifact of the 1:1 ratio. |
| `MAR01978` (c) | AKR1C4 (P17516) | DHT + NADPH → 3α-diol | +4.1 | **−13.0** | in vitro (Penning 2000 and others) | Correct (hepatic DHT inactivation). |
| `MAR02002` (c) | SRD5A1/2 (P18405, P31213) | progesterone + NADPH → 5α-DHP | −14.3 | **−31.4** | in vitro (Andersson 1990; Makridakis 2000) | Correct; no reverse 5α-reductase activity is known. |
| `MAR04442` (c), `MAR04444` (m) | MTHFD1 (P11586) | methylene-THF + NADP⁺ → methenyl-THF + NADPH | +6.5 | **+23.7** | domain expression in *E. coli* (Hum 1991) | **Doubtful.** Uphill at cellular NADPH/NADP⁺. In proliferating cells, cytosolic MTHFD1 commonly runs reductively, formate → methylene-THF (Ducker et al. 2016, Cell Metab 23:1140). MTHFD1 is cytosolic, yet its annotation also set the mitochondrial copy's direction. |
| `MAR08546` (c) | CBR1 (P16152) | PGE1 + NADP⁺ → 15-oxo-PGE1 + NADPH | −2.4 | **+14.7** | purification of an "NADPH-dependent carbonyl reductase" (Wermuth 1981) | **Doubtful.** Uphill in the cytosol, and the cited paper characterizes the enzyme as a reductase. Prostaglandin 15-oxidation in vivo is attributed to NAD⁺-dependent HPGD. |
| `MAR02593` (m), `MAR02780` (r), `MAR03030` (x) | CRAT (P43155) | acetyl-CoA + carnitine → acetylcarnitine + CoA | −0.8 | −0.8 | crystal structure and carnitine binding (Govindasamy 2004) | Peroxisomal (`x`) export direction is fine. **Mitochondrial is doubtful:** CRAT is freely reversible, and mitochondria must also convert imported (e.g. peroxisome-derived) acetylcarnitine back to acetyl-CoA. |
| `MAR04579`, `MAR04680` (c) | UPP1/UPP2 (Q16831, O95045) | (deoxy)uridine + Pᵢ → (deoxy)ribose-1-P + uracil | +1.2, +4.8 | same | cloning and expression papers (Watanabe 1995; Johansson 2003; Pontis 1961) | Plausible. The catabolic role is standard, and uracil removal by DPYD pulls the reaction. |
| `MAR04804` (c) | PAICS (P22234) | AIR + CO₂ → CAIR | +13.1 | +12.6 | **experimental** (Pelet 2019) | Correct. Purine synthesis requires it, and SAICAR synthetase (the same bifunctional enzyme) pulls it. |

**Consequence of reopening.** With `MAR04442`, `MAR04444`, `MAR08546` and all
three CRAT reactions reopened, alone or together, on the v5 reference:

- the default-bounds biomass optimum stays at 107.09;
- the all-compartment assay still finds 0/90 cycles.

These closures therefore do nothing for cycles or biomass. They only remove
flux routes. The cytosolic MTHFD1, CBR1 and mitochondrial CRAT closures are
candidates to reverse in the next build.

## Do the UniProt directions matter at all?

`reopen_uniprot.py` (`reopen-uniprot.json`) reopens, on the v5 reference, every
reaction whose direction came from UniProt (35 parents plus their β2 copies,
51 reactions in all), and separately only the 28 without experimental evidence
(40 reactions).

| Reopened | Biomass | All-compartment cycles |
|---|---:|---:|
| Nothing (v5) | 107.09 | 0/90 |
| All 35 UniProt directions | 107.09 | 0/90 |
| The 28 non-experimental ones | 107.09 | 0/90 |

```sh
python publication/manuscript/draft-v5-results/directions/reopen_uniprot.py \
  publication/manuscript/draft-v5-results/directions/beta1-curation.json \
  runs/draft-v5-reference/artifacts/export-reference/attempt-0001/thg-reference.json OUT_JSON
```

The UniProt layer contributes nothing to the cycle or biomass results; the two
chemistry rules carry all of them. **Decision (2026-12-08):** UniProt
directions are removed from the reference build. Direction curation keeps
only the oxygenation and phosphate-hydrolysis rules. The rebuild is v6
(`../../draft-v6-results/`).
