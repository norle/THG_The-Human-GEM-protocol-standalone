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


def _same_stoichiometry(reaction, equation):
    """True when ``reaction`` is ``equation`` up to scale and sign, any bounds."""
    coefficients = {m.id: v for m, v in reaction.metabolites.items()}
    if coefficients.keys() != equation.keys():
        return False
    first = next(iter(equation))
    ratio = coefficients[first] / equation[first]
    return all(math.isclose(coefficients[k], ratio * v) for k, v in equation.items())


def _annotate_rhea(reaction, rid):
    """Add ``rid`` to the reaction's ``rhea`` annotation; return the value added.

    Every reaction gets the bare number Human-GEM and MEMOTE use (``66172``,
    not ``RHEA:66172``). Returns ``None`` if already listed in either form.
    """
    number = rid.split(":")[1]
    listed = _listed(reaction.annotation.get("rhea"))
    if rid in listed or number in listed:
        return None
    reaction.annotation["rhea"] = [*listed, number]
    return number


def _prefixed(value):
    """``RHEA:<n>`` for a bare or prefixed Rhea annotation value."""
    return f"RHEA:{str(value).removeprefix('RHEA:')}"


def _annotate_new_genes(model, genes, catalogue_genes):
    """Name and annotate genes the stage added, from their catalogue records.

    ``catalogue_genes`` maps a gene ID to the UniProt accessions and gene
    symbols of the records that brought it in.
    """
    for gene_id in genes:
        gene = model.genes.get_by_id(gene_id)
        info = catalogue_genes.get(gene_id, {"uniprot": set(), "symbol": set()})
        accessions = sorted(info["uniprot"])
        symbols = sorted(info["symbol"])
        annotation = {"ensembl": [gene_id]}
        if accessions:
            annotation["uniprot"] = (
                accessions[0] if len(accessions) == 1 else accessions
            )
        if symbols:
            gene.name = symbols[0]
            annotation["hgnc.symbol"] = symbols[0] if len(symbols) == 1 else symbols
        annotation["sbo"] = "SBO:0000243"
        gene.annotation = annotation


def _same_equation(existing, equation, reversible):
    if reversible != existing.reversible or existing.equation.keys() != equation.keys():
        return False
    first = next(iter(equation))
    scale = existing.equation[first] / equation[first]
    return (scale > 0 or reversible) and all(
        math.isclose(existing.equation[k], scale * v) for k, v in equation.items()
    )


def _balanced(model, equation, extra=None):
    """Check the model microspecies after resolving Rhea's pH 7.3 aliases.

    ``extra`` maps IDs of metabolites not yet in the model to their objects.
    """
    balance = defaultdict(float)
    for mid, coefficient in equation.items():
        met = (extra or {}).get(mid) or model.metabolites.get_by_id(mid)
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


def _grouped(records, *, by_membrane=False):
    """One entry per Rhea reaction and membrane; proteins are merged.

    ``by_membrane`` keys on the record's own placement label, which tells the
    two faces of one surface apart.
    """
    groups = {}
    for record in records:
        sides = (
            [record["membrane"]]
            if by_membrane
            else sorted({term[1] for term in record["terms"]} - {"c"}) or ["c"]
        )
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
        if record["direction"] != group["direction"] or sorted(terms) != sorted(
            group["terms"]
        ):
            # Proteins disagree on the one-way direction, or one is reversible.
            group["direction"] = "both"
    return list(groups.values())


_ELEMENTS = frozenset(
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni "
    "Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe "
    "Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg "
    "Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg "
    "Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split()
)


def _specific(formula, charge):
    """A defined microspecies: element symbols with counts, and a charge.

    Generic formulas (``R``, ``*``, polymer indices such as ``(C6H10O5)n``)
    and a missing charge are rejected.
    """
    if not formula or charge is None:
        return False
    if not re.fullmatch(r"(?:[A-Z][a-z]?\d*)+", formula):
        return False
    return all(symbol in _ELEMENTS for symbol in re.findall(r"[A-Z][a-z]?", formula))


