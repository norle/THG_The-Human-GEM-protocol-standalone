"""Pin the validated publication reference and run the complete lung cohort."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from runpy import run_path

from thg_protocol.io.models import load_model
from thg_protocol.runtime.hashing import sha256_file, verify_artifact
from thg_protocol.workflow.runner import start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_run", type=Path)
    parser.add_argument("gct", type=Path)
    parser.add_argument("pilot_config", type=Path)
    parser.add_argument("output_run", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument(
        "--preserve-reaction",
        action="append",
        default=[],
        help="reaction ID to keep regardless of expression; may be repeated",
    )
    args = parser.parse_args()
    run = args.reference_run.resolve()
    manifest = json.loads((run / "manifest.json").read_text())
    step = manifest["steps"]["export-reference"]
    outputs = {item["role"]: item for item in step["outputs"]}
    if (
        step["status"] != "completed"
        or not {"model", "energy-validation"} <= outputs.keys()
    ):
        raise ValueError(
            "reference export and its required energy validation must finish"
        )
    for role in ("model", "energy-validation"):
        if not verify_artifact(outputs[role], run):
            raise ValueError(f"invalid reference artifact for {role}")
    checks = json.loads((run / outputs["energy-validation"]["path"]).read_text())
    if set(checks) != {"json", "xml"} or not all(r["passed"] for r in checks.values()):
        raise ValueError(
            "reference energy validation must pass on both exported formats"
        )
    reference = run / outputs["model"]["path"]
    prep = args.output_run.resolve().with_name(f"{args.output_run.name}-prep")
    prep_tool = Path(__file__).with_name("prepare_lung_expression.py")
    if not prep.exists():
        subprocess.run(
            [sys.executable, str(prep_tool), str(args.gct), str(reference), str(prep)],
            check=True,
        )
    mapping = json.loads((prep / "mapping-summary.json").read_text())
    if (
        mapping["reference_sha256"] != sha256_file(reference)
        or mapping["input_sha256"] != sha256_file(args.gct)
        or len(mapping["samples"]) != 604
    ):
        raise ValueError("prepared expression provenance does not match the cohort")
    publication = Path(__file__).resolve().parents[1]
    run_path(str(publication / "ws1/run_build.py"))["pin_solver"]()
    model = load_model(reference)
    config = json.loads(args.pilot_config.read_text())
    config["run"] = {
        "name": args.output_run.name,
        "output_dir": str(args.output_run.resolve()),
    }
    tasks = publication.parent / "files/metabolic_tasks"
    config["cell_specific"].update(
        input_model=str(reference),
        expression_file=str(prep / "expression.csv"),
        preserved_reactions=sorted(
            {r.id for r in model.boundary}
            | {model.reactions.get_by_id(i).id for i in args.preserve_reaction}
        ),
        validation_profile="cell-specific-standard",
        task_suite=str(tasks / "metabolicTasks_Full.txt"),
        task_mapping=str(tasks / "human_gem_names.json"),
    )
    args.archive.mkdir(parents=True, exist_ok=True)
    (args.archive / "lung-mapping.json").write_text(
        json.dumps(mapping, indent=2) + "\n"
    )
    config_path = args.archive / "lung-config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    output = start(config_path)
    manifest = json.loads((output / "manifest.json").read_text())
    artifacts = {
        item["role"]: item
        for item in manifest["steps"]["export-cell-specific"]["outputs"]
    }
    for role in ("validation", "gimme-sample-status"):
        record = artifacts[role]
        shutil.copy2(output / record["path"], args.archive / Path(record["path"]).name)
    validation = json.loads((output / artifacts["validation"]["path"]).read_text())
    names = (
        "source_reaction_count",
        "retained_reaction_count",
        "removed_reaction_count",
    )
    result = {
        **{name: validation[name] for name in names},
        "successful_samples": sum(
            row["status"] == "passed" for row in validation["gimme_samples"]
        ),
        "input_samples": len(mapping["samples"]),
        "source_model_checksum": sha256_file(reference),
        "validation_status": validation["status"],
        "run": str(output),
        "artifacts": artifacts,
    }
    (args.archive / "lung-result.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
