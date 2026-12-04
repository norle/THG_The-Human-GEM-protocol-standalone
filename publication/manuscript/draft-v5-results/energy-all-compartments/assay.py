"""Assay energy-generating cycles in every compartment of one or more models.

Each model is loaded in its own process with the pinned Gurobi settings
(``publication/ws1/run_build.py``) and assayed with
``energy_generating_cycles(model, compartments="all")``. The full results go to
``OUT_DIR/<label>.json`` and a per-compartment summary to ``OUT_DIR/summary.json``.

Usage, from the repo root:
    python assay.py OUT_DIR label=path [label=path ...]
"""

import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from runpy import run_path


def assay(label, path, out_dir):
    sys.path.insert(0, "src")
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.analysis.leakage import energy_generating_cycles
    from thg_protocol.validation import load_model

    start = time.time()
    model = load_model(path)
    result = energy_generating_cycles(model, compartments="all")
    result.pop("candidates", None)
    (Path(out_dir) / f"{label}.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, default=str) + "\n"
    )
    complete = all(row["maximum"] is not None for row in result["assays"])
    return {
        "label": label,
        "path": str(path),
        "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        "seconds": round(time.time() - start, 1),
        "requested": len(result["requested"]),
        "assays": len(result["assays"]),
        "all_assays_solved": complete,
        "ambiguous": sorted(result["ambiguous"]),
        "cycles": result["cycles"],
        "by_compartment": result["by_compartment"],
    }


def main():
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [item.split("=", 1) for item in sys.argv[2:]]
    with ProcessPoolExecutor(max_workers=len(jobs)) as pool:
        futures = [pool.submit(assay, label, path, out_dir) for label, path in jobs]
        summary = [future.result() for future in futures]
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    for row in summary:
        print(row["label"], row["seconds"], "s, cycles:", row["cycles"] or "none")


if __name__ == "__main__":
    main()
