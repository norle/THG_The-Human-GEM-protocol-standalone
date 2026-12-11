"""Human Database: experimentally supported human Rhea enzyme catalogue."""

import gzip
import io
import json
import tarfile

import pytest

from thg_protocol.gapfill.rhea_enzyme_catalogue import freeze_enzymes

RDF_HEAD = (
    '<?xml version="1.0"?>\n'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:rh="http://rdf.rhea-db.org/">\n'
)
RH = "http://rdf.rhea-db.org/"

# Rhea ID -> (DEFINITION, EQUATION, transport, balanced)
REACTIONS = {
    "1000": ("A = B", "CHEBI:1 = CHEBI:2", False, True),
    "1100": ("A(out) = A(in)", "CHEBI:1 = CHEBI:1", True, True),
    "1200": (
        "A + [protein]-L-serine = B + [protein]-O-phospho-L-serine",
        "CHEBI:1 + CHEBI:29999 = CHEBI:2 + CHEBI:83421",
        False,
        True,
    ),
    "1300": ("A = 2 B", "CHEBI:1 = 2 CHEBI:2", False, False),
    "1400": ("n A = B", "2 CHEBI:1 = CHEBI:2", False, True),
}
# Rhea ID -> generic or polymer compound accession among its participants
GENERIC = {"1200": "GENERIC:9001"}


def _rdf():
    body = []
    for rid, (_, _, transport, balanced) in REACTIONS.items():
        body.append(
            f'<rdf:Description rdf:about="{RH}{rid}">'
            f"<rh:id>{rid}</rh:id>"
            f'<rh:status rdf:resource="{RH}Approved"/>'
            f"<rh:isChemicallyBalanced>{str(balanced).lower()}</rh:isChemicallyBalanced>"
            f"<rh:isTransport>{str(transport).lower()}</rh:isTransport>"
            "</rdf:Description>\n"
        )
    for rid, accession in GENERIC.items():
        cid = accession.split(":")[1]
        body.append(
            f'<rdf:Description rdf:about="{RH}Participant_{rid}_compound_{cid}">'
            f'<rh:compound rdf:resource="{RH}Compound_{cid}"/>'
            "</rdf:Description>\n"
            f'<rdf:Description rdf:about="{RH}Compound_{cid}">'
            f"<rh:id>{cid}</rh:id><rh:accession>{accession}</rh:accession>"
            "</rdf:Description>\n"
        )
    return (RDF_HEAD + "".join(body) + "</rdf:RDF>\n").encode()


def _reactions_txt():
    lines = []
    for rid, (definition, equation, _, _) in REACTIONS.items():
        lines += [
            f"ENTRY       RHEA:{rid}",
            f"DEFINITION  {definition}",
            f"EQUATION    {equation}",
            "///",
        ]
    return gzip.compress(("\n".join(lines) + "\n").encode())


EXPERIMENTAL = [{"evidenceCode": "ECO:0000269", "source": "PubMed", "id": "222"}]
INFERRED = [{"evidenceCode": "ECO:0000305"}]


def _activity(rid, *, evidences=EXPERIMENTAL, directions=()):
    return {
        "commentType": "CATALYTIC ACTIVITY",
        "reaction": {
            "name": REACTIONS[rid][0],
            "reactionCrossReferences": [
                {"database": "Rhea", "id": f"RHEA:{rid}"},
                {"database": "ChEBI", "id": "CHEBI:1"},
            ],
            "evidences": evidences,
        },
        "physiologicalReactions": [
            {
                "directionType": direction,
                "reactionCrossReference": {"database": "Rhea", "id": "RHEA:x"},
                "evidences": EXPERIMENTAL,
            }
            for direction in directions
        ],
    }


def _location(*pairs):
    return {
        "commentType": "SUBCELLULAR LOCATION",
        "subcellularLocations": [
            {"location": {"value": value, "id": sl, "evidences": INFERRED}}
            for value, sl in pairs
        ],
    }


def _protein(accession, activities, locations=(), gene="ENSG00000000001"):
    return {
        "entryType": "UniProtKB reviewed (Swiss-Prot)",
        "primaryAccession": accession,
        "genes": [{"geneName": {"value": f"SYM{accession}"}}],
        "comments": [*activities, *([_location(*locations)] if locations else [])],
        "uniProtKBCrossReferences": [
            {
                "database": "Ensembl",
                "id": "ENST00000000001.2",
                "properties": [{"key": "GeneId", "value": f"{gene}.3"}],
            }
        ],
    }


GO_OBO = """format-version: 1.2

[Term]
id: GO:0005575
name: cellular_component

[Term]
id: GO:0005737
name: cytoplasm
is_a: GO:0005575

[Term]
id: GO:0005829
name: cytosol
relationship: part_of GO:0005737

[Term]
id: GO:0005739
name: mitochondrion
relationship: part_of GO:0005737

[Term]
id: GO:0005759
name: mitochondrial matrix
relationship: part_of GO:0005739

[Term]
id: GO:0005783
name: endoplasmic reticulum
relationship: part_of GO:0005737

[Term]
id: GO:0099999
name: somewhere unconfigured
is_a: GO:0005575
"""

