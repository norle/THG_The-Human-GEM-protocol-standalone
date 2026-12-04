import cobra
import pytest

from thg_protocol.analysis.leakage import energy_generating_cycles, metabolite_leaks
from thg_protocol.validation import validate_model


def leaky_model():
    """``a -> b -> a + c`` makes ``c`` and ``a + d -> b -> a`` destroys ``d``."""
    model = cobra.Model("leaky")
    a, b, c, d, e = [
        cobra.Metabolite(f"{name}_c", compartment="c", formula="C", charge=0)
        for name in "abcde"
    ]
    equations = {
        "make": {a: -1, b: 1},
        "split": {b: -1, a: 1, c: 1},
        "absorb": {a: -1, d: -1, e: 1},
        "release": {e: -1, a: 1},
        "EX_c": {c: -1},
        "EX_d": {d: -1},
    }
    for identifier, stoichiometry in equations.items():
        reaction = cobra.Reaction(identifier, lower_bound=-1000, upper_bound=1000)
        reaction.add_metabolites(stoichiometry)
        model.add_reactions([reaction])
    model.reactions.release.lower_bound = 0
    model.reactions.split.lower_bound = 0
    model.objective = "EX_c"
    return model


def conserved_model():
    model = cobra.Model("conserved")
    a = cobra.Metabolite("a_c", compartment="c", formula="C", charge=0)
    b = cobra.Metabolite("b_c", compartment="c", formula="C", charge=0)
    convert = cobra.Reaction("convert", lower_bound=-1000, upper_bound=1000)
    convert.add_metabolites({a: -1, b: 1})
    uptake = cobra.Reaction("EX_a", lower_bound=-10, upper_bound=1000)
    uptake.add_metabolites({a: -1})
    export = cobra.Reaction("EX_b", lower_bound=0, upper_bound=1000)
    export.add_metabolites({b: -1})
    model.add_reactions([convert, uptake, export])
    model.objective = "EX_b"
    return model


def energy_model(*, cycle):
    """ATP hydrolysis; with ``cycle`` also a free ATP synthesis reaction.

    As in Human-GEM, hydroxide shares water's MetaNetX ID (MetaNetX merges
    protonation states), so MEMOTE's lookup finds two water candidates.
    """
    model = cobra.Model("energy")
    species = {
        "atp": ("MNXM3", "C10H12N5O13P3", -4),
        "adp": ("MNXM7", "C10H12N5O10P2", -3),
        "pi": ("MNXM9", "HO4P", -2),
        "h": ("MNXM1", "H", 1),
        "h2o": ("MNXM2", "H2O", 0),
    }
    mets = {
        name: cobra.Metabolite(
            f"{name}_c",
            name=name,
            formula=formula,
            charge=charge,
            compartment="c",
        )
        for name, (_, formula, charge) in species.items()
    }
    for name, (mnx, _, _) in species.items():
        mets[name].annotation = {"metanetx.chemical": mnx}
    mets["h2o"].annotation.update(
        {"kegg.compound": "C00001", "bigg.metabolite": "h2o", "chebi": "CHEBI:15377"}
    )
    hydroxide = cobra.Metabolite(
        "oh_c", name="hydroxide", formula="HO", charge=-1, compartment="c"
    )
    hydroxide.annotation = {"metanetx.chemical": "MNXM2", "kegg.compound": "C01328"}
    hydrolysis = cobra.Reaction("hydrolysis", lower_bound=0, upper_bound=1000)
    hydrolysis.add_metabolites(
        {mets["atp"]: -1, mets["h2o"]: -1, mets["adp"]: 1, mets["pi"]: 1, mets["h"]: 1}
    )
    neutralise = cobra.Reaction("neutralise", lower_bound=0, upper_bound=1000)
    neutralise.add_metabolites({hydroxide: -1, mets["h"]: -1, mets["h2o"]: 1})
    model.add_reactions([hydrolysis, neutralise])
    for name in ("atp", "adp", "pi", "h", "h2o"):
        exchange = cobra.Reaction(f"EX_{name}", lower_bound=-1000, upper_bound=1000)
        exchange.add_metabolites({mets[name]: -1})
        model.add_reactions([exchange])
    if cycle:
        synthase = cobra.Reaction("free_synthase", lower_bound=0, upper_bound=1000)
        synthase.add_metabolites(
            {
                mets["adp"]: -1,
                mets["pi"]: -1,
                mets["h"]: -1,
                mets["atp"]: 1,
                mets["h2o"]: 1,
            }
        )
        model.add_reactions([synthase])
    model.objective = "hydrolysis"
    return model


