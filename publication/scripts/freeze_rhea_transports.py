"""Freeze membrane-specific, reviewed human Rhea transports (schema 2 or 3).

Usage, from the repository root:
    python publication/scripts/freeze_rhea_transports.py \
        141.tar.bz2 \
        publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz \
        publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz \
        publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz \
        configs/rhea-transports-v2.json

Schema 3 (reference v7) adds ``--schema 3 --chem-xref chem_xref.tsv.gz
--chem-prop chem_prop.tsv.gz`` (MetaNetX 4.4) and writes
``configs/rhea-transports-v3.json``.

The rules are in ``thg_protocol.gapfill.rhea_catalogue``. The archived
33-record catalogue (``configs/rhea-transports.json``, schema 1) was built by
the previous version of this script and is kept unchanged.
"""

import argparse
import gzip
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from thg_protocol.gapfill.rhea_catalogue import freeze  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "proteins", "ensembl", "ph_mapping", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--schema", type=int, choices=(2, 3), default=2)
    parser.add_argument("--chem-xref", type=Path)
    parser.add_argument("--chem-prop", type=Path)
    parser.add_argument(
        "--membranes", type=Path, help='JSON {"<UniProt membrane>": ["in", "out"]}'
    )
    args = parser.parse_args()
    metanetx = None
    if args.schema == 3:
        if not (args.chem_xref and args.chem_prop):
            parser.error("--schema 3 needs --chem-xref and --chem-prop")
        metanetx = (args.chem_xref, args.chem_prop)
    mapping = args.ph_mapping
    with tempfile.TemporaryDirectory() as scratch:
        if mapping.suffix == ".gz":
            plain = Path(scratch) / mapping.stem
            with gzip.open(mapping, "rb") as source, plain.open("wb") as target:
                shutil.copyfileobj(source, target)
            mapping = plain
        kwargs = {"schema": 3, "metanetx": metanetx} if args.schema == 3 else {}
        if args.membranes:
            kwargs["membranes"] = json.loads(args.membranes.read_text())
        snapshot = freeze(args.archive, args.proteins, args.ensembl, mapping, **kwargs)
    snapshot["ph_mapping_source"] = "Rhea release 143 tsv/chebi_pH7_3_mapping.tsv"
    snapshot["inputs_retrieved"] = "2026-12-04"
    args.output.write_text(json.dumps(snapshot, indent=2) + "\n")
