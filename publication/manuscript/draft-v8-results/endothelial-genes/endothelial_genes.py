"""Gene content of the endothelial glycocalyx (GL) and cytoskeleton (CK) module.

Reads the module config, the v8 reference, the lung and lung + endothelial
cell-specific models, the GIMME evidence of the endothelial run and the raw
GTEx v10 lung GCT. Writes:

- reactions.csv: one row per module reaction (class, GPR, genes, GIMME evidence)
- genes.csv: one row per GPR gene (symbol, model membership, lung CPM, check)
- known-genes.csv: canonical glycocalyx/cytoskeleton genes and where they are
- summary.json: the counts quoted in README.md

Run: python endothelial_genes.py  (thg_standalone env; reads ~2.5 GB jsonl).
"""

from __future__ import annotations

import csv
import json
import re
import statistics
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
from thg_protocol.cell_specific.gpr import reaction_expression_evidence  # noqa: E402

CONFIG = ROOT / "files/pathways/endothelial/config_glycocalyx_cytoskeleton_contractile.corrected.json"
REFERENCE = ROOT / "runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json"
LUNG = ROOT / "runs/v8-lung-preserved/artifacts/export-cell-specific/attempt-0001/cell-specific-model.json"
ENDO_DIR = ROOT / "runs/v8-endothelial/artifacts/export-cell-specific/attempt-0001"
ENDO = ENDO_DIR / "cell-specific-model.json"
PATHWAY_MODEL = ROOT / "runs/v8-endothelial/artifacts/apply-pathways/attempt-0001/pathway-model.json"
EXPRESSION = ROOT / "runs/draft-v2-expression-prep/expression.csv"  # sha e609c557..., as used by GIMME
# Raw GTEx v10 lung gene reads; sha256 d2dc9d44... equals mapping-summary.json input_sha256.
GCT = Path("/home/reinism/THG_The-Human-GEM-protocol/files/gene_reads_v10_lung.gct")
THRESHOLD = 1.0  # GIMME expression_threshold (CPM)

ENSG = re.compile(r"ENSG\w+")
VALID_ENSG = re.compile(r"^ENSG\d{11}$")

# Shared small-molecule transports: no GPR, serve both parts (amino acids,
# nucleotide sugars, PAPS, water, protons, sulfate, GPI precursors).
SHARED_SUBSYSTEMS = {
    "Amino acid transport",
    "Cofactor transport",
    "Ion transport",
    "Solvent transport",
    "Waste export",
    "GPI anchor precursor transport",
}

# Core-protein / glycan family, matched on reaction id then equation.
FAMILIES = [
    ("SDC1", r"SDC1|Syndecan1"),
    ("SDC2", r"SDC2|Syndecan2"),
    ("SDC4", r"SDC4|Syndecan4"),
    ("GPC1", r"GPC1|Glypican1|GPI_Anchor"),
    ("CSPG4 (NG2)", r"NG2"),
    ("TGFBR3 (betaglycan)", r"Betaglycan"),
    ("HSPG2 (perlecan)", r"Perlecan"),
    ("VCAN", r"Versican"),
    ("BGN", r"Biglycan"),
    ("DCN", r"Decorin"),
    ("LUM", r"Lumican"),
    ("FMOD", r"Fibromodulin"),
    ("SRGN", r"Serglycin"),
    ("ACAN", r"Aggrecan"),
    ("Hyaluronan", r"Hyaluronan"),
    ("Shared fragments", r"Shed_(HS|CS|KS)_Fragment"),
]

