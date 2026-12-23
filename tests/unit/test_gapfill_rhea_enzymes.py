"""Human Database: Rhea enzyme reactions placed with the shared Rhea engine."""

import cobra
import pytest

from thg_protocol.gapfill.rhea import place_rhea_reactions

# ChEBI -> (formula, charge)
FORMULAS = {
    "CHEBI:1": ("C3H6O3", 0),  # A
    "CHEBI:2": ("C3H6O3", 0),  # B, isomer of A
    "CHEBI:4170": ("C6H11O9P", -2),  # glucose 6-phosphate
    "CHEBI:4167": ("C6H12O6", 0),  # glucose
    "CHEBI:15377": ("H2O", 0),
    "CHEBI:43474": ("HO4P", -2),  # phosphate
    "CHEBI:20": ("C2H4", 0),
    "CHEBI:21": ("C2H4O2", 0),
    "CHEBI:15379": ("O2", 0),
}


def pool(chebi, compartment):
    formula, charge = FORMULAS[chebi]
    met = cobra.Metabolite(
        f"m{chebi.split(':')[1]}_{compartment}",
        formula=formula,
        charge=charge,
        compartment=compartment,
    )
    met.annotation = {"chebi": chebi}
    return met


def toy():
    model = cobra.Model("toy")
    model.add_metabolites(
        [pool(chebi, comp) for chebi in FORMULAS for comp in ("c", "m")]
    )
    return model


def record(rhea, terms, *, location=None, direction="both", **changes):
    compartment = terms[0][1]
    value = {
        "rhea": rhea,
        "uniprot": "P11111",
        "genes": ["ENSG_NEW"],
        "symbol": "NEW1",
        "reference": "PMID:1",
        "location": location or compartment,
        "membrane": compartment,
        "equation": "A = B",
        "direction": direction,
        "stoichiometry": "defined",
        "terms": [list(term) for term in terms],
    }
    value.update(changes)
    return value


def catalogue(*records, chemicals=None):
    return {
        "schema_version": 3,
        "kind": "enzyme",
        "taxon": 9606,
        "aliases": {},
        "chemicals": chemicals or {},
        "records": list(records),
    }


ISOMERASE = [("CHEBI:1", "m", -1), ("CHEBI:2", "m", 1)]
PHOSPHATASE = [
    ("CHEBI:4170", "c", -1),
    ("CHEBI:15377", "c", -1),
    ("CHEBI:4167", "c", 1),
    ("CHEBI:43474", "c", 1),
]
# Written as the reverse of an oxygenation: B = A + O2.
DEOXYGENATION = [("CHEBI:21", "c", -1), ("CHEBI:20", "c", 1), ("CHEBI:15379", "c", 1)]


def place(model, *records, **kwargs):
    return place_rhea_reactions(
        model, catalogue(*records, **kwargs), energy_compartments=None
    )


def test_enzyme_reaction_added_in_its_compartment():
    model = toy()
    report = place(model, record("RHEA:1000", ISOMERASE))
    assert report["added"] == ["THG_RHEA_1000_m"]
    r = model.reactions.THG_RHEA_1000_m
    assert r.annotation["rhea"] == ["1000"] and r.annotation["sbo"] == "SBO:0000176"
    assert r.subsystem == "Human Database (Rhea)"
    assert r.bounds == (-1000, 1000)
    assert r.gene_reaction_rule == "ENSG_NEW"
    assert {m.id: v for m, v in r.metabolites.items()} == {"m1_m": -1, "m2_m": 1}


def test_enzyme_reverse_written_existing_is_present():
    model = toy()
    exist = cobra.Reaction("EXIST", lower_bound=0, upper_bound=1000)
    model.add_reactions([exist])
    exist.add_metabolites({model.metabolites.m2_m: -2, model.metabolites.m1_m: 2})
    before = exist.bounds
    report = place(model, record("RHEA:1000", ISOMERASE))
    assert (
        report["present"] == ["RHEA:1000"] and "THG_RHEA_1000_m" not in model.reactions
    )
    assert model.reactions.EXIST.annotation["rhea"] == ["1000"]
    assert model.reactions.EXIST.bounds == before


def test_phosphate_rule_restricts_reversible_enzyme_addition():
    model = toy()
    report = place(model, record("RHEA:2000", PHOSPHATASE))
    assert model.reactions.THG_RHEA_2000_c.bounds == (0, 1000)
    assert report["direction_rules"] == {"THG_RHEA_2000_c": "phosphate-hydrolysis"}


