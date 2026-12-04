"""Run any THG workflow with the pinned native Gurobi settings of run_build.py.

Usage: python publication/ws1/run_pinned.py WORKFLOW CONFIG
"""

import sys
from runpy import run_path

if __name__ == "__main__":
    run_path("publication/ws1/run_build.py")["pin_solver"]()
    from thg_protocol.workflow.cli import main

    sys.argv = ["thg-run", sys.argv[1], sys.argv[2], "-v"]
    raise SystemExit(main())
