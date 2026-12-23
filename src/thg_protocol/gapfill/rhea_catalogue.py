"""Freeze reviewed human Rhea transports (catalogue schemas 2 and 3).

A record is kept when its Rhea reaction is approved, chemically balanced and a
transport; a reviewed human protein has experimental (``ECO:0000269``, PubMed)
evidence for the activity and an experimental location on one of
``MEMBRANES``; and UniProt gives at least one physiological direction (the
``EFFLUX`` exceptions excepted). Rhea ``(in)`` is the cytosolic side, so every
membrane maps ``in`` to ``c`` and ``out`` to the lumen or the outside.

Each record carries all its terms, coupled ions included. One-way records are
written in their physiological direction; ``direction`` names how the first
transported chemical moves (``in-to-out`` or ``out-to-in``), or ``both``.
Lipid flips between leaflets (equations naming a ``phospho`` chemical) are
excluded.

Schema 3 (reference v7) changes three rules. An activity no longer needs a
physiological direction: a record is one-way only when its UniProt
physiological reaction carries experimental (``ECO:0000269``, PubMed)
evidence, otherwise ``both``; ``EFFLUX`` is not used. Membrane subtypes in
``MEMBRANES_V3`` are mapped. Terms with a non-numeric coefficient (``n H(+)``)
mark the record ``"stoichiometry": "undefined"`` instead of being read as 1.
A ``funnel`` counts what each rule kept.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import tarfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

RH = "{http://rdf.rhea-db.org/}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
#: UniProt membrane -> (in-side, out-side) compartments.
MEMBRANES = {
    "Cell membrane": ("c", "e"),
    "Lysosome membrane": ("c", "l"),
    "Endoplasmic reticulum membrane": ("c", "r"),
    "Golgi apparatus membrane": ("c", "g"),
    "Peroxisome membrane": ("c", "x"),
    "Mitochondrion inner membrane": ("c", "m"),
    "Cytoplasmic vesicle membrane": ("c", "v"),
}
#: Schema 3: ``MEMBRANES`` plus subtypes whose compartments are unambiguous.
MEMBRANES_V3 = {
    **MEMBRANES,
    "Apical cell membrane": ("c", "e"),
    "Basolateral cell membrane": ("c", "e"),
    "Basal cell membrane": ("c", "e"),
    "Golgi apparatus, Golgi stack membrane": ("c", "g"),
    "Golgi apparatus, trans-Golgi network membrane": ("c", "g"),
    "Sarcoplasmic reticulum membrane": ("c", "r"),
}
#: Experimentally characterized lysosomal efflux without a UniProt direction.
EFFLUX = {
    ("O60931", "66172"),
    ("Q8NBW4", "73011"),
    ("Q8NBW4", "68572"),
    ("Q8NBW4", "73419"),
}
_TERM = re.compile(r"(?:(\d+) )?(.+)\((in|out)\)")
_UNDEFINED = re.compile(r"\d*n ")


def _payload(path: Path) -> bytes:
    data = Path(path).read_bytes()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def _lines(path: Path):
    """Stream the data lines of a plain or gzipped TSV, skipping ``#`` lines."""
    with open(path, "rb") as probe:
        gzipped = probe.read(2) == b"\x1f\x8b"
    opener = gzip.open if gzipped else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip() and not line.startswith("#"):
                yield line.rstrip("\n").split("\t")


def _experimental(evidences: list[dict[str, Any]]) -> set[str]:
    return {
        str(item["id"])
        for item in evidences
        if item.get("source") == "PubMed" and item.get("evidenceCode") == "ECO:0000269"
    }


def _transports(tar: tarfile.TarFile, release: str) -> set[str]:
    ids: set[str] = set()
    with gzip.open(tar.extractfile(f"{release}/rdf/rhea.rdf.gz")) as rdf:  # type: ignore[arg-type]
        for _, element in ET.iterparse(rdf):
            if element.tag != RDF + "Description":
                continue
            status = element.find(RH + "status")
            if (
                element.findtext(RH + "isTransport") == "true"
                and element.findtext(RH + "isChemicallyBalanced") == "true"
                and status is not None
                and str(status.get(RDF + "resource", "")).endswith("/Approved")
            ):
                ids.add(str(element.findtext(RH + "id")))
            element.clear()
    return ids