# Expected gene(s) for each GPR gene whose GTEx/GENCODE v39 symbol does not
# fit the reaction it is attached to (manual annotation from reaction name,
# subsystem and EC number). Genes absent here are taken to be correct.
EXPECTED = {
    "ENSG00000147883": ("CDKN2B", "SDC2", "SDC2 core protein synthesis"),
    "ENSG00000135052": ("GOLM1", "GPC1", "GPC1 core protein synthesis"),
    "ENSG00000174938": ("SEZ6L2", "CSPG4", "NG2 core protein synthesis"),
    "ENSG00000181029": ("TRAPPC5", "EXT1", "HS/CS chain elongation (2.4.1.-)"),
    "ENSG00000163918": ("RFC4", "EXT2", "HS/CS chain elongation (2.4.1.-)"),
    "ENSG00000115204": ("MPV17", "EXT1", "HS elongation on betaglycan/perlecan"),
    "ENSG00000148826": ("NKX6-2", "EXT2", "HS elongation on betaglycan/perlecan"),
    "ENSG00000103044": ("HAS3", "EXTL3", "HS elongation on betaglycan/perlecan (HAS3 is a hyaluronan synthase)"),
    "ENSG00000162614": ("NEXN", "NDST1", "HS/CS sulfation (2.8.2.-)"),
    "ENSG00000137288": ("UQCC2", "NDST1", "HS sulfation on betaglycan/perlecan"),
    "ENSG00000112759": ("SLC29A1", "SULF1", "HS 6-O-endosulfatase (3.1.6.-)"),
    "ENSG00000115290": ("GRB14", "GPLD1", "GPC1 release, EC 3.1.4.50 (GPI-PLD); NOTUM also"),
    "ENSG00000144057": ("ST6GAL2", "CHSY1", "CS chain elongation (2.4.1.-)"),
    "ENSG00000196377": (None, "CHST11", "CS-A/B 4-O-sulfation (2.8.2.-)"),
    "ENSG00000196468": ("FGF16", "CHST15", "CS-E 4,6-O-sulfation"),
    "ENSG00000159346": ("ADIPOR1", "ADAMTS4", "versican/SLRP/serglycin shedding"),
    "ENSG00000123124": ("WWP1", "ADAMTS5", "aggrecan shedding (aggrecanase)"),
    "ENSG00000163747": (None, "B3GNT7", "KS chain elongation"),
    "ENSG00000178738": (None, "CHST1", "KS 6-O-sulfation, EC 2.8.2.23"),
    "ENSG00000162595": ("DIRAS3", "MMP13", "KS-proteoglycan shedding"),
    "ENSG00000168264": ("IRF2BP2", "HAS3", "hyaluronan synthase (HAS3 is ENSG00000103044)"),
    "ENSG00000170266": ("GLB1", "HYAL1", "hyaluronidase, EC 3.2.1.35 (GLB1 is beta-galactosidase)"),
    "ENSG00000072986": (None, "HYAL1", "hyaluronidase"),
    "ENSG00000115380": ("EFEMP1", "CEMIP", "hyaluronidase"),
    "ENSG00000068323": ("TFE3", "CEMIP2", "hyaluronidase (CEMIP2, formerly TMEM2)"),
    "ENSG00000278139": (None, "HYAL3", "hyaluronidase"),
    "ENSG00000075785": ("RAB7A", "TUBA1B", "tubulin synthesis"),
    "ENSG00000101017": ("CD40", "MYL9", "myosin regulatory light chain synthesis"),
    "ENSG00000150093": ("ITGB1", "PIP5K1C", "PI4P 5-kinase, EC 2.7.1.68"),
    "ENSG00000115841": ("RMDN2", "OGT", "O-GlcNAc transferase on vimentin/actin"),
    "ENSG00000107295": ("SH3GL2", "PPP1R12A", "myosin light chain phosphatase, EC 3.1.3.16"),
    "ENSG000001XXXXXX": (None, "CHST11/ADAMTS4", "placeholder in NG2 CS sulfation and shedding"),
}
# Real genes kept as correct but loosely matched to their reaction.
LOOSE = {
    "ENSG00000122218": "COPA (COPI coat) on a GTP/ATP-hydrolysing vesicle activation step",
    "ENSG00000239672": "NME1 (NDP kinase) on CS vesicle activation steps; correct on R_GTP_Regen_NDPK",
    "ENSG00000137745": "MMP13 as syndecan sheddase (MMP9/MMP14/ADAM10 are more usual)",
    "ENSG00000086062": "B4GALT1 for KS elongation (B4GALT4 is the KS-specific galactosyltransferase)",
}