@pytest.mark.solver
def test_metabolite_leaks_name_metabolites_made_or_destroyed_without_boundaries():
    result = metabolite_leaks(leaky_model())
    assert result == {"produced": ["c_c"], "consumed": ["d_c"]}


@pytest.mark.solver
def test_metabolite_leaks_are_empty_for_a_conserved_network():
    assert metabolite_leaks(conserved_model()) == {"produced": [], "consumed": []}


@pytest.mark.solver
@pytest.mark.memote
def test_metabolite_leaks_solve_under_strict_tolerances_and_restore_them(monkeypatch):
    """Feasibility slack at the default 1e-7 can be amplified into a 1e-3 leak."""
    pytest.importorskip("memote")
    model = leaky_model()
    tolerances = model.solver.configuration.tolerances
    before = (tolerances.feasibility, tolerances.optimality)
    seen = []
    solve = type(model).slim_optimize

    def recording(self, *args, **kwargs):
        seen.append((tolerances.feasibility, tolerances.optimality))
        return solve(self, *args, **kwargs)

    monkeypatch.setattr(type(model), "slim_optimize", recording)
    assert metabolite_leaks(model) == {"produced": ["c_c"], "consumed": ["d_c"]}
    assert seen
    assert all(max(pair) <= 1e-8 for pair in seen)
    assert (tolerances.feasibility, tolerances.optimality) == before


@pytest.mark.solver
@pytest.mark.memote
def test_metabolite_leaks_restore_tolerances_after_a_solver_error(monkeypatch):
    pytest.importorskip("memote")
    model = leaky_model()
    tolerances = model.solver.configuration.tolerances
    before = (tolerances.feasibility, tolerances.optimality)

    def failing(self, *args, **kwargs):
        raise RuntimeError("solver failed")

    monkeypatch.setattr(type(model), "slim_optimize", failing)
    with pytest.raises(RuntimeError):
        metabolite_leaks(model)
    assert (tolerances.feasibility, tolerances.optimality) == before


@pytest.mark.solver
def test_metabolite_leaks_leave_the_model_unchanged():
    model = leaky_model()
    bounds = {reaction.id: reaction.bounds for reaction in model.reactions}
    variables = len(model.variables)
    metabolite_leaks(model)
    assert {reaction.id: reaction.bounds for reaction in model.reactions} == bounds
    assert len(model.variables) == variables


@pytest.mark.solver
@pytest.mark.memote
def test_energy_generating_cycle_names_the_reactions_charging_atp():
    pytest.importorskip("memote")
    result = energy_generating_cycles(energy_model(cycle=True))
    # The least-flux cycle: the free synthesis alone recharges dissipated ATP.
    assert result["cycles"] == {"atp_c": ["free_synthase"]}
    assert "atp_c" in result["tested"]


@pytest.mark.solver
@pytest.mark.memote
def test_energy_generating_cycles_pass_when_atp_cannot_be_charged_for_free():
    pytest.importorskip("memote")
    model = energy_model(cycle=False)
    bounds = {reaction.id: reaction.bounds for reaction in model.reactions}
    result = energy_generating_cycles(model)
    assert result["cycles"] == {}
    assert result["tested"] == ["atp_c"]
    assert {reaction.id: reaction.bounds for reaction in model.reactions} == bounds


@pytest.mark.solver
@pytest.mark.memote
def test_energy_generating_cycles_report_couples_missing_from_the_model():
    pytest.importorskip("memote")
    result = energy_generating_cycles(energy_model(cycle=False))
    assert "MNXM6" in result["not_found"]
    assert "MNXM3" not in result["not_found"]


@pytest.mark.solver
@pytest.mark.memote
def test_solver_profiles_report_leaks_and_energy_cycles_without_blocking():
    pytest.importorskip("memote")
    report = validate_model(energy_model(cycle=True), "beta1-standard")
    checks = {item["id"]: item for item in report["checks"]}
    cycles = checks["energy-generating-cycles"]
    assert cycles["status"] == "failed"
    assert cycles["release_blocking"] is False
    leaks = checks["metabolite-leaks"]
    assert leaks["release_blocking"] is False
    assert set(leaks["details"]["by_compartment"]) == {"produced", "consumed"}


def test_structural_profile_skips_leak_and_energy_checks():
    checks = {
        item["id"]
        for item in validate_model(conserved_model(), "structural-fast")["checks"]
    }
    assert not checks & {"metabolite-leaks", "energy-generating-cycles"}


