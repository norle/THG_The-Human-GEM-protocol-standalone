"""Build one layout up to the Rhea transports, without gap filling.

Usage, from the repository root:
    PYTHONPATH=src python publication/ws1/placement/run_screen.py CONFIG

The solver is pinned as in ``publication/ws1/run_build.py``. The run directory
is an ordinary reference run whose later stages were never registered, so a
full build of the same layout needs a new output directory. Running the same
command again resumes an interrupted screen.
"""

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_build import pin_solver  # noqa: E402

from thg_protocol.workflow import runner  # noqa: E402

LAST_STAGE = "add-rhea-transports"


FULL_DEFINITION = runner._definition


def screened(config):
    """The workflow cut after ``LAST_STAGE``, for both start and resume."""
    definition = FULL_DEFINITION(config)
    end = definition.stage_ids.index(LAST_STAGE) + 1
    return dataclasses.replace(definition, stages=definition.stages[:end])


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    pin_solver()
    runner._definition = screened
    print(runner.start(sys.argv[1]))
