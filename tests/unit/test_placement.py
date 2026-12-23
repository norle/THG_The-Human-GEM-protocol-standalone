"""Membrane faces, surfaces and volumes: the same rules for every compartment."""

import cobra
import pytest

from thg_protocol.curation.beta2 import (
    apply_expansion_plan,
    generate_expansion_plan,
    validate_beta2,
)
from thg_protocol.curation.placement import (
    MEMBRANE_FACES,
    PlacementError,
    Placer,
    call_side,
    check_compartments,
    freeze_sides,
    is_resident,
)
from thg_protocol.gapfill.links import add_compartment_links, drop_energy_links


def term(name, *parents):
    return {
        "name": name,
        "parents": [{"relation": r, "id": f"GO:{i}"} for r, i in parents],
    }


GRAPH = {
    f"GO:{key}": value
    for key, value in {
        "0016020": term("membrane"),
        "0012505": term("endomembrane system"),
        "0005829": term("cytosol"),
        "0005576": term("extracellular region"),
        "0005634": term("nucleus"),
        "0005654": term("nucleoplasm", ("part_of", "0005634")),
        "0005739": term("mitochondrion"),
        "0005759": term("mitochondrial matrix", ("part_of", "0005739")),
        "0005758": term("mitochondrial intermembrane space", ("part_of", "0005739")),
        "0005743": term(
            "mitochondrial inner membrane", ("is_a", "0016020"), ("part_of", "0005739")
        ),
        "0005741": term(
            "mitochondrial outer membrane", ("is_a", "0016020"), ("part_of", "0005739")
        ),
        "0005886": term("plasma membrane", ("is_a", "0016020")),
        "0005901": term("caveola", ("part_of", "0005886")),
        "0005783": term("endoplasmic reticulum", ("part_of", "0012505")),
        "0005789": term(
            "endoplasmic reticulum membrane",
            ("is_a", "0016020"),
            ("part_of", "0005783"),
        ),
        "0031982": term("vesicle"),
        "0030659": term(
            "cytoplasmic vesicle membrane", ("is_a", "0016020"), ("part_of", "0031982")
        ),
        "0042470": term("melanosome", ("is_a", "0031982")),
        "0005811": term("lipid droplet"),
    }.items()
}
BASE = {
    "c": "GO:0005829",
    "e": "GO:0005576",
    "m": "GO:0005739",
    "n": "GO:0005634",
    "r": "GO:0005783",
}
LIPIDS = {"lipidmaps": ["LMGP"], "names": ["^PC pool$"], "not_names": ["coa"]}
SURFACE = {"type": "surface", "residents": LIPIDS}


def feature(kind, start, end, description=""):
    return {
        "type": kind,
        "description": description,
        "location": {"start": {"value": start}, "end": {"value": end}},
    }


def protein(accession, *features, orientation=None, gene=None):
    entry = {"primaryAccession": accession, "features": list(features)}
    if orientation:
        sl_id, value = orientation
        entry["comments"] = [
            {
                "subcellularLocations": [
                    {"location": {"id": sl_id}, "orientation": {"value": value}}
                ]
            }
        ]
    if gene:
        entry["uniProtKBCrossReferences"] = [
            {
                "database": "Ensembl",
                "properties": [{"key": "GeneId", "value": f"{gene}.7"}],
            }
        ]
    return entry


SPAN = feature("Transmembrane", 1, 20)


def facing(accession, domain, **kwargs):
    return protein(
        accession,
        SPAN,
        feature("Topological domain", 21, 300, domain),
        feature("Active site", 100, 100),
        **kwargs,
    )


PROTEINS = [
    facing("CYT", "Cytoplasmic", gene="ENSG1"),
    facing("OUT", "Extracellular"),
    facing("LUM", "Lumenal"),
    facing("MAT", "Mitochondrial matrix"),
    facing("IMS", "Mitochondrial intermembrane"),
    facing("NUC", "Nuclear"),
    protein("TMX", SPAN),
    protein("SOL"),
    protein("SIG", feature("Signal", 1, 20)),
]