@pytest.mark.solver
@pytest.mark.memote
@pytest.mark.parametrize("cycle", [False, True])
def test_release_energy_cycle_gate_uses_evaluated_result(cycle):
    report = validate_model(energy_model(cycle=cycle), "release-full")
    check = next(c for c in report["checks"] if c["id"] == "energy-generating-cycles")
    assert check["passed"] is (not cycle)
    assert check["release_blocking"] is True
    assert report["passed"] is (not cycle)


def test_expanded_energy_pools_are_assayed_independently():
    pytest.importorskip("memote")
    model = energy_model(cycle=False)
    copied = {}
    for key in ("atp", "adp"):
        native = model.metabolites.get_by_id(key + "_c")
        source = cobra.Metabolite(key + "_m", compartment="m")
        copy = cobra.Metabolite(
            key + "_copy_c",
            compartment="c",
        )
        copy.annotation = {**native.annotation, "thg_source_metabolite": source.id}
        model.add_metabolites([source, copy])
        copied[native] = copy
    synthesis = cobra.Reaction("copy_synthase", lower_bound=0, upper_bound=1)
    hydrolysis = model.reactions.hydrolysis.metabolites
    synthesis.add_metabolites(
        {
            copied.get(metabolite, metabolite): -coefficient
            for metabolite, coefficient in hydrolysis.items()
        }
    )
    model.add_reactions([synthesis])
    report = energy_generating_cycles(model, ["MNXM3"])
    assert report["tested"] == ["atp_c", "atp_copy_c"]
    assert report["cycles"] == {"atp_copy_c": ["copy_synthase"]}
    assert [row["maximum"] for row in report["assays"]] == [0, 1]


def test_nonoptimal_energy_solve_is_unevaluable(monkeypatch):
    pytest.importorskip("memote")
    from thg_protocol.validation import energy_cycles

    model = energy_model(cycle=False)

    def infeasible(*args, **kwargs):
        model.solver._status = "infeasible"
        return float("nan")

    monkeypatch.setattr(model, "slim_optimize", infeasible)
    report = energy_cycles(model)
    assert report["passed"] is None
    assert report["tested"] == []
    assert report["assays"][0]["status"] == "infeasible"
    assert report["assays"][0]["maximum"] is None


@pytest.mark.solver
def test_energy_assay_lists_carrier_pools_outside_the_cytosol():
    pytest.importorskip("memote")
    model = energy_model(cycle=False)
    native = model.metabolites.atp_c
    outside = cobra.Metabolite(
        "atp_a",
        name="atp",
        formula=native.formula,
        charge=native.charge,
        compartment="a",
    )
    outside.annotation = dict(native.annotation)
    model.add_metabolites([outside])
    report = energy_generating_cycles(model, ["MNXM3"])
    assert report["tested"] == ["atp_c"]
    assert report["unassayed_pools"]["MNXM3"] == ["atp_a"]


@pytest.mark.solver
@pytest.mark.parametrize("profile", ["post-gapfill", "final-standard"])
def test_metabolite_leaks_agree_between_validation_and_direct_call(profile):
    pytest.importorskip("memote")
    direct = metabolite_leaks(leaky_model())
    # Validation solves flux consistency and the objective first, on the same
    # model object, so the leak search starts from a different solver state.
    report = validate_model(leaky_model(), profile, run_solver=True)
    checks = {item["id"]: item for item in report["checks"]}
    details = checks["metabolite-leaks"]["details"]
    assert {key: details[key] for key in ("produced", "consumed")} == direct
    assert direct == {"produced": ["c_c"], "consumed": ["d_c"]}


def _mitochondrial_copy(model, *, cycle):
    """Add native ``_m`` pools of every carrier partner and, with ``cycle``, a
    free ATP synthesis in ``m`` only."""
    model.compartments = {"c": "cytosol", "m": "mitochondrion"}
    copies = {}
    for metabolite in list(model.metabolites):
        copy = cobra.Metabolite(
            metabolite.id[:-2] + "_m",
            name=metabolite.name,
            formula=metabolite.formula,
            charge=metabolite.charge,
            compartment="m",
        )
        copy.annotation = dict(metabolite.annotation)
        copies[metabolite.id] = copy
    model.add_metabolites(list(copies.values()))
    hydrolysis = cobra.Reaction("hydrolysis_m", lower_bound=0, upper_bound=1000)
    hydrolysis.add_metabolites(
        {
            copies[key]: value
            for key, value in {
                "atp_c": -1,
                "h2o_c": -1,
                "adp_c": 1,
                "pi_c": 1,
                "h_c": 1,
            }.items()
        }
    )
    model.add_reactions([hydrolysis])
    if cycle:
        synthase = cobra.Reaction("free_synthase_m", lower_bound=0, upper_bound=1000)
        synthase.add_metabolites(
            {
                copies[key]: value
                for key, value in {
                    "adp_c": -1,
                    "pi_c": -1,
                    "h_c": -1,
                    "atp_c": 1,
                    "h2o_c": 1,
                }.items()
            }
        )
        model.add_reactions([synthase])
    return model


