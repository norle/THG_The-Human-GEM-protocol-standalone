"""Import-safe pathway implementation workflow for JSON model files."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .core import (
    add_compartment,
    create_compartment_metabolites,
    create_compartment_reactions,
)


def _residual(
    reaction: dict[str, Any], metabolites: dict[str, dict[str, Any]]
) -> dict[str, float] | None:
    """Element and charge residual (products minus substrates); ``None`` when
    a participant has no formula or charge. Boundary reactions return ``{}``."""
    coefficients = reaction.get("metabolites", {})
    if len({value > 0 for value in coefficients.values()}) < 2:
        return {}
    balance: dict[str, float] = {}
    for identifier, coefficient in coefficients.items():
        metabolite = metabolites.get(identifier, {})
        formula, charge = metabolite.get("formula"), metabolite.get("charge")
        if not formula or charge is None:
            return None
        for element, count in re.findall(r"([A-Z][a-z]*)(\d*)", str(formula)):
            balance[element] = balance.get(element, 0.0) + coefficient * int(count or 1)
        balance["charge"] = balance.get("charge", 0.0) + coefficient * float(charge)
    return {key: value for key, value in sorted(balance.items()) if abs(value) > 1e-9}


def implement_pathway(
    model: dict[str, Any],
    config: dict[str, Any],
    id_database: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Implement configured pathway components in a copied JSON model mapping.

    The caller-owned input is never mutated. The result contains the model,
    counts, structural validation, and a provenance fingerprint. No files,
    network services, or global state are accessed.
    """
    model = copy.deepcopy(model)
    errors: list[str] = []
    if not isinstance(config.get("compartments", []), list):
        errors.append("compartments must be a list")
    if errors:
        return {
            "model": model,
            "compartments_added": 0,
            "metabolites_added": 0,
            "reactions_added": 0,
            "status": "failed",
            "errors": errors,
        }
    compartments = config.get("compartments", [])
    abbreviation_map: dict[str, str] = {}
    resolved: list[tuple[str, str]] = []

    for compartment in compartments:
        config_abbreviation = compartment["abbreviation"]
        name = compartment["name"]
        model_abbreviation = config_abbreviation
        for abbreviation, existing_name in model.get("compartments", {}).items():
            if abbreviation.lower() == config_abbreviation.lower() or (
                isinstance(existing_name, str) and existing_name.lower() == name.lower()
            ):
                model_abbreviation = abbreviation
                break
        abbreviation_map[config_abbreviation] = model_abbreviation
        resolved.append((model_abbreviation, name))

    original_compartments = len(model.get("compartments", {}))
    for abbreviation, name in resolved:
        add_compartment(model, abbreviation, name)

    pathway_name = (
        str(config.get("pathway_name", "")).replace(" ", "_").replace("-", "_")
    )
    candidate_keys = [
        f"{pathway_name}_specific" if pathway_name else "",
        "pathway_specific",
        "cytoskeleton_specific",
        "glycocalyx_specific",
    ]
    metabolite_keys = set(config.get("metabolites", {}))

    def choose_key() -> str | tuple[str, str] | None:
        for key in candidate_keys:
            if key and (key in config or key in metabolite_keys):
                return ("metabolites", key) if key in metabolite_keys else key
        if "metabolites" in config and isinstance(config["metabolites"], dict):
            return "metabolites"
        return None

    pathway_key = choose_key()
    metabolites_added = 0
    for abbreviation, _ in resolved:
        metabolites_added += create_compartment_metabolites(
            model,
            id_database,
            abbreviation,
            config,
            pathway_key,
            abbreviation_map,
        )

    before = {item.get("id") for item in model.get("reactions", [])}
    reactions_added = create_compartment_reactions(
        model, id_database, "", config, abbreviation_map, errors
    )
    # A pathway reaction must be mass- and charge-balanced on the model's
    # metabolites; an imbalance creates or destroys atoms or protons. A
    # reaction the config marks ``"balance": "lumped"`` (macromolecule
    # bookkeeping on placeholder formulas) is reported, not refused.
    by_id = {item.get("id"): item for item in model.get("metabolites", [])}
    lumped_ids = {
        str(item.get("id"))
        for item in config.get("reactions", [])
        if item.get("balance") == "lumped"
    }
    imbalanced: dict[str, dict[str, float]] = {}
    imbalanced_lumped: dict[str, dict[str, float]] = {}
    unchecked: list[str] = []
    for reaction in model.get("reactions", []):
        if reaction.get("id") in before:
            continue
        residual = _residual(reaction, by_id)
        if residual is None:
            unchecked.append(str(reaction.get("id")))
        elif residual:
            target = (
                imbalanced_lumped if reaction.get("id") in lumped_ids else imbalanced
            )
            target[str(reaction.get("id"))] = residual
    errors.extend(
        f"reaction {identifier} is imbalanced: "
        + ", ".join(f"{key} {value:+g}" for key, value in residual.items())
        for identifier, residual in imbalanced.items()
    )

    metabolite_ids = [item.get("id") for item in model.get("metabolites", [])]
    reaction_ids = [item.get("id") for item in model.get("reactions", [])]
    errors.extend(
        ["duplicate metabolite IDs"]
        if len(metabolite_ids) != len(set(metabolite_ids))
        else []
    )
    errors.extend(
        ["duplicate reaction IDs"]
        if len(reaction_ids) != len(set(reaction_ids))
        else []
    )
    known = set(metabolite_ids)
    errors.extend(
        f"reaction {reaction.get('id')} references unknown metabolite {metabolite_id}"
        for reaction in model.get("reactions", [])
        for metabolite_id in reaction.get("metabolites", {})
        if metabolite_id not in known
    )
    status = "failed" if errors else "validated"
    fingerprint = hashlib.sha256(
        json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "model": model,
        "compartments_added": (
            len(model.get("compartments", {})) - original_compartments
        ),
        "metabolites_added": metabolites_added,
        "reactions_added": reactions_added,
        "status": status,
        "errors": errors,
        "imbalanced": imbalanced,
        "imbalanced_lumped": imbalanced_lumped,
        "balance_unchecked": unchecked,
        "provenance": {"config_keys": sorted(config), "model_sha256": fingerprint},
    }


def implement_pathway_files(
    model_path: str | Path,
    config_path: str | Path,
    id_database_path: str | Path,
    output_path: str | Path,
) -> dict[str, Any]:
    """Load a JSON or SBML model plus JSON inputs, run
    [`implement_pathway`][thg_protocol.pathway.workflow.implement_pathway], and write
    the result."""
    paths = [Path(model_path), Path(config_path), Path(id_database_path)]
    if paths[0].suffix.lower() == ".json":
        with paths[0].open() as handle:
            model = json.load(handle)
    else:
        from cobra.io import model_to_dict, read_sbml_model

        model = model_to_dict(read_sbml_model(str(paths[0])))
    with paths[1].open() as handle:
        config = json.load(handle)
    with paths[2].open() as handle:
        id_database = json.load(handle)

    result = implement_pathway(model, config, id_database)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w") as handle:
        json.dump(result["model"], handle, indent=2)
        handle.write("\n")
    return result
