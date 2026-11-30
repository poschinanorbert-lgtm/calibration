"""Slice 1A (DRAFT v1.5 item 3a/3b): GrossProfit and LongTermDebt line items from SEC companyfacts, per 10-K accession.
No returns, no F-scores. Pure functions take a companyfacts 'facts' dict so they can be tested synthetically.
Usage: python xbrl_items.py [day]   -> tables xbrl_items, debt_transition in spine.db"""
import os, sys, json, zipfile, datetime as dt

REVENUE_TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"]
COGS_TAGS = ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"]     # never CostsAndExpenses
LTD_TAGS = ["LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations"]   # Slice 1A order (superseded by debt() below)
REAL_BASES = ("total", "total_from_parts", "noncurrent_only", "noncurrent_incl_capital_lease")
ASC842_CUTOFF = "2018-12-15"
OL_LIAB_TAGS = ["OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent", "OperatingLeaseLiabilityCurrent"]
IMPUTE_NONCURRENT_MAX = 0.05
IMPUTE_SHORT_DEBT_MAX = 0.01
UNIT = "USD"


def _days(f):
    return (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days


def pick(facts, tag, accn, end, duration, tx="us-gaap"):
    """One fact for (tag, accession, period end) from a 10-K. duration=True: fiscal-year 350-380 days; False: instant.
    Returns (status, fact) with status in ok / missing / ambiguous (distinct values for the same period)."""
    vals = facts.get(tx, {}).get(tag, {}).get("units", {}).get(UNIT, [])
    m = [v for v in vals if v.get("accn") == accn and v.get("form") == "10-K" and v.get("end") == end
         and ((duration and v.get("start") and 350 <= _days(v) <= 380) or (not duration and not v.get("start")))]
    if not m:
        return "missing", None
    keys = {(v.get("start"), v["end"], v["val"]) for v in m}
    if len(keys) > 1:
        return "ambiguous", None
    return "ok", m[0]


def first_hit(facts, tags, accn, end, duration):
    """Ordered fallback: first tag with a fact wins; an ambiguous tag stops the search (no fallback, no summing)."""
    for t in tags:
        st, f = pick(facts, t, accn, end, duration)
        if st == "ok":
            return t, f, None
        if st == "ambiguous":
            return t, None, "ambiguous:%s" % t
    return None, None, "missing"


def gross_profit(facts, accn, end):
    r = dict(gp=None, gp_source="null", gp_reason=None, revenue=None, revenue_tag=None, cogs=None, cogs_tag=None, flags=[])
    rt, rf, rreason = first_hit(facts, REVENUE_TAGS, accn, end, True)
    if rf:
        r["revenue"], r["revenue_tag"] = rf["val"], rt
        if rf["val"] < 0:
            r["flags"].append("negative_revenue")
    st, gf = pick(facts, "GrossProfit", accn, end, True)
    if st == "ok":
        gp = gf["val"]
        if "negative_revenue" in r["flags"]:
            r["gp_reason"] = "negative_revenue"; return r
        if rf and (gp > rf["val"] or gp < -rf["val"]):
            r["gp_reason"] = "gp_outside_plus_minus_revenue"; return r
        r.update(gp=gp, gp_source="direct", gp_reason="GrossProfit"); return r
    if st == "ambiguous":
        r["gp_reason"] = "ambiguous:GrossProfit"; return r
    ct, cf, creason = first_hit(facts, COGS_TAGS, accn, end, True)
    if cf:
        r["cogs"], r["cogs_tag"] = cf["val"], ct
        if cf["val"] < 0:
            r["flags"].append("negative_cogs")
    if not rf or not cf:
        r["gp_reason"] = "no_direct; revenue:%s cogs:%s" % (rreason or "ok", creason or "ok"); return r
    if r["flags"]:
        r["gp_reason"] = ",".join(r["flags"]); return r
    if (rf["start"], rf["end"]) != (cf["start"], cf["end"]):
        r["gp_reason"] = "revenue_cogs_period_mismatch"; return r
    gp = rf["val"] - cf["val"]
    if gp > rf["val"] or gp < -rf["val"]:
        r["gp_reason"] = "gp_outside_plus_minus_revenue"; return r
    r.update(gp=gp, gp_source="computed", gp_reason="%s-%s" % (rt, ct))
    return r


def debt(facts, accn, end):
    """Slice 1A-2 (DRAFT 11): same accession + period end.
    LongTermDebt (total incl. current) > LongTermDebtNoncurrent + LongTermDebtCurrent (current explicitly reported)
    > LongTermDebtNoncurrent alone (basis noncurrent_only) > LongTermDebtAndCapitalLeaseObligations (only if period end
    <= 2018-12-15 or no OperatingLeaseLiability* fact) > imputed_zero (liabilities test) > NULL. Ambiguous tag -> NULL."""
    r = dict(ltd=None, ltd_tag=None, debt_source="null", debt_basis=None, debt_reason=None, total_liab=None, tl_source=None,
             liab_current=None, assets=None, stb=None, ltdc=None, flags=[])
    P = lambda t: pick(facts, t, accn, end, False)

    def real(val, tag, basis):
        if val < 0:
            r["flags"].append("negative_ltd"); r["debt_reason"] = "negative_ltd:%s" % tag; return r
        r.update(ltd=val, ltd_tag=tag, debt_source="real", debt_basis=basis, debt_reason=tag); return r
    st, f = P("LongTermDebt")
    if st == "ambiguous":
        r["debt_reason"] = "ambiguous:LongTermDebt"; return r
    if st == "ok":
        return real(f["val"], "LongTermDebt", "total")
    sn, fn = P("LongTermDebtNoncurrent")
    sc, fc = P("LongTermDebtCurrent")
    if "ambiguous" in (sn, sc):
        r["debt_reason"] = "ambiguous:LongTermDebtNoncurrent/Current"; return r
    if sn == "ok" and sc == "ok":
        if fn["val"] < 0 or fc["val"] < 0:
            r["flags"].append("negative_ltd"); r["debt_reason"] = "negative_ltd:parts"; return r
        return real(fn["val"] + fc["val"], "LongTermDebtNoncurrent+LongTermDebtCurrent", "total_from_parts")
    if sn == "ok":
        return real(fn["val"], "LongTermDebtNoncurrent", "noncurrent_only")
    sd, fd = P("LongTermDebtAndCapitalLeaseObligations")
    if sd == "ambiguous":
        r["debt_reason"] = "ambiguous:LongTermDebtAndCapitalLeaseObligations"; return r
    dcl_note = None
    if sd == "ok":
        ol = [t for t in OL_LIAB_TAGS if P(t)[0] != "missing"]
        if end <= ASC842_CUTOFF or not ol:
            return real(fd["val"], "LongTermDebtAndCapitalLeaseObligations", "noncurrent_incl_capital_lease")
        dcl_note = "dcl_skipped_operating_lease_present"
    g = lambda t: (lambda s_f: s_f[1]["val"] if s_f[0] == "ok" else None)(P(t))
    liab, lse, se = g("Liabilities"), g("LiabilitiesAndStockholdersEquity"), g("StockholdersEquity")
    if liab is not None:
        r["total_liab"], r["tl_source"] = liab, "Liabilities"
    elif lse is not None and se is not None:
        r["total_liab"], r["tl_source"] = lse - se, "LiabilitiesAndStockholdersEquity-StockholdersEquity"
    r["liab_current"], r["assets"] = g("LiabilitiesCurrent"), g("Assets")
    r["stb"], r["ltdc"] = g("ShortTermBorrowings"), g("LongTermDebtCurrent")
    pre = (dcl_note + "; ") if dcl_note else ""
    if r["total_liab"] is None or r["liab_current"] is None or not r["assets"] or r["assets"] <= 0:
        r["debt_reason"] = pre + "no_ltd_tag; impute inputs missing (total_liab/liab_current/assets)"; return r
    nc = (r["total_liab"] - r["liab_current"]) / r["assets"]
    short_ok = all(x is None or x < IMPUTE_SHORT_DEBT_MAX * r["assets"] for x in (r["stb"], r["ltdc"]))
    if nc < IMPUTE_NONCURRENT_MAX and short_ok:
        r.update(ltd=0.0, debt_source="imputed_zero", debt_basis="imputed_zero", debt_reason=pre + "noncurrent_liab/assets=%.4f" % nc); return r
    r["debt_reason"] = pre + "no_ltd_tag; noncurrent_liab/assets=%.4f short_debt_ok=%s" % (nc, short_ok)
    return r


ARMS = ("with_imputed_zero", "without_imputed_zero")


def delta_lev_allowed(prev_basis, cur_basis, arm="with_imputed_zero"):
    """Delta-leverage needs the same debt_basis in t-1 and t.
    with_imputed_zero arm: also real -> imputed_zero and imputed_zero -> real (Slice 1B patch 1c).
    without_imputed_zero arm: imputed_zero is treated as missing, so any pair touching imputed_zero is excluded."""
    if arm not in ARMS:
        raise ValueError(arm)
    if prev_basis is None or cur_basis is None:
        return False
    if arm == "without_imputed_zero":
        return prev_basis == cur_basis and prev_basis in REAL_BASES
    return prev_basis == cur_basis or (prev_basis in REAL_BASES and cur_basis == "imputed_zero") or \
        (prev_basis == "imputed_zero" and cur_basis in REAL_BASES)


def lease_items(facts, accn, end):
    g = lambda t: (lambda s_f: s_f[1]["val"] if s_f[0] == "ok" else None)(pick(facts, t, accn, end, False))
    return dict(rou=g("OperatingLeaseRightOfUseAsset"), ollc=g("OperatingLeaseLiabilityCurrent"), equity=g("StockholdersEquity"))


def asc842_transition(prev, cur):
    """1 if ROU asset or current operating-lease liability is absent/0 in t-1 and > 0 in t."""
    first = lambda a, b: (a is None or a == 0) and (b is not None and b > 0)
    return int(first(prev["rou"], cur["rou"]) or first(prev["ollc"], cur["ollc"]))


def transition(prev_source, cur_source):
    m = {"real": "real", "imputed_zero": "zero"}
    if prev_source not in m or cur_source not in m:
        return "any_null"
    return "%s_to_%s" % (m[prev_source], m[cur_source])


SCHEMA = """
CREATE TABLE IF NOT EXISTS xbrl_items(cik INTEGER, accn TEXT, filing_date TEXT, report_date TEXT,
  revenue REAL, revenue_tag TEXT, cogs REAL, cogs_tag TEXT, gp REAL, gp_source TEXT, gp_reason TEXT,
  ltd REAL, ltd_tag TEXT, debt_source TEXT, debt_basis TEXT, debt_reason TEXT, total_liab REAL, tl_source TEXT, liab_current REAL,
  assets REAL, stb REAL, ltdc REAL, rou REAL, ollc REAL, equity REAL, flags TEXT, PRIMARY KEY(cik, accn));
CREATE TABLE IF NOT EXISTS debt_transition(cik INTEGER, accn_prev TEXT, accn TEXT, report_date_prev TEXT, report_date TEXT,
  label TEXT, basis_prev TEXT, basis TEXT, delta_lev_allowed INTEGER, asc842_transition INTEGER, rou_prev REAL, rou REAL,
  ollc_prev REAL, ollc REAL, delta_lev_allowed_without INTEGER, PRIMARY KEY(cik, accn));
"""


def build(day):
    import spine_db as S
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    con.executescript("DROP TABLE IF EXISTS xbrl_items; DROP TABLE IF EXISTS debt_transition;")
    con.executescript(SCHEMA)
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", day, "companyfacts.zip"))
    have = set(z.namelist())
    rows = con.execute("SELECT cik, accn, filing_date, report_date FROM sec_10k WHERE filing_date >= '2012-01-01' AND filing_date <= '2025-06-30' "
                       "AND cik IN (SELECT cik FROM sec_filer WHERE sic IS NULL OR NOT (sic BETWEEN 6000 AND 6999 OR sic BETWEEN 4900 AND 4999)) "
                       "ORDER BY cik, report_date").fetchall()
    by = {}
    for r in rows:
        by.setdefault(r[0], []).append(r)
    out, trans, n = [], [], 0
    for cik, lst in by.items():
        n += 1
        name = "CIK%010d.json" % cik
        if name not in have:
            continue
        facts = json.loads(z.read(name)).get("facts", {})
        prev = None
        for _, accn, fd, rd in lst:
            if not rd:
                continue
            g, d, l = gross_profit(facts, accn, rd), debt(facts, accn, rd), lease_items(facts, accn, rd)
            out.append((cik, accn, fd, rd, g["revenue"], g["revenue_tag"], g["cogs"], g["cogs_tag"], g["gp"], g["gp_source"], g["gp_reason"],
                        d["ltd"], d["ltd_tag"], d["debt_source"], d["debt_basis"], d["debt_reason"], d["total_liab"], d["tl_source"], d["liab_current"],
                        d["assets"], d["stb"], d["ltdc"], l["rou"], l["ollc"], l["equity"], ",".join(g["flags"] + d["flags"]) or None))
            if prev and 300 <= (dt.date.fromisoformat(rd) - dt.date.fromisoformat(prev[1])).days <= 430:
                trans.append((cik, prev[0], accn, prev[1], rd, transition(prev[2], d["debt_source"]), prev[3], d["debt_basis"],
                              int(delta_lev_allowed(prev[3], d["debt_basis"])), asc842_transition(prev[4], l),
                              prev[4]["rou"], l["rou"], prev[4]["ollc"], l["ollc"],
                              int(delta_lev_allowed(prev[3], d["debt_basis"], "without_imputed_zero"))))
            prev = (accn, rd, d["debt_source"], d["debt_basis"], l)
        if n % 2000 == 0:
            print(S.now_utc(), "xbrl_items", n, len(by), flush=True)
    con.executemany("INSERT OR REPLACE INTO xbrl_items VALUES(%s)" % ",".join("?" * 26), out)
    con.executemany("INSERT OR REPLACE INTO debt_transition VALUES(%s)" % ",".join("?" * 15), trans)
    con.commit()
    print(S.now_utc(), "xbrl_items rows", len(out), "transitions", len(trans), flush=True)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "2026-11-30")
