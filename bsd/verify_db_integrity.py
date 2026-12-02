"""DB integrity check (read-only; every DB is opened with sqlite mode=ro). Nothing is written to any database.
1. Asserts spine.db trial_log has exactly EXPECTED_TRIALS rows (657) and that its sorted-row sha256 equals the recorded one.
2. Finds every table read (FROM/JOIN) by the verdict/statistics scripts in VERDICT_SCRIPTS and fingerprints each one
   (row count + order-independent hash = sum of per-row sha256 mod 2^256, streamed, so 18M-row tables fit in memory).
3. Asserts that no verdict/statistics script reads the test-artifact audit tables exclusion_applied / revision_log_draft15,
   and lists every reader of those two tables anywhere in the repo (file:line).
Usage: python -m bsd.verify_db_integrity [--out bsd/integrity/<name>.json] [--compare <earlier.json>]
Limit: table names built at run time (f-strings, variables) are not seen by the static scan."""
import glob, hashlib, json, os, re, sqlite3, sys
from bsd.dbfingerprint import fingerprint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED_TRIALS = 657
TRIAL_LOG_SHA = "c026a8cd7ac61c90bc9129367dc9a701790cb2bf933c6c6326a5e76b31542d3f"   # bsd.dbfingerprint, recorded 2026-12-02
AUDIT_TABLES = ("exclusion_applied", "revision_log_draft15")
DBS = ("spine.db", "calib.db")
LEGACY_VERDICT = ["stats.py", "grader.py", "report.py", "baselines.py", "run_prolog.py", "sanity_checks.py", "core.py",
                  "placebo.py", "placebo_ct.py", "piotroski.py", "gates.py", "slice1b_rules.py", "slice1b_report.py",
                  "v17_report.py", "v18_report.py"]
SKIP_DIRS = ("venv", "backups", "raw", "__pycache__", "tsa", "_bsd_dbcopy")
READ = re.compile(r"(?i)\b(?:FROM|JOIN)\s+[\"`\[]?([A-Za-z_][A-Za-z0-9_]*)")


def verdict_scripts():
    s = [f for f in LEGACY_VERDICT if os.path.exists(os.path.join(ROOT, f))]
    s += sorted(os.path.relpath(p, ROOT).replace("\\", "/") for p in glob.glob(os.path.join(ROOT, "m01", "*.py"))
                if not os.path.basename(p).startswith("test_"))
    return s


def ro(db):
    return sqlite3.connect("file:%s?mode=ro" % os.path.join(ROOT, db).replace("\\", "/"), uri=True)


def tables():
    out = {}
    for db in DBS:
        c = ro(db)
        for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            out.setdefault(n, db)
        c.close()
    return out


def readers(files, names):
    hits = {}
    for f in files:
        with open(f if os.path.isabs(f) else os.path.join(ROOT, f), encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh, 1):
                for m in READ.finditer(line):
                    if m.group(1) in names:
                        hits.setdefault(m.group(1), []).append("%s:%d" % (f, i))
    return hits


def all_py():
    out = []
    for p in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if any(part in SKIP_DIRS or part.startswith("backup_") for part in rel.split("/")[:-1]):
            continue
        out.append(rel)
    return sorted(out)


def audit_mentions():
    hits = []
    for f in all_py():
        if f.startswith("bsd/"):
            continue
        with open(os.path.join(ROOT, f), encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh, 1):
                if any(t in line for t in AUDIT_TABLES):
                    hits.append("%s:%d" % (f, i))
    return hits


def stream_fp(db, table):
    c = ro(db)
    n, acc = 0, 0
    for row in c.execute('SELECT * FROM "%s"' % table):
        h = hashlib.sha256(json.dumps(row, default=repr, separators=(",", ":")).encode()).digest()
        acc = (acc + int.from_bytes(h, "big")) % (1 << 256)
        n += 1
    c.close()
    return n, "%064x" % acc


def run(out=None, compare=None):
    problems = []
    names = tables()
    vs = verdict_scripts()
    rd = readers(vs, set(names))
    n, h = fingerprint(os.path.join(ROOT, "spine.db"), "trial_log")
    if n != EXPECTED_TRIALS:
        problems.append("trial_log has %d rows, expected %d" % (n, EXPECTED_TRIALS))
    if h != TRIAL_LOG_SHA:
        problems.append("trial_log content hash changed: %s" % h)
    for t in AUDIT_TABLES:
        if t in rd:
            problems.append("verdict/statistics script reads %s: %s" % (t, rd[t]))
    fps = {}
    for t in sorted(set(rd) | {"trial_log"}):
        cnt, mh = stream_fp(names[t], t)
        fps[t] = {"db": names[t], "rows": cnt, "multiset_sha256": mh, "read_by": rd.get(t, [])}
    res = {"trial_log": {"rows": n, "sorted_sha256": h}, "verdict_scripts": vs, "tables": fps,
           "audit_table_mentions_repo_wide": audit_mentions(), "problems": problems}
    if compare:
        with open(compare, encoding="utf-8") as f:
            old = json.load(f)
        for t, v in old["tables"].items():
            now = fps.get(t)
            if now is None or (now["rows"], now["multiset_sha256"]) != (v["rows"], v["multiset_sha256"]):
                problems.append("table %s changed since %s" % (t, compare))
        res["compared_with"] = compare
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1, sort_keys=True)
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else None
    cmp_ = a[a.index("--compare") + 1] if "--compare" in a else None
    r = run(out, cmp_)
    print("trial_log rows=%d sorted_sha256=%s" % (r["trial_log"]["rows"], r["trial_log"]["sorted_sha256"]))
    for t, v in r["tables"].items():
        print("  %-24s %-9s rows=%-9d %s  read by %d site(s)" % (t, v["db"], v["rows"], v["multiset_sha256"][:16], len(v["read_by"])))
    print("audit-table mentions repo-wide:", ", ".join(r["audit_table_mentions_repo_wide"]))
    print("RESULT:", "OK" if not r["problems"] else "PROBLEMS: " + "; ".join(r["problems"]))
    sys.exit(1 if r["problems"] else 0)
