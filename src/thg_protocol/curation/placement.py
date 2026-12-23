"""Which compartment a localized enzyme's reaction belongs in.

A location annotation names a structure; a reaction needs the pool its
substrates are in. The two agree for an enclosed volume (matrix, lumen,
cytosol) and differ for a membrane, whose enzymes work on one of its faces.
The rules here are the same for every compartment:

* A compartment is a ``volume`` (the default: everything inside has its own
  pool) or a ``surface`` (only its resident species, such as membrane lipids,
  have a pool; the rest come from the face the enzyme is on). GO says which
  terms are membranes, and a membrane may not be declared a volume.
* A location on a membrane goes to the volume the enzyme faces. The face is a
  GO term resolved through the same graph as any other location. When the
  membrane is a configured surface, the placement keeps both.
* A location at organelle level ("endoplasmic reticulum", "melanosome") stays
  there unless the protein is on the organelle's cytosolic face.
* An unknown face gives no placement: the original reaction stays where it is.

Side evidence comes from a frozen snapshot (``freeze_sides``), never the
network.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from .go import _walk_up, normalize_go_id, resolve_go_compartment

MEMBRANE = "GO:0016020"
CYTOSOL = "GO:0005829"
EXTRACELLULAR = "GO:0005576"
#: Marks a face as "the volume this membrane encloses".
ENCLOSED = "enclosed"

#: Faces of a membrane when no more specific entry applies.
DEFAULT_FACES = {"cytoplasmic": CYTOSOL, "lumenal": ENCLOSED}
#: Faces that differ from the default, by GO term; the nearest ancestor wins.
#: The plasma membrane encloses the cell, so its outer face is outside, and an
#: organelle with two membranes has faces that are not cytosol/lumen.
MEMBRANE_FACES: dict[str, dict[str, str]] = {
    "GO:0005886": {"cytoplasmic": CYTOSOL, "lumenal": EXTRACELLULAR},
    "GO:0005743": {"matrix": "GO:0005759", "intermembrane": "GO:0005758"},
    "GO:0005741": {"cytoplasmic": CYTOSOL, "intermembrane": "GO:0005758"},
    "GO:0031966": {
        "cytoplasmic": CYTOSOL,
        "matrix": "GO:0005759",
        "intermembrane": "GO:0005758",
    },
    "GO:0031965": {
        "cytoplasmic": CYTOSOL,
        "nuclear": "GO:0005654",
        # The perinuclear space is continuous with the ER lumen.
        "lumenal": "GO:0005783",
    },
}
#: Organelles whose lumen a protein reaches only through the secretory
#: pathway, so a protein without signal peptide or membrane span is outside.
SECRETORY = ("GO:0012505", "GO:0031982", "GO:0005773", "GO:0005764", "GO:0005886")
LUMEN = "GO:0043233"

_ORIENTATION = {
    "Cytoplasmic side": "cytoplasmic",
    "Extracellular side": "lumenal",
    "Lumenal side": "lumenal",
    "Matrix side": "matrix",
    "Intermembrane side": "intermembrane",
    "Nucleoplasmic side": "nuclear",
}
_DOMAIN = (
    ("mitochondrial matrix", "matrix"),
    ("mitochondrial intermembrane", "intermembrane"),
    ("cytoplasmic", "cytoplasmic"),
    ("nuclear", "nuclear"),
    ("extracellular", "lumenal"),
    ("lumenal", "lumenal"),
    ("vesicular", "lumenal"),
    ("vacuolar", "lumenal"),
    ("intragranular", "lumenal"),
    ("exoplasmic", "lumenal"),
    ("perinuclear", "lumenal"),
    ("peroxisomal", "lumenal"),
)


class PlacementError(ValueError):
    """A compartment declaration that contradicts the GO graph."""


def _domain_label(description: str) -> str | None:
    text = description.lower()
    return next((label for prefix, label in _DOMAIN if text.startswith(prefix)), None)


def protein_features(entry: Mapping[str, Any]) -> dict[str, Any]:
    """The side evidence of one UniProt entry, independent of any membrane."""
    orientation: dict[str, str] = {}
    gpi = False
    for comment in entry.get("comments", []):
        for item in comment.get("subcellularLocations", []):
            label = _ORIENTATION.get(item.get("orientation", {}).get("value", ""))
            sl_id = str(item.get("location", {}).get("id", ""))
            if label and sl_id:
                known = orientation.setdefault(sl_id, label)
                if known != label:
                    orientation[sl_id] = "conflict"
            gpi |= "GPI" in item.get("topology", {}).get("value", "")
    features = entry.get("features", [])

    def span(feature: Mapping[str, Any]) -> tuple[int | None, int | None]:
        location = feature["location"]
        return location["start"].get("value"), location["end"].get("value")

    domains = []
    for feature in features:
        label = _domain_label(feature.get("description", ""))
        start, end = span(feature)
        if feature["type"] == "Topological domain" and label and start and end:
            domains.append((start, end, label))

    def sites(kind: str) -> dict[str, int]:
        found: Counter[str] = Counter()
        for feature in features:
            position = span(feature)[0] if feature["type"] == kind else None
            for start, end, label in domains:
                if position and start <= position <= end:
                    found[label] += 1
        return dict(sorted(found.items()))

    length: Counter[str] = Counter()
    for start, end, label in domains:
        length[label] += end - start + 1
    lipids = [f.get("description", "") for f in features if f["type"] == "Lipidation"]
    result = {
        "orientation": dict(sorted(orientation.items())),
        "active": sites("Active site"),
        "binding": sites("Binding site"),
        "domains": dict(sorted(length.items())),
        "gpi": gpi or any("GPI" in item for item in lipids),
        "spans": sum(f["type"] in ("Transmembrane", "Intramembrane") for f in features),
        "signal": any(f["type"] == "Signal" for f in features),
        "transit": any(
            f["type"] == "Transit peptide"
            and "mitochondri" in f.get("description", "").lower()
            for f in features
        ),
    }
    return {key: value for key, value in result.items() if value}


def call_side(
    features: Mapping[str, Any],
    faces: Iterable[str],
    *,
    sl_id: str = "",
    secretory: bool = False,
) -> tuple[str | None, str]:
    """The face, out of ``faces``, a protein works on, and the rule that said so.

    Only faces the membrane has count: an ER "Lumenal" domain says nothing
    about the inner-mitochondrial form of the same enzyme. The first rule that
    gives exactly one face wins; ``None`` means unknown.
    """
    allowed = set(faces)
    if len(allowed) == 1:
        return next(iter(allowed)), "only one face"
    orientation = dict(features.get("orientation", {}))
    here = orientation.get(sl_id)
    if here == "matrix" and "matrix" not in allowed:
        here = "lumenal"  # the matrix of a peroxisome is what its membrane encloses
    if here in allowed:
        return here, "orientation at this location"
    others = {label for label in orientation.values() if label in allowed}
    if here is None and "conflict" not in orientation.values() and len(others) == 1:
        return others.pop(), "orientation at another location"

    def kept(key: str) -> Counter[str]:
        return Counter(
            {k: v for k, v in dict(features.get(key, {})).items() if k in allowed}
        )

    active, binding, domains = kept("active"), kept("binding"), kept("domains")
    if len(active) == 1:
        return next(iter(active)), "active site"
    if features.get("gpi") and "lumenal" in allowed:
        return "lumenal", "GPI anchor"
    if sum(binding.values()) >= 2:
        label, count = binding.most_common(1)[0]
        if count >= 0.75 * sum(binding.values()):
            return label, "binding sites"
    if not active and domains:
        ranked = domains.most_common()
        if ranked[0][1] >= 60 and (
            len(ranked) == 1 or ranked[0][1] >= 3 * ranked[1][1]
        ):
            return ranked[0][0], "dominant domain"
    if features.get("spans") or features.get("gpi"):
        return None, "unknown"
    if features.get("transit") and "matrix" in allowed:
        return "matrix", "transit peptide, no membrane span"
    if secretory and "cytoplasmic" in allowed:
        if features.get("signal"):
            return "lumenal" if "lumenal" in allowed else None, "signal peptide"
        return "cytoplasmic", "no signal peptide or membrane span"
    return None, "unknown"


def freeze_sides(
    entries: Iterable[Mapping[str, Any]],
    supplementary: Mapping[str, Mapping[str, Mapping[str, str]]] | None = None,
) -> dict[str, Any]:
    """Snapshot of side evidence: per accession, a gene index, and extra calls.

    ``supplementary`` maps gene -> membrane GO term -> ``{"side", "source"}``
    from other databases; it is used only where UniProt gives no face.
    """
    proteins: dict[str, Any] = {}
    genes: dict[str, set[str]] = {}
    for entry in entries:
        accession = str(entry["primaryAccession"])
        proteins[accession] = protein_features(entry)
        for xref in entry.get("uniProtKBCrossReferences", []):
            for item in xref.get("properties", []):
                if xref.get("database") == "Ensembl" and item.get("key") == "GeneId":
                    genes.setdefault(item["value"].split(".")[0], set()).add(accession)
    return {
        "schema_version": 1,
        "proteins": dict(sorted(proteins.items())),
        "genes": {gene: sorted(found) for gene, found in sorted(genes.items())},
        "supplementary": {
            gene: dict(calls) for gene, calls in sorted((supplementary or {}).items())
        },
    }


#: Separates surface and volume in a placement's display name.
SEPARATOR = " / "


def is_resident(
    spec: Mapping[str, Any], name: str, annotation: Mapping[str, Any] | None = None
) -> bool:
    """Whether a species belongs to a surface rather than to the volume beside it.

    ``spec["residents"]`` lists LIPID MAPS class prefixes (``lipidmaps``), name
    patterns (``names``) and patterns that overrule both (``not_names``).
    """
    residents = spec["residents"]
    if any(re.search(p, name, re.IGNORECASE) for p in residents.get("not_names", [])):
        return False
    classes = (annotation or {}).get("lipidmaps") or []
    classes = [classes] if isinstance(classes, str) else classes
    if any(str(c).startswith(tuple(residents.get("lipidmaps", []))) for c in classes):
        return True
    return any(re.search(p, name, re.IGNORECASE) for p in residents.get("names", []))


def compartment_types(value: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Normalized ``beta2.compartment_types``; unlisted compartments are volumes."""
    result = {}
    for key, item in (value or {}).items():
        spec = {"type": item} if isinstance(item, str) else dict(item)
        spec.setdefault("type", "volume")
        if spec["type"] not in {"volume", "surface"}:
            raise PlacementError(f"compartment '{key}' must be a volume or a surface")
        residents = spec.get("residents")
        if spec["type"] == "surface" and not (
            isinstance(residents, Mapping)
            and (residents.get("lipidmaps") or residents.get("names"))
            and set(residents) <= {"lipidmaps", "names", "not_names"}
        ):
            raise PlacementError(
                f"surface '{key}' must list its resident species (lipidmaps, names)"
            )
        result[str(key)] = spec
    return result


