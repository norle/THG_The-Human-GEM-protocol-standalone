# Bulk lung model on the v7 reference (plan Task 6)

Step `lung` of the v7 pipeline (rigs-server, 2026-12-09) on the v7 reference
export (`8ebe448cd7e8…`) using 604 GTEx v10 bulk lung samples (1 CPM threshold,
union consensus, `MAR06914` and `MAR06916` preserved alongside 1,654 exchange
and demand reactions).

- **Source → retained (removed):** 17,454 → 17,211 (**243 removed**)
- **Per-sample active reactions:** 15,473–16,369 (median 15,971); 14,575 active
  in every sample; 17,209 union + 2 preserved (`MAR06914`, `MAR06916`) = 17,211.
- **Full tasks:** 251 passed, 4 failed (tasks 241–244), 2 invalid (180, 239).
- **All-compartment energy cycles:** 0 / 90.

## Removed reactions (243 total, [`removed.json`](removed.json))

| Origin | Count |
|---|---:|
| Human-GEM (inherited) | 205 |
| β2 copies | 30 |
| Rhea transports | 8 |
| PTRs | 0 |
| **Total** | **243** |

By subsystem: Transport reactions 148, unassigned β2 copies 30, Bile acid
biosynthesis 15, Drug metabolism 7, Fatty acid oxidation 5, Sphingolipid
metabolism 4, Phenylalanine/tyrosine/tryptophan biosynthesis 4, Galactose
metabolism 3, and 27 reactions across 20 other subsystems (1–2 each). Compared
with v5 (204 Human-GEM reactions removed), the one extra Human-GEM reaction
removed in v7 is `MAR01820` (*UDP-Glucuronosyltransferase 1-10 Precursor,
Microsomal*, Steroid metabolism, `ENSG00000242366`).

The 8 removed Rhea transports are all plasma-membrane (`c–e`) solute carriers
with median lung expression < 0.08 CPM:

| Reaction | Gene (Ensembl) | Median lung CPM | Equation |
|---|---|---:|---|
| `THG_RHEA_28707_ec` | `SLC39A2` (`ENSG00000165794`) | 0.078 | Cd²⁺[c] ⇌ Cd²⁺[e] |
| `THG_RHEA_72023_ec` | `SLC22A12` (`ENSG00000197891`) | 0.013 | nicotinate[c] + urate[e] ⇌ nicotinate[e] + urate[c] |
| `THG_RHEA_72039_ec` | `SLC22A12` (`ENSG00000197891`) | 0.013 | nicotinate[c] + orotate[e] ⇌ nicotinate[e] + orotate[c] |
| `THG_RHEA_72051_ec` | `SLC22A9` (`ENSG00000149742`) | 0.018 | butyrate[e] + estrone 3-sulfate[c] ⇌ butyrate[c] + estrone 3-sulfate[e] |
| `THG_RHEA_72403_ec` | `SLC22A8` (`ENSG00000149452`) | 0.016 | AKG[e] + urate[c] ⇌ AKG[c] + urate[e] |
| `THG_RHEA_72551_ec` | `SLC22A8` (`ENSG00000149452`) | 0.016 | urate[c] + glutarate[e] ⇌ urate[e] + glutarate[c] |
| `THG_RHEA_72555_ec` | `SLC22A9` (`ENSG00000149742`) | 0.018 | estrone 3-sulfate[e] + propanoate[c] ⇌ estrone 3-sulfate[c] + propanoate[e] |
| `THG_RHEA_72559_ec` | `SLC22A9` (`ENSG00000149742`) | 0.018 | estrone 3-sulfate[e] + valeric acid[c] ⇌ estrone 3-sulfate[c] + valeric acid[e] |

## Bile acid task failure trace ([`trace.json`](trace.json))

Run on rigs-server (2026-12-10, step `lung-trace` of `v7_analyses.sh`) via
`publication/manuscript/draft-v5-results/lung-preserved/trace_tasks.py`. All
four failing tasks trace to the exact same two liver-specific bile acid
reductases as in v5:

| Task | Description | Required removed reactions |
|---|---|---|
| 241 | Glycocholate de novo synthesis | `MAR01768` (*AKR1D1*), `MAR01770` (*AKR1C4*) |
| 242 | Glycochenodeoxycholate de novo synthesis | `MAR01769` (*AKR1D1*), `MAR01771` (*AKR1C4*) |
| 243 | Taurocholate de novo synthesis | `MAR01768` (*AKR1D1*), `MAR01770` (*AKR1C4*) |
| 244 | Taurochenodeoxycholate de novo synthesis | `MAR01769` (*AKR1D1*), `MAR01771` (*AKR1C4*) |
