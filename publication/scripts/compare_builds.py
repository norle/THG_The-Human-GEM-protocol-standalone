"""Compare two builds of the reference: structure must match, annotations may differ.

Fails (exit 1) when any reaction ID, bound, stoichiometry, gene rule,
metabolite ID, formula or charge differs. Differences in reaction, metabolite
and gene annotations, gene names, the gene list and compartment names are
listed in the output but do not fail it.

Usage, from the repo root:
    PYTHONPATH=src python compare_builds.py A_MODEL B_MODEL OUT_JSON
"""

import hashlib
import json
import sys
from pathlib import Path

from thg_protocol.io.models import load_model


def _ids(a, b):
    return {"only_a": sorted(a - b), "only_b": sorted(b - a)}


def _differ(pairs):
    return [{"id": key, "a": va, "b": vb} for key, va, vb in pairs if va != vb]


def compare(a, b) -> dict:
    ra = {r.id: r for r in a.reactions}
    rb = {r.id: r for r in b.reactions}
    ma = {m.id: m for m in a.metabolites}
    mb = {m.id: m for m in b.metabolites}
    shared_r = sorted(ra.keys() & rb.keys())
    shared_m = sorted(ma.keys() & mb.keys())

    def stoichiometry(reaction):
        return {
            m.id: float(v) for m, v in sorted(reaction.metabolites.items(), key=str)
        }

    structural = {
        "reaction_ids": _ids(ra.keys(), rb.keys()),
        "metabolite_ids": _ids(ma.keys(), mb.keys()),
        "bounds": _differ(
            (
                i,
                [float(ra[i].lower_bound), float(ra[i].upper_bound)],
                [float(rb[i].lower_bound), float(rb[i].upper_bound)],
            )
            for i in shared_r
        ),
        "stoichiometry": _differ(
            (i, stoichiometry(ra[i]), stoichiometry(rb[i])) for i in shared_r
        ),
        "gene_rules": _differ(
            (i, ra[i].gene_reaction_rule, rb[i].gene_reaction_rule) for i in shared_r
        ),
        "formulas": _differ((i, ma[i].formula, mb[i].formula) for i in shared_m),
        "charges": _differ((i, ma[i].charge, mb[i].charge) for i in shared_m),
    }
    structural = {
        key: value
        for key, value in structural.items()
        if (value["only_a"] or value["only_b"] if isinstance(value, dict) else value)
    }
    ga = {g.id: g for g in a.genes}
    gb = {g.id: g for g in b.genes}
    names = {
        key: [a.compartments.get(key), b.compartments.get(key)]
        for key in sorted(a.compartments.keys() | b.compartments.keys())
        if a.compartments.get(key) != b.compartments.get(key)
    }
    annotations = {
        "reactions": [i for i in shared_r if ra[i].annotation != rb[i].annotation],
        "metabolites": [i for i in shared_m if ma[i].annotation != mb[i].annotation],
        "genes": sorted(
            i
            for i in ga.keys() & gb.keys()
            if (ga[i].annotation, ga[i].name) != (gb[i].annotation, gb[i].name)
        ),
        "gene_ids": _ids(ga.keys(), gb.keys()),
        "compartment_names": names,
    }
    return {
        "passed": not structural,
        "structural": structural,
        "annotations": annotations,
    }


def main(a_path: str, b_path: str, out: str) -> int:
    result = {
        "a": {
            "path": a_path,
            "sha256": hashlib.sha256(Path(a_path).read_bytes()).hexdigest(),
        },
        "b": {
            "path": b_path,
            "sha256": hashlib.sha256(Path(b_path).read_bytes()).hexdigest(),
        },
        **compare(load_model(Path(a_path)), load_model(Path(b_path))),
    }
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    counts = {
        key: sum(map(len, value.values())) if key == "gene_ids" else len(value)
        for key, value in result["annotations"].items()
    }
    print(
        "passed" if result["passed"] else "FAILED", sorted(result["structural"]), counts
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
