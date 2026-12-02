"""Read-only fingerprint of a table: row count + sha256 of its rows in primary-key order (JSON, sorted).
Usage: python -m bsd.dbfingerprint <db path> [table ...]   (default table: trial_log). Opens with mode=ro; writes nothing."""
import hashlib, json, sqlite3, sys


def fingerprint(db_path, table="trial_log"):
    uri = "file:" + db_path.replace("\\", "/") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = [list(r) for r in con.execute('SELECT * FROM "%s"' % table)]
    finally:
        con.close()
    rows.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
    h = hashlib.sha256(json.dumps(rows, sort_keys=True, default=str, ensure_ascii=True).encode("utf-8")).hexdigest()
    return len(rows), h


if __name__ == "__main__":
    db = sys.argv[1]
    for t in (sys.argv[2:] or ["trial_log"]):
        n, h = fingerprint(db, t)
        print("%s %s rows=%d sha256=%s" % (db, t, n, h))