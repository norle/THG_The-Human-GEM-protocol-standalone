"""Reference stage: curate reaction directions before β2 expansion.

Runs on the β1 export so that β2 copies inherit the curated directions. Off
unless ``reference.direction_curation`` is configured. Every change is gated:
biomass and, when ``task_suite`` is set, every task that passed before must
still pass, or the change that breaks it is reverted.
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

#: Optimum below which the objective counts as infeasible (``FLUX_EPSILON``).
BIOMASS_MINIMUM = 1e-4
SETTINGS = frozenset(
    {"rules", "evidence_file", "task_suite", "task_mapping", "energy_assay"}
)


def _settings(config: Any) -> Mapping[str, Any] | None:
    reference = getattr(config, "sections", {}).get("reference", {})
    if not isinstance(reference, Mapping):
        return None
    value = reference.get("direction_curation")
    return value if isinstance(value, Mapping) else None


def _checker(model: Any, settings: Mapping[str, Any]):
    """Failing check IDs: ``biomass`` and task IDs; ``only`` limits the run."""
    suite = None
    if isinstance(settings.get("task_suite"), str):
        from thg_protocol.raven_tasks import load_task_input

        suite = load_task_input(
            settings["task_suite"], model, mapping=settings.get("task_mapping")
        )

    def check(model: Any, only: set[str] | None = None) -> set[str]:
        failing: set[str] = set()
        if only is None or "biomass" in only:
            value = model.slim_optimize(error_value=None)
            if value is None or value < BIOMASS_MINIMUM:
                failing.add("biomass")
        if suite is not None:
            from thg_protocol.tasks import run_tasks

            tasks = [task for task in suite.tasks if only is None or task.id in only]
            if tasks:
                report = run_tasks(model, tasks)
                failing |= {
                    str(item["id"]) for item in report["tasks"] if not item["passed"]
                }
        return failing

    return check


def _energy(model: Any) -> dict[str, Any] | None:
    try:
        from thg_protocol.analysis.leakage import energy_generating_cycles

        result = energy_generating_cycles(model, compartments="all")
    except ImportError:
        return None
    return {
        "cycles": result["cycles"],
        "by_compartment": result["by_compartment"],
        "ambiguous": sorted(result["ambiguous"]),
    }


class DirectionCurationStage:
    implementation_version = 2
    id = "curate-directions"
    dependencies = ("export-beta1",)
    kind = "mutation"

    def enabled(self, config: Any) -> bool:
        return _settings(config) is not None

    def fingerprint_data(self, context: StageContext) -> Mapping[str, object]:
        settings = dict(_settings(context.config) or {})
        files = {
            key: sha256_file(Path(settings[key]))
            for key in ("evidence_file", "task_suite", "task_mapping")
            if isinstance(settings.get(key), str) and Path(settings[key]).is_file()
        }
        return {
            "stage": self.id,
            "version": self.implementation_version,
            "settings": settings,
            "files": files,
            "solver": context.config.sections.get("gapfill", {}).get("solver"),
            "dependencies": dependency_hashes(context, self.dependencies),
        }

    def run(self, context: StageContext, work_dir: Path) -> StageResult:
        from thg_protocol.curation.directions import curate_directions
        from thg_protocol.gapfill.solvers import default_solver, resolve_solver

        settings = _settings(context.config) or {}
        evidence = None
        if isinstance(settings.get("evidence_file"), str):
            evidence = json.loads(
                Path(settings["evidence_file"]).read_text(encoding="utf-8")
            )
        solver = context.config.sections.get("gapfill", {}).get("solver")
        with default_solver(resolve_solver(solver)):
            model = load_model(dependency_path(context, "export-beta1", "model"))
            assay = settings.get("energy_assay", True)
            before = _energy(model) if assay else None
            report = curate_directions(
                model,
                rules=list(settings.get("rules", [])),
                evidence=evidence,
                check=_checker(model, settings),
            )
            report["energy_before"] = before
            report["energy_after"] = _energy(model) if assay else None
        if evidence is not None:
            report["evidence_file"] = {
                "path": str(settings["evidence_file"]),
                "sha256": sha256_file(Path(settings["evidence_file"])),
                **{
                    key: evidence.get(key)
                    for key in ("uniprot_sha256", "rhea_sha256", "rhea_release")
                },
            }
        output = work_dir / "direction-curated-beta1.json"
        save_json(model, output)
        return StageResult(
            (
                ("model", output),
                ("report", dump_json(work_dir / "direction-curation.json", report)),
            ),
            dict(report["counts"]),
        )

    def validate(self, result: StageResult) -> None:
        if not result.outputs or any(not path.is_file() for _, path in result.outputs):
            raise ValueError(f"stage '{self.id}' did not produce complete artifacts")


__all__ = ["SETTINGS", "DirectionCurationStage"]
