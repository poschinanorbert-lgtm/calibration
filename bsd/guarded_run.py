"""Run an existing test module/script with the DB guard on, so any attempt to open the repo's spine.db/calib.db/predictions.db
for writing fails loudly.
Usage (repo root, venv python):
  python -m bsd.guarded_run m01.test_v23                 (module, run via unittest)
  python -m bsd.guarded_run test_ct.py                   (script with a __main__ block)
  python -m bsd.guarded_run --db-copy test_spine.py m01.test_v23   (same, but the code under test is pointed at ONE
                                                          TEMP COPY of spine.db and calib.db, shared by the targets
                                                          given; each target runs in its own child process; the real
                                                          files stay guarded)
--db-copy makes consistent copies with the sqlite backup API (source opened mode=ro), then redirects, without editing any
locked file: spine_db.DB and the default of spine_db.connect(path=DB) (bound at def time, so it is patched via __defaults__),
and config.DB (calib.db). The copies are deleted afterwards (keep them with --keep). Exit code is the test run's."""
import os, runpy, shutil, sqlite3, sys, tempfile, unittest
from bsd import dbguard

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COPY_DIR = os.path.join(os.path.dirname(ROOT), "_bsd_dbcopy")      # D:\Stack\_bsd_dbcopy (outside the repo)


def make_copies(names=("spine.db", "calib.db")):
    os.makedirs(COPY_DIR, exist_ok=True)
    d = tempfile.mkdtemp(prefix="run_", dir=COPY_DIR)
    out = {}
    for n in names:
        src = os.path.join(ROOT, n)
        if not os.path.exists(src):
            continue
        s = sqlite3.connect("file:%s?mode=ro" % src.replace("\\", "/"), uri=True)   # guard allows mode=ro
        dst = os.path.join(d, n)
        t = sqlite3.connect(dst)                 # a temp path: not protected
        s.backup(t); t.close(); s.close()
        out[n] = dst
    return d, out


def redirect(copies):
    sys.path.insert(0, ROOT) if ROOT not in sys.path else None
    if "spine.db" in copies:
        import spine_db
        spine_db.DB = copies["spine.db"]
        dflt = list(spine_db.connect.__defaults__)
        dflt[0] = copies["spine.db"]
        spine_db.connect.__defaults__ = tuple(dflt)
    if "calib.db" in copies:
        import config
        config.DB = copies["calib.db"]


def run_target(target):
    if target.endswith(".py"):
        sys.argv = [target]
        runpy.run_path(os.path.join(ROOT, target), run_name="__main__")
    else:
        sys.argv = ["unittest", "-v", target]
        unittest.main(module=None, argv=["unittest", "-v", target])


def main(argv):
    copy = "--db-copy" in argv
    keep = "--keep" in argv
    targets = [a for a in argv if not a.startswith("--")]
    target = targets[0]
    if copy:
        # parent: make the copies, run the tests in a child process (so every connection is closed when it ends), then delete
        import subprocess
        dbguard.install()
        d, copies = make_copies()
        print("[guarded_run] DB copies in %s: %s" % (d, ", ".join(sorted(copies))), flush=True)
        env = dict(os.environ, BSD_DB_COPY_DIR=d)
        rc = 0
        try:
            for tg in targets:                    # one copy, shared by every target given, each in its own child process
                print("[guarded_run] ==== %s ====" % tg, flush=True)
                r = subprocess.call([sys.executable, "-m", "bsd.guarded_run", tg], cwd=ROOT, env=env)
                print("[guarded_run] %s exit=%d" % (tg, r), flush=True)
                rc = rc or r
        finally:
            if not keep:
                shutil.rmtree(d)
                print("[guarded_run] copies deleted", flush=True)
        sys.exit(rc)
    dbguard.install()
    os.chdir(ROOT)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    d = os.environ.get("BSD_DB_COPY_DIR")
    if d:
        copies = {n: os.path.join(d, n) for n in ("spine.db", "calib.db") if os.path.exists(os.path.join(d, n))}
        redirect(copies)
        print("[guarded_run] code under test points at the copies in %s" % d, flush=True)
    run_target(target)


if __name__ == "__main__":
    main(sys.argv[1:])
