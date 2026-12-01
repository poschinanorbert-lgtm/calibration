"""Differential-test harness (SPEC_M01_DIFF.md section 7). Compares two output JSONs.
Deterministic fields: |a - b| <= 1e-10 (absolute, element-wise; integer fields exact).
Bootstrap fields: |a - b| <= tolerance from m01/diff_tolerances.json (pre-stated Monte Carlo tolerance).
Usage: python -m m01.diff_harness ours.json theirs.json [report.json]   (exit 0 = match, 1 = mismatch)"""
import sys, os, json, math
from m01 import config as K

HERE = os.path.dirname(os.path.abspath(__file__))
DET_VEC = ("signal", "x_strategy", "x_buyhold", "cost")
DET_SCALAR = ("sr_strategy", "sr_buyhold", "dsr", "se", "t")
DET_INT = ("b", "n_blocks", "T")
BOOT = ("ci_low", "ci_high", "p_one_sided", "lower_bound_one_sided")


def compare(a, b, tol_file=os.path.join(HERE, "diff_tolerances.json")):
    tol = json.load(open(tol_file))["bootstrap_abs_tolerance"]
    rep = dict(deterministic_tol=K.DETERMINISTIC_TOL, bootstrap_tol=tol, checks=[], ok=True)

    def add(name, diff, lim):
        ok = diff is not None and math.isfinite(diff) and diff <= lim
        rep["checks"].append(dict(field=name, max_abs_diff=diff, limit=lim, ok=ok)); rep["ok"] &= ok
    for f in DET_VEC:
        if len(a[f]) != len(b[f]):
            add(f + "(length)", float("inf"), 0); continue
        add(f, max((abs(x - y) for x, y in zip(a[f], b[f])), default=0.0), K.DETERMINISTIC_TOL)
    for f in DET_SCALAR:
        add(f, abs(a[f] - b[f]), K.DETERMINISTIC_TOL)
    for f in DET_INT:
        add(f, float(a[f] != b[f]), 0.0)
    for f in BOOT:
        add("boot." + f, abs(a["boot"][f] - b["boot"][f]), tol[f])
    return rep


if __name__ == "__main__":
    r = compare(json.load(open(sys.argv[1])), json.load(open(sys.argv[2])))
    if len(sys.argv) > 3:
        json.dump(r, open(sys.argv[3], "w"), indent=1)
    for c in r["checks"]:
        print("%-28s max|diff| %-12.3g limit %-10.3g %s" % (c["field"], c["max_abs_diff"], c["limit"], "OK" if c["ok"] else "MISMATCH"))
    print("RESULT", "MATCH" if r["ok"] else "MISMATCH")
    sys.exit(0 if r["ok"] else 1)