KNOWN = {
    "Proteoglycan core": "SDC1 SDC2 SDC3 SDC4 GPC1 GPC3 GPC4 GPC6 HSPG2 TGFBR3 CSPG4 VCAN BGN DCN LUM FMOD SRGN ACAN CD44",
    "GAG linkage": "XYLT1 XYLT2 B4GALT7 B3GALT6 B3GAT3 FAM20B",
    "HS polymerisation/modification": "EXTL1 EXTL2 EXTL3 EXT1 EXT2 NDST1 NDST2 GLCE HS2ST1 HS6ST1 HS6ST2 HS3ST1 SULF1 SULF2 HPSE",
    "CS/DS": "CSGALNACT1 CSGALNACT2 CHSY1 CHSY3 CHPF CHPF2 CHST11 CHST12 CHST13 CHST3 CHST15 CHST14 DSE DSEL UST",
    "KS": "B4GALT1 B4GALT4 B3GNT7 CHST1 CHST6",
    "Hyaluronan": "HAS1 HAS2 HAS3 HYAL1 HYAL2 HYAL3 CEMIP CEMIP2",
    "Sheddases": "ADAM10 ADAM17 MMP2 MMP7 MMP9 MMP13 MMP14 ADAMTS1 ADAMTS4 ADAMTS5 GPLD1 NOTUM",
    "Cytoskeleton/contractile": "ACTB ACTG1 TUBA1B TUBB VIM MYH9 MYH10 MYL6 MYL9 MYL12A MYL12B MYLK ROCK1 ROCK2 PPP1R12A PPP1CB RHOA PIP5K1A PIP5K1C OGT NME1",
}


def classify(rxn: dict) -> tuple[str, str]:
    """Return (class, step). GL = glycocalyx, CK = cytoskeleton/contractile."""
    rid, sub = rxn["id"], rxn["subsystem"]
    if sub.startswith("Cytoskeleton"):
        return "CK", sub.replace("Cytoskeleton ", "")
    if sub in SHARED_SUBSYSTEMS:
        return "shared transport", sub
    if rid.startswith("DM_"):
        step = "demand/turnover"
    elif "Synth" in rid and ("Core" in rid or "GPI" in rid):
        step = "core protein / anchor synthesis"
    elif rid == "R_Attach_GPI_to_GPC1":
        step = "core protein / anchor synthesis"
    elif "Elongation" in rid or rid == "R_Hyaluronan_Synthesis":
        step = "glycan chain synthesis"
    elif "Sulfation" in rid and "Sulfatase" not in rid:
        step = "glycan sulfation"
    elif re.search(r"Sulfatase|Shedding|Heparanase|Fragmentation|Degradation", rid):
        step = "editing/shedding/degradation"
    else:
        step = "trafficking/assembly"
    return "GL", step


def family(rxn: dict) -> str:
    text = rxn["id"] + " " + rxn["equation"]
    for name, pattern in FAMILIES:
        if re.search(pattern, rxn["id"]):
            return name
    for name, pattern in FAMILIES:
        if re.search(pattern, text):
            return name
    return ""


def structure(gpr: str) -> str:
    if not gpr.strip():
        return "none"
    tokens = {t.lower() for t in re.findall(r"\b(and|or)\b", gpr, re.I)}
    if not tokens:
        return "single"
    return "+".join(sorted(t.upper() for t in tokens))


