"""Where do unusual-proton and fractional-coefficient reactions come from?

Runs the validation's own ``unusual_protons`` and ``fractional_coefficients``
(no reference model, as in ``draft-v4-results/quality``) and classifies each
flagged reaction:

- ``native-inherited``: same ID and stoichiometry in patched Human-GEM 2.1.1
- ``native-changed``: same ID in patched Human-GEM, different stoichiometry
- ``copy-inherits-parent``: a β2 copy (``THG_marNNNNN_<comp>_…``) whose
  coefficients equal its parent's in the reference itself, comparing
  metabolites by base ID (``MAMnnnnn``, after mapping a copied metabolite
  through ``thg_source_metabolite``), since copies use the target
  compartment's pools
- ``copy-differs``: a β2 copy whose mapped coefficients differ from the parent's
- ``new``: anything else (gapfill, Rhea, pathway)

Usage, from the repo root:
    python measure.py MODEL PATCHED_HUMAN_GEM OUT_JSON
"""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "src")

from thg_protocol.io.models import load_model  # noqa: E402
from thg_protocol.validation import (  # noqa: E402
    fractional_coefficients,
    unusual_protons,
)


def coefficients(reaction, source=lambda m: m.id):
    return {source(m): round(float(v), 6) for m, v in reaction.metabolites.items()}


def base(metabolite):
    identifier = metabolite.annotation.get("thg_source_metabolite", metabolite.id)
    match = re.match(r"MAM\d+", identifier)
    return match.group(0) if match else identifier


def classify(model, patched, reaction_id):
    reaction = model.reactions.get_by_id(reaction_id)
    match = re.match(r"THG_(mar\d+)_[a-z]+_", reaction_id)
    if match:
        parent_id = match.group(1).upper()
        if parent_id not in model.reactions:
            return "copy-differs", parent_id

        parent = model.reactions.get_by_id(parent_id)
        same = coefficients(reaction, base) == coefficients(parent, base)
        return ("copy-inherits-parent" if same else "copy-differs"), parent_id
    if reaction_id in patched.reactions:
        same = coefficients(reaction) == coefficients(
            patched.reactions.get_by_id(reaction_id)
        )
        return ("native-inherited" if same else "native-changed"), reaction_id
    return "new", None


def main(model_path, patched_path, out):
    model = load_model(model_path)
    patched = load_model(patched_path)
    result = {
        "model": str(model_path),
        "model_sha256": hashlib.sha256(Path(model_path).read_bytes()).hexdigest(),
    }
    for name, check in (
        ("unusual_protons", unusual_protons),
        ("fractional_coefficients", fractional_coefficients),
    ):
        flagged = sorted(check(model)["reactions"])
        rows = {}
        for reaction_id in flagged:
            category, parent = classify(model, patched, reaction_id)
            rows[reaction_id] = {"category": category, "parent": parent}
        result[name] = {
            "flagged": len(flagged),
            "by_category": dict(Counter(row["category"] for row in rows.values())),
            "not_inherited": {
                key: row
                for key, row in rows.items()
                if row["category"] in {"copy-differs", "native-changed", "new"}
            },
            "reactions": rows,
        }
        print(name, len(flagged), result[name]["by_category"])
    Path(out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