def placer(extra=None, types=None, supplementary=None):
    return Placer(
        GRAPH,
        {**BASE, **(extra or {})},
        aliases={"GO:0005737": "c"},
        types=types,
        sides=freeze_sides(PROTEINS, supplementary),
    )


@pytest.mark.parametrize(
    ("go_id", "accession", "expected"),
    [
        ("GO:0005886", "CYT", "c"),
        ("GO:0005886", "OUT", "e"),
        ("GO:0005789", "CYT", "c"),
        ("GO:0005789", "LUM", "r"),
        ("GO:0005743", "MAT", "m"),
        ("GO:0005743", "IMS", "m"),  # no intermembrane space configured
        ("GO:0005741", "CYT", "c"),
        # Not membranes: the location already names the volume.
        ("GO:0005759", "TMX", "m"),
        ("GO:0005576", "TMX", "e"),
        ("GO:0005654", "TMX", "n"),
    ],
)
def test_one_rule_places_every_membrane_on_the_side_it_faces(
    go_id, accession, expected
):
    result = placer().resolve("", go_id, accession=accession)
    assert result["placements"] == [expected]


def test_intermembrane_space_is_used_once_configured():
    layout = placer({"i": "GO:0005758"})
    assert layout.resolve("", "GO:0005743", accession="IMS")["placements"] == ["i"]
    assert layout.resolve("", "GO:0005743", accession="MAT")["placements"] == ["m"]
    assert layout.resolve("", "GO:0005741", accession="IMS")["placements"] == ["i"]


@pytest.mark.parametrize("go_id", ["GO:0005743", "GO:0005886", "GO:0005789"])
def test_a_membrane_declared_as_a_volume_is_rejected(go_id):
    with pytest.raises(PlacementError, match="is a membrane"):
        check_compartments(GRAPH, {"c": "GO:0005829", "q": go_id})


def test_unknown_terms_and_surfaces_without_residents_are_rejected():
    with pytest.raises(PlacementError, match="not in the GO graph"):
        check_compartments(GRAPH, {"e": "GO:0005615"})
    with pytest.raises(PlacementError, match="resident species"):
        check_compartments(GRAPH, {"a": "GO:0005886"}, {"a": "surface"})
    check_compartments(GRAPH, {"a": "GO:0005886"}, {"a": SURFACE})


def test_unknown_face_gives_no_placement():
    result = placer().resolve("", "GO:0005886", accession="TMX")
    assert (result["status"], result["reason"]) == ("rejected", "side-unknown")
    assert "placements" not in result


def test_surface_keeps_the_face_and_other_databases_fill_gaps_only():
    layout = placer(
        {"a": "GO:0005886", "k": "GO:0005901"},
        {"a": SURFACE, "k": SURFACE},
        {
            "ENSG1": {"GO:0005886": {"side": "lumenal", "source": "GO"}},
            "ENSG2": {"GO:0005886": {"side": "lumenal", "source": "GO"}},
        },
    )
    assert layout.resolve("", "GO:0005886", accession="CYT")["placements"] == ["a/c"]
    assert layout.resolve("", "GO:0005901", accession="OUT")["placements"] == ["k/e"]
    # An unreviewed accession uses its gene's reviewed entry before GO.
    by_gene = layout.resolve("", "GO:0005886", accession="A0A", gene="ENSG1")
    assert by_gene["placements"] == ["a/c"]
    filled = layout.resolve("", "GO:0005886", accession="A0A", gene="ENSG2")
    assert filled["placements"] == ["a/e"] and filled["side_rule"] == "GO"


def test_lipid_droplet_has_one_declared_face():
    droplet = {**SURFACE, "faces": {"cytoplasmic": "GO:0005829"}}
    layout = placer({"d": "GO:0005811"}, {"d": droplet})
    assert layout.resolve("", "GO:0005811", accession="TMX")["placements"] == ["d/c"]


def test_organelle_level_location_moves_only_with_evidence_of_the_cytosolic_face():
    layout = placer({"v": "GO:0031982"})
    assert layout.resolve("", "GO:0042470", accession="SOL")["placements"] == ["c"]
    assert layout.resolve("", "GO:0042470", accession="SIG")["placements"] == ["v"]
    assert layout.resolve("", "GO:0042470", accession="TMX")["placements"] == ["v"]
    assert layout.resolve("", "GO:0042470", accession="none")["placements"] == ["v"]
    assert layout.resolve("", "GO:0030659", accession="CYT")["placements"] == ["c"]


