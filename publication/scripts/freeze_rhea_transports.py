"""Freeze membrane-specific, reviewed human transport chemistry from Rhea 141."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import tarfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

RH = "{http://rdf.rhea-db.org/}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
# Only membranes whose two aqueous compartments are explicit in the model.
MEMBRANES = {
    "Cell membrane": ("c", "e"),
    "Lysosome membrane": ("c", "l"),
    "Endoplasmic reticulum membrane": ("c", "r"),
    "Golgi apparatus membrane": ("c", "g"),
    "Peroxisome membrane": ("c", "x"),
}
# Experimentally characterized lysosomal efflux. Rhea left/right varies by reaction.
EFFLUX = {
    ("O60931", "66172"),
    ("Q8NBW4", "73011"),
    ("Q8NBW4", "68572"),
    ("Q8NBW4", "73419"),
}


def freeze(archive, proteins):
    payload = proteins.read_bytes()
    if proteins.suffix == ".gz":
        payload = gzip.decompress(payload)
    human = json.loads(payload)["results"]
    entries = {
        p["primaryAccession"]: p
        for p in human
        if p["entryType"] == "UniProtKB reviewed (Swiss-Prot)"
    }
    with tarfile.open(archive) as tar:

        def tsv(name):
            return csv.reader(
                io.TextIOWrapper(tar.extractfile(f"141/tsv/{name}.tsv")), delimiter="\t"
            )

        linked = defaultdict(set)
        for _, _, master, acc in tsv("rhea2uniprot_sprot"):
            if acc in entries:
                linked[master].add(acc)
        names = defaultdict(set)
        for cid, name in tsv("chebiId_name"):
            names[name.strip()].add(cid)
        mappings = list(tsv("chebi_pH7_3_mapping"))[1:]
        records = []
        with gzip.open(tar.extractfile("141/rdf/rhea.rdf.gz")) as rdf:
            for _, elem in ET.iterparse(rdf):
                if elem.tag != RDF + "Description":
                    continue
                master = elem.findtext(RH + "id")
                if (
                    master in linked
                    and elem.findtext(RH + "isTransport") == "true"
                    and elem.findtext(RH + "isChemicallyBalanced") == "true"
                    and elem.find(RH + "status")
                    .get(RDF + "resource")
                    .endswith("/Approved")
                ):
                    equation = elem.findtext(RH + "equation")
                    for acc in sorted(linked[master]):
                        records.extend(match(entries[acc], master, equation, names))
                elem.clear()
    chemicals = {term[0] for record in records for term in record["terms"]}
    aliases = {
        f"CHEBI:{a}": f"CHEBI:{b}"
        for a, b, _ in mappings
        if a != b and f"CHEBI:{b}" in chemicals
    }
    return {
        "schema_version": 1,
        "taxon": 9606,
        "rhea_release": 141,
        "uniprot_input_sha256": hashlib.sha256(payload).hexdigest(),
        "aliases": aliases,
        "records": sorted(records, key=lambda r: (r["rhea"], r["uniprot"], r["terms"])),
    }


def match(protein, master, equation, names):
    acc = protein["primaryAccession"]
    comments = protein.get("comments", [])
    for activity in comments:
        reaction = activity.get("reaction", {})
        if reaction.get("name") != equation:
            continue
        directions = {
            x["directionType"] for x in activity.get("physiologicalReactions", [])
        }
        reversible = directions == {"left-to-right", "right-to-left"}
        efflux = (acc, master) in EFFLUX
        if not reversible and not efflux:
            continue
        references = {
            x["id"]
            for x in reaction.get("evidences", [])
            if x.get("source") == "PubMed" and x["evidenceCode"] == "ECO:0000269"
        }
        if not references:
            continue
        sides = equation.split(" = ")
        if len(sides) != 2:
            continue
        parsed = []
        for sign, side in zip((-1, 1), sides, strict=True):
            for word in side.split(" + "):
                term = re.fullmatch(r"(?:(\d+) )?(.+)\((in|out)\)", word)
                if term and len(names[term[2]]) == 1:
                    parsed.append(
                        (next(iter(names[term[2]])), term[3], sign * int(term[1] or 1))
                    )
        if len(parsed) != sum(len(s.split(" + ")) for s in sides):
            continue
        # Restrict automatic placement to simple aqueous uniports. Lipid flops
        # between membrane leaflets require a different compartment mapping.
        if not efflux and (
            len(parsed) != 2 or "phospho" in equation or parsed[0][0] != parsed[1][0]
        ):
            continue
        locations = set()
        for c in comments:
            if c.get("molecule") != activity.get("molecule"):
                continue
            for item in c.get("subcellularLocations", []):
                loc = item["location"]
                if any(
                    x.get("source") == "PubMed" and x["evidenceCode"] == "ECO:0000269"
                    for x in loc.get("evidences", [])
                ):
                    locations.add(loc["value"])
        for location in sorted(locations & MEMBRANES.keys()):
            if efflux and location != "Lysosome membrane":
                continue
            inside, outside = MEMBRANES[location]
            cargo = parsed[0][0]
            ordered = sorted(parsed, key=lambda t: t[0] != cargo)
            if (
                len(ordered) < 2
                or ordered[1][0] != cargo
                or ordered[0][1] == ordered[1][1]
            ):
                continue

            outside_side = ordered[0][1] if efflux else "out"
            placement = {
                side: outside if side == outside_side else inside
                for side in ("in", "out")
            }

            yield {
                "rhea": "RHEA:" + master,
                "uniprot": acc,
                "reference": "PMID:" + min(references),
                "membrane": location,
                "equation": equation,
                "reversible": reversible,
                "terms": [[cid, placement[side], n] for cid, side, n in ordered],
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "proteins", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    snapshot = freeze(args.archive, args.proteins)
    snapshot["records"] = list(
        {json.dumps(r, sort_keys=True): r for r in snapshot["records"]}.values()
    )
    args.output.write_text(json.dumps(snapshot, indent=2) + "\n")
