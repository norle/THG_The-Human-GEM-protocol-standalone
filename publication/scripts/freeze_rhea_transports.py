"""Freeze membrane-specific, reviewed human Rhea transports (schema 2).

Usage, from the repository root:
    python publication/scripts/freeze_rhea_transports.py \
        141.tar.bz2 \
        publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz \
        publication/ws1/rhea/uniprot-human-transport-ensembl-2026-12-04.json.gz \
        publication/ws1/rhea/chebi_pH7_3_mapping-rhea143.tsv.gz \
        configs/rhea-transports-v2.json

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
    args = parser.parse_args()
    mapping = args.ph_mapping
    with tempfile.TemporaryDirectory() as scratch:
        if mapping.suffix == ".gz":
            plain = Path(scratch) / mapping.stem
            with gzip.open(mapping, "rb") as source, plain.open("wb") as target:
                shutil.copyfileobj(source, target)
            mapping = plain
        snapshot = freeze(args.archive, args.proteins, args.ensembl, mapping)
    snapshot["ph_mapping_source"] = "Rhea release 143 tsv/chebi_pH7_3_mapping.tsv"
    snapshot["inputs_retrieved"] = "2026-12-04"
    args.output.write_text(json.dumps(snapshot, indent=2) + "\n")