def test_a_domain_of_another_membrane_does_not_count():
    entry = freeze_sides(
        [
            protein(
                "P",
                SPAN,
                feature("Topological domain", 21, 40, "Cytoplasmic"),
                feature("Topological domain", 60, 300, "Lumenal"),
                feature("Active site", 100, 100),
            )
        ]
    )["proteins"]["P"]
    assert call_side(entry, ["cytoplasmic", "lumenal"])[0] == "lumenal"
    assert call_side(entry, ["matrix", "intermembrane"])[0] is None


def test_transporter_membranes_follow_the_same_faces():
    layout = placer({"v": "GO:0031982", "a": "GO:0005886"}, {"a": SURFACE})
    assert layout.transport_sides("GO:0005886") == ("c", "e")
    assert layout.transport_sides("GO:0005901") == ("c", "e")
    assert layout.transport_sides("GO:0005789") == ("c", "r")
    assert layout.transport_sides("GO:0030659") == ("c", "v")
    assert placer().transport_sides("GO:0030659") is None  # no vesicle configured
    for other in ("GO:0005743", "GO:0005741", "GO:0005783", "GO:0016020"):
        assert layout.transport_sides(other) is None


def test_conflicting_orientations_are_not_used():
    entry = {"orientation": {"SL-1": "conflict"}, "spans": 1}
    assert call_side(entry, ["cytoplasmic", "lumenal"], sl_id="SL-1")[0] is None


def test_residents_by_class_and_name():
    assert is_resident(SURFACE, "some lipid", {"lipidmaps": ["LMGP01010000"]})
    assert is_resident(SURFACE, "PC pool")
    assert not is_resident(SURFACE, "H2O", {})
    assert not is_resident(SURFACE, "acyl-CoA", {"lipidmaps": "LMGP01"})


# --- β2 copies -------------------------------------------------------------

NAMES = {"a": "cell membrane", "c": "cytosol", "e": "extracellular", "r": "ER"}
TYPES = {"a": SURFACE}


def metabolite(stem, name, formula, compartment):
    return cobra.Metabolite(
        f"MAM{stem}{compartment}",
        name=name,
        formula=formula,
        charge=0,
        compartment=compartment,
    )


def lipase_model():
    """PC pool + H2O -> LPC + acid in the ER; water also in c."""
    model = cobra.Model("m")
    er = [
        metabolite("1", "PC pool", "C4H8O2", "r"),
        metabolite("2", "H2O", "H2O", "r"),
        metabolite("3", "head", "C2H6O", "r"),
        metabolite("4", "acid", "C2H4O2", "r"),
    ]
    reaction = cobra.Reaction("MAR1", lower_bound=0, upper_bound=1000)
    reaction.add_metabolites(dict(zip(er, (-1, -1, 1, 1), strict=True)))
    reaction.gene_reaction_rule = "G1 or G2"
    model.add_reactions([reaction])
    model.add_metabolites([metabolite("2", "H2O", "H2O", "c")])
    return model


def expand(model, rules, **kwargs):
    plans = generate_expansion_plan(
        model,
        rules,
        compartments=NAMES,
        compartment_types=TYPES,
        merge_equivalent_gprs=True,
        **kwargs,
    )
    result, ledger = apply_expansion_plan(model, plans)
    return result, ledger, validate_beta2(result, plans, ledger, baseline=model)


@pytest.mark.parametrize("reuse_pools", [True, False])
def test_surface_copy_puts_only_residents_on_the_surface(reuse_pools):
    model = lipase_model()
    result, ledger, validation = expand(
        model, {"MAR1": {"cell membrane / cytosol": "G1"}}, reuse_pools=reuse_pools
    )
    (applied,) = [row for row in ledger if row["status"] == "applied"]
    copy = result.reactions.get_by_id(applied["object_id"])
    where = {met.name: met.compartment for met in copy.metabolites}
    assert where == {"PC pool": "a", "H2O": "c", "head": "c", "acid": "c"}
    assert ("MAM2c" in {met.id for met in copy.metabolites}) is reuse_pools
    assert copy.gene_reaction_rule == "G1"
    assert validation["valid"], validation


