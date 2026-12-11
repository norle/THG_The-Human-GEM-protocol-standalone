"""Flux classes of Human Database reactions (human_database_flux.py)."""

import importlib.util
from pathlib import Path

import cobra

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "publication/manuscript/draft-v8-results/human_database_flux.py"
)


def _module():
    spec = importlib.util.spec_from_file_location("human_database_flux", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _model():
    model = cobra.Model("toy")
    a, b, p, q = (cobra.Metabolite(f"{n}_c", compartment="c") for n in "abpq")
    q.annotation["thg_rhea_pool"] = ["RHEA:9"]
    p.annotation["thg_rhea_pool"] = ["RHEA:8"]
    ex_a = cobra.Reaction("EX_a", lower_bound=-10, upper_bound=10)
    ex_b = cobra.Reaction("EX_b", lower_bound=-10, upper_bound=10)
    model.add_reactions([ex_a, ex_b])
    ex_a.add_metabolites({a: -1})
    ex_b.add_metabolites({b: -1})

    def hd(rid, stoich, subsystem="Human Database (Rhea)"):
        r = cobra.Reaction(
            rid, lower_bound=-1000, upper_bound=1000, subsystem=subsystem
        )
        model.add_reactions([r])
        r.add_metabolites(stoich)
        r.annotation["sbo"] = "SBO:0000176"
        return r

    hd("THG_RHEA_1_c", {a: -1, b: 1})  # capable, native
    hd("THG_RHEA_2_c", {a: -1, q: 1})  # blocked, created pool q is a dead end
    hd("THG_RHEA_3_c", {b: -1, a: 1, p: 1})  # blocked on p (created)
    native = cobra.Metabolite("n_c", compartment="c")
    hd("THG_RHEA_4_c", {a: -1, native: 1})  # blocked, native only
    t = cobra.Reaction("THG_RHEA_5_ec", lower_bound=-1000, upper_bound=1000)
    model.add_reactions([t])
    t.add_metabolites({a: -1, b: 1})
    t.annotation["sbo"] = "SBO:0000185"  # transport, not counted
    return model


def test_flux_classes_of_human_database_reactions():
    out = _module().classify(_model())
    assert out["counts"] == {
        "capable_native": 1,
        "capable_created_pools": 0,
        "blocked_created_pools": 2,
        "blocked_native": 1,
    }
    assert out["per_compartment"] == {
        "c": {"blocked_created_pools": 2, "blocked_native": 1, "capable_native": 1}
    }
    assert [r["reaction"] for r in out["reactions"]] == [
        "THG_RHEA_1_c",
        "THG_RHEA_2_c",
        "THG_RHEA_3_c",
        "THG_RHEA_4_c",
    ]
