"""Spec v1.8: Piotroski F-score inputs, point-in-time from SEC companyfacts (10-K facts filed in each 10-K).
Each period's values come from the 10-K for that period (as originally reported); beginning-of-year assets/ROU are the
comparative instant (350-380 days before the period end) in the same 10-K. Debt uses xbrl_items.debt (debt_basis rules) and
delta-leverage needs delta_lev_allowed(arm). asc842_adjusted arm: Assets - ROU asset at the same date.
Signals (1 = good): ROA>0, CFO>0, dROA>0, CFO>NI, dLEV<0, dCR>0, shares_t <= shares_{t-1} x splits, dGM>0, dTURN>0.
Any missing input -> that signal None -> F None (no partial scores). Usage: python fscore.py (builds table fs_inputs)"""
import os, json, zipfile, datetime as dt
import xbrl_items as X

NI_TAGS = ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"]
CFO_TAGS = ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
SIGNALS = ("roa", "cfo", "droa", "accrual", "dlev", "dcr", "eq_offer", "dgm", "dturn")


def _val(facts, tags, accn, end, duration):
    t, f, why = X.first_hit(facts, tags, accn, end, duration)
    return (f["val"] if f else None), t


def prior_instant_end(facts, accn, end, tag="Assets"):
    """End date of the comparative instant (350-380 days before `end`) reported in the same accession."""
    vals = facts.get("us-gaap", {}).get(tag, {}).get("units", {}).get("USD", [])
    e = dt.date.fromisoformat(end)
    ends = {v["end"] for v in vals if v.get("accn") == accn and not v.get("start")
            and 350 <= (e - dt.date.fromisoformat(v["end"])).days <= 380}
    return ends.pop() if len(ends) == 1 else None


def dei_shares(facts, accn):
    vals = facts.get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    s = {v["val"] for v in vals if v.get("accn") == accn}
    return s.pop() if len(s) == 1 else None


def inputs(facts, accn, end):
    """All inputs of one 10-K for period `end`."""
    ni, ni_tag = _val(facts, NI_TAGS, accn, end, True)
    cfo, cfo_tag = _val(facts, CFO_TAGS, accn, end, True)
    g = X.gross_profit(facts, accn, end)
    d = X.debt(facts, accn, end)
    e1 = prior_instant_end(facts, accn, end)
    one = lambda tag, e: (_val(facts, [tag], accn, e, False)[0] if e else None)
    return dict(end=end, prior_end=e1, ni=ni, ni_tag=ni_tag, cfo=cfo, cfo_tag=cfo_tag, rev=g["revenue"], gp=g["gp"],
                assets=one("Assets", end), assets_beg=one("Assets", e1), ac=one("AssetsCurrent", end), lc=one("LiabilitiesCurrent", end),
                ltd=d["ltd"], debt_basis=d["debt_basis"], rou=one("OperatingLeaseRightOfUseAsset", end),
                rou_beg=one("OperatingLeaseRightOfUseAsset", e1), shares=dei_shares(facts, accn), equity=one("StockholdersEquity", end))


def _adj(a, rou, asc_arm):
    if a is None:
        return None
    return a - (rou if (asc_arm == "asc842_adjusted" and rou is not None and rou > 0) else 0.0)


def _div(a, b):
    return a / b if (a is not None and b not in (None, 0)) else None


def _gt(a, b):
    return None if a is None or b is None else int(a > b)


def signals(cur, prev, imp_arm="with_imputed_zero", asc_arm="raw", split_factor=1.0):
    """cur/prev: inputs() of the 10-K for t and t-1 (prev end = cur prior_end). Returns dict of the 9 signals + F."""
    s = dict.fromkeys(SIGNALS)
    if prev is None or prev["end"] != cur["prior_end"]:
        return dict(s, F=None)
    a_beg = _adj(cur["assets_beg"], cur["rou_beg"], asc_arm)
    p_beg = _adj(prev["assets_beg"], prev["rou_beg"], asc_arm)
    a_end = _adj(cur["assets"], cur["rou"], asc_arm)
    p_end = _adj(prev["assets"], prev["rou"], asc_arm)
    roa, proa = _div(cur["ni"], a_beg), _div(prev["ni"], p_beg)
    s["roa"] = _gt(roa, 0.0)
    s["cfo"] = _gt(cur["cfo"], 0.0)
    s["droa"] = _gt(roa, proa)
    s["accrual"] = _gt(cur["cfo"], cur["ni"])
    ltd_c, ltd_p = cur["ltd"], prev["ltd"]
    if imp_arm == "without_imputed_zero":
        ltd_c = None if cur["debt_basis"] == "imputed_zero" else ltd_c
        ltd_p = None if prev["debt_basis"] == "imputed_zero" else ltd_p
    if X.delta_lev_allowed(prev["debt_basis"], cur["debt_basis"], imp_arm) and None not in (a_end, a_beg, p_end, p_beg):
        lev = _div(ltd_c, (a_end + a_beg) / 2); plev = _div(ltd_p, (p_end + p_beg) / 2)
        s["dlev"] = None if lev is None or plev is None else int(lev < plev)
    s["dcr"] = _gt(_div(cur["ac"], cur["lc"]), _div(prev["ac"], prev["lc"]))
    if cur["shares"] is not None and prev["shares"] is not None:
        s["eq_offer"] = int(cur["shares"] <= prev["shares"] * split_factor)
    s["dgm"] = _gt(_div(cur["gp"], cur["rev"]), _div(prev["gp"], prev["rev"]))
    s["dturn"] = _gt(_div(cur["rev"], a_beg), _div(prev["rev"], p_beg))
    F = None if any(v is None for v in s.values()) else sum(s.values())
    return dict(s, F=F)


