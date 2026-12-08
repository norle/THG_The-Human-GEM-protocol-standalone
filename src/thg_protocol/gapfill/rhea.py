"""Apply a frozen, human membrane-specific transport evidence catalogue."""

import json
import math
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from cobra import Reaction

#: Annotation on metabolites created for Rhea transports (list of Rhea IDs).
RHEA_POOL = "thg_rhea_pool"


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


def _listed(value):
    return [value] if isinstance(value, str) else list(value or [])


def _pools(model, aliases, chemicals=None):
    """(ChEBI at pH 7.3, compartment) -> model metabolite IDs.

    With ``chemicals`` (schema 3), a metabolite is also indexed under every
    catalogue ChEBI ID whose MetaNetX chemical equals one of the metabolite's
    ``metanetx.chemical`` IDs. Matches are unions, so a ChEBI hit and a
    MetaNetX hit on two different pools make the term ambiguous.
    """
    by_mnx = defaultdict(set)
    for chebi, info in (chemicals or {}).items():
        if info.get("mnx"):
            by_mnx[info["mnx"]].add(chebi)
    pools = defaultdict(set)
    for met in model.metabolites:
        for chemical in _listed(met.annotation.get("chebi")):
            chemical = str(chemical)
            if not chemical.upper().startswith("CHEBI:"):
                chemical = f"CHEBI:{chemical}"
            pools[aliases.get(chemical, chemical), met.compartment].add(met.id)
        for mnx in _listed(met.annotation.get("metanetx.chemical")):
            for chebi in by_mnx.get(str(mnx), ()):
                pools[chebi, met.compartment].add(met.id)
    return pools


def _grouped(records):
    """One entry per Rhea reaction and membrane; proteins are merged."""
    groups = {}
    for record in records:
        sides = sorted({term[1] for term in record["terms"]} - {"c"}) or ["c"]
        key = (record["rhea"], sides[0])
        terms = [tuple(term) for term in record["terms"]]
        group = groups.get(key)
        if group is None:
            groups[key] = {
                "rhea": record["rhea"],
                "outside": sides[0],
                "terms": terms,
                "direction": record["direction"],
                "records": [record],
            }
            continue
        group["records"].append(record)
        if record["direction"] != group["direction"]:
            # Proteins disagree on the one-way direction, or one is reversible.
            group["direction"] = "both"
    return list(groups.values())


def place_rhea_transports(model, catalogue, *, energy_compartments="all"):
    """Add catalogue transports to ``model`` in place, before PTR gapfill.

    Each Rhea reaction and membrane becomes one reaction
    ``THG_RHEA_<number>_<out><in>`` with an OR rule over every protein's genes.
    A record is placed only when every term maps to exactly one model pool,
    the equation balances on the model's microspecies and no reaction already
    covers it. Additions that create an energy-generating cycle in the assayed
    compartments are removed again (``energy_compartments``; ``None`` skips
    the gate).
    """
    schema = catalogue.get("schema_version")
    if schema not in (2, 3) or catalogue.get("taxon") != 9606:
        raise ValueError("expected human Rhea transport catalogue version 2 or 3")
    v3 = schema == 3
    pools = _pools(
        model,
        catalogue.get("aliases", {}),
        catalogue.get("chemicals", {}) if v3 else None,
    )
    genes_before = {gene.id for gene in model.genes}
    report = {
        "added": [],
        "rejected_energy": {},
        "present": [],
        "ambiguous": [],
        "missing_pool": [],
        "unbalanced": [],
        "undefined_stoichiometry": [],
        "new_genes": [],
        "per_record": [],
    }
    for group in _grouped(catalogue["records"]):
        rid = group["rhea"]
        reaction_id = f"THG_RHEA_{rid.split(':')[1]}_{group['outside']}c"
        matches = [
            pools.get((chemical, side), set()) for chemical, side, _ in group["terms"]
        ]
        equation = {}
        if v3 and any(r.get("stoichiometry") == "undefined" for r in group["records"]):
            outcome = "undefined-stoichiometry"
        elif any(not match for match in matches):
            outcome = "missing-pool"
        elif any(len(match) > 1 for match in matches):
            outcome = "ambiguous"
        else:
            for (_, _, coefficient), match in zip(group["terms"], matches, strict=True):
                identifier = next(iter(match))
                equation[identifier] = equation.get(identifier, 0) + coefficient
            reversible = group["direction"] == "both"
            if any(value == 0 for value in equation.values()) or not _balanced(
                model, equation
            ):
                outcome = "unbalanced"
            elif any(
                _covers(reaction, equation, reversible)
                for identifier in equation
                for reaction in model.metabolites.get_by_id(identifier).reactions
            ):
                outcome = "present"
            elif model.reactions.has_id(reaction_id):
                outcome = "present"
            else:
                outcome = "added"
                genes = sorted(
                    {g for r in group["records"] for g in r.get("genes", [])}
                )
                reaction = Reaction(
                    reaction_id,
                    name=group["records"][0]["equation"],
                    subsystem="Transport reactions",
                    lower_bound=-1000 if reversible else 0,
                    upper_bound=1000,
                )
                model.add_reactions([reaction])
                reaction.add_metabolites(equation)
                reaction.gene_reaction_rule = " or ".join(genes)
                reaction.annotation.update(
                    {
                        "rhea": [rid],
                        "uniprot": sorted({r["uniprot"] for r in group["records"]}),
                        "pubmed": sorted(
                            {
                                r["reference"].removeprefix("PMID:")
                                for r in group["records"]
                            }
                        ),
                        "sbo": "SBO:0000185",
                    }
                )
                report["added"].append(reaction_id)
        if outcome != "added":
            key = outcome.replace("-", "_")
            if rid not in report[key]:
                report[key].append(rid)
        for record in group["records"]:
            report["per_record"].append(
                {
                    "rhea": rid,
                    "uniprot": record["uniprot"],
                    "membrane": record["membrane"],
                    "outcome": outcome,
                    "reaction": reaction_id if outcome == "added" else None,
                }
            )
    if energy_compartments is not None and report["added"]:
        from .gate import apply_energy_cycle_gate

        gate = apply_energy_cycle_gate(
            model, list(report["added"]), compartments=energy_compartments
        )
        report["energy_gate"] = gate
        rejected = gate.get("rejected", {})
        report["rejected_energy"] = {
            key: list(value) for key, value in rejected.items()
        }
        report["added"] = [item for item in report["added"] if item not in rejected]
        for row in report["per_record"]:
            if row["reaction"] in rejected:
                row["outcome"] = "rejected-energy"
    unused = [
        gene
        for gene in model.genes
        if gene.id not in genes_before and not gene.reactions
    ]
    if unused:
        cobra_remove_genes(model, unused)
    report["new_genes"] = sorted(
        gene.id for gene in model.genes if gene.id not in genes_before
    )
    report["added"].sort()
    report["counts"] = {
        key: len(report[key])
        for key in (
            "added",
            "rejected_energy",
            "present",
            "ambiguous",
            "missing_pool",
            "unbalanced",
            "undefined_stoichiometry",
            "new_genes",
        )
    }
    report["counts"]["records"] = len(report["per_record"])
    return report


def cobra_remove_genes(model, genes):
    from cobra.manipulation import remove_genes

    remove_genes(model, genes, remove_reactions=False)
