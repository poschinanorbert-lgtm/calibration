"""Zip spine.db and calib.db into backups\\ (consistent copies via sqlite backup API) and keep the last 7 zips per DB."""
import os, sqlite3, zipfile, datetime as dt, glob, tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "backups")
KEEP = 7


def backup(db):
    src = os.path.join(BASE, db)
    if not os.path.exists(src):
        print("skip (missing)", db); return
    os.makedirs(OUT, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp = os.path.join(OUT, "%s.%s.tmp" % (db, stamp))
    s, d = sqlite3.connect(src), sqlite3.connect(tmp)
    s.backup(d); d.close(); s.close()
    z = os.path.join(OUT, "%s.%s.zip" % (db, stamp))
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.write(tmp, db)
    os.remove(tmp)
    with zipfile.ZipFile(z) as f:
        assert f.testzip() is None
    print("wrote", z, os.path.getsize(z))
    old = sorted(glob.glob(os.path.join(OUT, "%s.*.zip" % db)))[:-KEEP]
    for o in old:
        os.remove(o); print("rotated out", o)


if __name__ == "__main__":
    for db in ("spine.db", "calib.db"):
        backup(db)
