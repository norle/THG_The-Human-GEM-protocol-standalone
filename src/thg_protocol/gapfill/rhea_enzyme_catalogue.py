"""Freeze experimentally supported human Rhea enzyme reactions (Human Database).

A record is kept when a reviewed human UniProt protein has a catalytic
activity with experimental evidence (``ECO:0000269``, PubMed) whose Rhea
reaction is approved, chemically balanced and not a transport, and every
participant is a ChEBI compound (no ``GENERIC:`` or ``POLYMER:`` compound in
``rhea.rdf``, no comma-joined residue list in the equation). Activities with
other evidence are counted, never recorded.

The compartment comes from the protein's UniProt subcellular locations: each
``SL-`` ID maps to GO terms through UniProt's SL→GO table, and each GO term
goes through β2's resolver (``curation.go.resolve_go_compartment``) with the
build's ``compartment_go_terms`` and ``compartment_go_aliases``. Every
resolved compartment gets one record; a protein with no location that maps
goes to ``c`` and is flagged ``"default-cytosol"``. With membrane-side evidence
(``sides``) the same rules as β2's apply (``curation.placement``): a membrane
enzyme goes to the volume it faces, and a record on a surface names it in
``"surface"`` while its terms name the volume; ``gapfill.rhea`` moves the
surface's resident species when it places the record.

A record is one-way (``"forward"``, terms written in that direction) only
when UniProt gives exactly one physiological direction with experimental
evidence; otherwise it is ``"both"``. A non-numeric coefficient in the Rhea
definition (``n``, ``2n``, ``(n+1)``) marks it ``"stoichiometry":
"undefined"``.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from thg_protocol.curation.go import parse_obo, resolve_go_compartment
from thg_protocol.curation.placement import Placer

from .rhea_catalogue import RDF, RH, _ensembl_genes, _experimental, _metanetx, _payload

_PARTICIPANT = re.compile(r".*/Participant_(\d+)_compound_(\d+)$")
_COMPOUND = re.compile(r".*/Compound_(\d+)$")
_CHEMICAL = re.compile(r"(?:(\d+) )?(CHEBI:\d+)")
_UNDEFINED = re.compile(r"(?:^| \+ | <?=>? )(?:\(n[+-]\d+\)|\d*n) ")


def _classify(tar: tarfile.TarFile, release: str) -> tuple[set, set, set]:
    """Rhea IDs that are enzymatic, transports, and with a non-ChEBI participant.

    Enzymatic: approved, chemically balanced and not a transport. Transport:
    ``isTransport`` (any status). Non-ChEBI: a participant compound whose
    accession is not ``CHEBI:`` (``GENERIC:``, ``POLYMER:``).
    """
    enzymatic: set[str] = set()
    transport: set[str] = set()
    participants: dict[str, set[str]] = defaultdict(set)  # compound -> reactions
    generic: set[str] = set()
    with gzip.open(tar.extractfile(f"{release}/rdf/rhea.rdf.gz")) as rdf:  # type: ignore[arg-type]
        for _, element in ET.iterparse(rdf):
            if element.tag != RDF + "Description":
                continue
            about = str(element.get(RDF + "about", ""))
            if match := _PARTICIPANT.fullmatch(about):
                participants[match[2]].add(match[1])
            elif match := _COMPOUND.fullmatch(about):
                accession = element.findtext(RH + "accession") or ""
                if accession and not accession.startswith("CHEBI:"):
                    generic.add(match[1])
            elif (rid := element.findtext(RH + "id")) is not None:
                status = element.find(RH + "status")
                approved = status is not None and str(
                    status.get(RDF + "resource", "")
                ).endswith("/Approved")
                if element.findtext(RH + "isTransport") == "true":
                    transport.add(str(rid))
                elif (
                    approved and element.findtext(RH + "isChemicallyBalanced") == "true"
                ):
                    enzymatic.add(str(rid))
            element.clear()
    non_chebi = {rid for cid in generic for rid in participants.get(cid, ())}
    return enzymatic, transport, non_chebi


def _enzyme_equations(
    tar: tarfile.TarFile, release: str, wanted: set[str]
) -> dict[str, dict[str, Any]]:
    """Rhea ID -> definition, ``(chebi, coefficient)`` terms and ``undefined``.

    An equation with a participant that is not a single ``CHEBI:`` ID (a
    comma-joined residue list, a ``GENERIC:`` or ``POLYMER:`` term) maps to
    ``None``.
    """
    text = gzip.decompress(
        tar.extractfile(f"{release}/txt/rhea-reactions.txt.gz").read()  # type: ignore[union-attr]
    ).decode()
    result: dict[str, dict[str, Any] | None] = {}
    for block in text.split("///"):
        fields = dict(
            (line[:12].strip(), line[12:].strip())
            for line in block.strip().splitlines()
            if line[:12].strip()
        )
        rid = fields.get("ENTRY", "").removeprefix("RHEA:")
        definition, equation = fields.get("DEFINITION", ""), fields.get("EQUATION", "")
        if rid not in wanted or " = " not in equation:
            continue
        terms = []
        for sign, side in zip((-1, 1), equation.split(" = "), strict=True):
            for chemical in side.split(" + "):
                match = _CHEMICAL.fullmatch(chemical.strip())
                if not match:
                    terms = None
                    break
                terms.append((match[2], sign * int(match[1] or 1)))
            if terms is None:
                break
        result[rid] = (
            None
            if terms is None
            else {
                "definition": definition,
                "terms": terms,
                "undefined": bool(_UNDEFINED.search(definition)),
            }
        )
    return result  # type: ignore[return-value]


def _sl_to_go(path: Path) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines()[1:]:
        sl_id, _, terms = line.partition("\t")
        go_ids = [
            term.strip()[:10]
            for term in terms.split(";")
            if term.strip().startswith("GO:")
        ]
        if sl_id and go_ids:
            mapping[sl_id] = go_ids
    return mapping


def _compartments(
    entry: Mapping[str, Any],
    sl_to_go: Mapping[str, list[str]],
    graph: Mapping[str, Any],
    compartment_go_terms: Mapping[str, str],
    compartment_go_aliases: Mapping[str, str],
    placer: Placer | None = None,
) -> tuple[set[str], bool]:
    """Placements of the protein's UniProt locations, and if a face is unknown."""
    found: set[str] = set()
    unknown = False
    for comment in entry.get("comments", []):
        if comment.get("commentType") != "SUBCELLULAR LOCATION":
            continue
        for item in comment.get("subcellularLocations", []):
            location = item.get("location", {})
            name = str(location.get("value", ""))
            for go_id in sl_to_go.get(str(location.get("id", "")), []) or [None]:
                if placer is not None:
                    placed = placer.resolve(
                        name,
                        go_id,
                        accession=str(entry["primaryAccession"]),
                        sl_id=str(location.get("id", "")),
                    )
                    found.update(placed.get("placements", ()))  # type: ignore[arg-type]
                    unknown |= placed.get("reason") == "side-unknown"
                    continue
                resolved = resolve_go_compartment(
                    name,
                    go_id,
                    graph,
                    compartment_go_terms,
                    compartment_go_aliases=compartment_go_aliases,
                )
                if resolved.get("status") == "resolved":
                    found.update(resolved["target_compartment_ids"])  # type: ignore[arg-type]
    return found, unknown


