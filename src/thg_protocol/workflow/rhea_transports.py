"""Reference stage: place reviewed human Rhea transports before PTR gapfill.

Off unless ``gapfill.rhea_before_ptr`` is true. Takes the gapfill source model
(Human Database integration if it ran, else the β2 export) after the β2 gate,
adds the curated ChEBI cross-references in ``gapfill.rhea_chebi_additions``
(if set), places ``gapfill.rhea_catalogue`` with ``place_rhea_transports`` and gates the
additions over ``gapfill.energy_assay_compartments`` (``"all"`` if unset).
``load-gapfill-source`` then starts from this model.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from thg_protocol.io.models import load_model, save_json
from thg_protocol.runtime.hashing import sha256_file
from thg_protocol.runtime.stage import (
    StageContext,
    StageResult,
    dependency_hashes,
    dependency_path,
    dump_json,
)


def _section(config: Any) -> Mapping[str, Any]:
    value = getattr(config, "sections", {}).get("gapfill", {})
    return value if isinstance(value, Mapping) else {}


class RheaTransportStage:
    implementation_version = 1
    id = "add-rhea-transports"
    dependencies = ("gate-beta2", "integrate-human-database")
    kind = "mutation"

    def enabled(self, config: Any) -> bool:
        return bool(_section(config).get("rhea_before_ptr", False))

    def fingerprint_data(self, context: StageContext) -> Mapping[str, object]:
        section = _section(context.config)
        catalogue = section.get("rhea_catalogue")
        additions = section.get("rhea_chebi_additions")
        return {
            "stage": self.id,
            "version": self.implementation_version,
            "catalogue_sha256": sha256_file(Path(catalogue))
            if isinstance(catalogue, str) and Path(catalogue).is_file()
            else None,
            "energy_assay_compartments": section.get(
                "energy_assay_compartments", "all"
            ),
            "solver": section.get("solver"),
            "dependencies": dependency_hashes(context, self.dependencies),
            **(
                {"chebi_additions_sha256": sha256_file(Path(additions))}
                if isinstance(additions, str)
                else {}
            ),
        }

    def run(self, context: StageContext, work_dir: Path) -> StageResult:
        from thg_protocol.gapfill.rhea import (
            add_chebi_crossrefs,
            place_rhea_transports,
        )
        from thg_protocol.gapfill.solvers import default_solver, resolve_solver

        section = _section(context.config)
        gate = json.loads(
            dependency_path(context, "gate-beta2", "gate").read_text(encoding="utf-8")
        )
        if gate.get("status") not in {"passed", "warning"}:
            raise ValueError("β2 gate did not pass")
        steps = context.manifest.get("steps", {})
        integrated = steps.get("integrate-human-database", {})
        source_stage = (
            "integrate-human-database"
            if isinstance(integrated, Mapping)
            and integrated.get("status") == "completed"
            else "export-beta2"
        )
        source = dependency_path(context, source_stage, "model")
        catalogue_path = Path(str(section["rhea_catalogue"]))
        catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
        with default_solver(resolve_solver(section.get("solver"))):
            model = load_model(source)
            additions_path = section.get("rhea_chebi_additions")
            chebi_added = (
                add_chebi_crossrefs(
                    model,
                    json.loads(Path(str(additions_path)).read_text(encoding="utf-8")),
                )
                if additions_path
                else None
            )
            report = place_rhea_transports(
                model,
                catalogue,
                energy_compartments=section.get("energy_assay_compartments", "all"),
            )
        if chebi_added is not None:
            report["chebi_additions"] = {
                "path": str(additions_path),
                "sha256": sha256_file(Path(str(additions_path))),
                "metabolites": chebi_added,
            }
        report["source"] = {
            "stage": source_stage,
            "sha256": sha256_file(source),
        }
        report["catalogue"] = {
            "path": str(catalogue_path),
            "sha256": sha256_file(catalogue_path),
        }
        output = work_dir / "rhea-augmented.json"
        save_json(model, output)
        return StageResult(
            (
                ("model", output),
                ("report", dump_json(work_dir / "rhea-placement.json", report)),
            ),
            dict(report["counts"]),
        )

    def validate(self, result: StageResult) -> None:
        if not result.outputs or any(not path.is_file() for _, path in result.outputs):
            raise ValueError(f"stage '{self.id}' did not produce complete artifacts")


__all__ = ["RheaTransportStage"]
