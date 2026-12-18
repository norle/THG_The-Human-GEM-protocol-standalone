"""On which aqueous side do the membrane enzymes behind the a / i / v copies act?

THG places Human-GEM reaction copies into the membrane compartments
``a`` (cell membrane, GO:0005886), ``i`` (inner mitochondrial membrane,
GO:0005743) and ``v`` (vesicle, GO:0031982) when UniProt says the enzyme
sits in that membrane. The copies get their own metabolite pools, so most
are blocked. This script asks, gene by gene, whether public databases say
on which side of the membrane the enzyme works, and what compartment each
copy would get if placement used that side.

Sources (all cached in ``cache/``, see ``fetch.py``):

* UniProtKB (reviewed, human): subcellular-location orientation qualifiers
  ("Cytoplasmic side", "Extracellular side", "Lumenal side", "Matrix side",
  "Intermembrane side"), membrane topology types, lipid anchors, and the
  "Topological domain" / "Active site" / "Binding site" features.
* GOA via QuickGO: cellular-component "side" terms (GO:0098562 cytoplasmic
  side of membrane and descendants, GO:0009897 external side of plasma
  membrane, GO:0098576 lumenal side of membrane, GO:0099617 matrix side of
  mitochondrial inner membrane) and mitochondrial matrix / intermembrane
  space annotations.
* Reactome ContentService: reactions catalysed by the protein, with the
  compartment of every small-molecule input and output.

Run from the repo root (conda env thg_standalone):
    python publication/manuscript/draft-v8-results/membrane-sidedness/membrane_sidedness.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fetch  # noqa: E402
import trace_copies  # noqa: E402

REGISTRY = (trace_copies.V8 / "normalize-compartments/attempt-0001/"
            "compartment-registry.json")

# Side classes. "cyto" = cytoplasmic face; "exo" = extracellular / lumenal
# (topologically outside) face; "matrix" / "ims" for the inner mitochondrial
# membrane.
SIDES = ("cyto", "exo", "matrix", "ims")

# Compartment that each side means for each membrane compartment.
SIDE_TO_COMP = {
    "a": {"cyto": "c", "exo": "e"},
    "i": {"matrix": "m", "ims": "IMS", "cyto": "c"},
    "v": {"cyto": "c", "exo": "v-lumen"},
}

ORIENTATION = {
    "Cytoplasmic side": "cyto",
    "Extracellular side": "exo",
    "Lumenal side": "exo",
    "Matrix side": "matrix",
    "Intermembrane side": "ims",
}


def domain_side(desc: str) -> str | None:
    d = desc.lower()
    if d.startswith("mitochondrial matrix"):
        return "matrix"
    if d.startswith("mitochondrial intermembrane"):
        return "ims"
    if d.startswith(("cytoplasmic", "nuclear", "mother cell cytoplasmic")):
        return "cyto"
    if d.startswith(("extracellular", "lumenal", "vesicular", "vacuolar",
                     "intragranular", "exoplasmic", "perinuclear", "peroxisomal")):
        return "exo"
    return None


# UniProt location strings that count as "the membrane of this compartment".
RELEVANT_LOCATION = {
    "a": re.compile(r"cell membrane|plasma membrane|caveola|sarcolemma|"
                    r"apical|basolateral|basal cell|cleavage furrow|"
                    r"projection.*membrane|synaptic.*membrane|"
                    r"photoreceptor.*membrane|phagocytic cup", re.I),
    "i": re.compile(r"mitochondrion inner membrane", re.I),
    "v": re.compile(r"vesicle|endosome|melanosome|granule|acrosome|"
                    r"phagosome", re.I),
}


# ---------------------------------------------------------------- UniProt
def entry_gene(entry: dict) -> set[str]:
    return {
        p["value"].split(".")[0]
        for x in entry.get("uniProtKBCrossReferences", [])
        if x["database"] == "Ensembl"
        for p in x.get("properties", [])
        if p["key"] == "GeneId"
    }


def pos(feature: dict) -> tuple[int | None, int | None]:
    loc = feature["location"]
    return loc["start"].get("value"), loc["end"].get("value")


def uniprot_call(entry: dict, target: str) -> dict:
    """Side evidence from one reviewed UniProt entry, for membrane ``target``."""
    out: dict = {"accession": entry["primaryAccession"]}
    locs = []
    orient_rel, orient_any = [], []
    topologies = set()
    for c in entry.get("comments", []):
        if c["commentType"] != "SUBCELLULAR LOCATION":
            continue
        for s in c.get("subcellularLocations", []):
            loc = s["location"]["value"]
            topo = s.get("topology", {}).get("value", "")
            ori = s.get("orientation", {}).get("value", "")
            text = loc + (f"; {topo}" if topo else "") + (f"; {ori}" if ori else "")
            locs.append(text)
            if topo:
                topologies.add(topo)
            if ori in ORIENTATION:
                (orient_rel if RELEVANT_LOCATION[target].search(loc) else orient_any
                 ).append(ORIENTATION[ori])
    out["uniprot_locations"] = " | ".join(locs)
    out["topology_types"] = "; ".join(sorted(topologies))

    feats = entry.get("features", [])
    domains = [(pos(f), domain_side(f.get("description", "")), f.get("description", ""))
               for f in feats if f["type"] == "Topological domain"]
    domains = [d for d in domains if d[0][0] and d[0][1]]
    n_tm = sum(f["type"] == "Transmembrane" for f in feats)
    n_intra = sum(f["type"] == "Intramembrane" for f in feats)
    signal = any(f["type"] == "Signal" for f in feats)
    transit = [f.get("description", "") for f in feats if f["type"] == "Transit peptide"]
    lipids = [f.get("description", "") for f in feats if f["type"] == "Lipidation"]
    gpi = any("GPI" in x for x in lipids) or any("GPI" in t for t in topologies)
    cyto_lipid = any(re.search(r"palmitoyl|myristoyl|farnesyl|geranylgeranyl", x)
                     for x in lipids)

    def side_of(p: int) -> str | None:
        for (a, b), side, _ in domains:
            if side and a <= p <= b:
                return side
        return None

    act = [side_of(pos(f)[0]) for f in feats if f["type"] == "Active site" and pos(f)[0]]
    act = [s for s in act if s]
    bind = [side_of(pos(f)[0]) for f in feats if f["type"] == "Binding site" and pos(f)[0]]
    bind = [s for s in bind if s]
    length: Counter[str] = Counter()
    for (a, b), side, _ in domains:
        if side:
            length[side] += b - a + 1

    out.update({
        "n_transmembrane": n_tm,
        "n_intramembrane": n_intra,
        "signal_peptide": signal,
        "transit_peptide": "; ".join(transit),
        "lipidation": "; ".join(sorted(set(lipids))),
        "topo_domains": "; ".join(f"{d}:{a}-{b}" for (a, b), _, d in domains),
        "topo_domain_evidence": "; ".join(sorted({
            ev.get("evidenceCode", "") for f in feats if f["type"] == "Topological domain"
            for ev in f.get("evidences", [])})),
        "topo_domain_length_by_side": "; ".join(f"{k}={v}" for k, v in length.most_common()),
        "active_site_sides": "; ".join(f"{k}={v}" for k, v in Counter(act).most_common()),
        "binding_site_sides": "; ".join(f"{k}={v}" for k, v in Counter(bind).most_common()),
        "orientation_qualifiers": "; ".join(sorted(set(orient_rel + orient_any))),
    })

    # Keep only sides that exist for this membrane (e.g. an ER "Lumenal"
    # domain says nothing about the inner-mitochondrial form of a P450).
    orient_rel = [x for x in (valid_side(o, target) for o in orient_rel) if x]
    orient_any = [x for x in (valid_side(o, target) for o in orient_any) if x]
    act = [x for x in (valid_side(o, target) for o in act) if x]
    bind = [x for x in (valid_side(o, target) for o in bind) if x]
    length = Counter({k: v for k, v in length.items() if valid_side(k, target)})
    gpi = gpi and bool(valid_side("exo", target))
    cyto_lipid = cyto_lipid and bool(valid_side("cyto", target))

    # Ordered rules; the first that gives one side wins.
    call, rule = None, ""
    if len(set(orient_rel)) == 1:
        call, rule = orient_rel[0], "orientation qualifier"
    elif not orient_rel and len(set(orient_any)) == 1:
        call, rule = orient_any[0], "orientation qualifier (other location)"
    if call is None and act and len(set(act)) == 1:
        call, rule = act[0], "active site in topological domain"
    if call is None and gpi:
        call, rule = "exo", "GPI anchor"
    if call is None and len(bind) >= 2:
        top, n = Counter(bind).most_common(1)[0]
        if n >= 0.75 * len(bind):
            call, rule = top, "binding sites in topological domain"
    if call is None and length:
        ranked = length.most_common()
        if ranked[0][1] >= 60 and (len(ranked) == 1 or ranked[0][1] >= 3 * ranked[1][1]):
            call, rule = ranked[0][0], "dominant topological domain"
    if call is None and cyto_lipid and n_tm == 0:
        call, rule = "cyto", "cytosolic lipid anchor (palmitoyl/myristoyl/prenyl)"
    strong = call is not None
    if call is None and n_tm == 0 and not signal and not gpi:
        # No transmembrane segment and no signal peptide: the protein cannot
        # reach the exoplasmic face. For the plasma membrane and vesicles it
        # must sit on the cytoplasmic face. For the inner mitochondrial
        # membrane a mitochondrial transit peptide suggests matrix import.
        if target in ("a", "v"):
            call, rule = "cyto", "heuristic: no TM, no signal peptide"
        elif target == "i" and transit:
            call, rule = "matrix", "heuristic: no TM, transit peptide"
    if call is None and n_tm == 0 and signal and not gpi and target in ("a", "v"):
        # Signal peptide and no transmembrane segment: a soluble protein of
        # the secretory pathway, so it sits on the lumenal/extracellular face.
        call, rule = "exo", "heuristic: signal peptide, no TM"
    out["uniprot_side"] = call or ""
    out["uniprot_rule"] = rule
    out["uniprot_strong"] = strong
    return out


def combine_entries(calls: list[dict]) -> dict:
    """One gene may map to several reviewed entries; prefer strong calls."""
    if not calls:
        return {}
    strong = [c for c in calls if c["uniprot_strong"]]
    pool = strong or [c for c in calls if c["uniprot_side"]] or calls
    sides = {c["uniprot_side"] for c in pool if c["uniprot_side"]}
    best = dict(pool[0])
    if len(sides) > 1:
        best["uniprot_side"] = "conflict:" + "/".join(sorted(sides))
    best["accession"] = " ".join(c["accession"] for c in calls)
    return best


# ---------------------------------------------------------------- GO
def go_side_sets() -> dict[str, set[str]]:
    graph = json.loads(REGISTRY.read_text())["go_graph"]
    children: dict[str, set[str]] = defaultdict(set)
    for term, info in graph.items():
        for p in info.get("parents", []):
            if p["relation"] in ("is_a", "part_of"):
                children[p["id"]].add(term)

    def desc(root: str) -> set[str]:
        seen, stack = {root}, [root]
        while stack:
            for c in children[stack.pop()]:
                if c not in seen:
                    seen.add(c)
                    stack.append(c)
        return seen

    matrix = desc("GO:0099617")
    return {
        "cyto": desc("GO:0098562"),
        "exo": (desc("GO:0009897") | desc("GO:0098576")) - matrix,
        "matrix": matrix,
        # aqueous-compartment co-annotations (weaker)
        "matrix_space": desc("GO:0005759"),
        "ims_space": desc("GO:0005758"),
    }, graph


def go_call(annotations: list[dict], sets: dict, target: str) -> dict:
    ok = [a for a in annotations if not a["qualifier"].startswith("NOT")]
    side_terms: dict[str, set] = defaultdict(set)
    evid: dict[str, set] = defaultdict(set)
    for a in ok:
        for side in ("cyto", "exo", "matrix", "matrix_space", "ims_space"):
            if a["goId"] in sets[side]:
                side_terms[side].add(a["goId"])
                evid[side].add(a["goEvidence"])
    strong = {valid_side(s, target) for s in ("cyto", "exo", "matrix") if side_terms[s]}
    strong.discard("")
    call, rule = "", ""
    if len(strong) == 1:
        call, rule = strong.pop(), "GO side term"
    elif len(strong) > 1:
        call, rule = "conflict:" + "/".join(sorted(strong)), "GO side terms disagree"
    elif target == "i":
        m, s = bool(side_terms["matrix_space"]), bool(side_terms["ims_space"])
        if m and not s:
            call, rule = "matrix", "GO mitochondrial matrix co-annotation"
        elif s and not m:
            call, rule = "ims", "GO intermembrane space co-annotation"
        elif m and s:
            call, rule = "conflict:ims/matrix", "GO matrix and IMS co-annotation"
    return {
        "go_side_terms": "; ".join(
            f"{s}:{','.join(sorted(side_terms[s]))}[{','.join(sorted(evid[s]))}]"
            for s in ("cyto", "exo", "matrix", "matrix_space", "ims_space") if side_terms[s]),
        "go_side": call,
        "go_rule": rule,
        "go_cc_annotations": len(ok),
    }


# ---------------------------------------------------------------- Reactome
REACTOME_SIDE = {
    "cytosol": "cyto", "nucleoplasm": "cyto", "cytoplasm": "cyto",
    "extracellular region": "exo", "endoplasmic reticulum lumen": "exo",
    "Golgi lumen": "exo", "lysosomal lumen": "exo", "endosome lumen": "exo",
    "endocytic vesicle lumen": "exo", "secretory granule lumen": "exo",
    "ficolin-1-rich granule lumen": "exo", "azurophil granule lumen": "exo",
    "specific granule lumen": "exo", "tertiary granule lumen": "exo",
    "platelet dense granule lumen": "exo", "melanosome lumen": "exo",
    "synaptic vesicle lumen": "exo", "clathrin-sculpted monoamine transport vesicle lumen": "exo",
    "clathrin-sculpted acetylcholine transport vesicle lumen": "exo",
    "clathrin-sculpted glutamate transport vesicle lumen": "exo",
    "clathrin-sculpted gamma-aminobutyric acid transport vesicle lumen": "exo",
    "phagocytic vesicle lumen": "exo", "peroxisomal matrix": "exo",
    "mitochondrial matrix": "matrix", "mitochondrial intermembrane space": "ims",
}
TRIVIAL = {"15377", "15378"}  # ChEBI water, H+
BRACKET = re.compile(r"\[([^\]]+)\]\s*$")


def comp_of(display: str) -> str:
    m = BRACKET.search(display or "")
    return m.group(1) if m else ""


def reactome_calls(accessions: list[str]) -> dict[str, dict]:
    """Per accession: Reactome reactions it catalyses, with the compartment of
    the catalyst and of each small-molecule input/output."""
    acc_rx: dict[str, list[str]] = {}
    for a in accessions:
        acc_rx[a] = [r["stId"] for r in fetch.reactome_reactions_for(a)
                     if r.get("schemaClass") != "BlackBoxEvent"
                     or not r.get("displayName", "").startswith("Expression of")]
    all_rx = sorted({r for v in acc_rx.values() for r in v})
    details = {d["stId"]: d for d in fetch.reactome_query_ids(all_rx)}
    cat_ids = sorted({str(c["dbId"]) for d in details.values()
                      for c in d.get("catalystActivity", []) if isinstance(c, dict)})
    cats = {c["dbId"]: c for c in fetch.reactome_query_ids(cat_ids)}

    pe_name = {c["physicalEntity"]["dbId"]: c["physicalEntity"].get("displayName", "")
               for c in cats.values() if isinstance(c.get("physicalEntity"), dict)}
    rx_info: dict[str, dict] = {}
    for st, d in details.items():
        small = [x for k in ("input", "output") for x in d.get(k, [])
                 if isinstance(x, dict)]
        cat_pes = {cats[c["dbId"]]["physicalEntity"]["dbId"]
                   for c in d.get("catalystActivity", [])
                   if isinstance(c, dict) and c["dbId"] in cats
                   and isinstance(cats[c["dbId"]].get("physicalEntity"), dict)}
        rx_info[st] = {"name": d.get("displayName", ""), "small": small,
                       "catalyst_pes": cat_pes}

    out: dict[str, list[dict]] = {}
    for a, rxs in acc_rx.items():
        recs = []
        for st in rxs:
            info = rx_info.get(st)
            if not info or not info["catalyst_pes"]:
                continue
            parts = fetch.reactome_participants(st)
            pe_refs = {p["peDbId"]: {r.get("identifier") for r in p.get("refEntities", [])}
                       for p in parts}
            mols = {p["peDbId"]: {r.get("identifier") for r in p["refEntities"]}
                    for p in parts
                    if p.get("refEntities") and all(
                        r.get("schemaClass") == "ReferenceMolecule"
                        for r in p["refEntities"])}
            mine = [pe for pe in info["catalyst_pes"] if a in pe_refs.get(pe, set())]
            if not mine:
                continue
            cat_comps = {comp_of(pe_name.get(pe, "")) for pe in mine}
            # Water and H+ are often given a default compartment; ignore them.
            mol_comps = {comp_of(x["displayName"]) for x in info["small"]
                         if x["dbId"] in mols and not mols[x["dbId"]] <= TRIVIAL}
            recs.append({"stId": st, "catalyst_compartments": cat_comps,
                         "molecule_compartments": mol_comps})
        out[a] = {"mapped": len(rxs), "records": recs}
    return out


REACTOME_CATALYST = {
    "a": re.compile(r"plasma membrane|cell surface|ciliary membrane"),
    "i": re.compile(r"mitochondrial inner membrane"),
    "v": re.compile(r"vesicle|endosome|granule|melanosome|phagosome"),
}


def valid_side(side: str, target: str, source: str = "") -> str:
    """Restrict a side to those that exist for the membrane compartment."""
    if not side or side.startswith("conflict"):
        return side
    if target in ("a", "v"):
        return side if side in ("cyto", "exo") else ""
    # Inner mitochondrial membrane: matrix or intermembrane space. Reactome
    # gives IMS-facing substrates as cytosolic (the outer membrane is
    # permeable to small molecules), so a cytosol call from a reaction whose
    # catalyst is in the inner membrane means the IMS face.
    if side in ("matrix", "ims"):
        return side
    if side == "cyto" and source == "reactome-im":
        return "ims"
    return ""


def reactome_side(acc_data: list[dict], target: str) -> dict:
    """Side call from the Reactome reactions catalysed by one gene's proteins."""
    recs = [r for d in acc_data for r in d["records"]]
    mapped = sum(d["mapped"] for d in acc_data)
    rel = [r for r in recs if any(REACTOME_CATALYST[target].search(c)
                                  for c in r["catalyst_compartments"])]
    use, scope = (rel, "catalyst in this membrane") if rel else (recs, "catalyst elsewhere")
    sides, comps, vectorial = Counter(), Counter(), 0
    for r in use:
        for c in r["molecule_compartments"]:
            comps[c] += 1
        aq = {REACTOME_SIDE[c] for c in r["molecule_compartments"] if c in REACTOME_SIDE}
        if len(aq) == 1:
            src = "reactome-im" if (target == "i" and rel) else "reactome"
            s = valid_side(aq.pop(), target, src)
            if s:
                sides[s] += 1
        elif len(aq) > 1:
            vectorial += 1
    call, rule = "", ""
    if sides:
        top, n = sides.most_common(1)[0]
        tot = sum(sides.values())
        if n >= 0.75 * tot:
            call, rule = top, f"Reactome small molecules, {scope} ({n}/{tot})"
        else:
            call, rule = "conflict:" + "/".join(sorted(sides)), f"Reactome disagree, {scope}"
    return {
        "reactome_reactions_mapped": mapped,
        "reactome_reactions_catalysed": len(recs),
        "reactome_reactions_catalyst_in_membrane": len(rel),
        "reactome_vectorial_reactions": vectorial,
        "reactome_catalyst_compartments": "; ".join(sorted(
            {c for r in recs for c in r["catalyst_compartments"]})),
        "reactome_small_molecule_compartments": "; ".join(
            f"{k}={v}" for k, v in comps.most_common()),
        "reactome_side": call,
        "reactome_rule": rule,
        "reactome_example": (use[0]["stId"] if use else ""),
    }


