"""Reference construction report and release bundle stages."""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from thg_protocol.analysis.compare import compare_semantic_models
from thg_protocol.io.models import load_model, save_json, save_sbml
from thg_protocol.runtime.hashing import sha256_file
from thg_protocol.runtime.stage import (
    StageContext,
    StageResult,
    dependency_path,
    dump_json,
)


def _counts(model: Any) -> dict[str, int]:
    return {
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "genes": len(model.genes),
    }


def _changes(diff: Mapping[str, object]) -> dict[str, dict[str, int]]:
    raw = diff.get("diff", diff)
    return {
        kind: {
            change: (
                len(raw.get(change, {}).get(kind, []))
                if isinstance(raw, Mapping)
                else 0
            )
            for change in ("added", "removed", "changed")
        }
        for kind in ("reactions", "metabolites", "genes")
    }


def _optional_json(
    context: StageContext, stage_id: str, role: str
) -> dict[str, Any] | None:
    """An earlier stage's JSON output, or None when that stage did not write it."""
    try:
        path = dependency_path(context, stage_id, role)
    except RuntimeError:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


_ASSAY_KEYS = (
    "requested",
    "tested",
    "not_found",
    "missing_pools",
    "ambiguous",
    "unassayed_pools",
    "cycles",
    "compartments",
    "by_compartment",
)


def _verify_energy(
    config: Any, model_path: Path, sbml_path: Path, energy_path: Path
) -> None:
    """Re-assay both exports in the configured compartments (cytosol if unset)."""
    from thg_protocol import validation
    from thg_protocol.gapfill.solvers import default_solver, resolve_solver

    gapfill = config.sections["gapfill"]
    with default_solver(resolve_solver(gapfill.get("solver"))):
        validation.verify_exported_energy(
            model_path,
            sbml_path,
            energy_path,
            gapfill.get("energy_assay_compartments"),
        )


