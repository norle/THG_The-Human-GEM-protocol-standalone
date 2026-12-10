"""Schema 2 and 3 human Rhea transport catalogues."""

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
    "70016": (
        "L-histidine(out) + n H(+)(out) = L-histidine(in) + n H(+)(in)",
        "CHEBI:57595 + CHEBI:15378 = CHEBI:57595 + CHEBI:15378",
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


INFERRED = [{"evidenceCode": "ECO:0000305"}]


def _activity(
    rid, directions, *, evidences=EXPERIMENTAL, physiological_evidences=EXPERIMENTAL
):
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
                "evidences": physiological_evidences,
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
    {
        **_protein(
            "O60931", [_activity("66172", ["left-to-right"])], ["Lysosome membrane"]
        ),
        "genes": [{"geneName": {"value": "CTNS"}}],
    },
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
    _protein(
        "P00006",
        [_activity("70004", ["left-to-right"], physiological_evidences=INFERRED)],
        ["Apical cell membrane"],
    ),
    _protein("P00007", [_activity("70004", [])], ["Basolateral cell membrane"]),
    _protein("P00008", [_activity("70016", ["left-to-right"])], ["Lysosome membrane"]),
    _protein("P00009", [_activity("70000", ["left-to-right"])], ["Endosome membrane"]),
    _protein(
        "P00010",
        [_activity("66172", ["left-to-right"], physiological_evidences=INFERRED)],
        ["Lysosome membrane"],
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


def _inputs(tmp_path):
    archive = _archive(tmp_path / "141.tar.bz2")
    proteins = tmp_path / "proteins.json.gz"
    proteins.write_bytes(gzip.compress(json.dumps({"results": PROTEINS}).encode()))
    ensembl = tmp_path / "ensembl.json.gz"
    ensembl.write_bytes(gzip.compress(json.dumps({"results": ENSEMBL}).encode()))
    mapping = tmp_path / "chebi_pH7_3_mapping.tsv"
    mapping.write_text("CHEBI\tCHEBI_PH7_3\tORIGIN\n16947\t16947\tcomputation\n")
    return archive, proteins, ensembl, mapping


@pytest.fixture
def frozen(tmp_path):
    return freeze(*_inputs(tmp_path))


CHEM_XREF = (
    "### MetaNetX/MNXref reconciliation ###\n"
    "#source\tID\tdescription\n"
    "chebi:15378\tMNXM1\thydron\n"
    "CHEBI:35491\tMNXM1234\tL-cystine\n"
    "chebi:57595\tMNXM99\tL-histidine\n"
    "chebi:57595\tMNXM100\tL-histidine zwitterion\n"
    "kegg.compound:C00001\tMNXM2\twater\n"
)
CHEM_PROP = (
    "#ID\tname\treference\tformula\tcharge\tmass\tInChI\tInChIKey\tSMILES\n"
    "MNXM1\tH(+)\tchebi:15378\tH\t1\t1.007\t\t\t\n"
    "MNXM1234\tL-cystine\tchebi:35491\tC6H12N2O4S2\t0\t240.3\t\t\t\n"
    "MNXM100\tL-histidine\tchebi:57595\tC6H9N3O2\t\t155.1\t\t\t\n"
)


@pytest.fixture
def frozen3(tmp_path):
    xref = tmp_path / "chem_xref.tsv.gz"
    xref.write_bytes(gzip.compress(CHEM_XREF.encode()))
    prop = tmp_path / "chem_prop.tsv"
    prop.write_text(CHEM_PROP)
    return freeze(*_inputs(tmp_path), schema=3, metanetx=(xref, prop))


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


def test_schema_3_header(frozen3):
    assert frozen3["schema_version"] == 3


def test_schema_3_keeps_activity_without_direction_as_reversible(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00003")
    assert record["direction"] == "both"


def test_schema_3_inferred_direction_is_reversible(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00006")
    assert record["direction"] == "both"
    assert record["membrane"] == "Apical cell membrane"
    assert {t[1] for t in record["terms"]} == {"c", "e"}


def test_schema_3_experimental_direction_kept(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00002")
    assert record["direction"] == "in-to-out"
    assert record["stoichiometry"] == "defined"


def test_schema_3_basolateral_maps_to_cell_membrane_pools(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00007")
    assert {t[1] for t in record["terms"]} == {"c", "e"}


def test_schema_3_no_efflux_exception(frozen3):
    (record,) = _records(frozen3, "RHEA:66172", "O60931")
    assert record["direction"] == "out-to-in"
    (inferred,) = _records(frozen3, "RHEA:66172", "P00010")
    assert inferred["direction"] == "both"


def test_schema_3_n_protons_flagged_undefined(frozen3):
    (record,) = _records(frozen3, "RHEA:70016", "P00008")
    assert record["stoichiometry"] == "undefined"


def test_schema_3_endosome_skipped_and_counted(frozen3):
    assert _records(frozen3, "RHEA:70000", "P00009") == []
    assert frozen3["funnel"]["skipped_locations"]["Endosome membrane"] == 1


def test_schema_3_funnel_counts(frozen3):
    funnel = frozen3["funnel"]
    assert funnel["records"] == len(frozen3["records"])
    assert funnel["undefined_stoichiometry"] == 1
    assert funnel["experimental_activities"] >= funnel["with_mapped_location"]


def test_schema3_record_carries_gene_symbol(frozen3):
    (record,) = _records(frozen3, "RHEA:66172", "O60931")
    assert record["symbol"] == "CTNS"


def test_schema3_record_without_gene_name_has_no_symbol(frozen3):
    (record,) = _records(frozen3, "RHEA:70004", "P00002")
    assert "symbol" not in record


def test_schema_2_unchanged(frozen):
    assert frozen["schema_version"] == 2
    assert _records(frozen, "RHEA:70004", "P00003") == []
    assert "stoichiometry" not in frozen["records"][0]
    assert all("symbol" not in record for record in frozen["records"])
    assert "funnel" not in frozen


def test_chemicals_table_from_metanetx(frozen3):
    assert frozen3["chemicals"]["CHEBI:15378"] == {
        "mnx": "MNXM1",
        "name": "H(+)",
        "formula": "H",
        "charge": 1,
    }
    assert frozen3["chemicals"]["CHEBI:35491"]["mnx"] == "MNXM1234"


def test_chemical_without_metanetx_entry_has_nulls(frozen3):
    assert frozen3["chemicals"]["CHEBI:17775"] == {
        "mnx": None,
        "name": None,
        "formula": None,
        "charge": None,
    }


def test_metanetx_multiple_ids_take_smallest_and_are_listed(frozen3):
    assert frozen3["chemicals"]["CHEBI:57595"] == {
        "mnx": "MNXM100",
        "name": "L-histidine",
        "formula": "C6H9N3O2",
        "charge": None,
    }
    assert frozen3["funnel"]["metanetx_multiple"] == ["CHEBI:57595"]


def test_chemicals_cover_exactly_record_terms(frozen3):
    terms = {t[0] for r in frozen3["records"] for t in r["terms"]}
    assert set(frozen3["chemicals"]) == terms


def test_metanetx_checksums_recorded(frozen3):
    assert frozen3["metanetx_release"] == "4.4"
    assert len(frozen3["chem_xref_sha256"]) == 64
    assert len(frozen3["chem_prop_sha256"]) == 64
