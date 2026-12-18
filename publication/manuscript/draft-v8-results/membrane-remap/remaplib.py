"""Shared code for the membrane / vesicle remap simulation (v8 reference).

A *variant* moves every reaction that touches a source compartment ``S``
(``a`` cell membrane, or ``v`` vesicle) into a target compartment chosen per
reaction. Each metabolite of ``S`` in the moved reaction is replaced by the
target compartment's existing metabolite for the same species, found by the
model's base-id convention:

* Human-GEM stem: ``MAMxxxxx`` + compartment letter (native), or a generated
  pool ``THG_mamxxxxx…_<letter>_<hash>`` whose ID or ``thg_source_metabolite``
  carries the same stem; name-independent, but formula and charge must agree
  (as ``curation.beta2.native_pool`` requires, which also checks the name; a
  name mismatch is recorded);
* ChEBI (Human Database pools ``THG_chebi_<n>_<letter>_<hash>``): a target
  metabolite annotated with the same ChEBI ID and the same formula and charge.

A metabolite with no such match becomes a new pool in the target compartment
(ID: the source ID with ``_<S>_`` replaced by ``_<T>_`` and suffix ``_remap``).

Each moved reaction is then classified, on its remapped stoichiometry
normalised as ``curation.beta2._stoich_key`` does:

* ``merge-existing``   identical stoichiometry already present in the model
  (outside ``S``), with every direction the moved reaction allows;
* ``merge-existing-narrower`` identical stoichiometry present, but the moved
  reaction would open a direction the existing one forbids. As in the
  expansion plan (``generate_expansion_plan``), it is not added;
* ``duplicate``        identical to an earlier moved reaction; folded into it
  (directions united, GPRs joined with ``or``);
* ``vanishes``         the stoichiometry cancels (a transport whose two sides
  map onto one pool);
* ``new``              a new reaction in the target compartment.

Reaction IDs of kept moved reactions are not changed, so they stay traceable.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V8 = ROOT / "runs/v8-reference/artifacts"
REF = V8 / "export-reference/attempt-0001/thg-reference.json"
HD_PLACEMENT = V8 / "add-human-database/attempt-0001/human-database-placement.json"
BIOMASS = "MAR13082"
COPY = re.compile(r"^THG_mar(\d+)_([a-z]+)_[0-9a-f]+$")
STEM_NATIVE = re.compile(r"^(MAM\d{5})[a-z]+$")
STEM_THG = re.compile(r"^THG_mam(\d{5})")


def load_json(path):
    return json.loads(Path(path).read_text())


def jsonl(path):
    with Path(path).open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def origin(rid, hd_ids, boundary=False):
    if rid.startswith("THG_mar"):
        return "copy"
    if rid.startswith("GAPFILL_PTR_"):
        return "ptr"
    if rid.startswith("THG_RHEA_"):
        return "human_db" if rid in hd_ids else "rhea_transport"
    if boundary:
        return "exchange"
    return "native"


# ------------------------------------------------------------ metabolites
def stem(met):
    """Compartment-free Human-GEM stem (``MAMxxxxx``) of a cobra metabolite."""
    hit = STEM_NATIVE.match(met.id)
    if hit:
        return hit.group(1)
    hit = STEM_THG.match(met.id)
    if hit:
        return "MAM" + hit.group(1)
    source = (met.annotation or {}).get("thg_source_metabolite")
    if isinstance(source, str):
        hit = STEM_NATIVE.match(source) or STEM_THG.match(source)
        if hit:
            return hit.group(1) if hit.re is STEM_NATIVE else "MAM" + hit.group(1)
    return None


def chebis(met):
    raw = (met.annotation or {}).get("chebi")
    raw = [raw] if isinstance(raw, str) else list(raw or [])
    out = set()
    for item in raw:
        item = str(item)
        out.add(item if item.upper().startswith("CHEBI:") else "CHEBI:" + item)
    return out


class PoolIndex:
    """Find the metabolite of compartment T that is the same species."""

    def __init__(self, model, exclude):
        self.by_stem = defaultdict(list)
        self.by_chebi = defaultdict(list)
        for met in model.metabolites:
            if met.compartment == exclude:
                continue
            key = (met.compartment, met.formula or "", met.charge)
            s = stem(met)
            if s:
                self.by_stem[(s, *key)].append(met)
            for c in chebis(met):
                self.by_chebi[(c, *key)].append(met)

    @staticmethod
    def _pick(cands, name):
        cands = sorted(
            cands,
            key=lambda m: (not m.id.startswith("MAM"), m.name != name, m.id),
        )
        return cands[0]

    def find(self, met, target):
        """Return (existing id or None, method, name_matches)."""
        key = (target, met.formula or "", met.charge)
        s = stem(met)
        if s and self.by_stem.get((s, *key)):
            hit = self._pick(self.by_stem[(s, *key)], met.name)
            kind = "stem-native" if hit.id.startswith("MAM") else "stem-generated"
            return hit.id, kind, hit.name == met.name
        for c in sorted(chebis(met)):
            if self.by_chebi.get((c, *key)):
                hit = self._pick(self.by_chebi[(c, *key)], met.name)
                return hit.id, "chebi", hit.name == met.name
        return None, "new", None


def new_pool_id(mid, source, target):
    return mid.replace(f"_{source}_", f"_{target}_", 1) + "_remap"


# -------------------------------------------------------------- reactions
def stoich_key(stoich):
    items = sorted((m, float(v)) for m, v in stoich.items() if abs(float(v)) > 1e-12)
    if not items:
        return None, None
    first = items[0][1]
    return tuple((m, round(v / first, 9)) for m, v in items), first


def directions(lower, upper, ratio):
    forward = upper > 0 if ratio > 0 else lower < 0
    reverse = lower < 0 if ratio > 0 else upper > 0
    return {n for n, on in (("forward", forward), ("reverse", reverse)) if on}


def bounds_for(dirs, ratio):
    """Bounds that open ``dirs`` (relative to a key whose first coef has sign
    ``ratio``) at the default magnitude 1000."""
    fwd = "forward" in dirs
    rev = "reverse" in dirs
    if ratio < 0:
        fwd, rev = rev, fwd
    return (-1000.0 if rev else 0.0, 1000.0 if fwd else 0.0)


def plan_variant(model, source, rule, hd_ids):
    """Classify every reaction touching ``source`` under ``rule``.

    ``rule(reaction, index) -> target letter``. Returns a dict with per
    reaction rows and per (metabolite, target) mapping rows; the model is not
    changed.
    """
    index = PoolIndex(model, exclude=source)
    moved = [r for r in model.reactions if any(m.compartment == source for m in r.metabolites)]
    moved_ids = {r.id for r in moved}
    existing = defaultdict(list)
    allowed = defaultdict(set)
    for r in model.reactions:
        if r.id in moved_ids:
            continue
        key, first = stoich_key({m.id: c for m, c in r.metabolites.items()})
        if key is None:
            continue
        existing[key].append(r.id)
        allowed[key] |= directions(r.lower_bound, r.upper_bound, first)
    maps = {}
    rows = []
    seen = {}
    for r in sorted(moved, key=lambda x: x.id):
        target = rule(r, index)
        stoich = defaultdict(float)
        for m, c in r.metabolites.items():
            if m.compartment != source:
                stoich[m.id] += c
                continue
            if (m.id, target) not in maps:
                hit, how, same_name = index.find(m, target)
                maps[(m.id, target)] = {
                    "metabolite": m.id,
                    "name": m.name,
                    "target": target,
                    "mapped_to": hit or new_pool_id(m.id, source, target),
                    "method": how,
                    "name_matches": same_name,
                }
            stoich[maps[(m.id, target)]["mapped_to"]] += c
        stoich = {k: v for k, v in stoich.items() if abs(v) > 1e-12}
        key, first = stoich_key(stoich)
        row = {
            "reaction": r.id,
            "origin": origin(r.id, hd_ids, r.boundary),
            "target": target,
            "stoich": stoich,
            "into": "",
        }
        if key is None:
            row["outcome"] = "vanishes"
        else:
            dirs = directions(r.lower_bound, r.upper_bound, first)
            if key in existing:
                row["into"] = existing[key][0]
                row["outcome"] = (
                    "merge-existing-narrower" if dirs - allowed[key] else "merge-existing"
                )
            elif key in seen:
                row["into"] = seen[key]
                row["outcome"] = "duplicate"
            else:
                seen[key] = r.id
                row["outcome"] = "new"
        rows.append(row)
    return {"rows": rows, "maps": list(maps.values())}


def build_variant(model, source, plan):
    """Apply a plan to ``model`` in place (use a copy)."""
    import cobra

    rows = plan["rows"]
    by_id = {r["reaction"]: r for r in rows}
    new_mets = {}
    for mp in plan["maps"]:
        mid = mp["mapped_to"]
        if mp["method"] == "new" and mid not in model.metabolites and mid not in new_mets:
            old = model.metabolites.get_by_id(mp["metabolite"])
            met = cobra.Metabolite(
                mid,
                formula=old.formula,
                name=old.name,
                charge=old.charge,
                compartment=mp["target"],
            )
            met.annotation = {**(old.annotation or {}), "thg_remapped_from": old.id}
            new_mets[mid] = met
    model.add_metabolites(list(new_mets.values()))
    for c in {mp["target"] for mp in plan["maps"]}:
        if c not in model.compartments:
            model.compartments = {**model.compartments, c: c}

    # Union of directions for each kept new reaction over its duplicates.
    kept_dirs = {}
    for row in rows:
        if row["outcome"] in {"new", "duplicate"}:
            head = row["reaction"] if row["outcome"] == "new" else row["into"]
            r = model.reactions.get_by_id(row["reaction"])
            key, first = stoich_key(by_id[head]["stoich"])
            _, own_first = stoich_key(row["stoich"])
            # express own directions relative to the head's key sign
            d = directions(r.lower_bound, r.upper_bound, own_first)
            if (own_first > 0) != (first > 0):
                d = {{"forward": "reverse", "reverse": "forward"}[x] for x in d}
            kept_dirs.setdefault(head, (set(), first))[0].update(d)

    genes_to_add = defaultdict(list)
    for row in rows:
        r = model.reactions.get_by_id(row["reaction"])
        if row["outcome"] in {"duplicate", "merge-existing", "merge-existing-narrower"}:
            if r.gene_reaction_rule:
                genes_to_add[row["into"]].append(r.gene_reaction_rule)

    replacements = []
    for row in rows:
        if row["outcome"] != "new":
            continue
        r = model.reactions.get_by_id(row["reaction"])
        dirs, first = kept_dirs[row["reaction"]]
        lb, ub = bounds_for(dirs, first)
        nr = cobra.Reaction(r.id, name=r.name, subsystem=r.subsystem, lower_bound=lb, upper_bound=ub)
        nr.annotation = dict(r.annotation or {})
        replacements.append((nr, row["stoich"], r.gene_reaction_rule))
    model.remove_reactions([model.reactions.get_by_id(r["reaction"]) for r in rows])
    added = []
    for nr, stoich, gpr in replacements:
        nr.add_metabolites({model.metabolites.get_by_id(m): c for m, c in stoich.items()})
        added.append((nr, gpr))
    model.add_reactions([nr for nr, _ in added])
    for nr, gpr in added:
        if gpr:
            nr.gene_reaction_rule = gpr
    for target, rules in genes_to_add.items():
        if target not in model.reactions:
            continue
        rx = model.reactions.get_by_id(target)
        parts = [rx.gene_reaction_rule] if rx.gene_reaction_rule else []
        have = {g.id for g in rx.genes}
        for rule in rules:
            if set(re.findall(r"ENSG\d+", rule)) - have:
                parts.append(rule)
                have |= set(re.findall(r"ENSG\d+", rule))
        if len(parts) > 1 or (parts and not rx.gene_reaction_rule):
            rx.gene_reaction_rule = " or ".join(f"({p})" for p in parts)
    orphans = [m for m in model.metabolites if m.compartment == source and not m.reactions]
    model.remove_metabolites(orphans)
    if not any(m.compartment == source for m in model.metabolites):
        model.compartments = {k: v for k, v in model.compartments.items() if k != source}
    return model


# -------------------------------------------------------------- rules
def copy_parent_compartment(rid, plan_by_new, b1_rx, b1_comp):
    row = plan_by_new.get(rid)
    if not row:
        return None
    src = b1_rx[row["source_reaction"]]
    return "".join(sorted({b1_comp[m] for m in src["metabolites"]}))


def side_by_pools(reaction, index, source, sides=("c", "e"), default="c"):
    """For a reaction without a parent: the side where most of its ``source``
    metabolites already exist; ties go to ``default``."""
    score = {}
    for side in sides:
        score[side] = sum(
            1
            for m in reaction.metabolites
            if m.compartment == source and index.find(m, side)[0] is not None
        )
    best = max(score.values())
    winners = [s for s in sides if score[s] == best]
    return default if default in winners else winners[0]