def _new_pool(model, chemical, side, by_chemical, chemicals, registry):
    """A metabolite (not yet added) for ``chemical`` in compartment ``side``.

    Returns ``(metabolite, info, None)`` or ``(None, None, outcome)``. A
    chemical with pools in other compartments is copied from them (all must
    share formula and charge; the source is the first ID); otherwise it is made
    from the catalogue's MetaNetX formula and charge.
    """
    from cobra import Metabolite

    from thg_protocol.workflow.ids import DeterministicIdRegistry

    registry = registry if registry is not None else DeterministicIdRegistry()
    sources = sorted(
        mid
        for mid in by_chemical.get(chemical, ())
        if model.metabolites.get_by_id(mid).compartment != side
    )
    if sources:
        species = {
            (
                model.metabolites.get_by_id(mid).formula,
                model.metabolites.get_by_id(mid).charge,
            )
            for mid in sources
        }
        if len(species) != 1:
            return None, None, "ambiguous"
        source = model.metabolites.get_by_id(sources[0])
        if not _specific(source.formula, source.charge):
            return None, None, "generic-chemical"
        identifier = registry.generate(
            object_type="metabolite",
            source_id=source.id,
            compartment=side,
            prefix="THG",
        )
        made = Metabolite(
            identifier,
            formula=source.formula,
            name=source.name,
            charge=source.charge,
            compartment=side,
        )
        made.annotation = {
            key: list(value) if isinstance(value, list) else value
            for key, value in source.annotation.items()
            if key != RHEA_POOL
        }
        made.annotation["thg_source_metabolite"] = source.id
        info = {"chebi": chemical, "compartment": side, "kind": "copy"}
        return made, {**info, "source": source.id}, None
    entry = chemicals.get(chemical) or {}
    if not _specific(entry.get("formula"), entry.get("charge")):
        return None, None, "generic-chemical"
    identifier = registry.generate(
        object_type="metabolite", source_id=chemical, compartment=side, prefix="THG"
    )
    made = Metabolite(
        identifier,
        formula=entry["formula"],
        name=entry.get("name") or chemical,
        charge=entry["charge"],
        compartment=side,
    )
    made.annotation = {"chebi": chemical, "sbo": "SBO:0000247"}
    if entry.get("mnx"):
        made.annotation["metanetx.chemical"] = entry["mnx"]
    info = {"chebi": chemical, "compartment": side, "kind": "new", "source": None}
    return made, info, None


def add_chebi_crossrefs(model, additions):
    """Add curated ChEBI cross-references before Rhea placement.

    ``additions`` (schema 1) lists ``{"model_chebi", "add_chebi", "reason"}``:
    every metabolite annotated ``model_chebi`` also gets ``add_chebi``; the
    original IDs are kept. This links model species to the (often more
    specific or differently charged) ChEBI entity a Rhea transport names.
    Returns ``"<model> -> <added>"`` -> sorted metabolite IDs. An entry that
    matches no metabolite is an error, so a stale file cannot pass silently.
    """
    if additions.get("schema_version") != 1:
        raise ValueError("expected ChEBI additions schema version 1")
    report = {}
    for entry in additions["additions"]:
        source, target = entry["model_chebi"], entry["add_chebi"]
        changed = []
        for met in model.metabolites:
            ids = [str(item) for item in _listed(met.annotation.get("chebi"))]
            if source not in ids:
                continue
            if target not in ids:
                ids.append(target)
            met.annotation["chebi"] = ids
            changed.append(met.id)
        if not changed:
            raise ValueError(f"ChEBI addition {source} -> {target} matches nothing")
        report[f"{source} -> {target}"] = sorted(changed)
    return report


#: Subsystem and SBO term of Human Database (Rhea enzyme) reactions.
ENZYME_SUBSYSTEM = "Human Database (Rhea)"
ENZYME_SBO = "SBO:0000176"


