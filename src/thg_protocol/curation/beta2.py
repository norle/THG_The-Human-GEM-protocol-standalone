"""Proposal-driven compartment expansion for a validated β1 model.

The core in this module is deliberately offline: callers provide normalized
gene-location evidence.  Network clients belong at the evidence-collection
boundary, never in the model mutation code.
"""

from __future__ import annotations

import ast
import json
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cobra import Metabolite, Reaction

from thg_protocol.curation.beta1 import classify_reaction
from thg_protocol.runtime.hashing import sha256_file
from thg_protocol.workflow.ids import DeterministicIdRegistry, metabolite_base_ids
from thg_protocol.workflow.proposals import proposal_id

LOCATION_ALIASES = {
    "cytoplasm": "Cytosol",
    "cytosol": "Cytosol",
    "cytosolic": "Cytosol",
    "mitochondrion": "Mitochondria",
    "mitochondria": "Mitochondria",
    "nucleus": "Nucleus",
    "nuclear": "Nucleus",
    "er": "Endoplasmic reticulum",
    "endoplasmic reticulum": "Endoplasmic reticulum",
    "golgi": "Golgi apparatus",
    "golgi apparatus": "Golgi apparatus",
    "peroxisome": "Peroxisome",
    "plasma membrane": "Plasma membrane",
}


def resolve_compartment(
    raw_location: str,
    cco_id: str | None,
    cco_graph: Mapping[str, Mapping[str, object]] | None,
    compartments: Mapping[str, str],
) -> dict[str, object]:
    """Resolve one recorded location to the configured registry, offline.

    Only exact names/synonyms and explicit ontology edges are followed.  The
    resolver intentionally ignores spatial-neighbour relations.
    """
    registry = normalize_compartment_registry(compartments)
    by_name = {normalize_location(name): key for key, name in registry.items()}
    normalized = normalize_location(raw_location)
    if normalized in by_name:
        key = by_name[normalized]
        return {
            "raw_location": raw_location,
            "normalized_location": normalized,
            "status": "resolved",
            "resolution_method": "configured-name",
            "resolution_path": [{"name": normalized}],
            "target_compartment_id": key,
            "target_compartment_name": registry[key],
        }

    graph = {str(key): value for key, value in (cco_graph or {}).items()}
    start = str(cco_id) if cco_id else None
    if start not in graph:
        for identifier, term in graph.items():
            names = [term.get("name", ""), *(term.get("synonyms", []) or [])]
            if normalized in {normalize_location(str(name)) for name in names}:
                start = identifier
                break
    if start not in graph:
        return {
            "raw_location": raw_location,
            "normalized_location": normalized,
            "status": "rejected",
            "reason": "location-not-in-registry",
        }

    queue: list[tuple[str, list[dict[str, object]], int, int]] = [(start, [], 0, 0)]
    candidates: list[tuple[int, int, str, list[dict[str, object]]]] = []
    visited: set[tuple[str, tuple[str, ...]]] = set()
    while queue:
        identifier, path, distance, path_rank = queue.pop(0)
        term = graph.get(identifier, {})
        name = normalize_location(str(term.get("name", identifier)))
        current_path = path + [{"cco_id": identifier, "name": name}]
        key = by_name.get(name)
        if key is not None:
            candidates.append((distance, path_rank, key, current_path))
        # At equal distance, prefer paths containing only containment edges.
        edges = [(str(item), 0) for item in term.get("component_of", []) or []]
        edges += [(str(item), 1) for item in term.get("superclasses", []) or []]
        for next_id, relation_rank in edges:
            if next_id not in graph or any(
                item.get("cco_id") == next_id for item in current_path
            ):
                continue
            marker = (next_id, tuple(item.get("cco_id", "") for item in current_path))
            if marker in visited:
                continue
            visited.add(marker)
            queue.append(
                (
                    next_id,
                    current_path
                    + [
                        {
                            "relation": "component-of"
                            if relation_rank == 0
                            else "superclass"
                        }
                    ],
                    distance + 1,
                    max(path_rank, relation_rank),
                )
            )
    if not candidates:
        return {
            "raw_location": raw_location,
            "normalized_location": normalized,
            "cco_id": cco_id,
            "status": "rejected",
            "reason": "location-not-in-registry",
        }
    nearest = min((item[0], item[1]) for item in candidates)
    selected = [item for item in candidates if (item[0], item[1]) == nearest]
    targets = sorted({item[2] for item in selected})
    if len(targets) != 1:
        return {
            "raw_location": raw_location,
            "normalized_location": normalized,
            "cco_id": cco_id,
            "status": "rejected",
            "reason": "ambiguous-compartment-resolution",
            "candidate_targets": targets,
        }
    key = targets[0]
    chosen = sorted(
        (item for item in selected if item[2] == key), key=lambda item: repr(item[3])
    )[0]
    return {
        "raw_location": raw_location,
        "normalized_location": normalized,
        "cco_id": cco_id,
        "status": "resolved",
        "resolution_method": (
            "cco-id"
            if chosen[0] == 0 and cco_id
            else "cco-name"
            if chosen[0] == 0
            else "cco-component-of"
            if chosen[1] == 0
            else "cco-superclass"
        ),
        "resolution_path": chosen[3],
        "target_compartment_id": key,
        "target_compartment_name": registry[key],
    }


def resolve_compartment_evidence(
    locations: list[Mapping[str, object]],
    cco_graph: Mapping[str, Mapping[str, object]] | None,
    compartments: Mapping[str, str],
) -> list[dict[str, object]]:
    """Resolve all location records without network access."""
    return [
        resolve_compartment(
            str(item.get("raw_location", item.get("location", ""))),
            str(item["cco_id"]) if item.get("cco_id") else None,
            cco_graph,
            compartments,
        )
        for item in locations
    ]


