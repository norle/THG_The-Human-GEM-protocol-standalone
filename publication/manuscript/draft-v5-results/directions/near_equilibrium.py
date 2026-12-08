"""ΔrG' of the near-equilibrium and uphill UniProt directions at cellular redox ratios.

``deltag.py`` uses 1 mM for every reactant, which puts NAD(P)+ and NAD(P)H at a
1:1 ratio. In cells the free ratios are far from 1:1, so for the reactions that
``deltag.py`` calls uncertain or unfavourable this script recomputes ΔrG' in the
curated direction with literature free-cofactor ratios and 1 mM for everything
else (dissolved CO2 1.2 mM):

  cytosol, ER, peroxisome  NADPH/NADP+ = 100   NAD+/NADH = 700
  mitochondria             NADPH/NADP+ = 100   NAD+/NADH = 8

(Veech et al. 1969, Biochem J 115:609; Williamson et al. 1967, Biochem J
103:514.) The ER and peroxisome have no well-measured free ratios; cytosolic
values are used for them. Writes CSV to OUT_CSV.

Run in the ``equilibrator`` env, from the repo root:
    python near_equilibrium.py beta1-curation.json curated-deltag.csv \
        BETA1_MODEL_JSON OUT_CSV
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from equilibrator_api import Q_, ComponentContribution, Reaction

sys.path.insert(0, str(Path(__file__).parent))

from deltag import PROTON, compound  # noqa: E402

MILLIMOLAR = Q_(1, "mM")
CYTOSOLIC = {
    "MNXM6": Q_(100, "uM"),  # NADPH
    "MNXM5": Q_(1, "uM"),  # NADP+
    "MNXM8": Q_(700, "uM"),  # NAD+
    "MNXM10": Q_(1, "uM"),  # NADH
    "MNXM13": Q_(1.2, "mM"),  # CO2
}
MITOCHONDRIAL = {**CYTOSOLIC, "MNXM8": Q_(800, "uM"), "MNXM10": Q_(100, "uM")}


def main():
    report = json.loads(Path(sys.argv[1]).read_text())
    verdicts = {
        row["reaction"]: row for row in csv.DictReader(open(sys.argv[2], newline=""))
    }
    model = json.loads(Path(sys.argv[3]).read_text())
    out = Path(sys.argv[4])
    metabolites = {item["id"]: item for item in model["metabolites"]}
    reactions = {item["id"]: item for item in model["reactions"]}
    cc = ComponentContribution()
    cache = {}
    rows = []
    for change in report["applied"]:
        identifier = change["reaction"]
        if verdicts[identifier]["verdict"] not in ("uncertain", "unfavourable"):
            continue
        reaction = reactions[identifier]
        sign = -1 if change["reoriented"] else 1
        stoichiometry = defaultdict(float)
        found = {}
        compartment = None
        for met_id, coefficient in reaction["metabolites"].items():
            metabolite = metabolites[met_id]
            compartment = metabolite["compartment"]
            annotation = metabolite.get("annotation", {})
            mnx = annotation.get("metanetx.chemical")
            mnx = mnx[0] if isinstance(mnx, list) else mnx
            if mnx in PROTON:
                continue
            key, item = compound(cc, annotation, cache)
            stoichiometry[key] += sign * coefficient
            found[key] = (item, mnx)
        levels = MITOCHONDRIAL if compartment == "m" else CYTOSOLIC
        equation = Reaction({found[k][0]: v for k, v in stoichiometry.items()})
        for item, mnx in found.values():
            if item.inchi_key != "XLYOFNOQVPJJNP-UHFFFAOYSA-N":  # not water
                equation.set_abundance(item, levels.get(mnx, MILLIMOLAR))
        cellular = cc.dg_prime(equation)
        evidence = change["evidence"]["uniprot"]
        rows.append(
            {
                "reaction": identifier,
                "compartment": compartment,
                "name": verdicts[identifier]["name"],
                "curated_equation": verdicts[identifier]["curated_equation"],
                "dGm_prime_kJ_mol": verdicts[identifier]["dGm_prime_kJ_mol"],
                "dG_prime_cellular_kJ_mol": round(cellular.value.m_as("kJ/mol"), 1),
                "sigma_kJ_mol": round(cellular.error.m_as("kJ/mol"), 1),
                "rhea": ";".join(evidence),
                "uniprot": ";".join(
                    f"{accession}:{','.join(value['evidence'])}"
                    for proteins in evidence.values()
                    for accession, value in proteins.items()
                ),
            }
        )
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(
            row["reaction"],
            row["compartment"],
            row["dGm_prime_kJ_mol"],
            "->",
            row["dG_prime_cellular_kJ_mol"],
            row["sigma_kJ_mol"],
            row["name"][:50],
        )


if __name__ == "__main__":
    main()
