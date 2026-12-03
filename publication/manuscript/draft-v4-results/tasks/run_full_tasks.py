"""Run the Full metabolic task suite on a reference, as the cell-specific
validation does (same loader, mapping, runner and pinned solver).

Usage, from the repo root:
    python run_full_tasks.py MODEL_JSON TASK_SUITE TASK_MAPPING OUT_JSON
"""

import json
import sys
from runpy import run_path

sys.path.insert(0, "src")
run_path("publication/ws1/run_build.py")["pin_solver"]()

from thg_protocol.io.models import load_model  # noqa: E402
from thg_protocol.raven_tasks import load_task_input  # noqa: E402
from thg_protocol.tasks import run_task_suite  # noqa: E402


def main(model_path, suite_path, mapping_path, out_path):
    model = load_model(model_path)
    suite = load_task_input(suite_path, model, mapping=mapping_path)
    result = run_task_suite(model, suite)
    with open(out_path, "w") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(result["counts"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
