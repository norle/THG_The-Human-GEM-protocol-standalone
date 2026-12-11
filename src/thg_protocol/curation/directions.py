"""Curate reaction directions from chemistry rules and UniProt evidence.

Two independent sources propose making a reversible reaction irreversible:

* **Chemistry rules.** ``oxygenation``: a reaction that consumes O2 on one
  side only (an oxygenase or oxidase) runs in the O2-consuming direction.
  ``phosphate-hydrolysis``: a reaction that consumes water on one side only and
  releases orthophosphate or diphosphate runs in the hydrolysis direction.
  Reactions coupled to an H+ or Na+ gradient (the ion on both sides, in
  different compartments) are left alone: their direction follows the gradient.
* **UniProt physiological direction.** The reaction's Rhea reactions are
  annotated, for every protein of its gene rule that catalyses them, with one
  and the same physiological direction. The model reaction is oriented against
  the Rhea equation through ChEBI identifiers.

A reaction whose physiological direction is the reverse of how it is written
is reoriented (stoichiometry negated, bounds ``(0, -lower)``), so the model
keeps no reverse-only reactions. An optional ``check`` callable gates the
changes: a change that makes a previously passing check fail is reverted.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

RULES = ("oxygenation", "phosphate-hydrolysis")

_O2 = {"MNXM4", "CHEBI:15379"}
_WATER = {"MNXM2", "CHEBI:15377"}
_PHOSPHATE = {"MNXM9", "CHEBI:43474", "MNXM11", "CHEBI:33019"}
_GRADIENT_IONS = ({"MNXM1", "CHEBI:15378"}, {"MNXM27", "CHEBI:29101"})
_CURRENCY = {"CHEBI:15378", "CHEBI:15377"}

Check = Callable[..., set]


def _listed(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value]  # type: ignore[union-attr]


def _chebi(value: str) -> str:
    value = value.strip()
    return value if value.upper().startswith("CHEBI:") else f"CHEBI:{value}"


def chemical_ids(metabolite: Any) -> set[str]:
    """MetaNetX and ChEBI identifiers of a metabolite."""
    annotation = metabolite.annotation or {}
    ids = set(_listed(annotation.get("metanetx.chemical")))
    ids |= {_chebi(item) for item in _listed(annotation.get("chebi"))}
    return ids


def _sides(reaction: Any) -> tuple[list[Any], list[Any]]:
    left = [item for item, value in reaction.metabolites.items() if value < 0]
    right = [item for item, value in reaction.metabolites.items() if value > 0]
    return left, right


def _has(side: Iterable[Any], ids: set[str]) -> bool:
    return any(chemical_ids(item) & ids for item in side)


def _gradient_coupled(reaction: Any) -> bool:
    for ion in _GRADIENT_IONS:
        compartments = {
            item.compartment
            for item in reaction.metabolites
            if chemical_ids(item) & ion
        }
        if len(compartments) > 1:
            return True
    return False


def rule_orientation(reaction: Any, rule: str) -> int | None:
    """+1 if ``rule`` orients ``reaction`` forward as written, -1 reverse, else None."""
    left, right = _sides(reaction)
    if _gradient_coupled(reaction):
        return None
    if rule == "oxygenation":
        on_left, on_right = _has(left, _O2), _has(right, _O2)
        if on_left != on_right:
            return 1 if on_left else -1
        return None
    if rule == "phosphate-hydrolysis":
        for sign, water_side, other in ((1, left, right), (-1, right, left)):
            if not _has(water_side, _WATER) or _has(other, _WATER):
                continue
            released = {
                identifier
                for item in other
                for identifier in chemical_ids(item) & _PHOSPHATE
            }
            consumed = {
                identifier
                for item in water_side
                for identifier in chemical_ids(item) & _PHOSPHATE
            }
            if released - consumed:
                return sign
        return None
    raise ValueError(f"unknown direction rule: {rule}")


_rule_orientation = rule_orientation


def _master(identifier: str) -> str:
    number = int(str(identifier).split(":")[-1])
    return f"RHEA:{number - number % 4}"


def _proteins(model: Any, reaction: Any) -> set[str]:
    accessions: set[str] = set()
    for gene in reaction.genes:
        accessions |= set(_listed((gene.annotation or {}).get("uniprot")))
    return accessions


def _rhea_orientation(reaction: Any, record: Mapping[str, Any]) -> int:
    """+1 when the model reaction is written as the Rhea equation, -1 reversed."""
    rhea_left = set(record["left"]) - _CURRENCY
    rhea_right = set(record["right"]) - _CURRENCY
    left, right = _sides(reaction)
    substrates = {i for item in left for i in chemical_ids(item)} - _CURRENCY
    products = {i for item in right for i in chemical_ids(item)} - _CURRENCY
    score = (
        len(substrates & rhea_left)
        + len(products & rhea_right)
        - len(substrates & rhea_right)
        - len(products & rhea_left)
    )
    return (score > 0) - (score < 0)


def _uniprot_proposal(
    model: Any, reaction: Any, evidence: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """The agreed UniProt orientation, or ``(None, reason)``."""
    records = evidence.get("reactions", {})
    masters = sorted(
        {_master(item) for item in _listed(reaction.annotation.get("rhea"))}
        & set(records)
    )
    proteins = _proteins(model, reaction)
    orientations: dict[str, int] = {}
    support: dict[str, dict[str, Any]] = {}
    unresolved = False
    for master in masters:
        record = records[master]
        annotated = {
            accession: value
            for accession, value in record["proteins"].items()
            if accession in proteins
        }
        # Every gene-rule protein annotated with this activity must give the
        # same single direction; one without a direction blocks agreement.
        directions = {d for value in annotated.values() for d in value["directions"]}
        if len(directions) != 1 or any(
            len(set(value["directions"])) != 1 for value in annotated.values()
        ):
            continue
        rhea = _rhea_orientation(reaction, record)
        if not rhea:
            unresolved = True
            continue
        physiological = 1 if directions == {"left-to-right"} else -1
        orientations[master] = rhea * physiological
        support[master] = {key: annotated[key] for key in sorted(annotated)}
    if not orientations:
        return None, "orientation-unresolved" if unresolved else None
    if len(set(orientations.values())) > 1:
        return None, "sources-disagree"
    return {
        "orientation": next(iter(orientations.values())),
        "evidence": support,
    }, None


def proposals(
    model: Any,
    *,
    rules: Sequence[str] = (),
    evidence: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """One row per reversible reaction that a source proposes to restrict.

    Rows carry ``orientation`` (+1 forward as written, -1 reverse) or, when
    sources disagree or Rhea cannot be oriented, ``skipped`` with a reason.
    """
    unknown = sorted(set(rules) - set(RULES))
    if unknown:
        raise ValueError(f"unknown direction rule(s): {', '.join(unknown)}")
    rows = []
    for reaction in sorted(model.reactions, key=lambda item: item.id):
        # Boundary reactions (exchanges, sinks, demands) set the medium, not
        # a chemical direction: an O2 exchange has O2 on one side only.
        if reaction.boundary or not reaction.lower_bound < 0 < reaction.upper_bound:
            continue
        votes: dict[str, int] = {}
        row: dict[str, Any] = {"reaction": reaction.id, "evidence": {}}
        for rule in rules:
            orientation = _rule_orientation(reaction, rule)
            if orientation:
                votes[f"rule:{rule}"] = orientation
                row["evidence"][f"rule:{rule}"] = True
        reason = None
        if evidence is not None:
            found, reason = _uniprot_proposal(model, reaction, evidence)
            if found is not None:
                votes["uniprot"] = found["orientation"]
                row["evidence"]["uniprot"] = found["evidence"]
        if not votes:
            if reason:
                rows.append({"reaction": reaction.id, "skipped": reason})
            continue
        if len(set(votes.values())) > 1:
            rows.append({"reaction": reaction.id, "skipped": "sources-disagree"})
            continue
        row.update(orientation=next(iter(votes.values())), sources=sorted(votes))
        rows.append(row)
    return rows


class _Change:
    def __init__(self, reaction: Any, orientation: int) -> None:
        self.reaction, self.orientation = reaction, orientation
        self.bounds = reaction.bounds
        self.applied = False

    def apply(self) -> None:
        if self.applied:
            return
        lower, upper = self.bounds
        if self.orientation < 0:
            self.reaction.add_metabolites(
                {item: -2 * value for item, value in self.reaction.metabolites.items()}
            )
            self.reaction.bounds = (0, -lower)
        else:
            self.reaction.bounds = (0, upper)
        self.applied = True

    def revert(self) -> None:
        if not self.applied:
            return
        if self.orientation < 0:
            self.reaction.add_metabolites(
                {item: -2 * value for item, value in self.reaction.metabolites.items()}
            )
        self.reaction.bounds = self.bounds
        self.applied = False


def _culprit(model: Any, changes: list[_Change], task: str, check: Check) -> int:
    """Index of the first change whose prefix makes ``task`` fail."""
    low, high = 0, len(changes)
    while high - low > 1:
        middle = (low + high) // 2
        for index, change in enumerate(changes):
            change.apply() if index < middle else change.revert()
        if task in check(model, only={task}):
            high = middle
        else:
            low = middle
    for change in changes:
        change.apply()
    return high - 1


def curate_directions(
    model: Any,
    *,
    rules: Sequence[str] = (),
    evidence: Mapping[str, Any] | None = None,
    check: Check | None = None,
) -> dict[str, Any]:
    """Apply the proposed directions to ``model`` in place and report them."""
    rows = proposals(model, rules=rules, evidence=evidence)
    candidates = [row for row in rows if "orientation" in row]
    report: dict[str, Any] = {
        "rules": list(rules),
        "uniprot": evidence is not None,
        "applied": [],
        "skipped": [
            {"reaction": row["reaction"], "reason": row["skipped"]}
            for row in rows
            if "skipped" in row
        ],
        "reverted": [],
        "checks": None,
    }
    changes = [
        _Change(model.reactions.get_by_id(row["reaction"]), row["orientation"])
        for row in candidates
    ]
    baseline: set = set() if check is None else set(check(model))
    for change in changes:
        change.apply()
    if check is not None:
        failing = set(check(model)) - baseline
        while failing:
            task = sorted(failing)[0]
            index = _culprit(model, changes, task, check)
            change = changes.pop(index)
            change.revert()
            report["reverted"].append(
                {"reaction": change.reaction.id, "breaks": [task]}
            )
            failing = set(check(model)) - baseline
        report["checks"] = {
            "baseline_failures": sorted(baseline),
            "final_failures": sorted(set(check(model))),
        }
    kept = {change.reaction.id for change in changes}
    for row in candidates:
        if row["reaction"] in kept:
            report["applied"].append(
                {
                    "reaction": row["reaction"],
                    "sources": row["sources"],
                    "reoriented": row["orientation"] < 0,
                    "bounds": list(model.reactions.get_by_id(row["reaction"]).bounds),
                    "evidence": row["evidence"],
                }
            )
    report["counts"] = {
        "applied": len(report["applied"]),
        "reverted": len(report["reverted"]),
        "skipped": len(report["skipped"]),
        **{
            source: sum(source in row["sources"] for row in report["applied"])
            for source in [*(f"rule:{rule}" for rule in rules), "uniprot"]
        },
    }
    return report


def _rhea_equations(path: Path) -> dict[str, dict[str, list[str]]]:
    equations: dict[str, dict[str, list[str]]] = {}
    entry = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("ENTRY"):
                entry = line.split()[1]
            elif line.startswith("EQUATION") and entry is not None:
                text = line[len("EQUATION") :].strip()
                if " = " not in text:
                    continue
                sides = [
                    list(dict.fromkeys(re.findall(r"CHEBI:\d+", part)))
                    for part in text.split(" = ")
                ]
                if len(sides) == 2:
                    equations[entry] = {"left": sides[0], "right": sides[1]}
    return equations


def freeze_direction_evidence(uniprot: Path, rhea_reactions: Path) -> dict[str, Any]:
    """Join UniProt physiological directions to Rhea master equations."""
    payload = Path(uniprot).read_bytes()
    entries = json.loads(
        gzip.decompress(payload) if payload[:2] == b"\x1f\x8b" else payload
    )
    equations = _rhea_equations(Path(rhea_reactions))
    proteins: dict[str, dict[str, dict[str, set[str]]]] = {}
    for entry in entries["results"]:
        accession = entry["primaryAccession"]
        for comment in entry.get("comments", []):
            if comment.get("commentType") != "CATALYTIC ACTIVITY":
                continue
            references = comment.get("reaction", {}).get("reactionCrossReferences", [])
            masters = {
                _master(item["id"])
                for item in references
                if item.get("database") == "Rhea" and item["id"].startswith("RHEA:")
            }
            physiological = comment.get("physiologicalReactions", [])
            for master in masters & equations.keys():
                value = proteins.setdefault(master, {}).setdefault(
                    accession, {"directions": set(), "evidence": set()}
                )
                for item in physiological:
                    value["directions"].add(item["directionType"])
                    value["evidence"] |= {
                        evidence["evidenceCode"]
                        for evidence in item.get("evidences", [])
                    }
    return {
        "schema_version": 1,
        "uniprot_sha256": hashlib.sha256(payload).hexdigest(),
        "rhea_sha256": hashlib.sha256(Path(rhea_reactions).read_bytes()).hexdigest(),
        "reactions": {
            master: {
                **equations[master],
                "proteins": {
                    accession: {
                        key: sorted(value[key]) for key in ("directions", "evidence")
                    }
                    for accession, value in sorted(proteins[master].items())
                },
            }
            for master in sorted(proteins)
        },
    }


__all__ = [
    "RULES",
    "chemical_ids",
    "curate_directions",
    "freeze_direction_evidence",
    "proposals",
    "rule_orientation",
]