def _sha256(path: Path | None) -> str | None:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None


def freeze_enzymes(
    archive: Path,
    proteins: Path,
    sl_to_go: Path,
    go_obo: Path,
    compartment_go_terms: Mapping[str, str],
    compartment_go_aliases: Mapping[str, str],
    ph_mapping: Path | None,
    metanetx: tuple[Path, Path] | None,
    *,
    release: str = "141",
    sides: Path | None = None,
    compartment_types: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the enzyme catalogue (``schema_version`` 3, ``kind`` ``"enzyme"``)."""
    entries = json.loads(_payload(proteins))["results"]
    with tarfile.open(archive) as tar:
        enzymatic, transport, non_chebi = _classify(tar, release)
        equations = _enzyme_equations(tar, release, enzymatic - non_chebi)
    graph = parse_obo(Path(go_obo).read_text(encoding="utf-8"))
    placer = (
        Placer(
            graph,
            compartment_go_terms,
            aliases=compartment_go_aliases,
            types=compartment_types,
            sides=json.loads(_payload(sides)),
        )
        if sides
        else None
    )
    locations = _sl_to_go(sl_to_go)
    genes = _ensembl_genes(proteins)
    funnel: dict[str, Any] = {
        "proteins": 0,
        "activities": 0,
        "experimental_activities": 0,
        "experimental_rhea_reactions": 0,
        "other_evidence_activities": 0,
        "transport_skipped": 0,
        "non_chebi_participant": 0,
        "unbalanced_or_unapproved": 0,
        "default_cytosol": 0,
    }
    records = []
    experimental_rhea: set[str] = set()
    for entry in entries:
        if entry.get("entryType") != "UniProtKB reviewed (Swiss-Prot)":
            continue
        funnel["proteins"] += 1
        accession = entry["primaryAccession"]
        symbol = ((entry.get("genes") or [{}])[0].get("geneName") or {}).get("value")
        grouped: dict[str, dict[str, set]] = {}
        for comment in entry.get("comments", []):
            if comment.get("commentType") != "CATALYTIC ACTIVITY":
                continue
            reaction = comment.get("reaction", {})
            references = _experimental(reaction.get("evidences", []))
            directions = {
                item["directionType"]
                for item in comment.get("physiologicalReactions", [])
                if _experimental(item.get("evidences", []))
            }
            for xref in reaction.get("reactionCrossReferences", []):
                # Generic compounds are cross-referenced as RHEA-COMP:<n>.
                identifier = str(xref.get("id", ""))
                if xref.get("database") != "Rhea" or not identifier.startswith("RHEA:"):
                    continue
                rid = identifier.removeprefix("RHEA:")
                group = grouped.setdefault(
                    rid, {"references": set(), "directions": set()}
                )
                group["references"] |= references
                if references:
                    group["directions"] |= directions
        compartments: set[str] | None = None
        side_unknown = False
        for rid, group in sorted(grouped.items()):
            funnel["activities"] += 1
            if not group["references"]:
                funnel["other_evidence_activities"] += 1
                continue
            funnel["experimental_activities"] += 1
            experimental_rhea.add(rid)
            if rid in transport:
                funnel["transport_skipped"] += 1
                continue
            if rid in non_chebi or (rid in equations and equations[rid] is None):
                funnel["non_chebi_participant"] += 1
                continue
            if rid not in equations:
                funnel["unbalanced_or_unapproved"] += 1
                continue
            equation = equations[rid]
            directions = group["directions"]
            terms = list(equation["terms"])
            if len(directions) == 1:
                direction = "forward"
                if directions == {"right-to-left"}:
                    terms = [(c, -n) for c, n in terms]
            else:
                direction = "both"
            terms = sorted(terms, key=lambda term: term[1] > 0)
            if compartments is None:
                compartments, side_unknown = _compartments(
                    entry,
                    locations,
                    graph,
                    compartment_go_terms,
                    compartment_go_aliases,
                    placer,
                )
            placed = sorted(compartments) or [None]
            for compartment in placed:
                surface, _, letter = (compartment or "c").rpartition("/")
                extra = {"symbol": symbol} if symbol else {}
                if surface:
                    extra["surface"] = surface
                if compartment is None and side_unknown:
                    extra["side"] = "unknown"
                records.append(
                    {
                        **extra,
                        "rhea": f"RHEA:{rid}",
                        "uniprot": accession,
                        "genes": genes.get(accession, []),
                        "reference": "PMID:" + min(group["references"], key=int),
                        "location": compartment or "default-cytosol",
                        "membrane": letter,
                        "equation": equation["definition"],
                        "direction": direction,
                        "stoichiometry": "undefined"
                        if equation["undefined"]
                        else "defined",
                        "terms": [[c, letter, n] for c, n in terms],
                    }
                )
    records = sorted(
        {json.dumps(r, sort_keys=True): r for r in records}.values(),
        key=lambda r: (int(r["rhea"].split(":")[1]), r["uniprot"], r["membrane"]),
    )
    chemicals = {term[0] for record in records for term in record["terms"]}
    aliases: dict[str, str] = {}
    if ph_mapping is not None:
        with open(ph_mapping, encoding="utf-8") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                source, target = f"CHEBI:{row['CHEBI']}", f"CHEBI:{row['CHEBI_PH7_3']}"
                if source != target and target in chemicals:
                    aliases[source] = target
    funnel["experimental_rhea_reactions"] = len(experimental_rhea)
    funnel["default_cytosol"] = sum(r["location"] == "default-cytosol" for r in records)
    if placer is not None:
        funnel["default_cytosol_side_unknown"] = sum("side" in r for r in records)
        funnel["records_per_surface"] = dict(
            sorted(Counter(r["surface"] for r in records if "surface" in r).items())
        )
    funnel["records"] = len(records)
    funnel["records_per_compartment"] = dict(
        sorted(Counter(r["membrane"] for r in records).items())
    )
    funnel["undefined_stoichiometry"] = sum(
        r["stoichiometry"] == "undefined" for r in records
    )
    catalogue: dict[str, Any] = {
        "schema_version": 3,
        "kind": "enzyme",
        "taxon": 9606,
        "rhea_release": int(release),
        "archive_sha256": _sha256(archive),
        "uniprot_input_sha256": _sha256(proteins),
        "sl_to_go_sha256": _sha256(sl_to_go),
        "go_obo_sha256": _sha256(go_obo),
        "ph_mapping_sha256": _sha256(ph_mapping),
        "compartment_go_terms": dict(sorted(compartment_go_terms.items())),
        "compartment_go_aliases": dict(sorted(compartment_go_aliases.items())),
        **(
            {
                "membrane_sides_sha256": _sha256(sides),
                "surfaces": sorted(placer.surfaces),
            }
            if placer is not None
            else {}
        ),
        "aliases": dict(sorted(aliases.items())),
        "chemicals": {},
        "records": records,
    }
    if metanetx is not None:
        chem_xref, chem_prop = metanetx
        table, multiple = _metanetx(chem_xref, chem_prop, chemicals)
        funnel["metanetx_multiple"] = multiple
        catalogue["metanetx_release"] = "4.4"
        catalogue["chem_xref_sha256"] = _sha256(chem_xref)
        catalogue["chem_prop_sha256"] = _sha256(chem_prop)
        catalogue["chemicals"] = table
    catalogue["funnel"] = funnel
    return catalogue


__all__ = ["freeze_enzymes"]
