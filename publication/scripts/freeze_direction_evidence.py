"""Freeze UniProt physiological directions joined to Rhea master equations.

Usage, from the repository root:
    python publication/scripts/freeze_direction_evidence.py \
        UNIPROT_JSON_GZ RHEA_REACTIONS_TXT_GZ OUTPUT_JSON

UNIPROT_JSON_GZ is the reviewed human catalytic-activity query
(organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*, fields
accession, gene_primary, xref_ensembl, cc_catalytic_activity, JSON).
RHEA_REACTIONS_TXT_GZ is ``141/txt/rhea-reactions.txt.gz`` from the Rhea 141
release archive.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from thg_protocol.curation.directions import freeze_direction_evidence  # noqa: E402

if __name__ == "__main__":
    uniprot, rhea, output = map(Path, sys.argv[1:4])
    frozen = freeze_direction_evidence(uniprot, rhea)
    frozen["uniprot_query"] = (
        "organism_id:9606 AND reviewed:true AND cc_catalytic_activity:*"
    )
    frozen["uniprot_retrieved"] = "2026-12-04"
    frozen["rhea_release"] = 141
    output.write_text(json.dumps(frozen, indent=1, sort_keys=True) + "\n")
