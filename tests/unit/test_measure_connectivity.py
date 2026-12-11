"""``publication/scripts/measure_connectivity.py``: graph connectivity per model."""

import importlib.util
import json
from pathlib import Path

import cobra
import pytest

from thg_protocol.io.models import save_json

SCRIPT = (
    Path(__file__).resolve().parents[2] / "publication/scripts/measure_connectivity.py"
)

CURRENCY = {"atp": "MNXM3", "adp": "MNXM40333", "h2o": "WATER", "h": "MNXM1"}


@pytest.fixture(scope="module")
def connectivity():
    spec = importlib.util.spec_from_file_location("measure_connectivity", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _met(mid, comp, mnx=None):
    met = cobra.Metabolite(f"{mid}_{comp}", compartment=comp)
    if mnx:
        met.annotation["metanetx.chemical"] = mnx
    return met


def _reaction(model, rid, stoich):
    rxn = cobra.Reaction(rid, lower_bound=-1000, upper_bound=1000)
    model.add_reactions([rxn])
    rxn.add_metabolites(stoich)
    return rxn


def _run(connectivity, tmp_path, model):
    path = tmp_path / "toy.json"
    save_json(model, path)
    out = tmp_path / "out.json"
    connectivity.main(str(out), [f"toy={path}"])
    return json.loads(out.read_text())


def test_two_compartments_linked_by_transport_form_one_component(
    connectivity, tmp_path
):
    model = cobra.Model("toy")
    a_c, b_c, b_m, c_m = (
        _met("a", "c"),
        _met("b", "c"),
        _met("b", "m"),
        _met("c", "m"),
    )
    _reaction(model, "R1", {a_c: -1, b_c: 1})
    _reaction(model, "T1", {b_c: -1, b_m: 1})
    _reaction(model, "R2", {b_m: -1, c_m: 1})
    _reaction(model, "EX_a", {a_c: -1})
    out = _run(connectivity, tmp_path, model)
    assert out["toy"]["components"] == 1
    assert out["toy"]["compartment_links"] == [["c", "m"]]
    assert out["toy"]["largest_component_reactions"] == 3
    assert out["toy"]["largest_component_fraction"] == 1.0


def test_currency_metabolites_do_not_connect_components(connectivity, tmp_path):
    model = cobra.Model("toy")
    cur = {k: _met(k, "c", v) for k, v in CURRENCY.items()}
    a, b, x, y = (_met(n, "c") for n in "abxy")
    _reaction(
        model, "R1", {a: -1, cur["atp"]: -1, b: 1, cur["adp"]: 1, cur["h"]: 1}
    )
    _reaction(
        model, "R2", {x: -1, cur["atp"]: -1, y: 1, cur["adp"]: 1, cur["h2o"]: -1}
    )
    out = _run(connectivity, tmp_path, model)
    # two pathways sharing only ATP/ADP/H2O/H+ stay two components
    assert out["toy"]["components"] == 2


def test_isolated_compartment_subnetwork_is_reported(connectivity, tmp_path):
    model = cobra.Model("toy")
    a_c, b_c, a_r, b_r = _met("a", "c"), _met("b", "c"), _met("a", "r"), _met("b", "r")
    _reaction(model, "R1", {a_c: -1, b_c: 1})
    _reaction(model, "R2", {a_r: -1, b_r: 1})
    out = _run(connectivity, tmp_path, model)
    assert out["toy"]["isolated_subnetworks"] == {"r": 1}
    assert out["toy"]["components"] == 2


def test_bigg_currency_ids_recognised_without_annotations(connectivity, tmp_path):
    model = cobra.Model("toy")
    atp, adp = _met("atp", "c"), _met("adp", "c")
    a, b, x, y = (_met(n, "c") for n in "abxy")
    _reaction(model, "R1", {a: -1, atp: -1, b: 1, adp: 1})
    _reaction(model, "R2", {x: -1, atp: -1, y: 1, adp: 1})
    out = _run(connectivity, tmp_path, model)
    assert out["toy"]["components"] == 2