@pytest.mark.parametrize("reuse_pools", [True, False])
def test_surface_next_to_the_parent_leaves_soluble_species_in_place(reuse_pools):
    model = lipase_model()
    result, ledger, validation = expand(
        model, {"MAR1": {"cell membrane / ER": "G1"}}, reuse_pools=reuse_pools
    )
    (applied,) = [row for row in ledger if row["status"] == "applied"]
    ids = {
        met.id for met in result.reactions.get_by_id(applied["object_id"]).metabolites
    }
    assert {"MAM2r", "MAM3r", "MAM4r"} < ids and "MAM1r" not in ids
    assert validation["valid"], validation


def test_surface_without_residents_is_the_volume_and_gene_rules_join():
    model = lipase_model()
    model.metabolites.MAM1r.name = "sugar"
    result, ledger, _ = expand(
        model, {"MAR1": {"cell membrane / cytosol": "G1", "cytosol": "G2"}}
    )
    (applied,) = [row for row in ledger if row["status"] == "applied"]
    copy = result.reactions.get_by_id(applied["object_id"])
    assert copy.compartments == {"c"} and copy.gene_reaction_rule == "G1 or G2"


def test_existing_reaction_gains_the_gene_instead_of_a_copy():
    model = lipase_model()
    twin = cobra.Reaction("MAR2", lower_bound=0, upper_bound=1000)
    parent = model.reactions.MAR1
    twin.add_metabolites(
        {
            metabolite(m.id[3:-1], m.name, m.formula, "c"): v
            for m, v in parent.metabolites.items()
        }
    )
    twin.gene_reaction_rule = "G9 and G8"
    model.add_reactions([twin])
    result, ledger, _ = expand(model, {"MAR1": {"cytosol": "G1"}})
    assert len(result.reactions) == 2
    assert result.reactions.MAR2.gene_reaction_rule == "(G9 and G8) or G1"
    assert [r["status"] for r in ledger if r.get("extended_reactions")] == [
        "gpr-extended"
    ]
    # A second application changes nothing.
    again, _, _ = expand(result, {"MAR1": {"cytosol": "G1"}})
    assert again.reactions.MAR2.gene_reaction_rule == "(G9 and G8) or G1"


# --- links -----------------------------------------------------------------


def link_model():
    model = cobra.Model("links")
    for stem, name, formula, places in (
        ("1", "PC pool", "C4H8O2", "arc"),
        ("2", "H2O", "H2O", "aci"),
        ("3", "H+", "H", "ci"),
        ("4", "ATP", "C10H12N5O13P3", "ci"),
        ("5", "only here", "C", "i"),
    ):
        model.add_metabolites([metabolite(stem, name, formula, p) for p in places])
    return model


def test_links_join_existing_pools_and_leave_out_protons():
    model = link_model()
    before = {met.id for met in model.metabolites}
    report = add_compartment_links(
        model,
        [
            {"between": ["c", "i"], "species": "all", "exclude": [r"^H\+$"]},
            {"between": ["r", "c", "a"], "species": "residents"},
        ],
        TYPES,
    )
    joined = {frozenset(m.id for m in r.metabolites) for r in model.reactions}
    assert joined == {
        frozenset({"MAM2c", "MAM2i"}),
        frozenset({"MAM4c", "MAM4i"}),
        frozenset({"MAM1r", "MAM1a"}),  # the first source that has it
    }
    assert {met.id for met in model.metabolites} == before
    assert [row["added"] for row in report["links"]] == [2, 1]
    assert (
        add_compartment_links(
            model, [{"between": ["c", "i"], "exclude": [r"^H\+$"]}], TYPES
        )["added"]
        == []
    )


def test_residents_link_needs_a_surface():
    with pytest.raises(ValueError, match="no resident species"):
        add_compartment_links(
            link_model(), [{"between": ["c", "i"], "species": "residents"}], TYPES
        )


