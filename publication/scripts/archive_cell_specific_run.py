"""Archive a finished cell-specific run the way run_lung_expression.py does.

Copies the validation report, per-sample GIMME status, model diff and, when
the run applied pathways, the pathway report, then writes ``lung-result.json``
with the reaction counts, sample counts and the run's artifact records.

Usage:
    python publication/scripts/archive_cell_specific_run.py RUN_DIR ARCHIVE_DIR
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.run / "manifest.json").read_text())
    steps = manifest["steps"]
    artifacts = {
        item["role"]: item for item in steps["export-cell-specific"]["outputs"]
    }
    args.archive.mkdir(parents=True, exist_ok=True)
    for role in ("validation", "gimme-sample-status", "model-diff"):
        record = artifacts[role]
        source = args.run / record["path"]
        if sha256_file(source) != record["sha256"]:
            raise ValueError(f"{role} does not match its manifest checksum")
        shutil.copy2(source, args.archive / Path(record["path"]).name)
    if "apply-pathways" in steps:
        for item in steps["apply-pathways"]["outputs"]:
            if item["path"].endswith("pathway-report.json"):
                shutil.copy2(args.run / item["path"], args.archive)
    config = json.loads((args.run / "config.snapshot.json").read_text())[
        "cell_specific"
    ]
    validation = json.loads((args.run / artifacts["validation"]["path"]).read_text())
    names = (
        "source_reaction_count",
        "retained_reaction_count",
        "removed_reaction_count",
    )
    samples = validation["gimme_samples"]
    result = {
        **{name: validation[name] for name in names},
        "successful_samples": sum(row["status"] == "passed" for row in samples),
        "input_samples": len(samples),
        "source_model_checksum": sha256_file(config["input_model"]),
        "validation_status": validation["status"],
        "run": str(args.run.resolve()),
        "artifacts": artifacts,
    }
    out = args.archive / "lung-result.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
