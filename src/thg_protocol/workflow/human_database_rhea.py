"""Reference stage: place the Human Database (Rhea enzyme reactions).

Enabled when ``gapfill.rhea_enzyme_catalogue`` is set. Takes the β2 export
after the β2 gate, adds the curated ChEBI cross-references in
``gapfill.rhea_chebi_additions`` (if set), places the experimentally
supported human Rhea enzyme reactions with ``place_rhea_reactions`` and gates
the additions over ``gapfill.energy_assay_compartments`` (``"all"`` if
unset). ``add-rhea-transports`` then starts from this model.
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

SOURCE_STAGE = "export-beta2"


def _section(config: Any) -> Mapping[str, Any]:
    value = getattr(config, "sections", {}).get("gapfill", {})
    return value if isinstance(value, Mapping) else {}


def _compartment_types(config: Any) -> Any:
    beta2 = getattr(config, "sections", {}).get("beta2", {})
    return beta2.get("compartment_types") if isinstance(beta2, Mapping) else None


def _file_sha256(value: object) -> str | None:
    return (
        sha256_file(Path(value))
        if isinstance(value, str) and Path(value).is_file()
        else None
    )


class HumanDatabaseRheaStage:
    implementation_version = 1
    id = "add-human-database"
    dependencies = ("gate-beta2",)
    kind = "mutation"

    def enabled(self, config: Any) -> bool:
        return bool(_section(config).get("rhea_enzyme_catalogue"))

    def fingerprint_data(self, context: StageContext) -> Mapping[str, object]:
        section = _section(context.config)
        return {
            "stage": self.id,
            "version": self.implementation_version,
            "catalogue_sha256": _file_sha256(section.get("rhea_enzyme_catalogue")),
            "chebi_additions_sha256": _file_sha256(section.get("rhea_chebi_additions")),
            "energy_assay_compartments": section.get(
                "energy_assay_compartments", "all"
            ),
            "solver": section.get("solver"),
            **(
                {"compartment_types": types}
                if (types := _compartment_types(context.config))
                else {}
            ),
            "dependencies": dependency_hashes(
                context, (*self.dependencies, SOURCE_STAGE)
            ),
        }

    def run(self, context: StageContext, work_dir: Path) -> StageResult:
        from thg_protocol.gapfill.rhea import add_chebi_crossrefs, place_rhea_reactions
        from thg_protocol.gapfill.solvers import default_solver, resolve_solver

        section = _section(context.config)
        gate = json.loads(
            dependency_path(context, "gate-beta2", "gate").read_text(encoding="utf-8")
        )
        if gate.get("status") not in {"passed", "warning"}:
            raise ValueError("β2 gate did not pass")
        source = dependency_path(context, SOURCE_STAGE, "model")
        catalogue_path = Path(str(section["rhea_enzyme_catalogue"]))
        catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
        additions_path = section.get("rhea_chebi_additions")
        with default_solver(resolve_solver(section.get("solver"))):
            model = load_model(source)
            chebi_added = (
                add_chebi_crossrefs(
                    model,
                    json.loads(Path(str(additions_path)).read_text(encoding="utf-8")),
                )
                if additions_path
                else None
            )
            report = place_rhea_reactions(
                model,
                catalogue,
                energy_compartments=section.get("energy_assay_compartments", "all"),
                compartment_types=_compartment_types(context.config),
            )
        if chebi_added is not None:
            report["chebi_additions"] = {
                "path": str(additions_path),
                "sha256": sha256_file(Path(str(additions_path))),
                "metabolites": chebi_added,
            }
        report["source"] = {"stage": SOURCE_STAGE, "sha256": sha256_file(source)}
        report["catalogue"] = {
            "path": str(catalogue_path),
            "sha256": sha256_file(catalogue_path),
        }
        output = work_dir / "human-database.json"
        save_json(model, output)
        return StageResult(
            (
                ("model", output),
                (
                    "report",
                    dump_json(work_dir / "human-database-placement.json", report),
                ),
            ),
            dict(report["counts"]),
        )

    def validate(self, result: StageResult) -> None:
        if not result.outputs or any(not path.is_file() for _, path in result.outputs):
            raise ValueError(f"stage '{self.id}' did not produce complete artifacts")


__all__ = ["HumanDatabaseRheaStage"]