def _equations(
    tar: tarfile.TarFile, release: str, wanted: set[str], *, undefined: bool = False
) -> dict[str, dict[str, Any]]:
    """Rhea ID -> definition and ``(chebi, side, coefficient)`` terms.

    With ``undefined``, a term named with a non-numeric coefficient (``n``,
    ``2n``) flags the equation ``undefined``; schema 2 reads it as 1.
    """
    text = gzip.decompress(
        tar.extractfile(f"{release}/txt/rhea-reactions.txt.gz").read()  # type: ignore[union-attr]
    ).decode()
    result: dict[str, dict[str, Any]] = {}
    for block in text.split("///"):
        fields = dict(
            (line[:12].strip(), line[12:].strip())
            for line in block.strip().splitlines()
            if line[:12].strip()
        )
        rid = fields.get("ENTRY", "").removeprefix("RHEA:")
        if rid not in wanted or " = " not in fields.get("DEFINITION", ""):
            continue
        definition, equation = fields["DEFINITION"], fields.get("EQUATION", "")
        names = [side.split(" + ") for side in definition.split(" = ")]
        chemicals = [side.split(" + ") for side in equation.split(" = ")]
        if len(names) != 2 or [len(s) for s in names] != [len(s) for s in chemicals]:
            continue
        terms = []
        flagged = False
        chemical_pattern = (
            r"(?:(\d+|\d*n) )?(CHEBI:\d+)" if undefined else r"(?:(\d+) )?(CHEBI:\d+)"
        )
        for sign, side_names, side_chemicals in zip(
            (-1, 1), names, chemicals, strict=True
        ):
            for name, chemical in zip(side_names, side_chemicals, strict=True):
                match = _TERM.fullmatch(name)
                chebi = re.fullmatch(chemical_pattern, chemical)
                if not match or not chebi:
                    terms = []
                    break
                if undefined and (
                    _UNDEFINED.match(match[2]) or (chebi[1] or "").endswith("n")
                ):
                    flagged = True
                terms.append((chebi[2], match[3], sign * int(match[1] or 1)))
            else:
                continue
            break
        if terms:
            result[rid] = {
                "definition": definition,
                "terms": terms,
                "undefined": flagged,
            }
    return result


def _ensembl_genes(path: Path | None) -> dict[str, list[str]]:
    if path is None:
        return {}
    genes: dict[str, set[str]] = defaultdict(set)
    for entry in json.loads(_payload(path))["results"]:
        for reference in entry.get("uniProtKBCrossReferences", []):
            if reference.get("database") != "Ensembl":
                continue
            for item in reference.get("properties", []):
                if item.get("key") == "GeneId":
                    genes[entry["primaryAccession"]].add(item["value"].split(".")[0])
    return {key: sorted(value) for key, value in genes.items()}


def _oriented(
    terms: list[tuple[str, str, int]], physiological: str
) -> tuple[list[tuple[str, str, int]], str]:
    """Terms in the physiological direction and the direction label."""
    if physiological == "right-to-left":
        terms = [(c, side, -n) for c, side, n in terms]
    terms = sorted(terms, key=lambda term: term[2] > 0)
    if physiological == "both":
        return terms, "both"
    produced = {c for c, _, n in terms if n > 0}
    cargo = next(term for term in terms if term[2] < 0 and term[0] in produced)
    return terms, f"{cargo[1]}-to-{'out' if cargo[1] == 'in' else 'in'}"


def _activities(
    entry: dict[str, Any],
    transports: set[str],
    *,
    experimental_directions: bool = False,
):
    """``(rhea id, references, directions, molecule)`` per experimental activity.

    With ``experimental_directions``, only physiological directions with
    experimental evidence are returned.
    """
    for comment in entry.get("comments", []):
        if comment.get("commentType") != "CATALYTIC ACTIVITY":
            continue
        reaction = comment.get("reaction", {})
        references = _experimental(reaction.get("evidences", []))
        if not references:
            continue
        for item in reaction.get("reactionCrossReferences", []):
            rid = str(item.get("id", "")).removeprefix("RHEA:")
            if item.get("database") == "Rhea" and rid in transports:
                directions = {
                    x["directionType"]
                    for x in comment.get("physiologicalReactions", [])
                    if not experimental_directions
                    or _experimental(x.get("evidences", []))
                }
                yield rid, references, directions, comment.get("molecule")