SCHEMA = """CREATE TABLE IF NOT EXISTS fs_inputs(cik INTEGER, accn TEXT, filing_date TEXT, report_date TEXT, prior_end TEXT,
 ni REAL, ni_tag TEXT, cfo REAL, cfo_tag TEXT, rev REAL, gp REAL, assets REAL, assets_beg REAL, ac REAL, lc REAL, ltd REAL,
 debt_basis TEXT, rou REAL, rou_beg REAL, shares REAL, equity REAL, PRIMARY KEY(cik, accn))"""
COLS = ["end", "prior_end", "ni", "ni_tag", "cfo", "cfo_tag", "rev", "gp", "assets", "assets_beg", "ac", "lc", "ltd", "debt_basis",
        "rou", "rou_beg", "shares", "equity"]


def build(day="2026-11-30"):
    import spine_db as S
    con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
    con.executescript("DROP TABLE IF EXISTS fs_inputs;" + SCHEMA)
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", day, "companyfacts.zip"))
    have = set(z.namelist())
    rows = con.execute("SELECT cik, accn, filing_date, report_date FROM sec_10k WHERE filing_date BETWEEN '2011-01-01' AND '2025-06-30' "
                       "AND report_date IS NOT NULL AND report_date != '' AND cik IN (SELECT cik FROM sec_filer WHERE sic IS NULL OR NOT "
                       "(sic BETWEEN 6000 AND 6999 OR sic BETWEEN 4900 AND 4999)) ORDER BY cik").fetchall()
    by = {}
    for r in rows:
        by.setdefault(r[0], []).append(r)
    n_blank = con.execute("SELECT COUNT(*) FROM sec_10k WHERE filing_date BETWEEN '2011-01-01' AND '2025-06-30' AND report_date = ''").fetchone()[0]
    print(S.now_utc(), "skipped 10-Ks with blank report_date:", n_blank, flush=True)
    out, n = [], 0
    for cik, lst in by.items():
        n += 1
        name = "CIK%010d.json" % cik
        if name not in have:
            continue
        facts = json.loads(z.read(name)).get("facts", {})
        for _, accn, fd, rd in lst:
            i = inputs(facts, accn, rd)
            out.append((cik, accn, fd, rd) + tuple(i[c] for c in COLS[1:]))
        if n % 2000 == 0:
            print(S.now_utc(), n, len(by), flush=True)
    con.executemany("INSERT OR REPLACE INTO fs_inputs VALUES(%s)" % ",".join("?" * 21), out)
    con.commit()
    print(S.now_utc(), "fs_inputs rows", len(out))


def load_inputs(con):
    """(cik, accn) -> inputs dict from fs_inputs; plus cik -> list of (report_date, accn, filing_date) sorted."""
    import pandas as pd
    df = pd.read_sql("SELECT * FROM fs_inputs", con)
    df = df.rename(columns={"report_date": "end"})
    rec = {(int(r["cik"]), r["accn"]): {c: (None if (isinstance(r[c], float) and r[c] != r[c]) else r[c]) for c in COLS + ["filing_date"]}
           for r in df.to_dict("records")}
    return rec


def prev_of(rec_by_cik, cik, cur):
    """The cik's 10-K whose period end equals cur['prior_end'] and was filed before cur (earliest such filing)."""
    c = [v for v in rec_by_cik.get(cik, []) if v["end"] == cur["prior_end"] and v["filing_date"] < cur["filing_date"]]
    return sorted(c, key=lambda v: v["filing_date"])[0] if c else None


if __name__ == "__main__":
    build()
