"""Cached, rate-limited downloads for the membrane-sidedness analysis.

Every response is stored under ``cache/`` (keyed by a hash of the request)
and read back as plain JSON. Responses are treated as untrusted data: they
are parsed with ``json`` only, never executed. Only protein, gene, GO and
reaction identifiers are sent. The User-Agent is generic.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"
UA = "generic-research-client/1.0"
DELAY = 0.25
_last = [0.0]


def _key(*parts: str) -> str:
    return hashlib.sha1("\n".join(parts).encode()).hexdigest()[:20]


def get_json(url: str, *, data: str | None = None, accept: str = "application/json",
             tag: str = "misc", allow_404: bool = False):
    """GET (or POST text/plain ``data``) ``url`` and return parsed JSON, cached."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{tag}-{_key(url, data or '')}.json"
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(6):
        wait = DELAY - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(
            url,
            data=data.encode() if data is not None else None,
            headers={"User-Agent": UA, "Accept": accept,
                     **({"Content-Type": "text/plain"} if data is not None else {})},
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = resp.read().decode()
            parsed = json.loads(body) if body.strip() else None
            path.write_text(json.dumps({"url": url, "data": data, "response": parsed}))
            return {"url": url, "data": data, "response": parsed}
        except urllib.error.HTTPError as err:
            if err.code == 404 and allow_404:
                path.write_text(json.dumps({"url": url, "data": data, "response": None}))
                return {"url": url, "data": data, "response": None}
            if err.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 ** attempt)
    raise RuntimeError(f"giving up on {url}")


# ------------------------------------------------------------------ UniProt
UNIPROT_FIELDS = ",".join([
    "accession", "gene_primary", "protein_name", "length", "xref_ensembl",
    "cc_subcellular_location", "ft_topo_dom", "ft_transmem", "ft_intramem",
    "ft_act_site", "ft_binding", "ft_signal", "ft_transit", "ft_lipid",
    "go_c", "xref_reactome",
])


def uniprot_by_ensembl(genes: list[str], batch: int = 40) -> list[dict]:
    """Reviewed human UniProt entries cross-referenced to the Ensembl genes."""
    out: list[dict] = []
    for i in range(0, len(genes), batch):
        chunk = genes[i:i + batch]
        query = "(" + " OR ".join(f"xref:ensembl-{g}" for g in chunk) + \
            ") AND reviewed:true AND organism_id:9606"
        url = ("https://rest.uniprot.org/uniprotkb/search?" + urllib.parse.urlencode(
            {"query": query, "fields": UNIPROT_FIELDS, "format": "json", "size": 500}))
        res = get_json(url, tag="uniprot")["response"]
        out.extend(res.get("results", []))
    return out


# ------------------------------------------------------------------ QuickGO
QUICKGO = "https://www.ebi.ac.uk/QuickGO/services"


def quickgo_cc(accessions: list[str], batch: int = 25) -> list[dict]:
    """All human GOA cellular-component annotations for the accessions."""
    out: list[dict] = []
    for i in range(0, len(accessions), batch):
        chunk = ",".join(f"UniProtKB:{a}" for a in accessions[i:i + batch])
        page = 1
        while True:
            url = f"{QUICKGO}/annotation/search?" + urllib.parse.urlencode({
                "geneProductId": chunk, "aspect": "cellular_component",
                "limit": 200, "page": page})
            res = get_json(url, tag="quickgo")["response"]
            out.extend(res.get("results", []))
            total = res.get("pageInfo", {}).get("total", 1)
            if page >= total:
                break
            page += 1
    return out


def quickgo_human_count(go_id: str, usage: str = "descendants", max_pages: int = 15) -> dict:
    """Human annotation and distinct gene-product counts for a GO term.

    Pages through annotation/search (the stats endpoint times out for large
    terms). When the term has more than ``max_pages`` pages only the
    annotation count is returned.
    """
    products: set[str] = set()
    page, total, hits = 1, 1, 0
    while page <= total:
        url = f"{QUICKGO}/annotation/search?" + urllib.parse.urlencode({
            "goId": go_id, "taxonId": 9606, "goUsage": usage,
            "goUsageRelationships": "is_a,part_of,occurs_in",
            "limit": 200 if page > 1 or max_pages else 1, "page": page})
        res = get_json(url, tag="quickgo-count")["response"]
        hits = res.get("numberOfHits", 0)
        total = res.get("pageInfo", {}).get("total", 1)
        if total > max_pages:
            return {"annotations": hits, "gene_products": None}
        products.update(r["geneProductId"] for r in res.get("results", [])
                        if not r["qualifier"].startswith("NOT"))
        page += 1
    return {"annotations": hits, "gene_products": len(products)}


def quickgo_term(go_ids: list[str]) -> dict:
    url = f"{QUICKGO}/ontology/go/terms/" + ",".join(go_ids)
    res = get_json(url, tag="quickgo-term")["response"]
    return {t["id"]: t.get("name", "") for t in res.get("results", [])}


# ------------------------------------------------------------------ Reactome
REACTOME = "https://reactome.org/ContentService"


def reactome_reactions_for(accession: str) -> list[dict]:
    url = f"{REACTOME}/data/mapping/UniProt/{accession}/reactions?species=9606"
    res = get_json(url, tag="reactome-map", allow_404=True)["response"]
    return res or []


def reactome_query_ids(ids: list[str], batch: int = 20) -> list[dict]:
    out: list[dict] = []
    for i in range(0, len(ids), batch):
        chunk = ",".join(ids[i:i + batch])
        res = get_json(f"{REACTOME}/data/query/ids", data=chunk,
                       tag="reactome-query")["response"]
        out.extend(res or [])
    return out


def reactome_participants(st_id: str) -> list[dict]:
    url = f"{REACTOME}/data/participants/{st_id}"
    res = get_json(url, tag="reactome-part", allow_404=True)["response"]
    return res or []
