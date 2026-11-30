"""Slice 1A (DRAFT v1.5 item 3a/3b): GrossProfit and LongTermDebt line items from SEC companyfacts, per 10-K accession.
No returns, no F-scores. Pure functions take a companyfacts 'facts' dict so they can be tested synthetically.
Usage: python xbrl_items.py [day]   -> tables xbrl_items, debt_transition in spine.db"""
import os, sys, json, zipfile, datetime as dt

REVENUE_TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"]
COGS_TAGS = ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"]     # never CostsAndExpenses
LTD_TAGS = ["LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations"]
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
    r = dict(ltd=None, ltd_tag=None, debt_source="null", debt_reason=None, total_liab=None, tl_source=None,
             liab_current=None, assets=None, stb=None, ltdc=None, flags=[])
    tag, f, reason = first_hit(facts, LTD_TAGS, accn, end, False)
    if f:
        if f["val"] < 0:
            r["flags"].append("negative_ltd"); r["debt_reason"] = "negative_ltd:%s" % tag; return r
        r.update(ltd=f["val"], ltd_tag=tag, debt_source="real", debt_reason=tag); return r
    if reason.startswith("ambiguous"):
        r["debt_reason"] = reason; return r
    g = lambda t: (lambda s_f: s_f[1]["val"] if s_f[0] == "ok" else None)(pick(facts, t, accn, end, False))
    liab, lse, se = g("Liabilities"), g("LiabilitiesAndStockholdersEquity"), g("StockholdersEquity")
    if liab is not None:
        r["total_liab"], r["tl_source"] = liab, "Liabilities"
    elif lse is not None and se is not None:
        r["total_liab"], r["tl_source"] = lse - se, "LiabilitiesAndStockholdersEquity-StockholdersEquity"
    r["liab_current"], r["assets"] = g("LiabilitiesCurrent"), g("Assets")
    r["stb"], r["ltdc"] = g("ShortTermBorrowings"), g("LongTermDebtCurrent")
    if r["total_liab"] is None or r["liab_current"] is None or not r["assets"] or r["assets"] <= 0:
        r["debt_reason"] = "no_ltd_tag; impute inputs missing (total_liab/liab_current/assets)"; return r
    nc = (r["total_liab"] - r["liab_current"]) / r["assets"]
    short_ok = all(x is None or x < IMPUTE_SHORT_DEBT_MAX * r["assets"] for x in (r["stb"], r["ltdc"]))
    if nc < IMPUTE_NONCURRENT_MAX and short_ok:
        r.update(ltd=0.0, debt_source="imputed_zero", debt_reason="noncurrent_liab/assets=%.4f" % nc); return r
    r["debt_reason"] = "no_ltd_tag; noncurrent_liab/assets=%.4f short_debt_ok=%s" % (nc, short_ok)
    return r


def transition(prev_source, cur_source):
    m = {"real": "real", "imputed_zero": "zero"}
    if prev_source not in m or cur_source not in m:
        return "any_null"
    return "%s_to_%s" % (m[prev_source], m[cur_source])


SCHEMA = """
CREATE TABLE IF NOT EXISTS xbrl_items(cik INTEGER, accn TEXT, filing_date TEXT, report_date TEXT,
  revenue REAL, revenue_tag TEXT, cogs REAL, cogs_tag TEXT, gp REAL, gp_source TEXT, gp_reason TEXT,
  ltd REAL, ltd_tag TEXT, debt_source TEXT, debt_reason TEXT, total_liab REAL, tl_source TEXT, liab_current REAL,
  assets REAL, stb REAL, ltdc REAL, flags TEXT, PRIMARY KEY(cik, accn));
CREATE TABLE IF NOT EXISTS debt_transition(cik INTEGER, accn_prev TEXT, accn TEXT, report_date_prev TEXT, report_date TEXT,
  label TEXT, PRIMARY KEY(cik, accn));
"""


def build(day):
    import spine_db as S
    con = S.connect()
    con.executescript(SCHEMA)
    con.execute("DELETE FROM xbrl_items"); con.execute("DELETE FROM debt_transition")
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
            g, d = gross_profit(facts, accn, rd), debt(facts, accn, rd)
            out.append((cik, accn, fd, rd, g["revenue"], g["revenue_tag"], g["cogs"], g["cogs_tag"], g["gp"], g["gp_source"], g["gp_reason"],
                        d["ltd"], d["ltd_tag"], d["debt_source"], d["debt_reason"], d["total_liab"], d["tl_source"], d["liab_current"],
                        d["assets"], d["stb"], d["ltdc"], ",".join(g["flags"] + d["flags"]) or None))
            if prev and 300 <= (dt.date.fromisoformat(rd) - dt.date.fromisoformat(prev[1])).days <= 430:
                trans.append((cik, prev[0], accn, prev[1], rd, transition(prev[2], d["debt_source"])))
            prev = (accn, rd, d["debt_source"])
        if n % 2000 == 0:
            print(S.now_utc(), "xbrl_items", n, len(by), flush=True)
    con.executemany("INSERT OR REPLACE INTO xbrl_items VALUES(%s)" % ",".join("?" * 22), out)
    con.executemany("INSERT OR REPLACE INTO debt_transition VALUES(?,?,?,?,?,?)", trans)
    con.commit()
    print(S.now_utc(), "xbrl_items rows", len(out), "transitions", len(trans), flush=True)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "2026-11-30")
