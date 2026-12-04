"""Schema 2 human Rhea transport catalogue."""

import gzip
import io
import json
import tarfile

import pytest

from thg_protocol.gapfill.rhea_catalogue import freeze

RDF_HEAD = (
    '<?xml version="1.0"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:rh="http://rdf.rhea-db.org/">\n'
)


def _rdf(ids, *, transport=True):
    body = "".join(
        f'<rdf:Description rdf:about="http://rdf.rhea-db.org/{rid}">'
        f"<rh:id>{rid}</rh:id>"
        '<rh:status rdf:resource="http://rdf.rhea-db.org/Approved"/>'
        "<rh:isChemicallyBalanced>true</rh:isChemicallyBalanced>"
        f"<rh:isTransport>{'true' if transport else 'false'}</rh:isTransport>"
        "</rdf:Description>\n"
        for rid in ids
    )
    return (RDF_HEAD + body + "</rdf:RDF>\n").encode()


# Rhea ID -> (DEFINITION, EQUATION)
REACTIONS = {
    "66172": (
        "L-cystine(out) + H(+)(out) = L-cystine(in) + H(+)(in)",
        "CHEBI:35491 + CHEBI:15378 = CHEBI:35491 + CHEBI:15378",
    ),
    "70000": (
        "L-proline(out) + H(+)(out) = L-proline(in) + H(+)(in)",
        "CHEBI:60039 + CHEBI:15378 = CHEBI:60039 + CHEBI:15378",
    ),
    "70004": (
        "urate(in) = urate(out)",
        "CHEBI:17775 = CHEBI:17775",
    ),
    "70008": (
        "citrate(in) + malate(out) = citrate(out) + malate(in)",
        "CHEBI:16947 + CHEBI:15589 = CHEBI:16947 + CHEBI:15589",
    ),
    "70012": (
        "a 1,2-diacyl-sn-glycero-3-phosphocholine(in) = "
        "a 1,2-diacyl-sn-glycero-3-phosphocholine(out)",
        "CHEBI:57643 = CHEBI:57643",
    ),
}


def _reactions_txt():
    lines = []
    for rid, (definition, equation) in REACTIONS.items():
        lines += [
            f"ENTRY       RHEA:{rid}",
            f"DEFINITION  {definition}",
            f"EQUATION    {equation}",
            "///",
        ]
    return gzip.compress(("\n".join(lines) + "\n").encode())


def _archive(path):
    with tarfile.open(path, "w:bz2") as tar:
        for name, payload in (
            ("141/rdf/rhea.rdf.gz", gzip.compress(_rdf(REACTIONS))),
            ("141/txt/rhea-reactions.txt.gz", _reactions_txt()),
        ):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    return path


EXPERIMENTAL = [{"evidenceCode": "ECO:0000269", "source": "PubMed", "id": "111"}]


def _activity(rid, directions, *, evidences=EXPERIMENTAL):
    name = REACTIONS[rid][0]
    master = int(rid)
    return {
        "commentType": "CATALYTIC ACTIVITY",
        "reaction": {
            "name": name,
            "reactionCrossReferences": [{"database": "Rhea", "id": f"RHEA:{rid}"}],
            "evidences": evidences,
        },
        "physiologicalReactions": [
            {
                "directionType": direction,
                "reactionCrossReference": {
                    "database": "Rhea",
                    "id": f"RHEA:{master + (1 if direction == 'left-to-right' else 2)}",
                },
                "evidences": EXPERIMENTAL,
            }
            for direction in directions
        ],
    }


def _location(value):
    return {
        "commentType": "SUBCELLULAR LOCATION",
        "subcellularLocations": [
            {"location": {"value": value, "evidences": EXPERIMENTAL}}
        ],
    }


def _protein(accession, activities, locations):
    return {
        "entryType": "UniProtKB reviewed (Swiss-Prot)",
        "primaryAccession": accession,
        "comments": [*activities, *map(_location, locations)],
    }


