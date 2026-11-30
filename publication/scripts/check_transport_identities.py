"""Blind equation matching on existing Build B reactions, then reveal their Rhea IDs."""

import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


def signature(terms):
    items = sorted(terms)
    scale = items[0][2]
    return tuple((cid, comp, Fraction(n) / scale) for cid, comp, n in items)


def main(model_path, catalog_path):
    model = json.loads(model_path.read_text())
    catalog = json.loads(catalog_path.read_text())
    equations = {}
    for record in catalog["records"]:
        equations.setdefault(signature(record["terms"]), set()).add(record["rhea"])
    metabolites = {m["id"]: m for m in model["metabolites"]}
    counts = Counter()
    disagreements = []
    for reaction in model["reactions"]:
        terms = []
        for mid, n in reaction["metabolites"].items():
            met = metabolites[mid]
            ids = met.get("annotation", {}).get("chebi", [])
            if isinstance(ids, str):
                ids = [ids]
            mapped = {catalog["aliases"].get(i, i) for i in ids}
            if len(mapped) != 1:
                break
            terms.append((mapped.pop(), met["compartment"], n))
        else:
            matches = equations.get(signature(terms), set()) if terms else set()
            if matches:
                ids = reaction.get("annotation", {}).get("rhea", [])
                if isinstance(ids, str):
                    ids = [ids]
                annotated = {"RHEA:" + str(i).removeprefix("RHEA:") for i in ids}
                counts["matched_equations"] += 1
                if not annotated:
                    counts["without_model_rhea_id"] += 1
                elif matches & annotated:
                    counts["shared_model_rhea_id"] += 1
                else:
                    counts["different_model_rhea_id"] += 1
                    disagreements.append(
                        {
                            "reaction": reaction["id"],
                            "model": sorted(annotated),
                            "catalog": sorted(matches),
                        }
                    )
    print(
        json.dumps({"counts": dict(counts), "disagreements": disagreements}, indent=2)
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