def _locations(entry: dict[str, Any], molecules: set[Any]) -> set[str]:
    found = set()
    for comment in entry.get("comments", []):
        if comment.get("commentType") != "SUBCELLULAR LOCATION":
            continue
        if comment.get("molecule") not in molecules:
            continue
        for item in comment.get("subcellularLocations", []):
            location = item.get("location", {})
            if _experimental(location.get("evidences", [])):
                found.add(location.get("value"))
    return found


def _metanetx(
    chem_xref: Path, chem_prop: Path, wanted: set[str]
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """ChEBI ID -> MetaNetX identity, name, formula and charge.

    A ChEBI ID cross-referenced to several MetaNetX chemicals takes the
    lexicographically smallest; those ChEBI IDs are returned as the second
    item. Chemicals without a MetaNetX entry get ``None`` throughout.
    """
    found: dict[str, set[str]] = defaultdict(set)
    for fields in _lines(chem_xref):
        source, mnx = fields[:2]
        prefix, _, number = source.partition(":")
        chebi = f"CHEBI:{number}"
        if prefix.lower() == "chebi" and chebi in wanted:
            found[chebi].add(mnx)
    chosen = {chebi: min(ids) for chebi, ids in found.items()}
    needed = set(chosen.values())
    properties: dict[str, dict[str, Any]] = {}
    for fields in _lines(chem_prop):
        if fields[0] not in needed:
            continue
        name, formula, charge = fields[1], fields[3], fields[4]
        properties[fields[0]] = {
            "name": name or None,
            "formula": formula or None,
            "charge": int(charge) if charge else None,
        }
    empty = {"name": None, "formula": None, "charge": None}
    table = {
        chebi: {"mnx": chosen.get(chebi), **properties.get(chosen.get(chebi), empty)}
        for chebi in sorted(wanted)
    }
    return table, sorted(chebi for chebi, ids in found.items() if len(ids) > 1)


def freeze(
    archive: Path,
    proteins: Path,
    ensembl: Path | None = None,
    ph_mapping: Path | None = None,
    *,
    release: str = "141",
    schema: int = 2,
    metanetx: tuple[Path, Path] | None = None,
    membranes: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, Any]:
    """Build the schema 2 or 3 catalogue from a Rhea release and UniProt JSON.

    ``metanetx`` (schema 3): MetaNetX 4.4 ``chem_xref.tsv`` and
    ``chem_prop.tsv``, plain or gzipped, frozen into a ``chemicals`` table.
    """
    if schema not in (2, 3):
        raise ValueError(f"unsupported catalogue schema {schema}")
    v3 = schema == 3
    if membranes is None:
        membranes = MEMBRANES_V3 if v3 else MEMBRANES
    elif any(len(set(pair)) != 2 for pair in membranes.values()):
        raise ValueError("a membrane must separate two different compartments")
    entries = json.loads(_payload(proteins))["results"]
    with tarfile.open(archive) as tar:
        transports = _transports(tar, release)
        equations = _equations(tar, release, transports, undefined=v3)
    genes = _ensembl_genes(ensembl)
    records = []
    funnel: dict[str, Any] = {
        "experimental_activities": 0,
        "lipid_flips": 0,
        "with_mapped_location": 0,
        "skipped_locations": defaultdict(int),
    }
    for entry in entries:
        if entry.get("entryType") != "UniProtKB reviewed (Swiss-Prot)":
            continue
        accession = entry["primaryAccession"]
        symbol = ((entry.get("genes") or [{}])[0].get("geneName") or {}).get("value")
        grouped: dict[str, dict[str, Any]] = {}
        for rid, references, directions, molecule in _activities(
            entry, set(equations), experimental_directions=v3
        ):
            group = grouped.setdefault(
                rid, {"references": set(), "directions": set(), "molecules": set()}
            )
            group["references"] |= references
            group["directions"] |= directions
            group["molecules"].add(molecule)
        for rid, group in sorted(grouped.items()):
            equation = equations[rid]
            funnel["experimental_activities"] += 1
            if "phospho" in equation["definition"]:
                funnel["lipid_flips"] += 1
                continue
            directions = group["directions"]
            if directions == {"left-to-right", "right-to-left"}:
                physiological = "both"
            elif len(directions) == 1:
                physiological = next(iter(directions))
            elif v3:
                physiological = "both"
            elif (accession, rid) in EFFLUX:
                left_cargo = equation["terms"][0][1]
                physiological = (
                    "left-to-right" if left_cargo == "out" else "right-to-left"
                )
            else:
                continue
            terms, direction = _oriented(list(equation["terms"]), physiological)
            found = _locations(entry, group["molecules"])
            locations = found & membranes.keys()
            if locations:
                funnel["with_mapped_location"] += 1
            else:
                for location in sorted(found) or ["(no experimental location)"]:
                    funnel["skipped_locations"][location] += 1
            for membrane in sorted(locations):
                if (
                    not v3
                    and (accession, rid) in EFFLUX
                    and membrane != "Lysosome membrane"
                ):
                    continue
                inside, outside = membranes[membrane]
                placement = {"in": inside, "out": outside}
                extra = (
                    {
                        "stoichiometry": "undefined"
                        if equation["undefined"]
                        else "defined"
                    }
                    if v3
                    else {}
                )
                if v3 and symbol:
                    extra["symbol"] = symbol
                records.append(
                    {
                        **extra,
                        "rhea": f"RHEA:{rid}",
                        "uniprot": accession,
                        "genes": genes.get(accession, []),
                        "reference": "PMID:" + min(group["references"], key=int),
                        "membrane": membrane,
                        "equation": equation["definition"],
                        "direction": direction,
                        "terms": [[c, placement[side], n] for c, side, n in terms],
                    }
                )
    chemicals = {term[0] for record in records for term in record["terms"]}
    aliases: dict[str, str] = {}
    if ph_mapping is not None:
        with open(ph_mapping, encoding="utf-8") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                source, target = f"CHEBI:{row['CHEBI']}", f"CHEBI:{row['CHEBI_PH7_3']}"
                if source != target and target in chemicals:
                    aliases[source] = target
    records = sorted(
        {json.dumps(r, sort_keys=True): r for r in records}.values(),
        key=lambda r: (r["rhea"], r["uniprot"], r["membrane"]),
    )
    catalogue: dict[str, Any] = {
        "schema_version": schema,
        "taxon": 9606,
        "rhea_release": int(release),
        "archive_sha256": hashlib.sha256(Path(archive).read_bytes()).hexdigest(),
        "uniprot_input_sha256": hashlib.sha256(Path(proteins).read_bytes()).hexdigest(),
        "ensembl_input_sha256": hashlib.sha256(Path(ensembl).read_bytes()).hexdigest()
        if ensembl
        else None,
        "ph_mapping_sha256": hashlib.sha256(Path(ph_mapping).read_bytes()).hexdigest()
        if ph_mapping
        else None,
        "aliases": dict(sorted(aliases.items())),
        "records": records,
    }
    if v3:
        funnel["skipped_locations"] = dict(sorted(funnel["skipped_locations"].items()))
        funnel["records"] = len(records)
        funnel["undefined_stoichiometry"] = sum(
            r["stoichiometry"] == "undefined" for r in records
        )
        if metanetx is not None:
            chem_xref, chem_prop = metanetx
            table, multiple = _metanetx(chem_xref, chem_prop, chemicals)
            funnel["metanetx_multiple"] = multiple
            catalogue["metanetx_release"] = "4.4"
            catalogue["chem_xref_sha256"] = hashlib.sha256(
                Path(chem_xref).read_bytes()
            ).hexdigest()
            catalogue["chem_prop_sha256"] = hashlib.sha256(
                Path(chem_prop).read_bytes()
            ).hexdigest()
            catalogue["chemicals"] = table
        catalogue["funnel"] = funnel
    return catalogue


__all__ = ["EFFLUX", "MEMBRANES", "MEMBRANES_V3", "freeze"]