PROTEINS = [
    _protein("O60931", [_activity("66172", ["left-to-right"])], ["Lysosome membrane"]),
    _protein(
        "P00001",
        [_activity("70000", ["left-to-right", "right-to-left"])],
        ["Cell membrane"],
    ),
    _protein("P00002", [_activity("70004", ["left-to-right"])], ["Cell membrane"]),
    _protein("P00003", [_activity("70004", [])], ["Cell membrane"]),
    _protein(
        "P00004",
        [_activity("70008", ["left-to-right", "right-to-left"])],
        ["Mitochondrion inner membrane"],
    ),
    _protein(
        "P00005",
        [_activity("70012", ["left-to-right", "right-to-left"])],
        ["Cell membrane"],
    ),
]
ENSEMBL = [
    {
        "primaryAccession": "O60931",
        "uniProtKBCrossReferences": [
            {
                "database": "Ensembl",
                "id": "ENST1.1",
                "properties": [{"key": "GeneId", "value": "ENSG00000040531.17"}],
            }
        ],
    }
]


@pytest.fixture
def frozen(tmp_path):
    archive = _archive(tmp_path / "141.tar.bz2")
    proteins = tmp_path / "proteins.json.gz"
    proteins.write_bytes(gzip.compress(json.dumps({"results": PROTEINS}).encode()))
    ensembl = tmp_path / "ensembl.json.gz"
    ensembl.write_bytes(gzip.compress(json.dumps({"results": ENSEMBL}).encode()))
    mapping = tmp_path / "chebi_pH7_3_mapping.tsv"
    mapping.write_text("CHEBI\tCHEBI_PH7_3\tORIGIN\n16947\t16947\tcomputation\n")
    return freeze(archive, proteins, ensembl, mapping)


def _records(frozen, rhea, uniprot=None):
    return [
        record
        for record in frozen["records"]
        if record["rhea"] == rhea and uniprot in (None, record["uniprot"])
    ]


def test_schema_2_header(frozen):
    assert frozen["schema_version"] == 2
    assert frozen["taxon"] == 9606
    assert {"archive_sha256", "uniprot_input_sha256", "ensembl_input_sha256"} <= set(
        frozen
    )


def test_symport_keeps_all_terms(frozen):
    (record,) = _records(frozen, "RHEA:70000")
    assert record["direction"] == "both"
    assert record["terms"] == [
        ["CHEBI:60039", "e", -1],
        ["CHEBI:15378", "e", -1],
        ["CHEBI:60039", "c", 1],
        ["CHEBI:15378", "c", 1],
    ]


def test_cystinosin_orientation(frozen):
    (record,) = _records(frozen, "RHEA:66172", "O60931")
    assert record["membrane"] == "Lysosome membrane"
    assert record["direction"] == "out-to-in"
    assert record["terms"] == [
        ["CHEBI:35491", "l", -1],
        ["CHEBI:15378", "l", -1],
        ["CHEBI:35491", "c", 1],
        ["CHEBI:15378", "c", 1],
    ]
    assert record["reference"] == "PMID:111"


def test_one_way_direction(frozen):
    (record,) = _records(frozen, "RHEA:70004", "P00002")
    assert record["direction"] == "in-to-out"
    assert record["terms"] == [["CHEBI:17775", "c", -1], ["CHEBI:17775", "e", 1]]


def test_no_physiological_direction_skipped(frozen):
    assert _records(frozen, "RHEA:70004", "P00003") == []


def test_inner_mitochondrial_membrane_maps_c_m(frozen):
    (record,) = _records(frozen, "RHEA:70008")
    assert record["membrane"] == "Mitochondrion inner membrane"
    assert {term[1] for term in record["terms"]} == {"c", "m"}
    assert record["terms"][0] == ["CHEBI:16947", "c", -1]
    assert record["terms"][1] == ["CHEBI:15589", "m", -1]


def test_genes_from_ensembl_xrefs(frozen):
    (record,) = _records(frozen, "RHEA:66172", "O60931")
    assert record["genes"] == ["ENSG00000040531"]
    (other,) = _records(frozen, "RHEA:70000")
    assert other["genes"] == []


def test_lipid_flip_excluded(frozen):
    assert _records(frozen, "RHEA:70012") == []


def test_aliases_point_to_catalogue_chemicals(frozen):
    assert "aliases" in frozen
    assert all(value.startswith("CHEBI:") for value in frozen["aliases"].values())