def energy_section(
    *,
    expansion_gate: Mapping[str, Any] | None,
    gapfill_gate: Mapping[str, Any] | None,
    energy_validation: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Collect the energy outcome from artifacts the run already wrote.

    The denominator (requested, tested, not found, missing and unassayed
    pools) comes from the exported JSON model's assay; nothing is recomputed.
    """
    validation = energy_validation or {}
    assay = validation.get("json", {}) if isinstance(validation, Mapping) else {}
    rejected = (expansion_gate or {}).get("rejected", {})
    return {
        **{
            key: assay.get(
                key, [] if key in {"requested", "tested", "compartments"} else {}
            )
            for key in _ASSAY_KEYS
        },
        "expansion_rejected": {
            "count": len(rejected),
            "ids": sorted(str(item) for item in rejected),
        },
        "gapfill_rejected": list((gapfill_gate or {}).get("energy_rejected", [])),
        "export_passed": {
            kind: (validation.get(kind) or {}).get("passed") for kind in ("json", "xml")
        },
    }


def _energy_markdown(energy: Mapping[str, Any]) -> list[str]:
    def listed(value: object) -> str:
        if isinstance(value, Mapping):
            items = [
                f"{key}: {', '.join(map(str, v)) if isinstance(v, list) else v}"
                for key, v in value.items()
            ]
        else:
            items = [str(item) for item in value or []]
        return "; ".join(items) if items else "none"

    lines = [
        "",
        "## Energy-generating cycles",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Targets requested | {len(energy['requested'])} |",
        f"| Pools assayed | {len(energy['tested'])} ({listed(energy['tested'])}) |",
        f"| Targets not found | {listed(energy['not_found'])} |",
        f"| Missing pool partners | {len(energy['missing_pools'])} targets |",
        f"| Ambiguous targets | {listed(list(energy['ambiguous']))} |",
        f"| Cycles in exported model | {listed(energy['cycles'])} |",
        f"| β2 copies rejected | {energy['expansion_rejected']['count']} |",
        f"| Gapfill additions rejected | {len(energy['gapfill_rejected'])} |",
        "| Export re-assay passed | "
        f"JSON {energy['export_passed']['json']}, "
        f"SBML {energy['export_passed']['xml']} |",
        "",
        "Carrier pools outside the assayed compartment (not assayed): "
        f"{listed(energy['unassayed_pools'])}.",
        "",
        "Rejected additions:",
        "",
    ]
    by_compartment = energy.get("by_compartment") or {}
    if by_compartment:
        lines[-2:-2] = [
            f"Denominator per compartment (targets of {len(energy['requested'])}):",
            "",
            "| Compartment | Tested | Not found | Missing pool partners | Cycles |",
            "|---|---:|---|---:|---:|",
            *(
                f"| {compartment} | {len(row['tested'])} | "
                + (
                    f"{len(row['not_found'])} ({', '.join(row['not_found'])})"
                    if row["not_found"]
                    else "0"
                )
                + f" | {len(row['missing_pools'])} | {len(row['cycles'])} |"
                for compartment, row in by_compartment.items()
            ),
            "",
        ]
    rejected = [
        f"- β2 copy `{item}`" for item in energy["expansion_rejected"]["ids"]
    ] + [
        f"- gapfill `{item['reaction']}` ({item['energy_metabolite']})"
        for item in energy["gapfill_rejected"]
    ]
    return lines + (rejected or ["- none"])


def _markdown(report: Mapping[str, object]) -> str:
    lines = [
        "# THG Reference Model Construction Report",
        "",
        "## Input",
        "",
        "| Metric | Count |",
        "|---|---:|",
    ]
    for key, value in report["input"]["counts"].items():
        lines.append(f"| {key.title()} | {value} |")
    for stage in report["stages"]:
        lines.extend(("", f"## {stage['id']}", "", "| Change | Count |", "|---|---:|"))
        for kind, values in stage["changes"].items():
            for change, value in values.items():
                lines.append(f"| {kind.title()} {change} | {value} |")
    lines.extend(
        (
            "",
            "## Overall",
            "",
            "| Metric | Input | Final | Net |",
            "|---|---:|---:|---:|",
        )
    )
    overall = report["overall"]
    for key, before in overall["counts_before"].items():
        after = overall["counts_after"][key]
        lines.append(f"| {key.title()} | {before} | {after} | {after - before:+d} |")
    if isinstance(report.get("energy"), Mapping):
        lines.extend(_energy_markdown(report["energy"]))
    return "\n".join(lines) + "\n"


def _diff_chain(manifest: Mapping[str, object]) -> list[tuple[str, str, str, str]]:
    """``(row, before stage, after stage, metrics stage)`` for the stage table.

    Optional stages get their own row when they completed, so direction
    curation is not counted under β2 nor Rhea placements under gapfill.
    """
    steps = manifest.get("steps", {})

    def completed(stage_id: str) -> bool:
        entry = steps.get(stage_id, {}) if isinstance(steps, Mapping) else {}
        return isinstance(entry, Mapping) and entry.get("status") == "completed"

    chain = [("beta1", "input", "export-beta1", "export-beta1")]
    last = "export-beta1"
    for name, stage_id, consumer in (
        ("directions", "curate-directions", None),
        ("beta2", "export-beta2", "always"),
        ("human-database", "integrate-human-database", None),
        ("human-database-rhea", "add-human-database", None),
        ("rhea-transports", "add-rhea-transports", None),
    ):
        if consumer or completed(stage_id):
            chain.append((name, last, stage_id, stage_id))
            last = stage_id
    chain.append(("gapfill", last, "export-gapfilled-reference", "apply-gapfill"))
    return chain


class ReferenceReportStage:
    implementation_version = 2

    def __init__(self, stage_id: str, dependencies: tuple[str, ...]) -> None:
        self.id, self.dependencies = stage_id, dependencies
        if stage_id == "export-reference":
            self.implementation_version = 3
        self.output_role, self.kind = "artifact", "analysis"

    def enabled(self, config: Any) -> bool:
        return True

    def fingerprint_data(self, context: StageContext) -> Mapping[str, object]:
        data = {
            "stage": self.id,
            "version": self.implementation_version,
            "dependencies": list(self.dependencies),
        }
        gapfill = context.config.sections.get("gapfill", {})
        if self.id == "export-reference" and gapfill.get("require_energy_cycle_gate"):
            from thg_protocol.gapfill.solvers import resolve_solver

            data["energy_solver"] = resolve_solver(gapfill.get("solver"))
        return data

    def run(self, context: StageContext, work_dir: Path) -> StageResult:
        if self.id == "summarize-reference":
            input_path = Path(str(context.config.sections["beta1"]["input_model"]))

            def model_path(stage_id: str) -> Path:
                if stage_id == "input":
                    return input_path
                return dependency_path(context, stage_id, "model")

            chain = _diff_chain(context.manifest)
            paths = [
                (name, model_path(before), model_path(after))
                for name, before, after, _ in chain
            ]
            metric_stage = {name: stage for name, _, _, stage in chain}
            final = model_path("export-gapfilled-reference")
            stages = []
            artifacts: dict[str, str] = {}
            semantic_paths: list[Path] = []
            for stage_id in (
                "export-beta1",
                "curate-directions",
                "export-beta2",
                "integrate-human-database",
                "add-rhea-transports",
                "export-gapfilled-reference",
            ):
                entry = context.manifest.get("steps", {}).get(stage_id, {})
                if isinstance(entry, Mapping):
                    for output in entry.get("outputs", []):
                        if isinstance(output, Mapping) and output.get("role") in {
                            "ledger",
                            "merge-report",
                            "model-diff",
                            "gapfill-change-ledger",
                        }:
                            artifacts[f"{stage_id}-{output['role']}"] = str(
                                output.get("path")
                            )
            for name, before_path, after_path in paths:
                before, after = load_model(before_path), load_model(after_path)
                semantic = compare_semantic_models(before, after)
                diff_path = dump_json(work_dir / f"{name}-semantic-diff.json", semantic)
                semantic_paths.append(diff_path)
                artifacts[f"{name}-semantic-diff"] = diff_path.name
                source_stage = metric_stage[name]
                entry = context.manifest.get("steps", {}).get(source_stage, {})
                metrics = entry.get("summary", {}) if isinstance(entry, Mapping) else {}
                stages.append(
                    {
                        "id": name,
                        "enabled": True,
                        "input_sha256": sha256_file(before_path),
                        "output_sha256": sha256_file(after_path),
                        "counts_before": _counts(before),
                        "counts_after": _counts(after),
                        "changes": _changes(semantic),
                        "metrics": metrics,
                    }
                )
            source, result = load_model(input_path), load_model(final)
            overall = compare_semantic_models(source, result)
            overall_path = dump_json(
                work_dir / "input-to-reference-semantic-diff.json", overall
            )
            semantic_paths.append(overall_path)
            artifacts["input-to-reference-semantic-diff"] = overall_path.name
            report = {
                "schema_version": 1,
                "workflow": "reference",
                "run": context.config.run.name,
                "input": {
                    "model_id": str(source.id),
                    "sha256": sha256_file(input_path),
                    "counts": _counts(source),
                },
                "stages": stages,
                "overall": {
                    "counts_before": _counts(source),
                    "counts_after": _counts(result),
                    "changes": _changes(overall),
                },
                "artifacts": artifacts,
                "construction_status": "complete",
                "validation_status": "not-run",
            }
            report_path = dump_json(work_dir / "reference-report.json", report)
            md_path = work_dir / "reference-report.md"
            md_path.write_text(_markdown(report), encoding="utf-8")
            return StageResult(
                (
                    ("report", report_path),
                    ("report-markdown", md_path),
                    ("overall-diff", overall_path),
                    *tuple(
                        ("semantic-diff", path)
                        for path in semantic_paths
                        if path != overall_path
                    ),
                ),
                report,
            )
        model = load_model(
            dependency_path(context, "export-gapfilled-reference", "model")
        )
        model.annotation["thg.construction_status"] = "complete"
        model.annotation["thg.validation_status"] = "not-run"
        model_path, sbml_path = (
            work_dir / "thg-reference.json",
            work_dir / "thg-reference.xml",
        )
        save_json(model, model_path)
        save_sbml(model, sbml_path)
        outputs = [("model", model_path), ("sbml", sbml_path)]
        energy_path = None
        if context.config.sections.get("gapfill", {}).get("require_energy_cycle_gate"):
            energy_path = work_dir / "reference-energy-validation.json"
            _verify_energy(context.config, model_path, sbml_path, energy_path)
            outputs.append(("energy-validation", energy_path))
        checksums = {
            stage: [item.get("sha256") for item in entry.get("outputs", [])]
            for stage, entry in context.manifest.get("steps", {}).items()
            if isinstance(entry, Mapping) and entry.get("status") == "completed"
        }
        checksums[self.id] = [sha256_file(model_path), sha256_file(sbml_path)]
        report = json.loads(
            dependency_path(context, "summarize-reference", "report").read_text(
                encoding="utf-8"
            )
        )
        if energy_path is not None:
            report["energy"] = energy_section(
                expansion_gate=_optional_json(
                    context, "apply-expansion", "energy-gate"
                ),
                gapfill_gate=_optional_json(context, "gate-gapfill", "gate"),
                energy_validation=json.loads(energy_path.read_text(encoding="utf-8")),
            )
        outputs.append(
            ("report", dump_json(work_dir / "reference-report.json", report))
        )
        markdown = work_dir / "reference-report.md"
        markdown.write_text(_markdown(report), encoding="utf-8")
        outputs.append(("report-markdown", markdown))
        for artifact in context.manifest["steps"]["summarize-reference"]["outputs"]:
            if artifact.get("role") in {"semantic-diff", "overall-diff"}:
                source = context.run_dir / str(artifact["path"])
                target = work_dir / source.name
                shutil.copy2(source, target)
                outputs.append((str(artifact["role"]), target))
        outputs.extend(
            (
                (
                    "checksums",
                    dump_json(work_dir / "reference-checksums.json", checksums),
                ),
                (
                    "provenance",
                    dump_json(
                        work_dir / "reference-provenance.json",
                        {
                            "configuration_checksum": context.manifest.get(
                                "config_sha256"
                            ),
                            "checksums": checksums,
                            "construction_status": "complete",
                            "validation_status": "not-run",
                        },
                    ),
                ),
            )
        )
        return StageResult(
            tuple(outputs),
            {"construction_status": "complete", "validation_status": "not-run"},
        )

    def validate(self, result: StageResult) -> None:
        if not result.outputs or any(not path.is_file() for _, path in result.outputs):
            raise ValueError(f"stage '{self.id}' did not produce complete artifacts")