@dataclass(frozen=True)
class LocationResolution:
    rules: Mapping[str, str]
    evidence: tuple[Mapping[str, object], ...]
    unresolved: tuple[str, ...] = ()


def normalize_location(value: str) -> str:
    key = " ".join(str(value).strip().lower().split())
    return LOCATION_ALIASES.get(key, str(value).strip())


def normalize_compartment_registry(
    value: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return a deterministic display-name -> model-compartment registry."""
    source = value or {
        "c": "Cytosol",
        "m": "Mitochondria",
        "n": "Nucleus",
        "p": "Peroxisome",
        "r": "Endoplasmic reticulum",
        "g": "Golgi apparatus",
    }
    return {
        str(key): normalize_location(str(name)) for key, name in sorted(source.items())
    }


def fill_compartment_names(
    compartments: dict[str, str], names: Mapping[str, str]
) -> list[str]:
    """Fill missing or empty compartment names in place from ``names``.

    The configured name gets an upper-case first letter ("cell membrane" ->
    "Cell membrane"), as the Human-GEM names do. Names already present are
    kept. Returns the compartment IDs filled, sorted.
    """
    filled = []
    for identifier in sorted(compartments):
        configured = names.get(identifier)
        if compartments[identifier] or not configured:
            continue
        compartments[identifier] = configured[:1].upper() + configured[1:]
        filled.append(identifier)
    return filled


def _parse(rule: str) -> ast.AST:
    from cobra.core.gene import GPR

    body = GPR.from_string(rule).body
    if body is None:
        raise ValueError("invalid GPR")
    return body


def _locations(node: ast.AST, genes: Mapping[str, set[str]]) -> set[str]:
    if isinstance(node, ast.Name):
        return set(genes.get(node.id, set()))
    if isinstance(node, ast.BoolOp):
        values = [_locations(item, genes) for item in node.values]
        if isinstance(node.op, ast.And):
            return set.intersection(*values) if values else set()
        return set.union(*values) if values else set()
    raise ValueError("GPR contains an unsupported expression")


def _possible_locations(node: ast.AST, genes: Mapping[str, set[str]]) -> set[str]:
    """Return locations mentioned by any branch for rejection evidence."""
    if isinstance(node, ast.Name):
        return set(genes.get(node.id, set()))
    if isinstance(node, ast.BoolOp):
        return set().union(*(_possible_locations(item, genes) for item in node.values))
    return set()


def _render(node: ast.AST, location: str, genes: Mapping[str, set[str]]) -> str | None:
    if isinstance(node, ast.Name):
        return node.id if location in genes.get(node.id, set()) else None
    if not isinstance(node, ast.BoolOp):
        return None
    children = [_render(item, location, genes) for item in node.values]
    children = [item for item in children if item]
    if isinstance(node.op, ast.And):
        # A required subunit missing from this location invalidates the branch.
        if len(children) != len(node.values):
            return None
        return "(" + " and ".join(children) + ")"
    if not children:
        return None
    if len(children) == 1:
        return children[0]
    return "(" + " or ".join(sorted(set(children))) + ")"


def resolve_gpr_locations(
    gpr: str,
    gene_locations: Mapping[str, set[str] | list[str] | tuple[str, ...]],
    *,
    fallback_location: str | None = None,
) -> LocationResolution:
    """Apply union semantics to OR and intersection semantics to AND."""
    if not gpr.strip():
        return LocationResolution({}, (), ())
    genes = {
        str(gene): {normalize_location(str(item)) for item in locations}
        for gene, locations in gene_locations.items()
    }
    try:
        tree = _parse(gpr)
    except ValueError as error:
        return LocationResolution({}, (), (f"invalid-gpr:{error}",))
    fallback = normalize_location(fallback_location) if fallback_location else None
    fallback_genes = set()
    if fallback:
        for gene in ast_names(tree):
            if not genes.get(gene):
                genes[gene] = {fallback}
                fallback_genes.add(gene)
    possible_locations = sorted(_possible_locations(tree, genes))
    rules: dict[str, str] = {}
    evidence: list[Mapping[str, object]] = []
    for location in possible_locations:
        rule = _render(tree, location, genes)
        if rule:
            rules[location] = rule
            evidence.append(
                {
                    "location": location,
                    "status": "supported",
                    "evidence_type": "fallback"
                    if fallback_genes & ast_names(tree)
                    else "direct-or-inferred",
                    "gpr": rule,
                }
            )
        else:
            evidence.append(
                {
                    "location": location,
                    "status": "rejected",
                    "reason": "required-subunit-location-intersection-is-empty",
                }
            )
    unresolved = tuple(sorted(name for name in ast_names(tree) if not genes.get(name)))
    return LocationResolution(rules, tuple(evidence), unresolved)


def ast_names(node: ast.AST) -> set[str]:
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}


def _any_of(rules: list[str]) -> str:
    return " or ".join(f"({rule})" if " and " in rule else rule for rule in rules)


def _extend_gpr(reaction: Any, gpr: str) -> bool:
    """Add ``gpr`` as an alternative unless the rule already has its genes."""
    current = str(reaction.gene_reaction_rule or "")
    if current and ast_names(_parse(gpr)) <= ast_names(_parse(current)):
        return False
    reaction.gene_reaction_rule = _any_of([current, gpr]) if current else gpr
    return True


def reaction_policy(reaction: Any) -> dict[str, object]:
    """Classify every reaction and return the β2 generic-expansion policy."""
    kind = classify_reaction(reaction)
    rid = str(getattr(reaction, "id", "")).lower()
    name = str(getattr(reaction, "name", "") or "").lower()
    if "spontaneous" in rid or "spontaneous" in name:
        kind = "spontaneous"
    has_gpr = bool(str(getattr(reaction, "gene_reaction_rule", "") or "").strip())
    eligible = kind == "internal" and has_gpr
    reason = (
        "eligible-internal-enzymatic"
        if eligible
        else ("no-gpr-or-ec-evidence" if kind == "internal" else f"excluded-{kind}")
    )
    return {"reaction_class": kind, "eligible": eligible, "reason": reason}


def native_pool(
    source: Any, compartment: str, metabolites: Mapping[str, Any]
) -> str | None:
    """Return the existing metabolite that is ``source`` in ``compartment``.

    Human-GEM IDs keep the curated ``MAM`` stem and add a compartment suffix.
    A match needs the same stem, name, formula and charge, and agreeing InChI,
    ChEBI, KEGG and MetaNetX identifiers when both sides have them. Human-GEM
    gives many generic and macromolecular species no InChI; the curated stem
    identifies them across compartments.
    """
    stem = _mam_stem(source)
    if stem is None:
        return None
    target = metabolites.get(stem + compartment)
    if target is None or target.compartment != compartment:
        return None
    if not source.formula or source.charge is None or not source.name:
        return None
    if (source.name, source.formula, source.charge) != (
        target.name,
        target.formula,
        target.charge,
    ):
        return None
    for namespace in ("inchi", "chebi", "kegg.compound", "metanetx.chemical"):
        left = (source.annotation or {}).get(namespace)
        right = (target.annotation or {}).get(namespace)
        if left and right and left != right:
            return None
    return str(target.id)


def _mam_stem(source: Any) -> str | None:
    """The compartment-free Human-GEM ``MAM`` stem of ``source``, if it has one."""
    suffix = str(getattr(source, "compartment", "") or "")
    stem = str(source.id).removesuffix(suffix) if suffix else str(source.id)
    if not (stem.startswith("MAM") and stem[3:].isdigit() and stem != source.id):
        return None
    return stem


def _chemistry(source: Any) -> tuple[object, ...]:
    return (source.name, source.formula, source.charge)


def _signature(stoichiometry: Mapping[str, float], bounds: Any) -> tuple[object, ...]:
    return tuple(sorted(stoichiometry.items())), tuple(float(v) for v in bounds)


def _stoich_key(
    stoichiometry: Mapping[str, float],
) -> tuple[tuple[tuple[str, float], ...], float] | None:
    coefficients = sorted(
        (str(m), float(v)) for m, v in stoichiometry.items() if float(v) != 0.0
    )
    if not coefficients:
        return None
    first = coefficients[0][1]
    return tuple((m, round(v / first, 9)) for m, v in coefficients), first


def _allowed_directions(lower: float, upper: float, ratio: float) -> set[str]:
    forward = upper > 0 if ratio > 0 else lower < 0
    reverse = lower < 0 if ratio > 0 else upper > 0
    return {name for name, on in (("forward", forward), ("reverse", reverse)) if on}


def generate_expansion_plan(
    model: Any,
    location_rules: Mapping[str, Mapping[str, str]],
    *,
    registry: DeterministicIdRegistry | None = None,
    compartments: Mapping[str, str] | None = None,
    subunit_stoichiometry: Mapping[str, object] | None = None,
    reuse_pools: bool = True,
    compartment_types: Mapping[str, object] | None = None,
    merge_equivalent_gprs: bool = False,
) -> list[dict[str, object]]:
    """Generate stable proposals without modifying ``model``.

    A location ``"<surface> / <volume>"`` places resident species of the
    surface there and every other participant in the volume; without a resident
    participant it is the volume alone. ``merge_equivalent_gprs`` records, for
    a copy that already exists, the reactions whose gene rule gains its genes.

    With ``reuse_pools`` a copy uses the model's existing metabolite for each
    participant that already has a chemically identical pool in the target
    compartment, so the copy connects to the network there. Participants
    without such a pool get one generated pool per metabolite and compartment,
    shared by every copy placed there. Without ``reuse_pools`` each copy's
    participants stay in pools of their own.
    """
    from thg_protocol.curation.placement import (
        SEPARATOR,
        is_resident,
    )
    from thg_protocol.curation.placement import (
        compartment_types as normalized_types,
    )

    registry = registry or DeterministicIdRegistry()
    compartment_registry = normalize_compartment_registry(compartments)
    names = {name: key for key, name in compartment_registry.items()}
    types = normalized_types(compartment_types)

    def residents_of(reaction: Any, surface: str) -> set[str]:
        return {
            str(item.id)
            for item in reaction.metabolites
            if is_resident(types[surface], str(item.name or ""), item.annotation)
        }

    def split(location: str) -> tuple[str | None, str]:
        surface, _, volume = location.rpartition(SEPARATOR)
        if surface and types.get(names.get(surface, ""), {}).get("type") == "surface":
            return names[surface], volume
        return None, location

    def collapsed(reaction: Any, rules: Mapping[str, str]) -> dict[str, str]:
        """Rules with surfaces that hold none of the participants dropped."""
        result: dict[str, list[str]] = {}
        for location, gpr in sorted(rules.items()):
            surface, volume = split(location)
            if surface and not residents_of(reaction, surface):
                location = volume
            found = result.setdefault(location, [])
            if gpr not in found:
                found.append(gpr)
        return {
            location: found[0] if len(found) == 1 else _any_of(found)
            for location, found in result.items()
        }

    plans: list[dict[str, object]] = []
    ordered_reactions = sorted(model.reactions, key=lambda item: str(item.id))
    bases = metabolite_base_ids(
        {
            item.id: {"compartment": item.compartment, "annotation": item.annotation}
            for item in model.metabolites
        }
    )

    def chemistry_key(
        reaction: Any,
        compartment_override: str | None = None,
    ) -> tuple[object, ...]:
        compartments = {
            str(getattr(metabolite, "compartment", ""))
            for metabolite in reaction.metabolites
        }
        stoichiometry = tuple(
            sorted(
                (
                    bases[metabolite.id],
                    str(getattr(metabolite, "formula", "") or ""),
                    getattr(metabolite, "charge", None),
                    float(coefficient),
                )
                for metabolite, coefficient in reaction.metabolites.items()
            )
        )
        compartment = (
            compartment_override
            if compartment_override is not None
            else next(iter(compartments))
            if len(compartments) == 1
            else ""
        )
        return compartment, stoichiometry, reaction.bounds

    def chemistry_stoich_key(
        reaction: Any,
        compartment_override: str | None = None,
    ) -> tuple[tuple[object, ...], float] | None:
        compartments = {
            str(getattr(metabolite, "compartment", ""))
            for metabolite in reaction.metabolites
        }
        compartment = (
            compartment_override
            if compartment_override is not None
            else next(iter(compartments))
            if len(compartments) == 1
            else ""
        )
        items = sorted(
            (
                (
                    bases[metabolite.id],
                    str(getattr(metabolite, "formula", "") or ""),
                    getattr(metabolite, "charge", None),
                ),
                float(coefficient),
            )
            for metabolite, coefficient in reaction.metabolites.items()
            if float(coefficient) != 0.0
        )
        if not items:
            return None
        first = items[0][1]
        norm = tuple((spec, round(coeff / first, 9)) for spec, coeff in items)
        return (compartment, norm), first

    # Formula agreement cannot distinguish isomers; source identity must agree.
    equivalent_index: dict[tuple[object, ...], list[str]] = {}
    chem_allowed: dict[tuple[object, ...], set[str]] = {}
    chem_by_stoich: dict[tuple[object, ...], list[str]] = {}
    for existing in ordered_reactions:
        equivalent_index.setdefault(chemistry_key(existing), []).append(
            str(existing.id)
        )
        ckeyed = chemistry_stoich_key(existing)
        if ckeyed is not None:
            ckey, cfirst = ckeyed
            chem_allowed.setdefault(ckey, set()).update(
                _allowed_directions(
                    float(existing.lower_bound), float(existing.upper_bound), cfirst
                )
            )
            chem_by_stoich.setdefault(ckey, []).append(str(existing.id))

    from thg_protocol.analysis.consistency import charge_balance, reaction_balance

    def parent_balanced(reaction: Any) -> bool:
        if reaction_balance(reaction):
            return False
        charge = charge_balance(reaction)
        return "missing" not in charge and abs(float(charge["charge"])) < 1e-9

    native_index = {str(item.id): item for item in model.metabolites}
    # One generated pool per MAM stem and target compartment, shared by every
    # copy placed there, whatever compartment its parent came from. Keyed on
    # the stem and chemistry, so a stem whose compartments disagree keeps its
    # copies apart rather than merge different species.
    shared_pools: dict[tuple[str, str, tuple[object, ...]], str] = {}

    def shared_pool(metabolite: Any, compartment: str) -> str | None:
        stem = _mam_stem(metabolite)
        if stem is None:
            return None
        chemistry = _chemistry(metabolite)
        key = (stem, compartment, chemistry)
        if key not in shared_pools:
            agreeing = not any(
                other_stem == stem
                and other_compartment == compartment
                and other_chemistry != chemistry
                for other_stem, other_compartment, other_chemistry in shared_pools
            )
            shared_pools[key] = registry.generate(
                object_type="metabolite",
                source_id=stem if agreeing else str(metabolite.id),
                compartment=compartment,
                prefix="THG",
            )
        return shared_pools[key]

    signatures: dict[tuple[object, ...], str] = {}
    existing_allowed: dict[tuple[tuple[str, float], ...], set[str]] = {}
    existing_by_stoich: dict[tuple[tuple[str, float], ...], list[str]] = {}
    for existing in ordered_reactions:
        existing_stoich = {
            str(item.id): float(coefficient)
            for item, coefficient in existing.metabolites.items()
        }
        signatures.setdefault(
            _signature(existing_stoich, existing.bounds),
            str(existing.id),
        )
        keyed = _stoich_key(existing_stoich)
        if keyed is not None:
            skey, first = keyed
            existing_allowed.setdefault(skey, set()).update(
                _allowed_directions(
                    float(existing.lower_bound), float(existing.upper_bound), first
                )
            )
            existing_by_stoich.setdefault(skey, []).append(str(existing.id))

    for reaction in ordered_reactions:
        policy = reaction_policy(reaction)
        eligible = bool(policy["eligible"])
        reaction_class = str(policy["reaction_class"])
        rules = location_rules.get(str(reaction.id), {})
        if types:
            rules = collapsed(reaction, rules)
        if not rules:
            plans.append(
                {
                    "proposal_id": proposal_id(
                        operation="retain",
                        object_type="reaction",
                        object_id=str(reaction.id),
                        before={},
                        after={"policy": policy},
                    ),
                    "reaction_id": str(reaction.id),
                    "action": "retain",
                    "reaction_class": reaction_class,
                    "policy": policy,
                    "reason": policy["reason"],
                }
            )
            continue
        for location, gpr in sorted(rules.items()):
            surface, volume = split(location)
            target = names.get(normalize_location(volume))
            if target is None:
                plans.append(
                    {
                        "proposal_id": proposal_id(
                            operation="expand",
                            object_type="reaction",
                            object_id=str(reaction.id) + ":" + location,
                            before={},
                            after={"location": location},
                        ),
                        "reaction_id": str(reaction.id),
                        "action": "reject",
                        "reason": "location-not-in-registry",
                        "location": location,
                    }
                )
                continue
            if eligible and not parent_balanced(reaction):
                # A copy inherits the parent's imbalance, and the release gate
                # rejects unbalanced additions, so do not propose it.
                plans.append(
                    {
                        "proposal_id": proposal_id(
                            operation="expand",
                            object_type="reaction",
                            object_id=str(reaction.id) + ":" + location,
                            before={},
                            after={"location": location},
                        ),
                        "reaction_id": str(reaction.id),
                        "action": "retain",
                        "reaction_class": reaction_class,
                        "location": location,
                        "reason": "unbalanced-parent",
                    }
                )
                continue
            if not eligible or (
                surface is None
                and target
                in {
                    str(getattr(item, "compartment", ""))
                    for item in reaction.metabolites
                }
            ):
                plans.append(
                    {
                        "proposal_id": proposal_id(
                            operation="expand",
                            object_type="reaction",
                            object_id=str(reaction.id) + ":" + location,
                            before={},
                            after={"location": location},
                        ),
                        "reaction_id": str(reaction.id),
                        "action": "retain",
                        "reaction_class": reaction_class,
                        "location": location,
                        "reason": "excluded-by-reaction-policy",
                    }
                )
                continue
            residents = residents_of(reaction, surface) if surface else set()
            placed_in = {
                str(item.id): str(surface) if str(item.id) in residents else target
                for item in reaction.metabolites
            }
            placement = f"{surface}/{target}" if surface else target
            new_id = registry.generate(
                object_type="reaction",
                source_id=str(reaction.id),
                compartment=f"{surface}{target}" if surface else target,
                prefix="THG",
            )

            def own_pool(metabolite: Any, placed: Mapping[str, str] = placed_in) -> str:
                """A pool of this copy's own, or the parent's where it stays put."""
                compartment = placed[str(metabolite.id)]
                if compartment == str(metabolite.compartment):
                    return str(metabolite.id)
                return registry.generate(
                    object_type="metabolite",
                    source_id=str(metabolite.id),
                    compartment=compartment,
                    prefix="THG",
                )

            # Participants a surface copy leaves where the parent has them.
            staying = {
                identifier: identifier
                for identifier, compartment in placed_in.items()
                if surface and compartment == str(native_index[identifier].compartment)
            }
            reused: dict[str, str] = dict(staying)
            if reuse_pools:
                reused = {
                    str(metabolite.id): native
                    for metabolite in reaction.metabolites
                    if (
                        native := str(metabolite.id)
                        if placed_in[str(metabolite.id)] == str(metabolite.compartment)
                        else native_pool(
                            metabolite, placed_in[str(metabolite.id)], native_index
                        )
                    )
                }
                if len(set(reused.values())) != len(reused):
                    # Two participants cannot share one species in a copy.
                    reused = dict(staying)
            metabolite_ids = {
                str(metabolite.id): reused.get(str(metabolite.id))
                or (
                    shared_pool(metabolite, placed_in[str(metabolite.id)])
                    if reuse_pools
                    else None
                )
                or own_pool(metabolite)
                for metabolite in reaction.metabolites
            }
            if len(set(metabolite_ids.values())) != len(metabolite_ids):
                # Two participants cannot share one species in a copy.
                reused = dict(staying)
                metabolite_ids = {
                    str(metabolite.id): own_pool(metabolite)
                    for metabolite in reaction.metabolites
                }
            equivalent = [
                identifier
                for identifier in equivalent_index.get(
                    chemistry_key(reaction, placement), ()
                )
                if identifier != str(reaction.id)
            ]
            bounds = [float(reaction.lower_bound), float(reaction.upper_bound)]
            mapped_stoich = {
                metabolite_ids[str(item.id)]: float(coefficient)
                for item, coefficient in reaction.metabolites.items()
            }
            mapped = _signature(mapped_stoich, bounds)
            if mapped in signatures:
                # Reuse can make the copy identical to an existing reaction or
                # to an earlier copy; it must not be added twice.
                equivalent = sorted({*equivalent, signatures[mapped]})
            # Same chemistry, place and bounds; the ones added below only share
            # chemistry with a reaction whose direction is restricted.
            same = list(equivalent)
            if mapped not in signatures:
                keyed = _stoich_key(mapped_stoich)
                if keyed is not None and keyed[0] in existing_by_stoich:
                    skey, first = keyed
                    opened = _allowed_directions(bounds[0], bounds[1], first)
                    if opened - existing_allowed[skey]:
                        # Do not add a copy that reopens a direction forbidden
                        # by an existing closed or one-way reaction.
                        equivalent = sorted(
                            {
                                *equivalent,
                                *(
                                    eid
                                    for eid in existing_by_stoich[skey]
                                    if eid != str(reaction.id)
                                ),
                            }
                        )
                ckeyed = chemistry_stoich_key(reaction, placement)
                if ckeyed is not None and ckeyed[0] in chem_by_stoich:
                    ckey, cfirst = ckeyed
                    opened = _allowed_directions(bounds[0], bounds[1], cfirst)
                    if opened - chem_allowed[ckey]:
                        equivalent = sorted(
                            {
                                *equivalent,
                                *(
                                    eid
                                    for eid in chem_by_stoich[ckey]
                                    if eid != str(reaction.id)
                                ),
                            }
                        )
            if not equivalent and mapped not in signatures:
                signatures[mapped] = str(new_id)
            subunits = (
                dict(subunit_stoichiometry.get(str(reaction.id), {}))
                if isinstance(subunit_stoichiometry, Mapping)
                and isinstance(subunit_stoichiometry.get(str(reaction.id), {}), Mapping)
                else {}
            )
            plans.append(
                {
                    "proposal_id": proposal_id(
                        operation="expand",
                        object_type="reaction",
                        object_id=str(reaction.id) + ":" + location,
                        before={},
                        after={"reaction_id": new_id, "gpr": gpr},
                    ),
                    "action": "retain" if equivalent else "create",
                    "reaction_id": str(reaction.id),
                    "new_reaction_id": new_id,
                    "location": location,
                    "target_compartment": target,
                    **(
                        {
                            "surface_compartment": surface,
                            "metabolite_compartments": placed_in,
                        }
                        if surface
                        else {}
                    ),
                    **(
                        {"merge_gpr_into": sorted(same)}
                        if merge_equivalent_gprs and same
                        else {}
                    ),
                    "gpr": gpr,
                    "s_gpr": subunits,
                    "metabolite_ids": metabolite_ids,
                    "reused_pools": reused,
                    "bounds": bounds,
                    "reaction_class": reaction_class,
                    "source_reaction": str(reaction.id),
                    "evidence_id": f"loc:{reaction.id}:{location}",
                    "equivalent_existing": sorted(equivalent),
                    "reason": "equivalent-existing-reaction"
                    if equivalent
                    else "eligible-expansion",
                }
            )
    return plans


def apply_expansion_plan(
    model: Any,
    plans: list[Mapping[str, object]],
    *,
    mode: str = "apply-all",
    approved: set[str] | None = None,
    decisions: Mapping[str, str] | None = None,
) -> tuple[Any, list[dict[str, object]]]:
    """Apply valid create proposals to a copy and return a change ledger."""
    if mode not in {"apply-all", "report-only", "user-approved-only"}:
        raise ValueError("unsupported β2 application mode: " + mode)
    result = model.copy()
    approved = approved or set()
    decisions = decisions or {}
    plan_ids = {str(item.get("proposal_id")) for item in plans}
    unknown_decisions = sorted(set(decisions) - plan_ids)
    if unknown_decisions:
        raise ValueError(
            "β2 decisions reference unknown proposals: " + ", ".join(unknown_decisions)
        )
    ledger: list[dict[str, object]] = []
    for original_plan in plans:
        plan = dict(original_plan)
        action = str(plan.get("action"))
        pid = str(plan.get("proposal_id"))
        detail = decisions.get(pid, "")
        if isinstance(detail, Mapping):
            decision = str(detail.get("action", ""))
            replacement = detail.get("replacement")
            if decision == "replace" and isinstance(replacement, Mapping):
                plan.update(dict(replacement))
                action = str(plan.get("action", "create"))
        else:
            decision = str(detail)
        apply = (
            action in {"create", "update"}
            and mode != "report-only"
            and decision != "reject"
            and (mode == "apply-all" or pid in approved or decision == "approve")
        )
        if (
            not apply
            and plan.get("merge_gpr_into")
            and mode == "apply-all"
            and decision != "reject"
        ):
            changed = [
                identifier
                for identifier in plan["merge_gpr_into"]  # type: ignore[attr-defined]
                if identifier in result.reactions
                and _extend_gpr(
                    result.reactions.get_by_id(identifier), str(plan["gpr"])
                )
            ]
            ledger.append(
                {
                    "proposal_id": pid,
                    "status": "gpr-extended" if changed else "not-applied",
                    "reason": plan.get("reason", "decision-policy"),
                    "extended_reactions": changed,
                }
            )
            continue
        if not apply:
            ledger.append(
                {
                    "proposal_id": pid,
                    "status": "rejected" if action == "reject" else "not-applied",
                    "reason": plan.get("reason", "decision-policy"),
                }
            )
            continue
        if str(plan["new_reaction_id"]) in result.reactions:
            ledger.append(
                {
                    "proposal_id": pid,
                    "status": "already-applied",
                    "object_id": plan["new_reaction_id"],
                }
            )
            continue
        metabolites: dict[Any, float] = {}
        for source, new_id in dict(plan["metabolite_ids"]).items():
            original = result.metabolites.get_by_id(source)
            if new_id in result.metabolites:
                target = result.metabolites.get_by_id(new_id)
            else:
                target = Metabolite(
                    new_id,
                    name=original.name,
                    formula=original.formula,
                    charge=original.charge,
                    compartment=str(
                        dict(plan.get("metabolite_compartments", {})).get(
                            source, plan["target_compartment"]
                        )
                    ),
                )
                target.annotation = dict(original.annotation or {})
                target.annotation["thg_source_metabolite"] = source
                result.add_metabolites([target])
            metabolites[target] = float(
                result.reactions.get_by_id(str(plan["reaction_id"])).metabolites[
                    original
                ]
            )
        source_reaction = result.reactions.get_by_id(str(plan["reaction_id"]))
        reaction = Reaction(
            str(plan["new_reaction_id"]), name=str(source_reaction.name)
        )
        reaction.add_metabolites(metabolites)
        reaction.lower_bound, reaction.upper_bound = plan["bounds"]
        reaction.gene_reaction_rule = str(plan["gpr"])
        reaction.annotation = dict(source_reaction.annotation or {})
        reaction.annotation.update(
            {
                "thg_source_reaction": str(plan["reaction_id"]),
                "thg_location": str(plan["location"]),
                "thg_proposal_id": pid,
                "thg_evidence_id": str(plan.get("evidence_id", "")),
                "thg_s_gpr": dict(plan.get("s_gpr", {})),
            }
        )
        result.add_reactions([reaction])
        for group in getattr(source_reaction, "groups", ()):
            group.add_members([reaction])
        ledger.append(
            {
                "proposal_id": pid,
                "status": "applied",
                "object_id": reaction.id,
                "source_reaction": plan["reaction_id"],
            }
        )
    return result, ledger


def _feasibility(model: Any, *, run_solver_checks: bool) -> dict[str, object]:
    if not run_solver_checks:
        return {"status": "not-requested"}
    try:
        solution = model.optimize()
    except Exception as error:  # solver is an optional environment dependency
        return {"status": "unavailable", "error": f"{type(error).__name__}: {error}"}
    return {
        "status": str(solution.status),
        "objective": float(solution.objective_value)
        if solution.objective_value is not None
        else None,
    }


def energy_gate_expansion(
    model: Any, ledger: list[dict[str, Any]], *, compartments: Any = None
) -> dict[str, Any]:
    """Remove copies that create an energy-generating cycle, in place.

    Copies share metabolite pools with the network, so a copy can close a
    cycle that charges ATP, NADH or another MEMOTE energy couple from nothing.
    The assay compares the expanded model with the same model without its
    copies and removes every copy that takes part in a new or larger witness,
    repeating until none does. Rejected copies keep their ledger entry with
    status ``rejected-energy-cycle``. ``compartments`` is passed to the
    energy assay: ``None`` is the cytosol only, ``"all"`` every compartment.
    """
    from thg_protocol.gapfill.gate import apply_energy_cycle_gate

    applied = {
        str(item["object_id"]): item
        for item in ledger
        if item.get("status") == "applied" and item.get("object_id")
    }
    report = apply_energy_cycle_gate(model, sorted(applied), compartments=compartments)
    for identifier, energies in report["rejected"].items():
        applied[identifier].update(
            status="rejected-energy-cycle", energy_metabolites=list(energies)
        )
    orphans = [
        item
        for item in model.metabolites
        if not item.reactions and (item.annotation or {}).get("thg_source_metabolite")
    ]
    if orphans:
        model.remove_metabolites(orphans)
    report["removed_orphan_metabolites"] = sorted(str(item.id) for item in orphans)
    return report


def validate_beta2(
    model: Any,
    plans: list[Mapping[str, object]],
    ledger: list[Mapping[str, object]],
    *,
    baseline: Any | None = None,
    run_solver_checks: bool = False,
) -> dict[str, object]:
    from thg_protocol.analysis.consistency import charge_balance, reaction_balance

    added = {
        str(item.get("object_id"))
        for item in ledger
        if item.get("status") == "applied" and item.get("object_id")
    }
    planned = {
        str(item.get("new_reaction_id"))
        for item in plans
        if item.get("action") in {"create", "update"}
    }
    missing = sorted(added - planned)
    invalid_gprs: list[str] = []
    missing_source: list[str] = []
    missing_evidence: list[str] = []
    missing_proposal: list[str] = []
    missing_metabolite_source: list[str] = []
    wrong_compartment: list[str] = []
    plan_by_new = {str(item.get("new_reaction_id")): item for item in plans}
    balance_status: dict[str, str] = {}
    charge_status: dict[str, str] = {}
    for reaction_id in sorted(added):
        reaction = (
            model.reactions.get_by_id(reaction_id)
            if reaction_id in model.reactions
            else None
        )
        if reaction is None or not str(
            getattr(reaction, "annotation", {}).get("thg_source_reaction", "")
        ):
            missing_source.append(reaction_id)
            continue
        if not str(reaction.annotation.get("thg_evidence_id", "")):
            missing_evidence.append(reaction_id)
        if not str(reaction.annotation.get("thg_proposal_id", "")):
            missing_proposal.append(reaction_id)
        for metabolite in reaction.metabolites:
            reused = set(
                dict(plan_by_new.get(reaction_id, {}).get("reused_pools", {})).values()
            )
            if str(metabolite.id) not in reused and not str(
                getattr(metabolite, "annotation", {}).get("thg_source_metabolite", "")
            ):
                missing_metabolite_source.append(str(metabolite.id))
            plan = plan_by_new.get(reaction_id, {})
            placed = dict(plan.get("metabolite_compartments", {}))
            ids = dict(plan.get("metabolite_ids", {}))
            expected = next(
                (
                    str(placed[source])
                    for source, new_id in ids.items()
                    if new_id == str(metabolite.id) and source in placed
                ),
                str(plan.get("target_compartment", "")),
            )
            if expected and str(getattr(metabolite, "compartment", "")) != expected:
                wrong_compartment.append(reaction_id)
        try:
            ast.parse(str(reaction.gene_reaction_rule), mode="eval")
        except SyntaxError:
            invalid_gprs.append(reaction_id)
        balance_status[reaction_id] = (
            "balanced" if not reaction_balance(reaction) else "unbalanced"
        )
        charge = charge_balance(reaction)
        charge_status[reaction_id] = (
            "missing-charge"
            if "missing" in charge
            else "balanced"
            if abs(float(charge["charge"])) < 1e-9
            else "unbalanced"
        )
    solver = {
        "beta1": _feasibility(baseline, run_solver_checks=run_solver_checks)
        if baseline is not None
        else {"status": "not-provided"},
        "beta2": _feasibility(model, run_solver_checks=run_solver_checks),
    }
    objective = {
        "beta1": str(getattr(getattr(baseline, "objective", None), "expression", ""))
        if baseline is not None
        else None,
        "beta2": str(getattr(getattr(model, "objective", None), "expression", "")),
    }
    equivalent = {
        str(item.get("reaction_id")): list(item.get("equivalent_existing", []))
        for item in plans
        if item.get("equivalent_existing")
    }
    return {
        "schema_version": 1,
        "valid": not (
            missing
            or missing_source
            or missing_evidence
            or missing_proposal
            or missing_metabolite_source
            or invalid_gprs
            or wrong_compartment
        ),
        "added_reactions": sorted(added),
        "missing_provenance": sorted(set(missing + missing_source)),
        "missing_evidence": sorted(set(missing_evidence)),
        "missing_proposals": sorted(set(missing_proposal)),
        "missing_metabolite_provenance": sorted(set(missing_metabolite_source)),
        "wrong_compartment_reactions": sorted(set(wrong_compartment)),
        "invalid_gprs": invalid_gprs,
        "mass_balance": balance_status,
        "charge_status": charge_status,
        "equivalent_existing_chemistry": equivalent,
        "transport_policy": {
            str(item.get("reaction_id")): str(item.get("reason", ""))
            for item in plans
            if item.get("reaction_class") == "transport"
        },
        "excluded_expansions": sum(
            item.get("action") not in {"create", "update"} for item in plans
        ),
        "plan_count": len(plans),
        "feasibility": solver,
        "objective": objective,
        "blocked_reactions": {
            "status": "not-requested" if not run_solver_checks else "not-evaluated"
        },
        "cycle_risk": {
            "status": "not-requested" if not run_solver_checks else "not-evaluated"
        },
    }


RELEASE_CANDIDATE_FILES = (
    "thg-beta2-candidate.json",
    "thg-beta2-candidate.xml",
    "beta2-expansion-plan.jsonl",
    "beta2-proposals.jsonl",
    "beta2-id-registry.json",
    "beta2-change-ledger.jsonl",
    "beta2-location-evidence.jsonl",
    "beta2-unresolved.tsv",
    "beta2-validation.json",
    "beta1-to-beta2-diff.json",
    "beta2-summary.md",
    "beta2-provenance.json",
)


def beta2_release_gate(
    bundle_dir: str | Path, *, require_beta1_release: bool = True
) -> dict[str, object]:
    """Check the β2 artifact gate without assigning the public β2 label."""
    root = Path(bundle_dir)
    reasons: list[str] = []
    missing = [name for name in RELEASE_CANDIDATE_FILES if not (root / name).is_file()]
    if missing:
        reasons.append("missing artifacts: " + ", ".join(missing))
    validation: Mapping[str, object] = {}
    try:
        loaded = json.loads(
            (root / "beta2-validation.json").read_text(encoding="utf-8")
        )
        if isinstance(loaded, Mapping):
            validation = loaded
    except (OSError, json.JSONDecodeError):
        reasons.append("beta2 validation is unreadable")
    if validation.get("valid") is not True:
        reasons.append("required β2 validation did not pass")
    if any(
        value != "balanced" for value in validation.get("mass_balance", {}).values()
    ):
        reasons.append("added reactions include mass- or charge-unbalanced chemistry")
    if any(
        value != "balanced" for value in validation.get("charge_status", {}).values()
    ):
        reasons.append("added reactions include charge-unbalanced chemistry")
    feasibility = validation.get("feasibility", {})
    if isinstance(feasibility, Mapping):
        for branch in ("beta1", "beta2"):
            status = (
                feasibility.get(branch, {}).get("status")
                if isinstance(feasibility.get(branch), Mapping)
                else None
            )
            if status not in {"optimal", "feasible", "not-requested"}:
                reasons.append(f"{branch} feasibility did not report a usable result")
    try:
        provenance = json.loads(
            (root / "beta2-provenance.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        provenance = {}
        reasons.append("β2 provenance is unreadable")
    if provenance.get("external_beta1_equivalent"):
        reasons.append("external β1-equivalent input is not a sanctioned release input")
    upstream = provenance.get("upstream")
    if not isinstance(upstream, Mapping):
        reasons.append("verified β1 upstream reference is missing")
    else:
        try:
            from thg_protocol.curation.beta1 import beta1_release_gate
            from thg_protocol.runtime.artifacts import resolve_artifact

            resolved = resolve_artifact(upstream)
            if isinstance(provenance.get("input_sha256"), str) and sha256_file(
                resolved.path
            ) != provenance.get("input_sha256"):
                reasons.append("β2 input checksum does not match verified β1 artifact")
            upstream_root = Path(str(upstream.get("run_dir")))
            manifest = json.loads(
                (upstream_root / "manifest.json").read_text(encoding="utf-8")
            )
            record = next(
                item
                for item in manifest["steps"][str(upstream.get("stage_id"))]["outputs"]
                if item.get("role") == upstream.get("role")
            )
            if require_beta1_release:
                upstream_bundle = upstream_root / str(record["path"])
                upstream_gate = beta1_release_gate(upstream_bundle.parent)
                if upstream_gate.get("ready") is not True:
                    reasons.append("β1 upstream release gate did not pass")
        except Exception as error:
            reasons.append(f"β1 upstream gate unavailable: {type(error).__name__}")
    return {
        "passed": not reasons,
        "reasons": reasons,
        "missing": missing,
        "validation": dict(validation),
    }


def release_beta2(bundle_dir: str | Path) -> dict[str, object]:
    """Promote candidate filenames only after the β2 release gate passes."""
    root = Path(bundle_dir)
    gate = beta2_release_gate(root)
    if not gate["passed"]:
        raise ValueError("β2 release gate failed: " + "; ".join(gate["reasons"]))
    shutil.copy2(root / "thg-beta2-candidate.json", root / "thg-beta2.json")
    shutil.copy2(root / "thg-beta2-candidate.xml", root / "thg-beta2.xml")
    return {
        **gate,
        "json": str(root / "thg-beta2.json"),
        "sbml": str(root / "thg-beta2.xml"),
        "label": "THGβ2",
    }


__all__ = [
    "LocationResolution",
    "normalize_location",
    "normalize_compartment_registry",
    "resolve_compartment",
    "resolve_compartment_evidence",
    "resolve_gpr_locations",
    "reaction_policy",
    "generate_expansion_plan",
    "apply_expansion_plan",
    "energy_gate_expansion",
    "native_pool",
    "validate_beta2",
    "beta2_release_gate",
    "release_beta2",
]