@pytest.mark.solver
def test_energy_cycle_found_outside_cytosol():
    pytest.importorskip("memote")
    model = _mitochondrial_copy(energy_model(cycle=False), cycle=True)
    default = energy_generating_cycles(model, ["MNXM3"])
    assert default["cycles"] == {}
    assert default["tested"] == ["atp_c"]
    report = energy_generating_cycles(model, ["MNXM3"], compartments=["c", "m"])
    assert set(report["cycles"]) == {"MNXM3@m"}
    assert "free_synthase_m" in report["cycles"]["MNXM3@m"]
    assert report["tested"] == ["MNXM3@c", "MNXM3@m"]
    assert {row["compartment"] for row in report["assays"]} == {"c", "m"}
    assert report["by_compartment"]["m"]["cycles"] == ["MNXM3"]
    every = energy_generating_cycles(model, ["MNXM3"], compartments="all")
    assert every["cycles"].keys() == report["cycles"].keys()


@pytest.mark.solver
def test_unassayed_pools_exclude_requested_compartments():
    pytest.importorskip("memote")
    model = _mitochondrial_copy(energy_model(cycle=False), cycle=False)
    assert energy_generating_cycles(model, ["MNXM3"])["unassayed_pools"] == {
        "MNXM3": ["atp_m"]
    }
    report = energy_generating_cycles(model, ["MNXM3"], compartments=["c", "m"])
    assert report["unassayed_pools"] == {}
    assert report["cycles"] == {}
    only = energy_generating_cycles(model, ["MNXM3", "MNXM6"], compartments=["m"])
    assert only["unassayed_pools"] == {"MNXM3": ["atp_c"]}
    assert only["not_found"] == {"MNXM6@m": ["MNXM6", "MNXM5"]}


@pytest.mark.solver
def test_copy_compartment_partners_from_single_pools_are_assayed():
    """A THG copy compartment holds one pool per chemical, each copied from a
    different source compartment; every partner is still that compartment's."""
    pytest.importorskip("memote")
    model = energy_model(cycle=False)
    model.compartments = {"c": "cytosol", "a": "copy"}
    sources = {"atp": "c", "adp": "c", "pi": "c", "h": "c", "h2o": "c"}
    origin = {}
    for key in sources:
        native = model.metabolites.get_by_id(key + "_c")
        source = cobra.Metabolite(
            key + ("_g" if key == "h" else "_e"), compartment="g" if key == "h" else "e"
        )
        copy = cobra.Metabolite(
            key + "_a",
            name=key,
            formula=native.formula,
            charge=native.charge,
            compartment="a",
        )
        copy.annotation = {**native.annotation, "thg_source_metabolite": source.id}
        model.add_metabolites([source, copy])
        origin[key] = copy
    synthase = cobra.Reaction("free_synthase_a", lower_bound=0, upper_bound=1000)
    synthase.add_metabolites(
        {
            origin["adp"]: -1,
            origin["pi"]: -1,
            origin["h"]: -1,
            origin["atp"]: 1,
            origin["h2o"]: 1,
        }
    )
    model.add_reactions([synthase])
    report = energy_generating_cycles(model, ["MNXM3"], compartments=["a"])
    assert report["missing_pools"] == {}
    assert report["tested"] == ["MNXM3@a"]
    assert report["cycles"] == {"MNXM3@a": ["free_synthase_a"]}


@pytest.mark.solver
def test_copy_pools_from_two_origins_are_assayed_once_and_not_ambiguous():
    pytest.importorskip("memote")
    model = energy_model(cycle=False)
    sources = {"atp": "e", "adp": "n", "pi": "e", "h": "g", "h2o": "e"}
    for key, compartment in sources.items():
        native = model.metabolites.get_by_id(key + "_c")
        source = cobra.Metabolite(f"{key}_{compartment}", compartment=compartment)
        copy = cobra.Metabolite(
            key + "_a",
            name=key,
            formula=native.formula,
            charge=native.charge,
            compartment="a",
        )
        copy.annotation = {**native.annotation, "thg_source_metabolite": source.id}
        model.add_metabolites([source, copy])
    report = energy_generating_cycles(model, ["MNXM3"], compartments=["a"])
    assert report["ambiguous"] == {}
    assert report["tested"] == ["MNXM3@a"]
    assert len(report["assays"]) == 1

