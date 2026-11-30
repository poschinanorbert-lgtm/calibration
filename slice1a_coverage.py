"""Slice 1A: before/after coverage 2013-2025 (ticker mapping, Yahoo identity, GP, LTD). Regenerates coverage_report.md
(step-0 sections via sec_coverage.report) and appends the Slice 1A section. No returns, no F-scores."""
import os, sys, json
import pandas as pd
import spine_db as S
import sec_coverage as C

SCHEMA = """CREATE TABLE IF NOT EXISTS cov_slice1a_year(year INTEGER PRIMARY KEY, n_eligible INTEGER,
 ticker_before_pct REAL, ticker_after_n INTEGER, ticker_after_pct REAL, n_ticker_unverified INTEGER,
 yahoo_sampled INTEGER, yahoo_data_before_pct REAL, identity_tested INTEGER, identity_pass INTEGER, identity_pass_pct REAL,
 gp_before_pct REAL, gp_direct INTEGER, gp_computed INTEGER, gp_null INTEGER, gp_direct_pct REAL, gp_computed_pct REAL, gp_null_pct REAL,
 ltd_before_pct REAL, ltd_real INTEGER, ltd_imputed_zero INTEGER, ltd_null INTEGER, ltd_real_pct REAL, ltd_imputed_pct REAL, ltd_null_pct REAL,
 n_no_xbrl_row INTEGER)"""

pct = lambda a, b: round(100.0 * a / b, 1) if b else None


