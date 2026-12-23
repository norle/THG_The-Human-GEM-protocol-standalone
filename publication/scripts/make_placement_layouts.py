"""Write the compartment layouts of the placement screen.

Usage, from the repository root:
    PYTHONPATH=src python publication/scripts/make_placement_layouts.py \\
        --go-obo publication/ws2/hpa/go/go-basic.obo --server-root DIR

Each layout becomes ``publication/ws1/placement/<layout>/`` with

* ``config.json``: the v8 build with this layout's compartments, types, side
  evidence and catalogues (paths under ``--server-root``);
* ``membranes.json``: UniProt membrane -> (cytosolic, other) compartment for
  the transporter catalogue, derived from GO by the placement rule;
* ``links.json``: the declared passages (``gapfill.links``).
"""

import argparse
import gzip
import json
from pathlib import Path

from thg_protocol.curation.go import parse_obo
from thg_protocol.curation.placement import Placer
from thg_protocol.gapfill.rhea_enzyme_catalogue import _sl_to_go

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "publication/ws1/placement"

BASE = {
    "c": ("cytosol", "GO:0005829"),
    "e": ("extracellular", "GO:0005576"),
    "g": ("golgi apparatus", "GO:0005794"),
    # Human-GEM's "inner mitochondria" holds the pumped protons: it is the
    # intermembrane space, not the inner membrane.
    "i": ("inner mitochondria", "GO:0005758"),
    "l": ("lysosome", "GO:0005764"),
    "m": ("mitochondria", "GO:0005739"),
    "n": ("nucleus", "GO:0005634"),
    "r": ("endoplasmic reticulum", "GO:0005783"),
    "x": ("peroxisome", "GO:0005777"),
}
#: Cytoplasm as such means cytosol; the nuclear envelope lumen is ER lumen.
ALIASES = {"GO:0005737": "c", "GO:0005641": "r"}
EXTRA = {
    "v": ("vesicle", "GO:0031982"),
    "d": ("lipid droplet", "GO:0005811"),
    "a": ("cell membrane", "GO:0005886"),
    "o": ("endosome", "GO:0005768"),
    "k": ("caveola", "GO:0005901"),
}
LAYOUTS = {
    "run0-baseline": "",
    "run1-vesicle-droplet": "vd",
    "run2-cell-membrane": "vda",
    "run3-all-candidates": "vdaok",
}

#: Lipids of a bilayer: phospholipids, sphingolipids, sterols, GPI anchors.
#: Lipoprotein, bile and blood pools, CoA thioesters and the water-soluble
#: glycerophosphodiesters are not in the membrane.
NOT_RESIDENT = [
    r"coa\b",
    r"^sn-glycer",
    r"^glycerophospho",
    r"^fatty acid",
    r"chylomicron|[vhl]dl\b|bile|blood|plasma|extracellular",
]
MEMBRANE_LIPIDS = {
    "lipidmaps": ["LMGP", "LMSP", "LMST01", "LMGL02"],
    "names": [
        r"phosphatidyl",
        # Any acyl, alkyl or alkenyl chain on a glycerophosphate.
        r"(yl|lyso)[\w)(:\]-]*-sn-glycero(l )?-?3-((di)?phosph|cytidine)",
        r"^acylglycerone-phosphate$",
        r"^(PC|PE|PS|PI|PG|CL|SM|PE-PS|PE-NME|PPE-NME2)(-LD|-CL)? pool$",
        r"^[12]-(\(1-alkenyl\)|acyl)-(PE|PC|PS|PI) pool$",
        r"^2-acyl-1-\(1-alkenyl\)-sn-glycero-3-phosphate$",
        r"ceramide|cer\b|sphing|ganglioside|globoside|cholesta-",
        r"^G[ADMTQP]\d[a-c]?\b",
        r"glycophosphatidylinositol|^cholesterol$|1,2-di.*-sn-glycerol$",
        r"yl\)?-2-.*yl\)?-sn-glycerol$|sulfatide",
    ],
    # Sterol esters belong to droplets and lipoproteins, not to a bilayer.
    "not_names": [*NOT_RESIDENT, r"cholesteryl"],
}
DROPLET_LIPIDS = {
    "lipidmaps": [*MEMBRANE_LIPIDS["lipidmaps"], "LMGL"],
    "names": [
        *MEMBRANE_LIPIDS["names"],
        r"^TAG|triacyl|diacylglycerol|monoacylglycerol|acyl-?glycerol",
        r"cholesterol.?ester|cholesteryl|retinyl|(oyl|cyl)\)?-?(sn-)?glycerol$",
    ],
    "not_names": NOT_RESIDENT,
}
TYPES = {
    "a": {"type": "surface", "residents": MEMBRANE_LIPIDS},
    "k": {"type": "surface", "residents": MEMBRANE_LIPIDS},
    # A droplet has no lumen: its proteins face the cytosol.
    "d": {
        "type": "surface",
        "residents": DROPLET_LIPIDS,
        "faces": {"cytoplasmic": "GO:0005829"},
    },
}
CONNECTIONS = {
    "": ["cg", "cl", "cm", "cn", "cr", "cx", "el", "im", "ci"],
    "v": ["cv", "rv"],
    "d": ["cd", "dr"],
    "a": ["ac", "ae", "ar"],
    "o": ["co", "eo", "lo"],
    "k": ["ak", "ck"],
}
JOINT_CONNECTIONS = {"va": "av", "vo": "ov"}
PORIN = {
    "between": ["c", "i"],
    "species": "all",
    # Protons stay out: free passage would let the cytosol's proton symports
    # short-circuit the ATP synthase. Links that carry them indirectly are
    # dropped by ``gapfill.links.drop_energy_links``.
    "exclude": [
        r"^H\+$",
        r"protein|peptide|tRNA|cytochrome|histone|glycan",
        r"ubiquino|dolich",
        *MEMBRANE_LIPIDS["names"],
        r"\bpool\b",
    ],
    "reason": "VDAC porins of the outer mitochondrial membrane",
}


