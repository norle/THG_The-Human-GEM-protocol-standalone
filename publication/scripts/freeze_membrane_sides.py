"""Freeze which face of a membrane each reviewed human protein works on.

Usage, from the repository root:
    python publication/scripts/freeze_membrane_sides.py \\
        publication/ws1/placement/uniprot-human-topology.json.gz OUTPUT.json \\
        --supplementary PATH/membrane-sidedness/genes.csv

The rules are in ``thg_protocol.curation.placement``. ``--supplementary`` adds
the GO and Reactome calls of the v8 membrane-sidedness analysis, used only
where UniProt gives no face.
"""

import argparse
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from thg_protocol.curation.placement import freeze_sides  # noqa: E402

MEMBRANE = {"a": "GO:0005886", "i": "GO:0005743", "v": "GO:0031982"}
SIDE = {
    "cyto": "cytoplasmic",
    "exo": "lumenal",
    "ims": "intermembrane",
    "matrix": "matrix",
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uniprot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--supplementary", type=Path)
    args = parser.parse_args()
    extra: dict[str, dict[str, dict[str, str]]] = {}
    if args.supplementary:
        with args.supplementary.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                source = row["predicted_source"]
                if row["predicted_side"] in SIDE and source.startswith(
                    ("GO ", "Reactome ")
                ):
                    extra.setdefault(row["gene"], {})[
                        MEMBRANE[row["membrane_compartment"]]
                    ] = {"side": SIDE[row["predicted_side"]], "source": source}
    entries = json.loads(gzip.decompress(args.uniprot.read_bytes()))["results"]
    snapshot = freeze_sides(entries, extra)
    snapshot["uniprot_release"] = "2026_04"
    snapshot["uniprot_sha256"] = hashlib.sha256(args.uniprot.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(snapshot, sort_keys=True) + "\n")
    print(
        f"{len(snapshot['proteins'])} proteins, {len(snapshot['genes'])} genes, "
        f"{len(extra)} genes with a supplementary call"
    )