def check_compartments(
    graph: Mapping[str, Mapping[str, object]],
    terms: Mapping[str, str],
    types: Mapping[str, Any] | None = None,
) -> None:
    """Reject declarations the GO graph contradicts, for any compartment."""
    specs = compartment_types(types)
    if unknown := sorted(set(specs) - set(terms)):
        raise PlacementError(f"compartment types without a GO term: {unknown}")
    problems = []
    for key, value in sorted(terms.items()):
        term = normalize_go_id(value)
        if term not in graph:
            problems.append(f"{key}: {value} is not in the GO graph (obsolete?)")
        elif specs.get(key, {}).get(
            "type", "volume"
        ) == "volume" and MEMBRANE in _walk_up(graph, term):
            name = graph[term].get("name", term)
            problems.append(
                f"{key}: {value} ({name}) is a membrane, so it cannot be an "
                "enclosed volume; declare it a surface or use the space it bounds"
            )
    if problems:
        raise PlacementError("invalid compartments: " + "; ".join(problems))


class Placer:
    """Resolve locations to placements ``"<volume>"`` or ``"<surface>/<volume>"``."""

    def __init__(
        self,
        graph: Mapping[str, Mapping[str, object]],
        terms: Mapping[str, str],
        *,
        aliases: Mapping[str, str] | None = None,
        types: Mapping[str, Any] | None = None,
        sides: Mapping[str, Any],
    ) -> None:
        if sides.get("schema_version") != 1:
            raise PlacementError("expected membrane-side snapshot schema version 1")
        check_compartments(graph, terms, types)
        self.graph, self.terms, self.aliases = graph, dict(terms), dict(aliases or {})
        self.types = compartment_types(types)
        self.surfaces = {k for k, v in self.types.items() if v["type"] == "surface"}
        self.sides = sides
        self._volumes = {k: v for k, v in terms.items() if k not in self.surfaces}
        self._volume_aliases = {
            k: v for k, v in self.aliases.items() if v in self._volumes
        }
        self._up: dict[str, dict[str, list[dict[str, object]]]] = {}
        self._cache: dict[tuple[object, ...], dict[str, object]] = {}

    def _ancestors(self, term: str) -> dict[str, list[dict[str, object]]]:
        if term not in self._up:
            self._up[term] = _walk_up(self.graph, term)
        return self._up[term]

    def _volume(self, term: str) -> list[str]:
        found = resolve_go_compartment(
            "", term, self.graph, self._volumes, None, self._volume_aliases
        )
        return list(found.get("target_compartment_ids", []))  # type: ignore[call-overload]

    def _faces(self, term: str, surface: str | None) -> dict[str, str]:
        if surface and self.types[surface].get("faces"):
            return dict(self.types[surface]["faces"])
        # Ancestors come nearest first.
        for ancestor in self._ancestors(term):
            if ancestor in MEMBRANE_FACES:
                return MEMBRANE_FACES[ancestor]
        return DEFAULT_FACES

    def transport_sides(self, go_id: str) -> tuple[str, str] | None:
        """(cytosolic, other) volumes a transporter in this membrane joins.

        ``None`` for a term that is no membrane, a membrane without a cytosolic
        and an enclosed or outer face (the inner mitochondrial and nuclear
        membranes), or one whose other side is not exactly one configured volume.
        """
        term = normalize_go_id(go_id)
        if term not in self.graph or term == MEMBRANE:
            return None
        if MEMBRANE not in self._ancestors(term):
            return None
        faces = self._faces(term, None)
        if set(faces) != {"cytoplasmic", "lumenal"}:
            return None
        other = faces["lumenal"]
        inside = self._volume(faces["cytoplasmic"])
        outside = self._volume(term if other == ENCLOSED else other)
        if len(inside) != 1 or len(outside) != 1 or inside == outside:
            return None
        return inside[0], outside[0]

    def _call(
        self,
        term: str,
        faces: Mapping[str, str],
        accession: str,
        gene: str,
        sl_id: str,
    ) -> tuple[str | None, str]:
        proteins = self.sides["proteins"]
        # Most evidence rows are unreviewed isoforms; their gene's reviewed
        # entries carry the topology.
        accessions = (
            [accession]
            if accession in proteins
            else self.sides["genes"].get(gene.split(".")[0], [])
        )
        ancestors = self._ancestors(term)
        secretory = any(root in ancestors for root in SECRETORY)
        calls = {}
        for item in accessions:
            side, rule = call_side(
                proteins[item], faces, sl_id=sl_id, secretory=secretory
            )
            if side:
                calls.setdefault(side, rule)
        if len(faces) == 1:
            return next(iter(faces)), "only one face"
        if len(calls) == 1:
            return next(iter(calls.items()))
        if calls:
            return None, "reviewed entries disagree"
        extra = self.sides.get("supplementary", {}).get(gene.split(".")[0], {})
        for membrane, item in sorted(extra.items()):
            if membrane in ancestors and item["side"] in faces:
                return item["side"], item["source"]
        return None, "unknown"

    def resolve(
        self,
        raw_location: str,
        go_id: str | None,
        *,
        accession: str = "",
        gene: str = "",
        sl_id: str = "",
    ) -> dict[str, object]:
        """Like ``resolve_go_compartment``, with faces; adds ``placements``."""
        key = (raw_location, go_id, accession, gene, sl_id)
        if key not in self._cache:
            self._cache[key] = self._resolve(*key)  # type: ignore[arg-type]
        return dict(self._cache[key])

    def _resolve(
        self, raw: str, go_id: str | None, accession: str, gene: str, sl_id: str
    ) -> dict[str, object]:
        base = resolve_go_compartment(
            raw, go_id, self.graph, self.terms, None, self.aliases
        )
        term = str(base.get("go_id") or "")
        ancestors = self._ancestors(term) if term in self.graph else {}
        reached = (
            list(base.get("target_compartment_ids", []))  # type: ignore[call-overload]
            if base["status"] == "resolved"
            else []
        )
        surfaces = [item for item in reached if item in self.surfaces]
        membrane = MEMBRANE in ancestors
        if term == MEMBRANE or (base["status"] != "resolved" and not membrane):
            return base
        aliased = base.get("resolution_method") == "configured-alias"
        organelle = (
            not aliased
            and LUMEN not in ancestors
            and any(root in ancestors for root in SECRETORY)
        )
        if not (membrane or surfaces or organelle):
            return {**base, "placements": reached}

        faces = self._faces(term, surfaces[0] if surfaces else None)
        side, rule = self._call(term, faces, accession, gene, sl_id)
        evidence = {"side": side, "side_rule": rule}
        if organelle and not membrane and not surfaces:
            volumes = self._volume(CYTOSOL) if side == "cytoplasmic" else reached
            return self._result(base, volumes, [], evidence)
        if side is None:
            return self._rejected(base, "side-unknown", evidence)
        target = faces[side]
        volumes = self._volume(term if target == ENCLOSED else target)
        if not volumes:
            return self._rejected(base, "facing-compartment-not-configured", evidence)
        return self._result(base, volumes, surfaces, evidence)

    def _result(
        self,
        base: Mapping[str, object],
        volumes: list[str],
        surfaces: list[str],
        evidence: Mapping[str, object],
    ) -> dict[str, object]:
        placements = [f"{s}/{v}" for s in surfaces for v in volumes] or list(volumes)
        touched = [*surfaces, *volumes]
        return {
            **base,
            "status": "resolved",
            "reason": None,
            "target_compartment_ids": touched,
            "target_go_ids": [self.terms[item] for item in touched],
            "placements": placements,
            **evidence,
        }

    @staticmethod
    def _rejected(
        base: Mapping[str, object], reason: str, evidence: Mapping[str, object]
    ) -> dict[str, object]:
        return {
            "raw_location": base.get("raw_location"),
            "go_id": base.get("go_id"),
            "status": "rejected",
            "reason": reason,
            **evidence,
        }


__all__ = [
    "MEMBRANE_FACES",
    "Placer",
    "PlacementError",
    "call_side",
    "check_compartments",
    "compartment_types",
    "freeze_sides",
    "is_resident",
    "protein_features",
]
