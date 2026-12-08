import json
import os
from pathlib import Path

import pytest

from thg_protocol import config
from thg_protocol.config import load_environment_files
from thg_protocol.workflow.config import ConfigError, load_workflow_config


def test_load_config_resolves_relative_path_from_cwd(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"model": {"base": "base.xml"}}))
    monkeypatch.chdir(tmp_path)

    loaded_config = config.load_config("config.json")

    assert loaded_config == {"model": {"base": "base.xml"}}


def test_get_model_paths_resolves_relative_paths_from_project_root():
    base_path, output_path = config.get_model_paths(
        {"model": {"base": "models/base.xml", "output": "models/output.xml"}}
    )

    assert base_path == str(config.get_project_root() / "models/base.xml")
    assert output_path == str(config.get_project_root() / "models/output.xml")


def test_load_environment_files_does_not_override_process_environment(
    tmp_path, monkeypatch
):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "# comment\n"
        "export BIOCYC_EMAIL=file@example.com\n"
        "BIOCYC_PASSWORD='secret value'\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BIOCYC_EMAIL", "process@example.com")
    monkeypatch.delenv("BIOCYC_PASSWORD", raising=False)

    loaded = load_environment_files([dotenv])

    assert loaded == (dotenv.resolve(),)
    assert os.environ["BIOCYC_EMAIL"] == "process@example.com"
    assert os.environ["BIOCYC_PASSWORD"] == "secret value"


def test_load_environment_files_checks_cwd_before_package_root(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    package = tmp_path / "package"
    cwd.mkdir()
    package.mkdir()
    (cwd / ".env").write_text("THG_DOTENV_ORDER=cwd\n", encoding="utf-8")
    (package / ".env").write_text("THG_DOTENV_ORDER=package\n", encoding="utf-8")
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(config, "get_project_root", lambda: package)
    monkeypatch.delenv("THG_ENV_FILE", raising=False)
    monkeypatch.delenv("THG_DOTENV_ORDER", raising=False)

    loaded = load_environment_files()

    assert loaded == ((cwd / ".env").resolve(), (package / ".env").resolve())
    assert os.environ["THG_DOTENV_ORDER"] == "cwd"


def test_get_compartments_validates_required_fields():
    with pytest.raises(ValueError, match="Invalid compartment definition"):
        config.get_compartments({"compartments": [{"name": "cytosol"}]})


def test_resolve_compartment_abbreviation_matches_name_or_abbreviation():
    model = {"compartments": {"c": "Cytosol", "m": "Mitochondria"}}

    resolved_by_name = config.resolve_compartment_abbreviation(
        model,
        {"name": "cytosol", "abbreviation": "x"},
    )
    resolved_by_abbreviation = config.resolve_compartment_abbreviation(
        model,
        {"name": "Different", "abbreviation": "m"},
    )

    assert resolved_by_name["exists"] is True
    assert resolved_by_name["abbreviation"] == "c"
    assert resolved_by_abbreviation["exists"] is True
    assert resolved_by_abbreviation["abbreviation"] == "m"


def test_resolve_compartment_abbreviation_reports_missing_compartment():
    resolved = config.resolve_compartment_abbreviation(
        {"compartments": {"c": "Cytosol"}},
        {"name": "peroxisome", "abbreviation": "p"},
    )

    assert resolved == {
        "abbreviation": "p",
        "exists": False,
        "existing_abbrev": None,
        "name": "peroxisome",
    }


def test_beta2_go_targets_are_validated_at_load_time(tmp_path):
    path = tmp_path / "beta2.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "beta2",
                "run": {"name": "check", "output_dir": str(tmp_path / "run")},
                "beta2": {
                    "compartments": {"x": "Mitochondria", "y": "Cytosol"},
                    "compartment_go_terms": {
                        "x": "GO:0005739",
                        "y": "GO:0005739",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="must be unique"):
        load_workflow_config(path)


@pytest.mark.parametrize(
    ("aliases", "message"),
    [
        ({"cytoplasm": "y"}, "keys must be valid GO IDs"),
        ({"GO:0005737": "z"}, "values must be keys of compartment_go_terms"),
        ({"GO:0005739": "y"}, "must not repeat a compartment_go_terms target"),
    ],
)
def test_beta2_go_aliases_are_validated_at_load_time(tmp_path, aliases, message):
    path = tmp_path / "beta2.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "beta2",
                "run": {"name": "check", "output_dir": str(tmp_path / "run")},
                "beta2": {
                    "compartments": {"x": "Mitochondria", "y": "Cytosol"},
                    "compartment_go_terms": {
                        "x": "GO:0005739",
                        "y": "GO:0005829",
                    },
                    "compartment_go_aliases": aliases,
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match=message):
        load_workflow_config(path)


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ({"uncertainty_policy": "report"}, "uncertainty_policy"),
        ({"goa_excluded_evidence_codes": "HDA"}, "goa_excluded_evidence_codes"),
        ({"goa_excluded_evidence_codes": ["hda"]}, "goa_excluded_evidence_codes"),
    ],
)
def test_beta2_location_policy_settings_are_validated(tmp_path, setting, message):
    path = tmp_path / "beta2.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "beta2",
                "run": {"name": "check", "output_dir": str(tmp_path / "run")},
                "beta2": setting,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match=message):
        load_workflow_config(path)


