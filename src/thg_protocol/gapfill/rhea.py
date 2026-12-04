"""Apply a frozen, human membrane-specific transport evidence catalogue."""

import json
import math
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path


def merge_transport_evidence(model, candidates, path, mode):
    if mode not in {"ptr-only", "rhea-only", "hybrid"}:
        raise ValueError("transport_mode must be ptr-only, rhea-only or hybrid")
    if mode == "ptr-only":
        return candidates
    if not path:
        raise ValueError("rhea_transport_file is required for hybrid and rhea-only")
    records = json.loads(Path(path).read_text())
    version = records["schema_version"]
    if version not in (1, 2) or records["taxon"] != 9606:
        raise ValueError("expected human Rhea transport catalogue version 1 or 2")

    by_chemical = defaultdict(set)
    for met in model.metabolites:
        ids = met.annotation.get("chebi") or []
        for chemical in [ids] if isinstance(ids, str) else ids:
            canonical = records.get("aliases", {}).get(chemical, chemical)
            by_chemical[canonical, met.compartment].add(met.id)

    merged = {c.reaction_id: c for c in candidates}
    mechanisms = {}
    for record in records["records"]:
        if version == 2:
            # Schema 2 states a direction and allows coupled terms in any order.
            # This path places only records whose first two terms are the cargo.
            record = {**record, "reversible": record["direction"] == "both"}
            terms = record["terms"]
            if (
                len(terms) < 2
                or terms[0][0] != terms[1][0]
                or terms[0][1] == terms[1][1]
                or terms[0][2] >= 0
                or terms[0][2] != -terms[1][2]
                or any(t[1] not in (terms[0][1], terms[1][1]) for t in terms)
            ):
                continue
        rid, protein = record["rhea"], record["uniprot"]
        terms = record["terms"]
        if not (
            re.fullmatch(r"RHEA:\d+", rid)
            and protein
            and record["reference"]
            and type(record["reversible"]) is bool
            and len(terms) >= 2
        ):
            raise ValueError("invalid transport evidence")
        pools = []
        for chemical, compartment, coefficient in terms:
            if not (
                re.fullmatch(r"CHEBI:\d+", chemical)
                and compartment
                and type(coefficient) in (int, float)
                and math.isfinite(coefficient)
                and coefficient != 0
            ):
                raise ValueError(f"invalid participant in {rid}")
            pools.append(by_chemical[chemical, compartment])
        # The first two terms are the transported substrate, in physiological order.
        if (
            terms[0][0] != terms[1][0]
            or terms[0][1] == terms[1][1]
            or terms[0][2] >= 0
            or terms[0][2] != -terms[1][2]
            or len({(t[0], t[1]) for t in terms}) != len(terms)
            or any(t[1] not in (terms[0][1], terms[1][1]) for t in terms)
        ):
            raise ValueError(f"invalid transport sides in {rid}")
        if any(len(pool) != 1 for pool in pools[2:]):
            continue
        for c in candidates:
            for first, second in ((c.met1, c.met2), (c.met2, c.met1)):
                if first not in pools[0] or second not in pools[1]:
                    continue
                direction = 1 if first == c.met1 else -1
                if not record["reversible"] and c.direction == -direction:
                    continue
                ids = [first, second, *(next(iter(pool)) for pool in pools[2:])]
                if len(set(ids)) != len(ids):
                    continue
                equation = dict(zip(ids, (t[2] for t in terms), strict=True))
                if not _balanced(model, equation):
                    continue
                backward = record["reversible"] and not c.direction
                if record["reversible"] and c.direction == -direction:
                    equation = {k: -v for k, v in equation.items()}
                identical = len(terms) == 2 and (c.direction or backward)
                key = c.reaction_id if identical else f"{c.reaction_id}_RHEA_{rid[5:]}"
                # Group proportional equations with the same allowed flux directions.
                pivot = equation[min(equation)]
                signature = (
                    tuple(sorted((mid, n / pivot) for mid, n in equation.items())),
                    0 if backward else (1 if pivot > 0 else -1),
                )
                key = mechanisms.setdefault(signature, key)
                existing = merged.get(key)
                if (
                    existing
                    and existing.equation
                    and not _same_equation(existing, equation, backward)
                ):
                    raise ValueError(f"inconsistent Rhea placements for {key}")
                evidence = dict(existing.evidence or {}) if existing else {}
                for field in ("rhea", "uniprot", "reference"):
                    evidence[field] = sorted(
                        set(evidence.get(field, [])) | {record[field]}
                    )
                # Compare the entire equation and the required direction.
                present = any(
                    _covers(rx, equation, backward)
                    for rx in model.metabolites.get_by_id(first).reactions
                )
                merged[key] = replace(
                    c,
                    reaction_id=key,
                    evidence=evidence,
                    equation=equation,
                    direction=0 if backward else (c.direction or direction),
                    reversible=bool(backward),
                    present=present,
                )
    return sorted(
        (c for c in merged.values() if mode == "hybrid" or c.evidence),
        key=lambda c: c.reaction_id,
    )


def _covers(reaction, equation, reversible):
    coefficients = {m.id: v for m, v in reaction.metabolites.items()}
    if coefficients.keys() != equation.keys():
        return False
    first = next(iter(equation))
    ratio = coefficients[first] / equation[first]
    if not all(math.isclose(coefficients[k], ratio * v) for k, v in equation.items()):
        return False
    forward = reaction.upper_bound > 0 if ratio > 0 else reaction.lower_bound < 0
    return forward and (
        not reversible or reaction.lower_bound < 0 < reaction.upper_bound
    )


def _same_equation(existing, equation, reversible):
    if reversible != existing.reversible or existing.equation.keys() != equation.keys():
        return False
    first = next(iter(equation))
    scale = existing.equation[first] / equation[first]
    return (scale > 0 or reversible) and all(
        math.isclose(existing.equation[k], scale * v) for k, v in equation.items()
    )


def _balanced(model, equation):
    """Check the model microspecies after resolving Rhea's pH 7.3 aliases."""
    balance = defaultdict(float)
    for mid, coefficient in equation.items():
        met = model.metabolites.get_by_id(mid)
        if not met.elements or met.charge is None:
            return False
        for element, count in {**met.elements, "charge": met.charge}.items():
            balance[element] += count * coefficient
    return all(abs(value) < 1e-9 for value in balance.values())