def read_gct(path: Path):
    """Symbols for every GCT gene and CPM (reads per million of all rows)."""
    symbols, counts = {}, {}
    with path.open() as handle:
        next(handle), next(handle)
        samples = next(handle).rstrip("\n").split("\t")[2:]
        totals = [0.0] * len(samples)
        for line in handle:
            fields = line.rstrip("\n").split("\t")
            gene = fields[0].split(".")[0]
            values = [float(v) for v in fields[2:]]
            for i, v in enumerate(values):
                totals[i] += v
            symbols[gene] = fields[1]
            counts[gene] = values
    cpm = {g: [v * 1e6 / t for v, t in zip(vals, totals)] for g, vals in counts.items()}
    return samples, symbols, cpm


def grep_jsonl(path: Path, reaction_ids: list[str]) -> list[dict]:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as handle:
        for rid in reaction_ids:
            handle.write(f'"reaction_id": "{rid}",\n')
        patterns = handle.name
    out = subprocess.run(
        ["grep", "-F", "-f", patterns, str(path)], capture_output=True, text=True, check=False
    ).stdout
    Path(patterns).unlink()
    return [json.loads(line) for line in out.splitlines() if line]


def main() -> None:
    config = json.loads(CONFIG.read_text())["reactions"]
    module_ids = [r["id"] for r in config]
    models = {name: json.loads(path.read_text()) for name, path in
              [("reference", REFERENCE), ("lung", LUNG), ("endothelial", ENDO), ("pathway", PATHWAY_MODEL)]}
    genes = {name: {g["id"]: g for g in m["genes"]} for name, m in models.items()}
    endo_rxns = {r["id"]: r for r in models["endothelial"]["reactions"]}
    ref_symbol = {gid: g.get("name") or g.get("annotation", {}).get("hgnc.symbol")
                  for gid, g in genes["reference"].items()}

    samples, gct_symbol, cpm = read_gct(GCT)
    symbol_to_id = defaultdict(list)
    for gid, sym in gct_symbol.items():
        symbol_to_id[sym].append(gid)

    expression_genes = set()
    with EXPRESSION.open() as handle:
        reader = csv.reader(handle)
        next(reader)
        first = None
        for sample, gene, *_ in reader:
            if first is None:
                first = sample
            if sample != first:
                break
            expression_genes.add(gene)
    # Check our CPM reproduces the GIMME input for a module gene that was used.
    check = {}
    with EXPRESSION.open() as handle:
        for line in handle:
            if "ENSG00000115884" in line:  # SDC1
                s, g, v, _ = line.split(",")
                check[s] = float(v)
    max_dev = max(abs(cpm["ENSG00000115884"][samples.index(s)] - v) for s, v in check.items())

    # GIMME evidence for the module reactions (endothelial run).
    evid = grep_jsonl(ENDO_DIR / "reaction-expression.jsonl", module_ids)
    by_rxn = defaultdict(list)
    for e in evid:
        by_rxn[e["reaction_id"]].append(e)
    consensus = {e["reaction_id"]: e for e in grep_jsonl(ENDO_DIR / "consensus-reaction-activity.jsonl", module_ids)}
    selected = {}
    with (ENDO_DIR / "gimme-activity-matrix.csv").open() as handle:
        reader = csv.reader(handle)
        next(reader)
        wanted = set(module_ids)
        for row in reader:
            if row[0] in wanted:
                selected[row[0]] = sum(int(x) for x in row[1:]) / (len(row) - 1)

    def gene_cpm(gid):
        return cpm.get(gid)

    def counterfactual(rid, rule):
        """GPR score per sample if every GPR gene had been taken from the GCT."""
        if not rule.strip():
            return None, None
        scores = []
        for i in range(len(samples)):
            expr = {g: cpm[g][i] for g in ENSG.findall(rule) if g in cpm}
            ev = reaction_expression_evidence(rid, rule, expr)
            scores.append(ev.score)
        known = [s for s in scores if s is not None]
        if not known:
            return None, None
        return statistics.median(known), sum(s >= THRESHOLD for s in known) / len(samples)

    rows, gene_rxns = [], defaultdict(list)
    for r in config:
        cls, step = classify(r)
        gpr = r.get("gpr", "") or ""
        ids = sorted(set(ENSG.findall(gpr)))
        for g in ids:
            gene_rxns[g].append((r["id"], cls))
        endo = endo_rxns.get(r["id"])
        endo_rule = endo.get("gene_reaction_rule", "") if endo else None
        ev = by_rxn.get(r["id"], [])
        status = Counter(e["status"] for e in ev)
        exact_scores = [e["score"] for e in ev if e.get("exact") and e["score"] is not None]
        cf_median, cf_frac = counterfactual(r["id"], gpr)
        rows.append({
            "reaction_id": r["id"],
            "class": cls,
            "family": family(r) if cls == "GL" else "",
            "step": step,
            "subsystem": r["subsystem"],
            "name": r.get("name", ""),
            "lumped": r.get("balance") == "lumped",
            "demand": r["id"].startswith("DM_"),
            "ec": r.get("ec", ""),
            "gpr": gpr,
            "gpr_structure": structure(gpr),
            "n_genes": len(ids),
            "gene_symbols": " ".join(gct_symbol.get(g) or ref_symbol.get(g) or "?" for g in ids),
            "genes_in_reference": " ".join(g for g in ids if g in genes["reference"]),
            "genes_new": " ".join(g for g in ids if g not in genes["reference"]),
            "genes_suspect": " ".join(g for g in ids if g in EXPECTED),
            "in_endothelial_model": endo is not None,
            "endothelial_gpr_identical": endo_rule == gpr if endo is not None else "",
            "all_gpr_genes_resolve": all(g in genes["endothelial"] for g in ids) if ids else "",
            "gimme_status": " ".join(f"{k}:{v}" for k, v in sorted(status.items())),
            "gimme_exact_samples": len(exact_scores),
            "gimme_exact_below_threshold": sum(s < THRESHOLD for s in exact_scores),
            "gimme_median_exact_score": round(statistics.median(exact_scores), 3) if exact_scores else "",
            "gimme_selected_fraction": round(selected.get(r["id"], float("nan")), 4),
            "consensus_reason": consensus.get(r["id"], {}).get("reason", ""),
            "gtex_full_gpr_median_cpm": round(cf_median, 3) if cf_median is not None else "",
            "gtex_full_gpr_fraction_ge_1": round(cf_frac, 4) if cf_frac is not None else "",
        })

    with (HERE / "reactions.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def stats(gid):
        values = gene_cpm(gid)
        if values is None:
            return "", ""
        return round(statistics.median(values), 3), round(sum(v >= THRESHOLD for v in values) / len(values), 4)

    gene_rows = []
    for gid in sorted(gene_rxns):
        sym = gct_symbol.get(gid)
        med, frac = stats(gid)
        if not VALID_ENSG.match(gid):
            check_ = "placeholder (not an Ensembl ID)"
        elif sym is None:
            check_ = "not in GENCODE v39 (GTEx v10); unverifiable offline"
        elif gid in EXPECTED:
            check_ = "symbol does not fit reaction"
        elif gid in LOOSE:
            check_ = "plausible, loosely matched"
        else:
            check_ = "fits reaction"
        exp_sym = EXPECTED.get(gid, (None, "", ""))[1]
        exp_ids = [i for s in exp_sym.split("/") for i in symbol_to_id.get(s, [])] if exp_sym else []
        exp_med = [stats(i)[0] for i in exp_ids]
        classes = Counter(c for _, c in gene_rxns[gid])
        endo_gene = genes["endothelial"].get(gid, {})
        gene_rows.append({
            "gene_id": gid,
            "gtex_symbol": sym or "",
            "model_gene_name": endo_gene.get("name", ""),
            "check": check_,
            "note": EXPECTED.get(gid, (None, "", ""))[2] or LOOSE.get(gid, ""),
            "expected_symbol": exp_sym,
            "expected_gene_id": " ".join(exp_ids),
            "expected_median_cpm": " ".join(str(m) for m in exp_med),
            "classes": " ".join(f"{k}:{v}" for k, v in sorted(classes.items())),
            "n_module_reactions": len(gene_rxns[gid]),
            "reactions": " ".join(r for r, _ in gene_rxns[gid]),
            "in_reference": gid in genes["reference"],
            "in_lung_model": gid in genes["lung"],
            "in_endothelial_model": gid in genes["endothelial"],
            "in_gimme_expression_input": gid in expression_genes,
            "lung_median_cpm": med,
            "lung_fraction_samples_ge_1cpm": frac,
        })
    with (HERE / "genes.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(gene_rows[0]))
        writer.writeheader()
        writer.writerows(gene_rows)

    module_genes = set(gene_rxns)
    ref_by_symbol = defaultdict(list)
    for gid, sym in ref_symbol.items():
        ref_by_symbol[sym].append(gid)
    known_rows = []
    for group, symbols in KNOWN.items():
        for sym in symbols.split():
            ids = symbol_to_id.get(sym, [])
            gid = ids[0] if ids else ""
            med, frac = stats(gid) if gid else ("", "")
            known_rows.append({
                "group": group,
                "symbol": sym,
                "gene_id": gid,
                "in_module_gpr": gid in module_genes,
                "in_reference": gid in genes["reference"],
                "n_reference_reactions": sum(
                    gid in ENSG.findall(r.get("gene_reaction_rule", ""))
                    for r in models["reference"]["reactions"]) if gid else 0,
                "lung_median_cpm": med,
                "lung_fraction_samples_ge_1cpm": frac,
            })
    with (HERE / "known-genes.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(known_rows[0]))
        writer.writeheader()
        writer.writerows(known_rows)

    # Summary.
    summary = {"reactions": len(rows), "module_genes": len(module_genes),
               "cpm_check_max_abs_dev_SDC1": max_dev}
    per_class = {}
    for cls in ["GL", "CK", "shared transport"]:
        sub = [r for r in rows if r["class"] == cls]
        g = set()
        for r in sub:
            g |= set(ENSG.findall(r["gpr"]))
        with_gpr = [r for r in sub if r["gpr"]]
        per_class[cls] = {
            "reactions": len(sub),
            "lumped": sum(r["lumped"] for r in sub),
            "non_lumped": sum(not r["lumped"] for r in sub),
            "demand": sum(r["demand"] for r in sub),
            "with_gpr": len(with_gpr),
            "with_gpr_lumped": sum(r["lumped"] for r in with_gpr),
            "with_ec": sum(bool(r["ec"]) for r in sub),
            "with_ec_no_gpr": sum(bool(r["ec"]) and not r["gpr"] for r in sub),
            "gpr_structure": dict(Counter(r["gpr_structure"] for r in with_gpr)),
            "distinct_genes": len(g),
            "genes_per_gpr_reaction_mean": round(sum(r["n_genes"] for r in with_gpr) / len(with_gpr), 2) if with_gpr else 0,
            "genes_in_reference": len(g & set(genes["reference"])),
            "genes_new": len(g - set(genes["reference"])),
            "steps": dict(Counter(r["step"] for r in sub)),
            "steps_with_gpr": dict(Counter(r["step"] for r in with_gpr)),
        }
    summary["per_class"] = per_class
    summary["genes_overlap_GL_CK"] = sorted(
        g for g in module_genes if {c for _, c in gene_rxns[g]} >= {"GL", "CK"})
    new = module_genes - set(genes["reference"])
    summary["gene_counts"] = {
        "reference": len(genes["reference"]), "lung": len(genes["lung"]),
        "pathway_model": len(genes["pathway"]), "endothelial": len(genes["endothelial"]),
        "endothelial_minus_lung": sorted(set(genes["endothelial"]) - set(genes["lung"])) == sorted(new),
        "lung_minus_endothelial": sorted(set(genes["lung"]) - set(genes["endothelial"])),
        "module_genes_in_reference": len(module_genes & set(genes["reference"])),
        "module_genes_new": len(new),
        "new_genes_in_endothelial_model": len(new & set(genes["endothelial"])),
        "gimme_expression_input_genes": len(expression_genes),
        "reference_genes_in_gimme_expression_input": len(set(genes["reference"]) & expression_genes),
        "reference_genes_missing_from_input_but_in_gtex": len(
            (set(genes["reference"]) - expression_genes) & set(cpm)),
        "module_genes_in_gimme_expression_input": len(module_genes & expression_genes),
        "module_reference_genes_not_in_expression_input": sorted(
            (module_genes & set(genes["reference"])) - expression_genes),
        "new_genes_in_gimme_expression_input": len(new & expression_genes),
        "new_gene_objects_without_symbol": sorted(
            g for g in new if not genes["endothelial"].get(g, {}).get("name")),
    }
    summary["gene_checks"] = dict(Counter(r["check"] for r in gene_rows))
    summary["gene_checks_new"] = dict(Counter(r["check"] for r in gene_rows if not r["in_reference"]))
    summary["module_rxns_in_endothelial_model"] = sum(r["in_endothelial_model"] for r in rows)
    summary["gpr_identical_in_model"] = sum(r["endothelial_gpr_identical"] is True for r in rows if r["gpr"])
    summary["gpr_all_genes_resolve"] = sum(r["all_gpr_genes_resolve"] is True for r in rows if r["gpr"])
    gpr_rows = [r for r in rows if r["gpr"]]
    status_all = Counter()
    for r in rows:
        for item in r["gimme_status"].split():
            k, v = item.split(":")
            status_all[k] += int(v)
    summary["gimme"] = {
        "status_sample_reaction_pairs": dict(status_all),
        "gpr_reactions_unknown_in_all_samples": sum(r["gimme_status"] == f"unknown:{len(samples)}" for r in gpr_rows),
        "gpr_reactions_measured_exact": sum(r["gimme_exact_samples"] > 0 for r in gpr_rows),
        "gpr_reactions_exact_below_1_in_some_sample": [
            (r["reaction_id"], r["gene_symbols"], r["gimme_exact_below_threshold"], r["gimme_median_exact_score"])
            for r in gpr_rows if r["gimme_exact_below_threshold"]],
        "consensus_reasons": dict(Counter(r["consensus_reason"] for r in rows)),
        "selected_fraction_min": min(r["gimme_selected_fraction"] for r in rows),
        "reactions_selected_in_all_samples": sum(r["gimme_selected_fraction"] == 1 for r in rows),
    }
    measured_new = [r for r in gene_rows if r["lung_median_cpm"] != ""]
    summary["expression"] = {
        "genes_with_gtex_values": len(measured_new),
        "median_ge_1": sum(r["lung_median_cpm"] >= THRESHOLD for r in measured_new),
        "median_lt_1": sorted((r["gtex_symbol"], r["lung_median_cpm"]) for r in measured_new
                              if r["lung_median_cpm"] < THRESHOLD),
        "gpr_reactions_full_gtex_median_ge_1": sum(
            r["gtex_full_gpr_median_cpm"] != "" and r["gtex_full_gpr_median_cpm"] >= THRESHOLD for r in gpr_rows),
        "gpr_reactions_full_gtex_unscorable": sum(r["gtex_full_gpr_median_cpm"] == "" for r in gpr_rows),
    }
    summary["known_genes_missing_from_module_and_reference"] = sorted(
        r["symbol"] for r in known_rows if not r["in_module_gpr"] and not r["in_reference"])
    summary["known_genes_in_reference_not_module"] = sorted(
        r["symbol"] for r in known_rows if not r["in_module_gpr"] and r["in_reference"])
    (HERE / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n")
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