def test_rule_reverses_reaction_written_against_it():
    model = toy()
    report = place(model, record("RHEA:2100", DEOXYGENATION))
    r = model.reactions.THG_RHEA_2100_c
    assert r.bounds == (0, 1000)
    assert r.metabolites[model.metabolites.m15379_c] == -1
    assert report["direction_rules"] == {"THG_RHEA_2100_c": "oxygenation"}


def test_rule_does_not_override_experimental_direction():
    model = toy()
    report = place(model, record("RHEA:3000", DEOXYGENATION, direction="forward"))
    r = model.reactions.THG_RHEA_3000_c
    assert r.bounds == (0, 1000)  # UniProt forward kept
    assert r.metabolites[model.metabolites.m15379_c] == 1
    assert report["direction_conflicts"] == {"THG_RHEA_3000_c": "oxygenation"}
    assert report["direction_rules"] == {}


def test_opposite_experimental_directions_make_reaction_reversible():
    model = toy()
    reverse = [(c, comp, -n) for c, comp, n in reversed(ISOMERASE)]
    place(
        model,
        record("RHEA:1000", ISOMERASE, direction="forward"),
        record("RHEA:1000", reverse, direction="forward", uniprot="P22222"),
    )
    assert model.reactions.THG_RHEA_1000_m.bounds == (-1000, 1000)


def test_generic_chemical_without_pool_is_not_added():
    model = toy()
    chemicals = {
        "CHEBI:9": {"mnx": None, "name": "R", "formula": "C3H5O3R", "charge": 0}
    }
    terms = [("CHEBI:1", "m", -1), ("CHEBI:9", "m", 1)]
    report = place(model, record("RHEA:4000", terms), chemicals=chemicals)
    assert report["generic_chemical"] == ["RHEA:4000"]
    assert not [r for r in model.reactions if r.id.startswith("THG_RHEA_4000")]


def test_default_cytosol_reactions_are_listed():
    model = toy()
    terms = [("CHEBI:1", "c", -1), ("CHEBI:2", "c", 1)]
    report = place(model, record("RHEA:5000", terms, location="default-cytosol"))
    assert report["default_cytosol"] == ["THG_RHEA_5000_c"]


def test_transport_catalogue_rejected_by_enzyme_placement():
    model = toy()
    transport_catalogue = {**catalogue(), "kind": None}
    del transport_catalogue["kind"]
    with pytest.raises(ValueError):
        place_rhea_reactions(model, transport_catalogue)


def test_surface_record_moves_only_residents_and_keeps_the_faces_apart():
    model = toy()
    model.metabolites.m1_c.annotation["lipidmaps"] = "LMGP01"
    types = {"a": {"type": "surface", "residents": {"lipidmaps": ["LMGP"]}}}

    def on_surface(volume, **changes):
        return record(
            "RHEA:900",
            [("CHEBI:1", volume, -1), ("CHEBI:2", volume, 1)],
            surface="a",
            direction="forward",
            **changes,
        )

    records = catalogue(
        on_surface("c"),
        on_surface("m", genes=["ENSG_OTHER"], uniprot="P2"),
        # Holds no resident: an ordinary reaction in the volume it faces.
        record(
            "RHEA:901",
            [("CHEBI:4167", "c", -1), ("CHEBI:4170", "c", 1)],
            surface="a",
        ),
    )
    report = place_rhea_reactions(
        model, records, energy_compartments=None, compartment_types=types
    )
    assert report["added"] == ["THG_RHEA_900_ac", "THG_RHEA_900_am"]
    cytosolic = model.reactions.THG_RHEA_900_ac
    assert cytosolic.compartments == {"a", "c"}
    assert "m2_c" in {met.id for met in cytosolic.metabolites}
    assert cytosolic.gene_reaction_rule == "ENSG_NEW" and cytosolic.bounds == (0, 1000)
    assert model.reactions.THG_RHEA_900_am.gene_reaction_rule == "ENSG_OTHER"
    assert report["unbalanced"] == ["RHEA:901"]  # reached the volume, not the surface
    assert {row["membrane"] for row in report["per_record"]} == {"ac", "am", "c"}


def test_surface_record_needs_the_surface_configured():
    records = catalogue(record("RHEA:900", ISOMERASE, surface="a"))
    with pytest.raises(ValueError, match="surface 'a'"):
        place_rhea_reactions(toy(), records, energy_compartments=None)