@pytest.mark.skipif(
    not (Path(__file__).parents[2] / "inputs" / "models" / "Human2.xml").is_file(),
    reason="shipped configs reference gitignored inputs absent from a clean checkout",
)
def test_shipped_configs_pass_beta2_validation():
    for name in ("beta2.json", "reference.json"):
        load_workflow_config(Path(__file__).parents[2] / "configs" / name)


_SANCTIONED_FIXTURE = (
    Path(__file__).parents[1] / "fixtures" / "beta1" / "sanctioned_human_reference.json"
)


def _reference_config(
    tmp_path, *, beta2, allowed_connections=(("c", "e"),), gapfill=None
):
    path = tmp_path / "reference.json"
    path.write_text(
        json.dumps(
            {
                "workflow": "reference",
                "run": {"name": "check", "output_dir": str(tmp_path / "run")},
                "beta1": {"input_model": str(_SANCTIONED_FIXTURE)},
                "beta2": beta2,
                "gapfill": gapfill
                or {
                    "method": "greedy",
                    "max_additions": 1,
                    "allowed_connections": [list(pair) for pair in allowed_connections],
                    "candidate_types": ["A", "B", "C"],
                    "validation_profile": "structural-fast",
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def test_transport_gapfill_requires_an_allowed_connection(tmp_path):
    path = _reference_config(
        tmp_path,
        beta2={"gene_locations": {"ENSG000001": ["cytosol"]}},
        allowed_connections=(),
    )
    with pytest.raises(ConfigError, match="allowed_connections"):
        load_workflow_config(path)


def test_reference_requires_a_beta2_evidence_source(tmp_path):
    path = _reference_config(
        tmp_path, beta2={"compartments": {"c": "cytosol", "e": "extracellular"}}
    )
    with pytest.raises(ConfigError, match="evidence source"):
        load_workflow_config(path)


def test_reference_accepts_configured_gene_locations(tmp_path):
    path = _reference_config(
        tmp_path, beta2={"gene_locations": {"ENSG000001": ["cytosol"]}}
    )
    assert load_workflow_config(path).workflow == "reference"


def test_shipped_reference_config_uses_the_beta2_evidence_settings():
    configs = Path(__file__).parents[2] / "configs"
    standalone = json.loads((configs / "beta2.json").read_text())["beta2"]
    reference = json.loads((configs / "reference.json").read_text())["beta2"]
    # Only the run wiring may differ: the reference run builds β1 itself.
    shared = set(standalone) - {"upstream", "n_jobs"}
    assert {key: reference.get(key) for key in shared} == {
        key: standalone[key] for key in shared
    }


_SINK_MILP = {
    "method": "sink-milp",
    "max_additions": 10,
    "allowed_connections": [["c", "e"]],
    "validation_profile": "structural-fast",
}


def _sink_milp_config(tmp_path, **changes):
    section = {**_SINK_MILP, **changes}
    return _reference_config(
        tmp_path,
        beta2={"gene_locations": {"ENSG000001": ["cytosol"]}},
        gapfill={key: value for key, value in section.items() if value is not None},
    )


def test_sink_milp_accepts_its_parameters(tmp_path):
    config = load_workflow_config(
        _sink_milp_config(
            tmp_path,
            candidate_types=["A", "B"],
            tradeoff_lambda=0.5,
            min_component_size=2,
            coverage_workers=3,
            solver="highs",
        )
    )
    assert config.sections["gapfill"]["method"] == "sink-milp"
    assert config.sections["gapfill"]["coverage_workers"] == 3
    assert config.sections["gapfill"]["solver"] == "highs"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"allowed_connections": None}, "allowed_connections"),
        ({"allowed_connections": []}, "allowed_connections"),
        ({"tradeoff_lambda": 0}, "tradeoff_lambda"),
        ({"tradeoff_lambda": 1}, "tradeoff_lambda"),
        ({"tradeoff_lambda": True}, "tradeoff_lambda"),
        ({"min_component_size": 0}, "min_component_size"),
        ({"min_component_size": 1.5}, "min_component_size"),
        ({"coverage_workers": 0}, "coverage_workers"),
        ({"coverage_workers": 1.5}, "coverage_workers"),
        ({"coverage_workers": True}, "coverage_workers"),
        ({"solver": "cplex"}, "gapfill.solver"),
        ({"solver": 1}, "gapfill.solver"),
        ({"candidate_types": ["D"]}, "candidate_types"),
        ({"objective": "R1"}, "objective"),
        ({"universal_model": "u.json"}, "universal_model"),
    ],
)
def test_sink_milp_rejects_invalid_parameters(tmp_path, changes, message):
    with pytest.raises(ConfigError, match=message):
        load_workflow_config(_sink_milp_config(tmp_path, **changes))


