"""Proteome-wide API checks behind the source survey in README.md.

* UniProtKB: number of reviewed human entries with each orientation
  qualifier, topology type and topological-domain feature.
* QuickGO: human GOA annotations and distinct gene products for the GO
  cellular-component side terms.
* Rhea, HPA, OPM: one example call each to show what location information
  they carry.

Writes ``survey.json``. All responses are cached in ``cache/``.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

import fetch

HERE = Path(__file__).resolve().parent
BASE = "reviewed:true AND organism_id:9606"

UNIPROT_QUERIES = {
    "reviewed human entries": "",
    "orientation: Cytoplasmic side (SL-9910)": "cc_scl_term:SL-9910",
    "orientation: Extracellular side (SL-9911)": "cc_scl_term:SL-9911",
    "orientation: Intermembrane side (SL-9912)": "cc_scl_term:SL-9912",
    "orientation: Matrix side (SL-9913)": "cc_scl_term:SL-9913",
    "orientation: Lumenal side (SL-9914)": "cc_scl_term:SL-9914",
    "topology: Peripheral membrane protein (SL-9903)": "cc_scl_term:SL-9903",
    "topology: Multi-pass membrane protein (SL-9909)": "cc_scl_term:SL-9909",
    "topology: Single-pass type I (SL-9905)": "cc_scl_term:SL-9905",
    "topology: Single-pass type II (SL-9906)": "cc_scl_term:SL-9906",
    "topology: GPI-anchor (SL-9902)": "cc_scl_term:SL-9902",
    "any Topological domain feature": "ft_topo_dom:*",
    "Topological domain 'Cytoplasmic'": "ft_topo_dom:cytoplasmic",
    "Topological domain 'Extracellular'": "ft_topo_dom:extracellular",
    "Topological domain 'Lumenal'": "ft_topo_dom:lumenal",
    "Topological domain 'Mitochondrial matrix'": 'ft_topo_dom:"mitochondrial matrix"',
    "Topological domain 'Mitochondrial intermembrane'": 'ft_topo_dom:"mitochondrial intermembrane"',
    "any Transmembrane feature": "ft_transmem:*",
    "any Active site feature": "ft_act_site:*",
    "Topological domain AND Active site": "ft_topo_dom:* AND ft_act_site:*",
    "Topological domain AND EC number": "ft_topo_dom:* AND ec:*",
}

GO_TERMS = {
    "GO:0098562": "cytoplasmic side of membrane",
    "GO:0009898": "cytoplasmic side of plasma membrane",
    "GO:0031234": "extrinsic component of cytoplasmic side of plasma membrane",
    "GO:0009897": "external side of plasma membrane",
    "GO:0031232": "extrinsic component of external side of plasma membrane",
    "GO:0098576": "lumenal side of membrane",
    "GO:0098554": "cytoplasmic side of endoplasmic reticulum membrane",
    "GO:0098553": "lumenal side of endoplasmic reticulum membrane",
    "GO:0098548": "cytoplasmic side of Golgi membrane",
    "GO:0098547": "lumenal side of Golgi membrane",
    "GO:0010009": "cytoplasmic side of endosome membrane",
    "GO:0098574": "cytoplasmic side of lysosomal membrane",
    "GO:0099617": "matrix side of mitochondrial inner membrane",
    "GO:0099616": "extrinsic component of matrix side of mitochondrial inner membrane",
    "GO:0031314": "extrinsic component of mitochondrial inner membrane",
    "GO:0005758": "mitochondrial intermembrane space",
    "GO:0005743": "mitochondrial inner membrane (for scale)",
    "GO:0005886": "plasma membrane (for scale)",
}


def uniprot_count(query: str) -> int:
    q = BASE + (f" AND {query}" if query else "")
    url = "https://rest.uniprot.org/uniprotkb/search?" + urllib.parse.urlencode(
        {"query": q, "size": 0, "format": "json"})
    path = fetch.CACHE / f"uniprot-count-{fetch._key(url)}.json"
    if path.exists():
        return json.loads(path.read_text())["count"]
    req = urllib.request.Request(url, headers={"User-Agent": fetch.UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        n = int(resp.headers.get("x-total-results", "0"))
    path.write_text(json.dumps({"url": url, "count": n}))
    return n


def main() -> None:
    out: dict = {"uniprot_reviewed_human": {}, "quickgo_human": {}, "examples": {}}
    for label, q in UNIPROT_QUERIES.items():
        out["uniprot_reviewed_human"][label] = uniprot_count(q)
    for go, name in GO_TERMS.items():
        out["quickgo_human"][f"{go} {name}"] = fetch.quickgo_human_count(go)

    rhea = "https://www.rhea-db.org/rhea?" + urllib.parse.urlencode(
        {"query": "uniprot:O43772", "columns": "rhea-id,equation", "format": "tsv",
         "limit": 5})
    rhea_enzyme = "https://www.rhea-db.org/rhea?" + urllib.parse.urlencode(
        {"query": "uniprot:P21589", "columns": "rhea-id,equation", "format": "tsv",
         "limit": 5})
    for label, url in (("rhea SLC25A20 (transporter)", rhea),
                       ("rhea NT5E (ectoenzyme)", rhea_enzyme)):
        path = fetch.CACHE / f"rhea-{fetch._key(url)}.json"
        if not path.exists():
            req = urllib.request.Request(url, headers={"User-Agent": fetch.UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                path.write_text(json.dumps({"url": url, "tsv": resp.read().decode()}))
        out["examples"][label] = json.loads(path.read_text())["tsv"].strip().splitlines()

    hpa = ("https://www.proteinatlas.org/api/search_download.php?search=ENSG00000135318"
           "&format=json&columns=g,scl,scml,scal&compress=no")
    out["examples"]["hpa NT5E"] = fetch.get_json(hpa, tag="hpa")["response"]

    opm = ("https://opm-back.cc.lehigh.edu/opm-backend/primary_structures?"
           + urllib.parse.urlencode({"search": "dihydroorotate", "pageSize": 20}))
    res = fetch.get_json(opm, tag="opm")["response"]
    out["examples"]["opm dihydroorotate dehydrogenase"] = [
        {k: o.get(k) for k in ("pdbid", "name", "species_name_cache", "membrane_name_cache",
                               "topology_show_in", "uniprotcodes")}
        for o in res.get("objects", [])]
    (HERE / "survey.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
