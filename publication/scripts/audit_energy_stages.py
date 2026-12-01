"""Run the shared energy assay on named, checksum-pinned publication models."""

import argparse
import json
import runpy
from pathlib import Path

from thg_protocol.analysis.leakage import energy_generating_cycles
from thg_protocol.io.models import load_model
from thg_protocol.runtime.hashing import sha256_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("models", nargs="+", help="stage=path")
    args = parser.parse_args()
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "ws1/run_build.py"))[
        "pin_solver"
    ]()
    args.output.mkdir(parents=True, exist_ok=True)
    for entry in args.models:
        stage, path = entry.split("=", 1)
        model = load_model(path)
        result = energy_generating_cycles(model)
        result.update(stage=stage, path=path, sha256=sha256_file(path))
        (args.output / f"{stage}.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    main()