@pytest.mark.parametrize(
    "key", ["tradeoff_lambda", "min_component_size", "coverage_workers"]
)
def test_greedy_rejects_sink_milp_parameters(tmp_path, key):
    with pytest.raises(ConfigError, match=key):
        load_workflow_config(
            _sink_milp_config(
                tmp_path, method="greedy", candidate_types=["A"], **{key: 0.5}
            )
        )


def test_transport_gapfill_accepts_cofactor_and_gate_settings(tmp_path):
    config = load_workflow_config(
        _sink_milp_config(
            tmp_path,
            excluded_metabolites=["MNXM3", "custom_id"],
            energy_cycle_gate=False,
            connection_costs={"c:e": 1, "c:m": 2.5},
            carrier_compartments=["a", "v"],
        )
    )
    section = config.sections["gapfill"]
    assert section["carrier_compartments"] == ["a", "v"]
    for value in ("all", ["c", "m"]):
        assay = load_workflow_config(
            _sink_milp_config(tmp_path, energy_assay_compartments=value)
        )
        assert assay.sections["gapfill"]["energy_assay_compartments"] == value
    assert section["excluded_metabolites"] == ["MNXM3", "custom_id"]
    assert section["energy_cycle_gate"] is False


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"excluded_metabolites": "MNXM3"}, "excluded_metabolites"),
        ({"excluded_metabolites": [""]}, "excluded_metabolites"),
        ({"energy_cycle_gate": "yes"}, "energy_cycle_gate"),
        ({"connection_costs": {"c:e": 0}}, "connection_costs"),
        ({"connection_costs": {"ce": 1}}, "connection_costs"),
        ({"connection_costs": [1]}, "connection_costs"),
        ({"carrier_compartments": "a"}, "carrier_compartments"),
        ({"carrier_compartments": [""]}, "carrier_compartments"),
        ({"energy_assay_compartments": "every"}, "energy_assay_compartments"),
        ({"energy_assay_compartments": []}, "energy_assay_compartments"),
        ({"energy_assay_compartments": ["c", ""]}, "energy_assay_compartments"),
    ],
)
def test_transport_gapfill_rejects_invalid_cofactor_and_gate_settings(
    tmp_path, changes, message
):
    with pytest.raises(ConfigError, match=message):
        load_workflow_config(_sink_milp_config(tmp_path, **changes))


