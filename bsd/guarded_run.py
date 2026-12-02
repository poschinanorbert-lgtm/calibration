"""Run an existing test module/script with the DB guard on, so any attempt to open spine.db/calib.db for writing fails loudly.
Usage (repo root, venv python):  python -m bsd.guarded_run m01.test_v23        (module, run via unittest)
                                  python -m bsd.guarded_run test_ct.py          (script with a __main__ block)
Exit code is the test run's. Never writes the DB itself."""
import os, runpy, sys, unittest
from bsd import dbguard


def main(target):
    dbguard.install()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(root)
    if root not in sys.path:
        sys.path.insert(0, root)
    if target.endswith(".py"):
        sys.argv = [target]
        runpy.run_path(os.path.join(root, target), run_name="__main__")
    else:
        sys.argv = ["unittest", "-v", target]
        unittest.main(module=None, argv=["unittest", "-v", target])


if __name__ == "__main__":
    main(sys.argv[1])