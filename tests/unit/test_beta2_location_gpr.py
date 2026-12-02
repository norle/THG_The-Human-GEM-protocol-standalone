from thg_protocol.workflow.beta2._stages import _resolve_location_payload


def _payload(gpr, candidate_sgpr, genes, locations):
    record = {"gpr": gpr, "genes": genes, "candidate_sgpr": candidate_sgpr}
    items = tuple((gene, locations[gene]) for gene in genes if gene in locations)
    return ("MAR00001", gpr, items, (), None, record)


def test_sgpr_from_another_gene_namespace_does_not_replace_model_gpr():
    # MAR00001 in the corrected reference: model GPR in Ensembl IDs, KEGG sGPR
    # in Entrez IDs. Location evidence is keyed by Ensembl ID.
    genes = ["ENSG00000074416", "ENSG00000100997"]
    locations = {
        "ENSG00000074416": ["Cytosol"],
        "ENSG00000100997": ["Endoplasmic reticulum"],
    }
    _, result, _, unresolved = _resolve_location_payload(
        _payload(" or ".join(genes), "4023", genes, locations)
    )
    assert result["rules"] == {
        "Cytosol": "ENSG00000074416",
        "Endoplasmic reticulum": "ENSG00000100997",
    }
    assert unresolved == []


def test_sgpr_over_model_genes_still_supplies_complex_structure():
    genes = ["A", "B"]
    locations = {"A": ["Mitochondria"], "B": ["Mitochondria", "Nucleus"]}
    _, result, _, _ = _resolve_location_payload(
        _payload("A or B", "A*2 and B", genes, locations)
    )
    assert set(result["rules"]) == {"Mitochondria"}