# ---------------------------------------------------------------- main
# Priority: UniProt strong rule > GO side term (or, for i, matrix/IMS
# co-annotation) > Reactome with the catalyst in this membrane > UniProt
# heuristic > Reactome with the catalyst elsewhere.


def decide(row: dict) -> tuple[str, str]:
    def clean(x: str) -> str:
        return x if x and not x.startswith("conflict") else ""

    up = clean(row.get("uniprot_side", ""))
    if up and row.get("uniprot_strong"):
        return up, "UniProt: " + row["uniprot_rule"]
    if clean(row.get("go_side", "")):
        return row["go_side"], row["go_rule"]
    rc = clean(row.get("reactome_side", ""))
    if rc and "catalyst in this membrane" in row.get("reactome_rule", ""):
        return rc, row["reactome_rule"]
    if up:
        return up, "UniProt " + row["uniprot_rule"]
    if rc:
        return rc, row["reactome_rule"]
    return "unknown", ""


def main() -> int:
    copies, genes, resolved_only, symbol = trace_copies.trace()
    driver = {g["gene"]: g for g in genes}
    all_genes = sorted(set(driver) | set(resolved_only))

    entries = fetch.uniprot_by_ensembl(all_genes)
    by_gene: dict[str, list[dict]] = defaultdict(list)
    for e in entries:
        for g in entry_gene(e) & set(all_genes):
            by_gene[g].append(e)
    accessions = sorted({e["primaryAccession"] for es in by_gene.values() for e in es})
    annotations = fetch.quickgo_cc(accessions)
    ann_by_acc: dict[str, list] = defaultdict(list)
    for a in annotations:
        ann_by_acc[a["geneProductId"].split(":")[1]].append(a)
    sets, _ = go_side_sets()

    driver_acc = sorted({e["primaryAccession"] for g in driver for e in by_gene.get(g, [])})
    reactome = reactome_calls(driver_acc)

    # Which membrane compartment(s) a resolved-only gene belongs to.
    gene_locs = json.loads(trace_copies.RESOLUTION.read_text())["gene_locations"]

    rows = []
    for g in all_genes:
        targets = (driver[g]["compartments"] if g in driver else "".join(
            t for t, n in trace_copies.TARGETS.items()
            if n in gene_locs[g]["locations"]))
        for t in targets:
            es = by_gene.get(g, [])
            up = combine_entries([uniprot_call(e, t) for e in es])
            anns = [a for e in es for a in ann_by_acc.get(e["primaryAccession"], [])]
            go = go_call(anns, sets, t) if es else {}
            rc = {}
            if g in driver and es:
                rc = reactome_side([reactome[e["primaryAccession"]] for e in es
                                    if e["primaryAccession"] in reactome], t)
            row = {
                "gene": g,
                "symbol": symbol.get(g, g),
                "membrane_compartment": t,
                "drives_copies": g in driver,
                "copies": driver[g][f"copies_{t}"] if g in driver else 0,
                "uniprot_entry": bool(es),
                **up, **go, **rc,
            }
            side, source = decide(row)
            row["predicted_side"] = side
            row["predicted_compartment"] = SIDE_TO_COMP[t].get(side, "unknown" if side == "unknown"
                                                              else f"?{side}")
            row["predicted_source"] = source
            sources = {k: row.get(f"{k}_side", "") for k in ("uniprot", "go", "reactome")}
            usable = {k: v for k, v in sources.items() if v and not v.startswith("conflict")}
            row["sources_with_call"] = "+".join(sorted(usable))
            row["sources_agree"] = (len(set(usable.values())) <= 1) if usable else ""
            rows.append(row)

    columns = [
        "gene", "symbol", "membrane_compartment", "drives_copies", "copies",
        "predicted_side", "predicted_compartment", "predicted_source",
        "sources_with_call", "sources_agree",
        "uniprot_side", "uniprot_rule", "go_side", "go_rule",
        "reactome_side", "reactome_rule",
        "accession", "uniprot_locations", "topology_types", "orientation_qualifiers",
        "n_transmembrane", "n_intramembrane", "signal_peptide", "transit_peptide",
        "lipidation", "topo_domains", "topo_domain_evidence", "topo_domain_length_by_side",
        "active_site_sides", "binding_site_sides",
        "go_side_terms", "go_cc_annotations",
        "reactome_reactions_mapped", "reactome_reactions_catalysed",
        "reactome_reactions_catalyst_in_membrane", "reactome_catalyst_compartments",
        "reactome_vectorial_reactions", "reactome_small_molecule_compartments",
        "reactome_example",
    ]
    rows.sort(key=lambda r: (r["membrane_compartment"], not r["drives_copies"],
                             -r["copies"], r["symbol"]))
    with (HERE / "genes.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # Per copy: side of the driver genes.
    gene_side = {(r["gene"], r["membrane_compartment"]): r for r in rows}
    copy_rows = []
    for c in copies:
        t = c["target"]
        sides = {gene_side[(g, t)]["predicted_side"] for g in c["driver_genes"].split()}
        known = sides - {"unknown"}
        if len(known) == 1:
            side = known.pop()
        elif len(known) > 1:
            side = "conflict:" + "/".join(sorted(known))
        else:
            side = "unknown"
        comp = SIDE_TO_COMP[t].get(side, "unknown" if side == "unknown" else f"?{side}")
        parent = c["parent_compartments"]
        if side.startswith("conflict"):
            fate = "split: driver genes act on different sides"
        elif comp in ("unknown",) or comp.startswith("?"):
            fate = "unresolved"
        elif comp in ("IMS", "v-lumen"):
            fate = f"stays in a new pool ({comp})"
        elif comp == parent:
            fate = "same as parent (copy redundant)"
        else:
            fate = f"moves to existing {comp}"
        copy_rows.append({**c, "predicted_side": side, "predicted_compartment": comp,
                          "fate": fate})
    with (HERE / "copies.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(copy_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(copy_rows)

    # Summary.
    summary: dict = {"sources": {
        "plan": str(trace_copies.PLAN.relative_to(trace_copies.ROOT)),
        "resolution": str(trace_copies.RESOLUTION.relative_to(trace_copies.ROOT)),
        "blocked": str(trace_copies.BLOCKED.relative_to(trace_copies.ROOT)),
        "uniprot": "rest.uniprot.org (reviewed, organism 9606), downloaded 2026-12-18",
        "quickgo": "www.ebi.ac.uk/QuickGO annotation/search, downloaded 2026-12-18",
        "reactome": "reactome.org/ContentService, downloaded 2026-12-18",
    }}
    for t in trace_copies.TARGETS:
        for scope, sel in (("driver_genes", True), ("all_resolved_genes", None)):
            rs = [r for r in rows if r["membrane_compartment"] == t
                  and (sel is None or r["drives_copies"])]
            n = len(rs)

            def has(key, rs=rs):
                return sum(1 for r in rs if r.get(key) and not str(r[key]).startswith("conflict"))
            s = {
                "genes": n,
                "with_reviewed_uniprot": sum(r["uniprot_entry"] for r in rs),
                "uniprot_orientation_qualifier": sum(1 for r in rs if r.get("orientation_qualifiers")),
                "uniprot_topological_domains": sum(1 for r in rs if r.get("topo_domains")),
                "uniprot_active_site_in_domain": sum(1 for r in rs if r.get("active_site_sides")),
                "uniprot_strong_call": sum(1 for r in rs if r.get("uniprot_strong")
                                           and not str(r.get("uniprot_side", "")).startswith("conflict")),
                "uniprot_any_call_incl_heuristic": has("uniprot_side"),
                "go_side_call": has("go_side"),
                "go_strong_side_term": sum(1 for r in rs if r.get("go_rule") == "GO side term"),
                "reactome_catalysed_reactions_any": sum(
                    1 for r in rs if r.get("reactome_reactions_catalysed")),
                "reactome_call": has("reactome_side"),
                "predicted_side": dict(Counter(r["predicted_side"] for r in rs).most_common()),
                "predicted_source": dict(Counter(
                    r["predicted_source"].split(" (")[0] for r in rs).most_common()),
                "agreement_when_2plus_sources": dict(Counter(
                    str(r["sources_agree"]) for r in rs
                    if "+" in r["sources_with_call"]).most_common()),
                "source_combinations": dict(Counter(
                    r["sources_with_call"] or "none" for r in rs).most_common()),
            }
            if sel:
                s["copies"] = sum(c["target"] == t for c in copy_rows)
                s["copies_by_predicted_compartment"] = dict(Counter(
                    c["predicted_compartment"] for c in copy_rows if c["target"] == t).most_common())
                s["copies_by_fate"] = dict(Counter(
                    c["fate"] for c in copy_rows if c["target"] == t).most_common())
                s["copies_parent_vs_predicted"] = dict(Counter(
                    f"{c['parent_compartments']}->{c['predicted_compartment']}"
                    for c in copy_rows if c["target"] == t).most_common(15))
            summary[f"{t}_{scope}"] = s

    # Pairwise agreement among driver genes.
    pairs = Counter()
    for r in rows:
        if not r["drives_copies"]:
            continue
        calls = {k: r.get(f"{k}_side", "") for k in ("uniprot", "go", "reactome")}
        calls = {k: v for k, v in calls.items() if v and not v.startswith("conflict")}
        ks = sorted(calls)
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                key = f"{ks[i]}-{ks[j]}"
                pairs[key + (" agree" if calls[ks[i]] == calls[ks[j]] else " disagree")] += 1
    summary["pairwise_agreement_driver_genes"] = dict(sorted(pairs.items()))
    (HERE / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