def _on_surfaces(model, catalogue, by_chemical, types):
    """Enzyme records with the residents of their surface moved onto it.

    A chemical is resident if one of the model's metabolites for it is (by its
    LIPID MAPS class or name), or if its catalogue name says so. A record
    whose surface holds none of its chemicals is an ordinary volume record.
    """
    from thg_protocol.curation.placement import compartment_types, is_resident

    specs = compartment_types(types)
    chemicals = catalogue.get("chemicals", {})
    known = {}

    def resident(surface, chemical):
        if (surface, chemical) not in known:
            found = [
                model.metabolites.get_by_id(mid)
                for mid in by_chemical.get(chemical, ())
            ]
            name = (chemicals.get(chemical) or {}).get("name") or ""
            known[surface, chemical] = is_resident(specs[surface], name) or any(
                is_resident(specs[surface], met.name or "", met.annotation)
                for met in found
            )
        return known[surface, chemical]

    records = []
    for record in catalogue["records"]:
        surface = record.get("surface")
        if surface is None:
            records.append(record)
            continue
        if specs.get(surface, {}).get("type") != "surface":
            raise ValueError(f"catalogue surface '{surface}' is not configured as one")
        terms = [
            [chemical, surface if resident(surface, chemical) else volume, coefficient]
            for chemical, volume, coefficient in record["terms"]
        ]
        moved = any(term[1] == surface for term in terms)
        records.append(
            {
                **record,
                "terms": terms,
                "membrane": f"{surface}{record['membrane']}"
                if moved
                else record["membrane"],
            }
        )
    return records


def place_rhea_reactions(
    model, catalogue, *, energy_compartments="all", compartment_types=None
):
    """Add Human Database enzyme reactions (``kind`` ``"enzyme"``) to ``model``.

    Each Rhea reaction and compartment becomes one reaction
    ``THG_RHEA_<number>_<compartment>`` (subsystem ``ENZYME_SUBSYSTEM``, SBO
    ``ENZYME_SBO``), placed with the rules of ``place_rhea_transports``:
    pools by ChEBI and MetaNetX, created pools tagged ``RHEA_POOL``, and an
    existing reaction with the same stoichiometry up to a non-zero factor
    marks the record ``present`` (it gets the Rhea number, its bounds stay).

    Before the energy gate, each reversible addition goes through the rules
    of ``curation.directions.RULES``; the first that orients it makes it
    one-way (``direction_rules``). A one-way addition (UniProt experimental
    direction) keeps its bounds; a rule that disagrees is listed in
    ``direction_conflicts``. ``default_cytosol`` lists additions whose every
    protein had no location that maps.
    """
    if (
        catalogue.get("kind") != "enzyme"
        or catalogue.get("schema_version") != 3
        or catalogue.get("taxon") != 9606
    ):
        raise ValueError("expected human Rhea enzyme catalogue (schema 3)")
    return _place_rhea(
        model,
        catalogue,
        kind="enzyme",
        energy_compartments=energy_compartments,
        types=compartment_types,
    )


def _orient_by_rules(model, reaction_ids, reversible, report):
    from thg_protocol.curation.directions import RULES, rule_orientation

    report["direction_rules"] = {}
    report["direction_conflicts"] = {}
    for reaction_id in reaction_ids:
        reaction = model.reactions.get_by_id(reaction_id)
        if reaction_id in reversible:
            for rule in RULES:
                orientation = rule_orientation(reaction, rule)
                if orientation:
                    if orientation < 0:
                        reaction.add_metabolites(
                            {m: -2 * v for m, v in reaction.metabolites.items()}
                        )
                    reaction.bounds = (0, 1000)
                    report["direction_rules"][reaction_id] = rule
                    break
            continue
        for rule in RULES:
            if rule_orientation(reaction, rule) == -1:
                report["direction_conflicts"][reaction_id] = rule
                break


def place_rhea_transports(model, catalogue, *, energy_compartments="all"):
    """Add catalogue transports to ``model`` in place, before PTR gapfill.

    Each Rhea reaction and membrane becomes one reaction
    ``THG_RHEA_<number>_<out><in>`` with an OR rule over every protein's genes.
    A record is placed only when every term maps to exactly one model pool,
    the equation balances on the model's microspecies and no reaction already
    covers it. Additions that create an energy-generating cycle in the assayed
    compartments are removed again (``energy_compartments``; ``None`` skips
    the gate).

    Schema 3 catalogues also match pools by MetaNetX identity, never place
    records with undefined stoichiometry, and create a missing pool (a
    compartment copy of an existing metabolite, or a new metabolite from the
    catalogue's ``chemicals`` table). Created pools carry ``RHEA_POOL``; they
    get no other reaction, and are removed again if the energy gate rejects
    every transport that used them.
    """
    schema = catalogue.get("schema_version")
    if (
        schema not in (2, 3)
        or catalogue.get("taxon") != 9606
        or catalogue.get("kind", "transport") != "transport"
    ):
        raise ValueError("expected human Rhea transport catalogue version 2 or 3")
    return _place_rhea(
        model, catalogue, kind="transport", energy_compartments=energy_compartments
    )


