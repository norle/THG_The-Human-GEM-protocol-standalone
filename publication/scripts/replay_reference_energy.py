"""Fork a checksum-verified Build B run and rerun energy-sensitive stages."""

import argparse
import json
import shutil
from pathlib import Path
from runpy import run_path

from thg_protocol.runtime.hashing import sha256_file, sha256_json
from thg_protocol.runtime.stage import StageContext
from thg_protocol.workflow.config import load_workflow_config, workflow_config_to_dict
from thg_protocol.workflow.reference import REFERENCE_STAGES
from thg_protocol.workflow.runner import start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    run_path(str(Path(__file__).resolve().parents[1] / "ws1/run_build.py"))[
        "pin_solver"
    ]()
    archive, destination = args.archive.resolve(), args.destination.resolve()
    if destination.exists():
        start(args.config)
        return
    old = load_workflow_config(archive / "config.snapshot.json")
    original = json.loads((archive / "manifest.json").read_text())
    if original["overall_status"] != "completed":
        raise ValueError("expected a completed reference run")
    for stage in original["steps"].values():
        for item in stage.get("outputs", []):
            if sha256_file(archive / item["path"]) != item["sha256"]:
                raise ValueError(f"archive checksum mismatch: {item['path']}")
    shutil.copytree(
        archive, destination, ignore=shutil.ignore_patterns(".tmp", ".lock")
    )
    snapshot = destination / "config.snapshot.json"
    manifest_path = destination / "manifest.json"
    raw = workflow_config_to_dict(old)
    raw["run"].update(name=destination.name, output_dir=str(destination))
    snapshot.write_text(json.dumps(raw, indent=2) + "\n")
    new = load_workflow_config(snapshot)
    manifest = json.loads(manifest_path.read_text())
    manifest.update(
        run_id=destination.name, config_sha256=sha256_json(workflow_config_to_dict(new))
    )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    old_context = StageContext(old, archive, original)
    new_context = StageContext(new, destination, manifest)
    for stage in REFERENCE_STAGES:
        entry = manifest["steps"][stage.id]
        if entry["status"] != "completed":
            continue
        previous = stage.fingerprint_data(old_context)
        upstream = previous.get("upstream", {}).get("reference", {})
        if upstream.get("run_dir") != str(archive):
            continue
        if sha256_json(previous) != entry["fingerprint"]:
            continue
        current = stage.fingerprint_data(new_context)
        upstream["run_dir"] = str(destination)
        if previous == current:
            entry["fingerprint"] = sha256_json(current)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    raw["gapfill"]["require_energy_cycle_gate"] = True
    args.config.write_text(json.dumps(raw, indent=2) + "\n")
    start(args.config)


if __name__ == "__main__":
    main()