def main():
    con = S.connect()
    con.execute(SCHEMA)
    con.execute("DELETE FROM cov_slice1a_year")
    th = pd.read_sql("SELECT ticker, cik, status FROM ticker_history_rec", con)
    per_cik = th.groupby("cik").agg(n=("ticker", "nunique"), bad=("status", lambda s: (s != "ok").any()))
    one_ok = set(per_cik[(per_cik.n == 1) & (~per_cik.bad)].index)
    unver = set(per_cik[per_cik.bad].index)
    yi = pd.read_sql("SELECT * FROM yahoo_identity", con)
    ident = dict(zip(yi.cik, yi["pass"]))
    xi = pd.read_sql("SELECT cik, accn, gp_source, debt_source FROM xbrl_items", con).set_index(["cik", "accn"])
    old = pd.read_sql("SELECT * FROM cov_universe_year", con).set_index("year")
    oldx = pd.read_sql("SELECT year, item, pct_hit FROM cov_xbrl_item", con).pivot(index="year", columns="item", values="pct_hit")
    for y in C.YEARS:
        c, e = C.universe(con, y)
        n = len(e)
        keys = list(zip(e.cik.astype(int), e.accn))
        g = [xi.loc[k, "gp_source"] if k in xi.index else None for k in keys]
        d = [xi.loc[k, "debt_source"] if k in xi.index else None for k in keys]
        s = [cik for cik in e.cik if cik in ident]
        tested = [cik for cik in s if ident[cik] in (0, 1)]
        passed = [cik for cik in tested if ident[cik] == 1]
        ta = sum(1 for cik in e.cik if cik in one_ok)
        row = dict(year=y, n_eligible=n, ticker_before_pct=old.loc[y, "pct_one_ticker"], ticker_after_n=ta, ticker_after_pct=pct(ta, n),
                   n_ticker_unverified=sum(1 for cik in e.cik if cik in unver), yahoo_sampled=len(s), yahoo_data_before_pct=old.loc[y, "pct_yahoo"],
                   identity_tested=len(tested), identity_pass=len(passed), identity_pass_pct=pct(len(passed), len(tested)),
                   gp_before_pct=oldx.loc[y, "GrossProfit"], gp_direct=g.count("direct"), gp_computed=g.count("computed"),
                   gp_null=n - g.count("direct") - g.count("computed"),
                   ltd_before_pct=oldx.loc[y, "LongTermDebt"], ltd_real=d.count("real"), ltd_imputed_zero=d.count("imputed_zero"),
                   ltd_null=n - d.count("real") - d.count("imputed_zero"), n_no_xbrl_row=sum(1 for k in keys if k not in xi.index))
        row.update(gp_direct_pct=pct(row["gp_direct"], n), gp_computed_pct=pct(row["gp_computed"], n), gp_null_pct=pct(row["gp_null"], n),
                   ltd_real_pct=pct(row["ltd_real"], n), ltd_imputed_pct=pct(row["ltd_imputed_zero"], n), ltd_null_pct=pct(row["ltd_null"], n))
        con.execute("INSERT INTO cov_slice1a_year(%s) VALUES(%s)" % (",".join(row), ",".join("?" * len(row))), [float(v) if isinstance(v, (float,)) else (int(v) if hasattr(v, "item") else v) for v in row.values()])
    con.commit()
    C.report(con)
    u = pd.read_sql("SELECT * FROM cov_slice1a_year ORDER BY year", con)
    meta = dict(con.execute("SELECT k, v FROM ticker_recovery_meta").fetchall())
    tr = pd.read_sql("SELECT label, COUNT(*) n FROM debt_transition GROUP BY label ORDER BY n DESC", con)
    pf = pd.read_sql("SELECT * FROM public_float_check", con)
    gpr = pd.read_sql("SELECT gp_reason, COUNT(*) n FROM xbrl_items WHERE gp_source='null' GROUP BY 1 ORDER BY 2 DESC LIMIT 8", con)
    dr = pd.read_sql("SELECT CASE WHEN debt_reason LIKE 'no_ltd_tag; noncurrent%' THEN 'no LTD tag; imputation test failed' "
                     "WHEN debt_reason LIKE 'no_ltd_tag; impute inputs%' THEN 'no LTD tag; imputation inputs missing' ELSE debt_reason END r, "
                     "COUNT(*) n FROM xbrl_items WHERE debt_source='null' GROUP BY 1 ORDER BY 2 DESC LIMIT 6", con)
    th_n = pd.read_sql("SELECT status, COUNT(*) n FROM ticker_history_rec GROUP BY 1", con)
    L = ["", "## Slice 1A coverage patch (DRAFT v1.5 slice1a_additions; generated %s UTC)" % S.now_utc(), "",
         "Same universe definition as above (eligible filers at June 30). 'before' = step-0 numbers; 'after' = Slice 1A rules.", "",
         "### Ticker mapping and Yahoo identity", "",
         "dei:TradingSymbol in companyfacts: %s of %s files contain it, so no point-in-time ticker source was available; 'after' uses submissions + company_tickers.json (current only) with the cross-CIK overlap rule." % (meta.get("companyfacts_files_with_TradingSymbol"), meta.get("companyfacts_files")),
         "ticker_history_rec rows by status: " + ", ".join("%s %d" % (r.status, r.n) for r in th_n.itertuples()), "",
         "| year | eligible | one ticker before % | one verified ticker after | % | CIKs with unverified ticker | Yahoo sampled | Yahoo data at formation (before) % | identity tested | identity pass | % |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %d | %s | %d | %s | %d | %d | %s | %d | %d | %s |" % (r.year, r.n_eligible, r.ticker_before_pct, r.ticker_after_n, r.ticker_after_pct,
                 r.n_ticker_unverified, r.yahoo_sampled, r.yahoo_data_before_pct, r.identity_tested, r.identity_pass, r.identity_pass_pct))
    yi = pd.read_sql("SELECT * FROM yahoo_identity", con)
    L += ["", "Identity sample overall: %d tickers, %d tested, %d pass, %d fail (dropped as recycled under the rule), %d errors/empty." % (
        len(yi), int(yi["pass"].notna().sum()), int((yi["pass"] == 1).sum()), int((yi["pass"] == 0).sum()), int(yi["pass"].isna().sum()))]
    ok = pf[pf.ratio.notna()]
    L += ["Public-float flag (flag only): %d 10-K checks with a ratio, %d flagged outside 0.25x-4x (%s%%); %d checks without a ratio (%s)." % (
        len(ok), int(ok.flag.sum()), pct(int(ok.flag.sum()), len(ok)), int(pf.ratio.isna().sum()),
        ", ".join("%s %d" % (k, v) for k, v in pf[pf.ratio.isna()].note.value_counts().items())), "",
          "### Gross profit and long-term debt (% of eligible filers)", "",
          "| year | GP before % (GrossProfit tag) | GP direct % | GP computed % | GP null % | LTD before % (old 4-tag list) | LTD real % | LTD imputed_zero % | LTD null % | no xbrl_items row |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %s | %s | %s | %s | %s | %s | %s | %s | %d |" % (r.year, r.gp_before_pct, r.gp_direct_pct, r.gp_computed_pct, r.gp_null_pct,
                 r.ltd_before_pct, r.ltd_real_pct, r.ltd_imputed_pct, r.ltd_null_pct, r.n_no_xbrl_row))
    L += ["", "Debt transitions (consecutive fiscal years, all non-financial 10-Ks filed 2012-01-01..2025-06-30): " + ", ".join("%s %d" % (r.label, r.n) for r in tr.itertuples()),
          "", "Top GP null reasons (all xbrl_items rows): " + "; ".join("%s %d" % (r.gp_reason, r.n) for r in gpr.itertuples()),
          "", "Top LTD null reasons (all xbrl_items rows): " + "; ".join("%s %d" % (r.r, r.n) for r in dr.itertuples()),
          "", "### Slice 1A limitations", "",
          "- No point-in-time ticker source: companyfacts has no dei:TradingSymbol. Ticker ranges are unknown (open), so the overlap rule marks every ticker shared by two CIKs today as unverified, and historical tickers of delisted/renamed companies are still missing.",
          "- Identity check uses the first 10-K filed on/after 2012-03-31 as a proxy for 'first 10-K under that ticker'. Companies that filed 10-Ks before listing fail it (dropped by the rule even if not recycled).",
          "- Public-float ratio mixes the float date (Q2 end) with the cover-page share count date; public float excludes affiliates, so ratios > 1 are normal.",
          "- LTD 'before' used a 4-tag list incl. LongTermNotesPayable; the Slice 1A list has 3 tags (rule), so 'real' can be below 'before'.",
          "- FINDING (KAT, verified in ITW 10-K acc 0000049826-24-000008): us-gaap:LongTermDebt includes current maturities (7,700 = 6,339 LongTermDebtNoncurrent + 1,361 LongTermDebtCurrent, $M). The rule order takes Noncurrent when present but falls back to LongTermDebt (total incl. current) otherwise (e.g. Target, Adobe KATs), so 'real' LTD mixes noncurrent and total definitions across companies. Not changed (rule frozen as written); needs a decision before F-scores.",
          "- Total_Liabilities via LiabilitiesAndStockholdersEquity - StockholdersEquity counts noncontrolling interest as a liability (conservative: makes imputed_zero less likely)."]
    with open(os.path.join(S.BASE, "coverage_report.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("coverage_report.md updated")


if __name__ == "__main__":
    main()
