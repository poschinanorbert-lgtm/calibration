"""Slice 1A-2 report: LTD basis, delta-leverage eligibility, ASC 842 transitions, Book_Equity <= 0, historical tickers
(FSN dei:TradingSymbol + cover-page pilot), before/after mapping 2013-2025. Appends to coverage_report.md. No returns, no F-scores."""
import os, glob, json
import pandas as pd
import spine_db as S
import sec_coverage as C

pct = lambda a, b: round(100.0 * a / b, 1) if b else None
BASES = ["total", "total_from_parts", "noncurrent_only", "noncurrent_incl_capital_lease", "imputed_zero"]


def months_back(t, m):
    return C.months_back(t, m).isoformat()


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    xi = pd.read_sql("SELECT cik, accn, debt_basis, equity FROM xbrl_items", con).set_index(["cik", "accn"])
    th = con.execute("SELECT cik, COUNT(DISTINCT ticker), SUM(status!='ok') FROM ticker_history_rec GROUP BY cik").fetchall()
    one_ok = {c for c, n, bad in th if n == 1 and not bad}
    fsn = pd.read_sql("SELECT f.cik, f.adsh, f.filed, f.ticker_norm FROM fsn_trading_symbol f JOIN fsn_ticker_range r "
                      "ON r.cik=f.cik AND r.ticker=f.ticker_norm WHERE r.status='ok'", con)
    nsym = fsn.groupby("adsh").ticker_norm.nunique()
    fsn = fsn[fsn.adsh.isin(nsym[nsym == 1].index)]
    old = pd.read_sql("SELECT * FROM cov_slice1a_year_v1", con).set_index("year")
    rows = []
    for y in C.YEARS:
        c, e = C.universe(con, y)
        n = len(e)
        keys = list(zip(e.cik.astype(int), e.accn))
        b = [xi.loc[k, "debt_basis"] if k in xi.index else None for k in keys]
        b = [None if (x is None or (isinstance(x, float) and pd.isna(x))) else x for x in b]       # SQL NULL may arrive as NaN
        eq = [xi.loc[k, "equity"] if k in xi.index else None for k in keys]
        eq = [None if (v is None or pd.isna(v)) else float(v) for v in eq]
        t = C.dt.date(y, 6, 30)
        win = fsn[(fsn.filed > months_back(t, 15)) & (fsn.filed <= t.isoformat())]
        fsn_ciks = set(win.cik.astype(int))
        ciks = set(e.cik.astype(int))
        cur = ciks & one_ok
        added = (ciks - one_ok) & fsn_ciks
        r = dict(year=y, n_eligible=n, **{"ltd_%s" % k: pct(b.count(k), n) for k in BASES},
                 ltd_null=pct(sum(1 for x in b if x is None), n),
                 equity_le0=sum(1 for v in eq if v is not None and v <= 0), equity_missing=sum(1 for v in eq if v is None),
                 map_before_pct=old.loc[y, "ticker_after_pct"], map_current_n=len(cur), map_fsn_added_n=len(added),
                 map_after_pct=pct(len(cur) + len(added), n), fsn_any_ciks=len(ciks & fsn_ciks))
        rows.append(r)
    u = pd.DataFrame(rows)
    u.to_sql("cov_slice1a2_year", con, if_exists="replace", index=False)
    tr = pd.read_sql("SELECT * FROM debt_transition", con)
    tr["fy"] = tr.report_date.str[:4]
    asc = tr.groupby("fy").asc842_transition.sum()
    dl = tr.groupby(["label", "delta_lev_allowed"]).size()
    meta = {}
    for q in sorted(glob.glob(os.path.join(S.BASE, "raw", "sec_fsn", "*", "*_notes.zip"))):
        meta[os.path.basename(os.path.dirname(q))] = os.path.getsize(q)
    fts = con.execute("SELECT COUNT(*), COUNT(DISTINCT cik), SUM(ticker_norm IS NULL), SUM(value=lower(value) AND value!=upper(value)) FROM fsn_trading_symbol").fetchone()
    fr = con.execute("SELECT COUNT(*), SUM(status!='ok') FROM fsn_ticker_range").fetchone()
    yi = pd.read_sql("SELECT * FROM yahoo_identity_hist", con)
    pf = pd.read_sql("SELECT * FROM public_float_check_hist", con)
    cov = con.execute("SELECT COUNT(*), SUM(ticker IS NOT NULL), SUM(range_honored=1) FROM cover_ticker WHERE batch='pilot'").fetchone()
    kat = con.execute("SELECT accn, url, ticker FROM cover_ticker WHERE batch='kat'").fetchall()
    L = ["", "## Slice 1A-2 (DRAFT v1.5 slice1a2_additions; generated %s UTC)" % S.now_utc(), "",
         "### Long-term debt basis (% of eligible filers; new rule order LongTermDebt > Noncurrent+Current > Noncurrent only > capital-lease tag (cutoff) > imputed_zero > NULL)", "",
         "| year | eligible | total | total_from_parts | noncurrent_only | noncurrent_incl_capital_lease | imputed_zero | null | Slice 1A real / imputed / null |", "|---|---|---|---|---|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %d | %s | %s | %s | %s | %s | %s | %s / %s / %s |" % (r.year, r.n_eligible, r.ltd_total, r.ltd_total_from_parts, r.ltd_noncurrent_only,
                 r.ltd_noncurrent_incl_capital_lease, r.ltd_imputed_zero, r.ltd_null, old.loc[r.year, "ltd_real_pct"], old.loc[r.year, "ltd_imputed_pct"], old.loc[r.year, "ltd_null_pct"]))
    L += ["", "Delta-leverage eligibility (consecutive fiscal-year pairs, all non-financial 10-Ks 2012-2025): " +
          ", ".join("%s allowed=%d: %d" % (k[0], k[1], v) for k, v in dl.items()),
          "", "### ASC 842 transitions (ROU asset or current operating-lease liability absent/0 in t-1, > 0 in t), by fiscal year of t", "",
          ", ".join("%s: %d" % (k, v) for k, v in asc.items() if v), "",
          "### Book equity <= 0 (StockholdersEquity of the 10-K used at formation)", "",
          "| year | eligible | equity <= 0 | equity missing |", "|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %d | %d | %d |" % (r.year, r.n_eligible, r.equity_le0, r.equity_missing))
    L += ["", "### Historical tickers", "",
          "- FSN probe 2016q2: Financial Statement and NOTES data set txt.tsv has dei:TradingSymbol (3,553 of 7,523 submissions; 10-K 402/858, 10-Q 2,844/5,980); plain Financial Statement data set: 0 rows. Of 5,462 unmapped eligible CIKs, 2,673 filed in 2016q2 and 1,317 carried a TradingSymbol.",
          "- Downloaded %d quarterly notes zips (%s), total %.1f GB." % (len(meta), "..".join([min(meta), max(meta)]) if meta else "", sum(meta.values()) / 1e9),
          "- fsn_trading_symbol: %d rows, %d CIKs; %d values not ticker-shaped (dropped); %d all-lowercase values (upper-cased; some may be XBRL prefixes, not tickers)." % fts,
          "- fsn_ticker_range: %d (CIK, ticker) ranges; %d ticker_unverified (same ticker on two CIKs with overlapping filed-date ranges)." % fr,
          "- Cover-page 32 KB pilot: %d filings, %d tickers found (%.1f%%), Range honored on %d -> below the 10%% gate, rest NOT run." % (cov[0], cov[1], 100.0 * cov[1] / cov[0], cov[2] or 0),
          "- Cover parser known-answer (full documents, not 32 KB): RadioShack 0000096289-14-000005 'trades under the symbol \"RSH.\"' (byte offset 369,099), LinkedIn 0001271024-16-000035 'under the symbol \u201cLNKD\u201d' (76,256), Whole Foods 0000865436-16-000366 'under the symbol \u201cWFM.\u201d' (55,996): parser returns RSH, LNKD, WFM on the full text; 0/3 inside the first 32 KB (only ~4k text chars there).",
          "- Yahoo identity on recovered FSN tickers (sample %d): %d pass, %d fail, %d no data/error. Public-float flag: %d checks with a ratio, %d flagged (%s%%); %d without a ratio." % (
              len(yi), int((yi["pass"] == 1).sum()), int((yi["pass"] == 0).sum()), int(yi["pass"].isna().sum()),
              int(pf.ratio.notna().sum()), int(pf.flag.fillna(0).sum()), pct(int(pf.flag.fillna(0).sum()), int(pf.ratio.notna().sum())), int(pf.ratio.isna().sum())), "",
          "### Ticker mapping before/after (eligible filers at June 30; after = current verified single ticker OR FSN point-in-time ticker filed in the prior 15 months)", "",
          "| year | eligible | before % (Slice 1A) | current | added by FSN | after % |", "|---|---|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %d | %s | %d | %d | %s |" % (r.year, r.n_eligible, r.map_before_pct, r.map_current_n, r.map_fsn_added_n, r.map_after_pct))
    L += ["", "FSN covers filings 2012q1-2019q4 only, so 'added by FSN' for 2021+ comes only from filings up to 2019; 2020+ quarters not downloaded (out of scope).",
          "Added tickers are NOT yet identity-verified one by one (sample only); treat 'after %' as an upper bound."]
    with open(os.path.join(S.BASE, "coverage_report.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