def _place_rhea(model, catalogue, *, kind, energy_compartments, types=None):
    """Shared engine of ``place_rhea_transports`` and ``place_rhea_reactions``."""
    from thg_protocol.workflow.ids import DeterministicIdRegistry

    enzyme = kind == "enzyme"
    v3 = catalogue.get("schema_version") == 3
    chemicals = catalogue.get("chemicals", {}) if v3 else {}
    pools = _pools(model, catalogue.get("aliases", {}), chemicals if v3 else None)
    by_chemical = defaultdict(set)
    for (chemical, _), identifiers in pools.items():
        by_chemical[chemical] |= identifiers
    registry = DeterministicIdRegistry()
    created = {}  # (chemical, side) -> metabolite ID created in this call
    genes_before = {gene.id for gene in model.genes}
    report = {
        "added": [],
        "added_new_pool": [],
        "rejected_energy": {},
        "present": [],
        "annotated": {},  # existing reaction ID -> Rhea IDs written onto it
        "ambiguous": [],
        "missing_pool": [],
        "unbalanced": [],
        "undefined_stoichiometry": [],
        "generic_chemical": [],
        "created_pools": {},
        "new_genes": [],
        "per_record": [],
    }
    new_pool_reactions = {}  # reaction ID -> Rhea ID
    reversible_added = set()
    default_cytosol = set()
    catalogue_genes = defaultdict(lambda: {"uniprot": set(), "symbol": set()})
    records = (
        _on_surfaces(model, catalogue, by_chemical, types)
        if enzyme
        else catalogue["records"]
    )
    for group in _grouped(records, by_membrane=enzyme):
        rid = group["rhea"]
        suffix = group["outside"] if enzyme else f"{group['outside']}c"
        reaction_id = f"THG_RHEA_{rid.split(':')[1]}_{suffix}"
        matches = [
            pools.get((chemical, side), set()) for chemical, side, _ in group["terms"]
        ]
        equation = {}
        pending = {}  # (chemical, side) -> (metabolite, info) to add on placement
        outcome = None
        if v3 and any(r.get("stoichiometry") == "undefined" for r in group["records"]):
            outcome = "undefined-stoichiometry"
        elif not v3 and any(not match for match in matches):
            outcome = "missing-pool"
        elif any(len(match) > 1 for match in matches):
            outcome = "ambiguous"
        else:
            identifiers = []
            for (chemical, side, _), match in zip(group["terms"], matches, strict=True):
                key = (chemical, side)
                if match:
                    identifiers.append(next(iter(match)))
                elif key in created:
                    identifiers.append(created[key])
                elif key in pending:
                    identifiers.append(pending[key][0].id)
                else:
                    made, info, problem = _new_pool(
                        model, chemical, side, by_chemical, chemicals, registry
                    )
                    if problem:
                        outcome = problem
                        break
                    pending[key] = (made, info)
                    identifiers.append(made.id)
        if outcome is None:
            for (_, _, coefficient), identifier in zip(
                group["terms"], identifiers, strict=True
            ):
                equation[identifier] = equation.get(identifier, 0) + coefficient
            reversible = group["direction"] == "both"
            extra = {made.id: made for made, _ in pending.values()}
            uses_created = bool(extra) or bool(set(equation) & set(created.values()))
            unbalanced = any(value == 0 for value in equation.values()) or not (
                _balanced(model, equation, extra)
            )
            # The model's reaction and its bounds win over the catalogue: an
            # existing reaction with this stoichiometry (one-way, closed or
            # reversible) gets the Rhea ID instead of a duplicate.
            existing = (
                []
                if unbalanced
                else sorted(
                    {
                        reaction
                        for identifier in equation
                        if identifier not in extra
                        for reaction in model.metabolites.get_by_id(
                            identifier
                        ).reactions
                        if _same_stoichiometry(reaction, equation)
                    },
                    key=lambda reaction: reaction.id,
                )
            )
            if unbalanced:
                outcome = "unbalanced"
            elif existing:
                outcome = "present"
                for reaction in existing:
                    if value := _annotate_rhea(reaction, rid):
                        report["annotated"].setdefault(reaction.id, []).append(value)
            elif model.reactions.has_id(reaction_id):
                outcome = "present"
            else:
                outcome = "added-new-pool" if uses_created else "added"
                for key, (made, info) in pending.items():
                    model.add_metabolites([made])
                    created[key] = made.id
                    report["created_pools"][made.id] = {**info, "rhea": []}
                genes = sorted(
                    {g for r in group["records"] for g in r.get("genes", [])}
                )
                reaction = Reaction(
                    reaction_id,
                    name=group["records"][0]["equation"],
                    subsystem=ENZYME_SUBSYSTEM if enzyme else "Transport reactions",
                    lower_bound=-1000 if reversible else 0,
                    upper_bound=1000,
                )
                model.add_reactions([reaction])
                reaction.add_metabolites(equation)
                reaction.gene_reaction_rule = " or ".join(genes)
                for item in group["records"]:
                    for gene in item.get("genes", []):
                        catalogue_genes[gene]["uniprot"].add(item["uniprot"])
                        if item.get("symbol"):
                            catalogue_genes[gene]["symbol"].add(item["symbol"])
                reaction.annotation.update(
                    {
                        "rhea": [rid.split(":")[1]],
                        "uniprot": sorted({r["uniprot"] for r in group["records"]}),
                        "pubmed": sorted(
                            {
                                r["reference"].removeprefix("PMID:")
                                for r in group["records"]
                            }
                        ),
                        "sbo": ENZYME_SBO if enzyme else "SBO:0000185",
                    }
                )
                report["added"].append(reaction_id)
                if reversible:
                    reversible_added.add(reaction_id)
                if all(
                    r.get("location") == "default-cytosol" for r in group["records"]
                ):
                    default_cytosol.add(reaction_id)
                if uses_created:
                    new_pool_reactions[reaction_id] = rid
        if outcome not in ("added", "added-new-pool"):
            key = outcome.replace("-", "_")
            if rid not in report[key]:
                report[key].append(rid)
        for record in group["records"]:
            report["per_record"].append(
                {
                    "rhea": rid,
                    "uniprot": record["uniprot"],
                    "membrane": record.get("membrane"),
                    "outcome": outcome,
                    "reaction": reaction_id
                    if outcome in ("added", "added-new-pool")
                    else None,
                }
            )
    if enzyme:
        _orient_by_rules(model, report["added"], reversible_added, report)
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
    # Created pools carry only Rhea transports; drop those left without one.
    for identifier in sorted(report["created_pools"]):
        met = model.metabolites.get_by_id(identifier)
        users = sorted(
            {
                _prefixed(rhea)
                for reaction in met.reactions
                for rhea in _listed(reaction.annotation.get("rhea"))
            }
        )
        if not met.reactions:
            model.remove_metabolites([met])
            del report["created_pools"][identifier]
            continue
        report["created_pools"][identifier]["rhea"] = users
        met.annotation[RHEA_POOL] = users
    report["added_new_pool"] = sorted(
        {
            rid
            for reaction_id, rid in new_pool_reactions.items()
            if reaction_id in report["added"]
        }
    )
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
    _annotate_new_genes(model, report["new_genes"], catalogue_genes)
    report["added"].sort()
    report["counts"] = {
        key: len(report[key])
        for key in (
            "added",
            "added_new_pool",
            "rejected_energy",
            "present",
            "annotated",
            "ambiguous",
            "missing_pool",
            "unbalanced",
            "undefined_stoichiometry",
            "generic_chemical",
            "created_pools",
            "new_genes",
        )
    }
    if enzyme:
        report["default_cytosol"] = sorted(default_cytosol & set(report["added"]))
        for key in ("direction_rules", "direction_conflicts", "default_cytosol"):
            report["counts"][key] = len(report[key])
    report["counts"]["records"] = len(report["per_record"])
    return report


def cobra_remove_genes(model, genes):
    from cobra.manipulation import remove_genes

    remove_genes(model, genes, remove_reactions=False)