def test_links_prefer_a_pool_of_the_source_model():
    model = link_model()
    model.metabolites.MAM1r.annotation["thg_source_metabolite"] = "MAM1c"
    link = {"between": ["r", "c", "a"], "species": "residents"}
    (added,) = add_compartment_links(model, [link], TYPES)["added"]
    assert added == "THG_LINK_MAM1c_MAM1a"
    # With nothing but a created pool, that one is used.
    model = link_model()
    model.remove_metabolites([model.metabolites.MAM1c])
    model.metabolites.MAM1r.annotation["thg_source_metabolite"] = "MAM1c"
    (added,) = add_compartment_links(model, [link], TYPES)["added"]
    assert added == "THG_LINK_MAM1r_MAM1a"


def test_nuclear_envelope_lumen_is_er_and_peroxisomal_matrix_is_enclosed():
    assert MEMBRANE_FACES["GO:0031965"]["lumenal"] == "GO:0005783"
    entry = {"orientation": {"SL-0203": "matrix"}, "spans": 1}
    faces = ["cytoplasmic", "lumenal"]
    assert call_side(entry, faces, sl_id="SL-0203")[0] == "lumenal"
    assert call_side(entry, faces, sl_id="SL-0095")[0] is None


def test_only_links_that_make_energy_from_nothing_are_dropped(monkeypatch):
    """X/XH carry a proton from i to c; ATP synthase turns that into ATP."""
    helpers = pytest.importorskip("memote.support.helpers")
    from thg_protocol.analysis import leakage

    model = cobra.Model("leak")

    def add(rid, bounds=(0, 1000), **terms):
        reaction = cobra.Reaction(rid, lower_bound=bounds[0], upper_bound=bounds[1])
        for mid, value in terms.items():
            if not model.metabolites.has_id(mid):
                name, place = mid.rsplit("_", 1)
                formula = {"x": "C9H8", "xh": "C9H9", "h": "H"}
                model.add_metabolites(
                    [
                        cobra.Metabolite(
                            mid,
                            name=name,
                            formula=formula.get(name, "C10H12R"),
                            charge=0,
                            compartment=place,
                        )
                    ]
                )
            reaction.add_metabolites({model.metabolites.get_by_id(mid): value})
        model.add_reactions([reaction])

    both = (-1000, 1000)
    for place in "ci":
        add(
            f"R_{place}", both, **{f"h_{place}": -1, f"x_{place}": -1, f"xh_{place}": 1}
        )
    add("SYMPORT", both, h_c=-1, h_m=1)
    add("SYNTHASE", h_i=-1, adp_c=-1, h_m=1, atp_c=1)
    model.add_metabolites(
        [
            cobra.Metabolite(
                f"water_{p}", name="water", formula="H2O", charge=0, compartment=p
            )
            for p in "ci"
        ]
    )

    def assay(target, compartments):
        with target:
            use = cobra.Reaction("USE", lower_bound=0, upper_bound=1000)
            use.add_metabolites(
                {target.metabolites.atp_c: -1, target.metabolites.adp_c: 1}
            )
            target.add_reactions([use])
            target.objective = use
            most = target.slim_optimize()
        return {
            "cycles": {"ATP@c": []} if most > 1e-6 else {},
            "assays": [{"equation": {"atp_c": -1, "adp_c": 1}}],
        }

    monkeypatch.setattr(leakage, "energy_generating_cycles", assay)
    monkeypatch.setattr(helpers, "close_boundaries_sensibly", lambda model: None)
    report = add_compartment_links(
        model, [{"between": ["c", "i"], "exclude": ["^h$"]}], {}
    )
    assert len(report["added"]) == 3
    checked = drop_energy_links(model, report["added"])
    # One of the two carriers has to go: the heavier.
    assert checked["rejected"] == ["THG_LINK_xh_c_xh_i"]
    assert checked["cycles"] == [["THG_LINK_x_c_x_i", "THG_LINK_xh_c_xh_i"]]
    left = {r.id for r in model.reactions if r.id.startswith("THG_LINK")}
    assert left == {"THG_LINK_water_c_water_i", "THG_LINK_x_c_x_i"}
    assert all(model.reactions.get_by_id(rid).bounds == (-1000, 1000) for rid in left)
    assert not assay(model, "all")["cycles"]