@pytest.mark.parametrize(
    "key",
    [
        "excluded_metabolites",
        "energy_cycle_gate",
        "energy_assay_compartments",
        "connection_costs",
        "carrier_compartments",
    ],
)
def test_milp_gapfill_rejects_transport_only_settings(tmp_path, key):
    value = {"connection_costs": {"c:e": 1}, "carrier_compartments": ["a"]}.get(
        key, [] if key[0] == "e" else True
    )
    section = {
        "method": "milp",
        "max_additions": 5,
        "universal_model": str(_SANCTIONED_FIXTURE),
        "objective": "R1",
        "minimum_flux": 0.1,
        "penalties": {},
        "validation_profile": "structural-fast",
        key: value,
    }
    path = _reference_config(
        tmp_path,
        beta2={"gene_locations": {"ENSG000001": ["cytosol"]}},
        gapfill=section,
    )
    with pytest.raises(ConfigError, match=key):
        load_workflow_config(path)


def test_greedy_rejects_connection_costs(tmp_path):
    with pytest.raises(ConfigError, match="connection_costs"):
        load_workflow_config(
            _sink_milp_config(
                tmp_path,
                method="greedy",
                candidate_types=["A"],
                connection_costs={"c:e": 2},
            )
        )


def test_reference_accepts_direction_curation_without_human_database(tmp_path):
    path = _reference_config(
        tmp_path, beta2={"gene_locations": {"ENSG000001": ["cytosol"]}}
    )
    payload = json.loads(path.read_text())
    evidence = tmp_path / "evidence.json"
    evidence.write_text("{}")
    payload["reference"] = {
        "direction_curation": {
            "rules": ["oxygenation", "phosphate-hydrolysis"],
            "evidence_file": "evidence.json",
        }
    }
    path.write_text(json.dumps(payload))
    settings = load_workflow_config(path).sections["reference"]["direction_curation"]
    assert settings["evidence_file"] == str(evidence.resolve())


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"rules": ["guess"]}, "rules"),
        ({"rules": "oxygenation"}, "rules"),
        ({"evidence_file": "missing.json"}, "evidence_file"),
        ({"surprise": 1}, "surprise"),
        ({"energy_assay": "yes"}, "energy_assay"),
    ],
)
def test_reference_rejects_invalid_direction_curation(tmp_path, settings, message):
    path = _reference_config(
        tmp_path, beta2={"gene_locations": {"ENSG000001": ["cytosol"]}}
    )
    payload = json.loads(path.read_text())
    payload["reference"] = {"direction_curation": settings}
    path.write_text(json.dumps(payload))
    with pytest.raises(ConfigError, match=message):
        load_workflow_config(path)


def test_rhea_before_ptr_needs_a_catalogue(tmp_path):
    with pytest.raises(ConfigError, match="rhea_catalogue"):
        load_workflow_config(_sink_milp_config(tmp_path, rhea_before_ptr=True))
    catalogue = tmp_path / "rhea.json"
    catalogue.write_text("{}")
    config = load_workflow_config(
        _sink_milp_config(
            tmp_path, rhea_before_ptr=True, rhea_catalogue=str(catalogue)
        )
    )
    assert config.sections["gapfill"]["rhea_catalogue"] == str(catalogue.resolve())
    with pytest.raises(ConfigError, match="rhea_before_ptr"):
        load_workflow_config(_sink_milp_config(tmp_path, rhea_before_ptr="yes"))


def test_rhea_chebi_additions_is_a_resolved_workflow_only_path(tmp_path):
    from thg_protocol.workflow.gapfill import _parameters

    catalogue = tmp_path / "rhea.json"
    catalogue.write_text("{}")
    extra = tmp_path / "additions.json"
    extra.write_text("{}")
    config = load_workflow_config(
        _sink_milp_config(
            tmp_path,
            rhea_before_ptr=True,
            rhea_catalogue=str(catalogue),
            rhea_chebi_additions=str(extra),
        )
    )
    section = config.sections["gapfill"]
    assert section["rhea_chebi_additions"] == str(extra.resolve())
    assert "rhea_chebi_additions" not in _parameters(section)
