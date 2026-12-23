"""Freeze the experimentally supported human Rhea enzyme catalogue (Human Database).

Usage, from the repository root (writes the catalogue to stdout):
    python publication/scripts/freeze_rhea_enzymes.py ~/thg-inputs/141.tar.bz2 \\
        publication/ws1/rhea-enzymes/uniprot-human-enzymes-2026-12-11.json.gz \\
        --sl-go publication/ws1/rhea-enzymes/uniprot-locations-sl-go-2026-12-11.tsv \\
        --go-obo publication/ws2/hpa/go/go-basic.obo \\
        --config publication/ws1/release-reference-rigs.json \\
        --ph-mapping publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz \\
        --chem-xref ~/thg-inputs/chem_xref.tsv.gz \\
        --chem-prop ~/thg-inputs/chem_prop.tsv.gz > configs/rhea-enzymes-v1.json

The compartments come from the build config's ``beta2.compartment_go_terms``
and ``beta2.compartment_go_aliases``. The rules are in
``thg_protocol.gapfill.rhea_enzyme_catalogue``.
"""

import argparse
import gzip
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from thg_protocol.gapfill.rhea_enzyme_catalogue import freeze_enzymes  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("proteins", type=Path)
    parser.add_argument("--sl-go", type=Path, required=True)
    parser.add_argument("--go-obo", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--ph-mapping", type=Path, required=True)
    parser.add_argument("--chem-xref", type=Path, required=True)
    parser.add_argument("--chem-prop", type=Path, required=True)
    parser.add_argument("--release", default="141")
    parser.add_argument(
        "--sides", type=Path, help="membrane-side snapshot (freeze_membrane_sides.py)"
    )
    args = parser.parse_args()
    beta2 = json.loads(args.config.read_text())["beta2"]
    mapping = args.ph_mapping
    with tempfile.TemporaryDirectory() as scratch:
        if mapping.suffix == ".gz":
            plain = Path(scratch) / mapping.stem
            with gzip.open(mapping, "rb") as source, plain.open("wb") as target:
                shutil.copyfileobj(source, target)
            mapping = plain
        snapshot = freeze_enzymes(
            args.archive,
            args.proteins,
            args.sl_go,
            args.go_obo,
            beta2["compartment_go_terms"],
            beta2.get("compartment_go_aliases", {}),
            mapping,
            (args.chem_xref, args.chem_prop),
            release=args.release,
            sides=args.sides,
            compartment_types=beta2.get("compartment_types"),
        )
    snapshot["ph_mapping_source"] = "Rhea release 143 tsv/chebi_pH7_3_mapping.tsv"
    snapshot["inputs_retrieved"] = "2026-12-11"
    snapshot["uniprot_release"] = "2026_04"
    sys.stdout.write(json.dumps(snapshot, indent=2) + "\n")