def lipid_link(surface: str) -> dict:
    return {
        "between": ["r", "g", "c", surface],
        "species": "residents",
        "reason": "lipid supply from the ER by vesicle flow and transfer proteins",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--go-obo", type=Path, required=True)
    parser.add_argument("--server-root", required=True)
    args = parser.parse_args()
    graph = parse_obo(args.go_obo.read_text(encoding="utf-8"))
    sides = json.loads((OUT / "membrane-sides.json").read_text())
    template = json.loads((ROOT / "publication/ws1/v8-reference-rigs.json").read_text())
    old_root = "/home/rmui0001/thg-standalone"
    sl_to_go = _sl_to_go(
        ROOT / "publication/ws1/rhea-enzymes/uniprot-locations-sl-go-2026-12-11.tsv"
    )
    transporters = json.loads(
        gzip.decompress(
            (
                ROOT / "publication/ws1/rhea/uniprot-human-transport-2026_04.json.gz"
            ).read_bytes()
        )
    )["results"]
    locations = {
        item["location"]["value"]: item["location"].get("id", "")
        for entry in transporters
        for comment in entry.get("comments", [])
        for item in comment.get("subcellularLocations", [])
    }
    for name, extra in LAYOUTS.items():
        chosen = {**BASE, **{key: EXTRA[key] for key in extra}}
        terms = {key: go for key, (_, go) in sorted(chosen.items())}
        types = {key: TYPES[key] for key in sorted(extra) if key in TYPES}
        placer = Placer(graph, terms, aliases=ALIASES, types=types, sides=sides)
        membranes = {
            location: found.pop()
            for location, sl_id in sorted(locations.items())
            if len(
                found := {
                    pair
                    for go_id in sl_to_go.get(sl_id, [])
                    if (pair := placer.transport_sides(go_id))
                }
            )
            == 1
        }
        # Human-GEM writes mitochondrial carriers between cytosol and matrix.
        membranes["Mitochondrion inner membrane"] = ("c", "m")
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        config = json.loads(json.dumps(template).replace(old_root, args.server_root))
        config["beta2"].update(
            compartments={key: label for key, (label, _) in sorted(chosen.items())},
            compartment_go_terms=terms,
            compartment_go_aliases=ALIASES,
            membrane_sides=(
                f"{args.server_root}/publication/ws1/placement/membrane-sides.json"
            ),
        )
        if types:
            config["beta2"]["compartment_types"] = types
        catalogues = f"{args.server_root}/publication/ws1/placement/{name}"
        pairs = [pair for key in ("", *extra) for pair in CONNECTIONS[key]]
        pairs += [
            pair for keys, pair in JOINT_CONNECTIONS.items() if set(keys) <= set(extra)
        ]
        config["gapfill"].update(
            allowed_connections=sorted(sorted(pair) for pair in pairs),
            rhea_enzyme_catalogue=f"{catalogues}/rhea-enzymes.json",
            rhea_catalogue=f"{catalogues}/rhea-transports.json",
        )
        config["run"] = {
            "name": name,
            "output_dir": f"{args.server_root}/runs/{name}",
        }
        for file, value in (
            ("config.json", config),
            ("membranes.json", membranes),
            ("links.json", [PORIN, *(lipid_link(k) for k in sorted(types))]),
        ):
            (folder / file).write_text(json.dumps(value, indent=2) + "\n")
        print(name, "".join(sorted(chosen)), len(membranes), "transporter membranes")


if __name__ == "__main__":
    main()