SL_GO = (
    "Subcellular location ID\tGene Ontologies\n"
    "SL-0173\tGO:0005739:mitochondrion\n"
    "SL-0170\tGO:0005759:mitochondrial matrix\n"
    "SL-0095\tGO:0005783:endoplasmic reticulum\n"
    "SL-9999\tGO:0099999:somewhere unconfigured\n"
)
TERMS = {"c": "GO:0005829", "m": "GO:0005739", "r": "GO:0005783"}
ALIASES = {"GO:0005737": "c"}
MITO = ("Mitochondrion", "SL-0173")


@pytest.fixture
def build(tmp_path):
    archive = tmp_path / "141.tar.bz2"
    with tarfile.open(archive, "w:bz2") as tar:
        for name, payload in (
            ("141/rdf/rhea.rdf.gz", gzip.compress(_rdf())),
            ("141/txt/rhea-reactions.txt.gz", _reactions_txt()),
        ):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    sl_go = tmp_path / "sl-go.tsv"
    sl_go.write_text(SL_GO)
    obo = tmp_path / "go-basic.obo"
    obo.write_text(GO_OBO)
    ph = tmp_path / "ph.tsv"
    ph.write_text("CHEBI\tCHEBI_PH7_3\n")

    def run(proteins):
        path = tmp_path / "uniprot.json.gz"
        path.write_bytes(gzip.compress(json.dumps({"results": proteins}).encode()))
        return freeze_enzymes(archive, path, sl_go, obo, TERMS, ALIASES, ph, None)

    return run


def test_experimental_enzyme_activity_becomes_record_in_resolved_compartment(build):
    cat = build([_protein("P1", [_activity("1000")], [MITO])])
    assert cat["kind"] == "enzyme" and cat["schema_version"] == 3
    (rec,) = cat["records"]
    assert rec["rhea"] == "RHEA:1000" and rec["location"] == "m"
    assert rec["membrane"] == "m" and rec["direction"] == "both"
    assert rec["terms"] == [["CHEBI:1", "m", -1], ["CHEBI:2", "m", 1]]
    assert rec["genes"] == ["ENSG00000000001"] and rec["reference"] == "PMID:222"
    assert rec["symbol"] == "SYMP1" and rec["stoichiometry"] == "defined"
    assert cat["funnel"]["records_per_compartment"] == {"m": 1}


def test_non_experimental_activity_is_counted_not_recorded(build):
    cat = build([_protein("P1", [_activity("1000", evidences=INFERRED)], [MITO])])
    assert cat["records"] == [] and cat["funnel"]["other_evidence_activities"] == 1
    assert cat["funnel"]["activities"] == 1


def test_transport_reaction_is_skipped(build):
    cat = build([_protein("P1", [_activity("1100")], [MITO])])
    assert cat["records"] == [] and cat["funnel"]["transport_skipped"] == 1


def test_polymer_participant_is_skipped(build):  # generic protein-residue compound
    cat = build([_protein("P1", [_activity("1200")], [MITO])])
    assert cat["records"] == [] and cat["funnel"]["non_chebi_participant"] == 1


def test_unbalanced_reaction_is_skipped(build):
    cat = build([_protein("P1", [_activity("1300")], [MITO])])
    assert cat["records"] == [] and cat["funnel"]["unbalanced_or_unapproved"] == 1


def test_non_numeric_coefficient_marks_record_undefined(build):
    cat = build([_protein("P1", [_activity("1400")], [MITO])])
    assert cat["records"][0]["stoichiometry"] == "undefined"
    assert cat["funnel"]["undefined_stoichiometry"] == 1


def test_unmapped_location_defaults_to_cytosol(build):
    cat = build([_protein("P1", [_activity("1000")], [("Elsewhere", "SL-9999")])])
    (rec,) = cat["records"]
    assert rec["location"] == "default-cytosol" and rec["terms"][0][1] == "c"
    assert rec["membrane"] == "c" and cat["funnel"]["default_cytosol"] == 1


def test_experimental_right_to_left_direction_orients_terms(build):
    activity = _activity("1000", directions=["right-to-left"])
    (rec,) = build([_protein("P1", [activity], [MITO])])["records"]
    assert rec["direction"] == "forward" and rec["terms"][0] == ["CHEBI:2", "m", -1]


def test_two_locations_give_two_records(build):
    locations = [MITO, ("Endoplasmic reticulum", "SL-0095")]
    cat = build([_protein("P1", [_activity("1000")], locations)])
    assert sorted(r["location"] for r in cat["records"]) == ["m", "r"]


def test_sub_compartment_location_resolves_to_its_compartment(build):
    cat = build([_protein("P1", [_activity("1000")], [("Matrix", "SL-0170")])])
    assert [r["location"] for r in cat["records"]] == ["m"]


def test_rhea_compound_cross_references_are_not_activities(build):
    activity = _activity("1000")
    activity["reaction"]["reactionCrossReferences"].append(
        {"database": "Rhea", "id": "RHEA-COMP:9867"}
    )
    cat = build([_protein("P1", [activity], [MITO])])
    assert cat["funnel"]["activities"] == 1
    assert cat["funnel"]["unbalanced_or_unapproved"] == 0
    assert len(cat["records"]) == 1


def test_distinct_experimental_rhea_reactions_are_counted(build):
    proteins = [
        _protein("P1", [_activity("1000"), _activity("1100")], [MITO]),
        _protein("P2", [_activity("1000")], [MITO]),
    ]
    funnel = build(proteins)["funnel"]
    assert funnel["experimental_activities"] == 3
    assert funnel["experimental_rhea_reactions"] == 2
