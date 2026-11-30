"""Slice 1A-2 step 4d: point-in-time tickers from FSN dei:TradingSymbol (table fsn_trading_symbol), cross-CIK overlap rule,
then Yahoo first-bar identity check + public-float flag on a sample (<= 300) of recovered tickers for CIKs WITHOUT a current
verified ticker. Usage: python hist_tickers.py"""
import os, json, zipfile, time, random
import pandas as pd
import spine_db as S
import ticker_recovery as T
import cover_fetch as CF

DAY = "2026-11-30"
SCHEMA = """
CREATE TABLE IF NOT EXISTS fsn_ticker_range(cik INTEGER, ticker TEXT, valid_from TEXT, valid_to TEXT, n_filings INTEGER, status TEXT,
  PRIMARY KEY(cik, ticker));
CREATE TABLE IF NOT EXISTS yahoo_identity_hist(ticker TEXT, cik INTEGER, first_bar TEXT, first_filed_under_ticker TEXT, pass INTEGER,
  n_rows INTEGER, sha256 TEXT, error TEXT, PRIMARY KEY(ticker, cik));
CREATE TABLE IF NOT EXISTS public_float_check_hist(ticker TEXT, cik INTEGER, accn TEXT, float_date TEXT, public_float REAL, shares REAL,
  close_unsplit REAL, close_date TEXT, ratio REAL, flag INTEGER, note TEXT, PRIMARY KEY(ticker, accn));
"""


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    con.executescript("DROP TABLE IF EXISTS fsn_ticker_range;")
    con.executescript(SCHEMA)
    f = pd.read_sql("SELECT cik, adsh, filed, ticker_norm FROM fsn_trading_symbol WHERE ticker_norm IS NOT NULL", con)
    multi = f.groupby("adsh").ticker_norm.nunique()
    f = f[f.adsh.isin(multi[multi == 1].index)]                     # filings with >1 symbol (multi-class) are not used
    rng = f.groupby(["cik", "ticker_norm"]).agg(valid_from=("filed", "min"), valid_to=("filed", "max"), n=("adsh", "nunique")).reset_index()
    rows = T.classify([dict(ticker=r.ticker_norm, cik=int(r.cik), valid_from=r.valid_from, valid_to=r.valid_to, n=int(r.n)) for r in rng.itertuples()])
    con.executemany("INSERT INTO fsn_ticker_range VALUES(?,?,?,?,?,?)",
                    [(r["cik"], r["ticker"], r["valid_from"], r["valid_to"], r["n"], r["status"]) for r in rows])
    con.commit()
    print(S.now_utc(), "fsn_ticker_range rows", len(rows), "unverified", sum(r["status"] != "ok" for r in rows), flush=True)
    # sample: recovered (cik, ticker) for unmapped target CIKs, status ok
    tcik = {c for c, _ in CF.targets(con).values()}
    cand = sorted((r["ticker"], r["cik"], r["valid_from"]) for r in rows if r["status"] == "ok" and r["cik"] in tcik)
    sample = sorted(random.Random(20261130).sample(cand, min(300, len(cand))))
    print(S.now_utc(), "recovered candidates for unmapped CIKs", len(cand), "sample", len(sample), flush=True)
    import yfinance as yf
    ydir = os.path.join(S.BASE, "raw", "yf_identity_hist", DAY)
    os.makedirs(ydir, exist_ok=True)
    for i, (tk, cik, vf) in enumerate(sample):
        if con.execute("SELECT 1 FROM yahoo_identity_hist WHERE ticker=? AND cik=? AND error IS NULL", (tk, cik)).fetchone():
            continue
        p = os.path.join(ydir, "%s.csv" % tk)
        try:
            if os.path.exists(p):
                h = pd.read_csv(p, index_col=0)
            else:
                h = yf.Ticker(tk.replace(".", "-")).history(period="max", auto_adjust=False, actions=True, timeout=30)
                h.index = [str(x.date()) for x in h.index]
                h.to_csv(p)
                time.sleep(0.6)
            sha = S.sha256_file(p)
            con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                        ("yfinance:%s:max" % tk, DAY, sha, os.path.relpath(p, S.BASE), "yf_identity_hist_sample"))
            fb = str(h.index[0]) if len(h) else None
            ok = T.identity_pass(fb, vf)
            con.execute("INSERT OR REPLACE INTO yahoo_identity_hist VALUES(?,?,?,?,?,?,?,?)", (tk, cik, fb, vf, None if ok is None else int(ok), len(h), sha, None))
        except Exception as ex:
            con.execute("INSERT OR REPLACE INTO yahoo_identity_hist VALUES(?,?,?,?,?,?,?,?)", (tk, cik, None, vf, None, 0, None, repr(ex)[:300]))
        con.commit()
        if i % 50 == 0:
            print(S.now_utc(), "identity_hist", i, len(sample), flush=True)
    # public-float flag (flag only)
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", DAY, "companyfacts.zip"))
    names = set(z.namelist())
    con.execute("DELETE FROM public_float_check_hist")
    for tk, cik, vf in sample:
        p = os.path.join(ydir, "%s.csv" % tk)
        n = "CIK%010d.json" % cik
        if not os.path.exists(p) or n not in names:
            continue
        h = pd.read_csv(p, index_col=0)
        if h.empty:
            continue
        h.index = h.index.astype(str)
        vt = con.execute("SELECT valid_to FROM fsn_ticker_range WHERE cik=? AND ticker=?", (cik, tk)).fetchone()[0]
        dei = json.loads(z.read(n)).get("facts", {}).get("dei", {})
        pf = [v for v in dei.get("EntityPublicFloat", {}).get("units", {}).get("USD", []) if v.get("form") == "10-K" and vf <= v.get("filed", "") <= vt]
        sh = {}
        for v in dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", []):
            if v.get("form") == "10-K":
                sh.setdefault(v["accn"], set()).add(v["val"])
        for v in pf:
            s = sh.get(v["accn"])
            cu, cd = T.unsplit_close(h, v["end"])
            note = "no_dei_shares" if not s else ("multiple_share_values" if len(s) > 1 else ("public_float_nonpositive" if not v["val"] or v["val"] <= 0 else (None if cu is not None else "no_yahoo_bar_before_float_date")))
            if note:
                con.execute("INSERT OR REPLACE INTO public_float_check_hist VALUES(?,?,?,?,?,?,?,?,?,?,?)", (tk, cik, v["accn"], v["end"], v["val"], None, cu, cd, None, None, note))
                continue
            ratio, flag = T.float_ratio(cu, next(iter(s)), v["val"])
            con.execute("INSERT OR REPLACE INTO public_float_check_hist VALUES(?,?,?,?,?,?,?,?,?,?,?)", (tk, cik, v["accn"], v["end"], v["val"], next(iter(s)), cu, cd, ratio, int(flag), None))
    con.commit()
    print(S.now_utc(), "hist_tickers done", flush=True)


if __name__ == "__main__":
    main()
