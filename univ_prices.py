"""Slice 1B step 1/3 input: Yahoo daily history (period=max, auto_adjust=False, actions=True) for every candidate ticker of
non-financial/non-utility 10-K filers 2011-10..2025: current single verified ticker (ticker_history_rec) + FSN point-in-time
tickers (fsn_ticker_range status ok). Batches of 50 via yf.download, cached per ticker (empty file = no data), SHA-256 in
source_doc. Usage: python univ_prices.py list|download|load"""
import os, sys, time, glob, shutil
import pandas as pd
import spine_db as S

DAY = "2026-11-30"
D = os.path.join(S.BASE, "raw", "yf_universe", DAY)
COLS = ["Open", "High", "Low", "Close", "Adj Close", "Volume", "Dividends", "Stock Splits"]
BATCH = 50


def build_list(con):
    ciks = pd.read_sql("SELECT DISTINCT k.cik FROM sec_10k k JOIN sec_filer f USING(cik) WHERE k.filing_date BETWEEN '2011-10-01' AND '2025-11-30' "
                       "AND (f.sic IS NULL OR NOT (f.sic BETWEEN 6000 AND 6999 OR f.sic BETWEEN 4900 AND 4999))", con).cik
    cs = set(int(c) for c in ciks)
    th = pd.read_sql("SELECT cik, ticker, status FROM ticker_history_rec", con)
    g = th.groupby("cik").agg(n=("ticker", "nunique"), bad=("status", lambda s: (s != "ok").any()), ticker=("ticker", "first"))
    cur = [(int(c), r.ticker, "current") for c, r in g.iterrows() if r.n == 1 and not r.bad and int(c) in cs]
    fr = pd.read_sql("SELECT cik, ticker FROM fsn_ticker_range WHERE status='ok'", con)
    fsn = [(int(r.cik), r.ticker, "fsn") for r in fr.itertuples() if int(r.cik) in cs]
    con.executescript("DROP TABLE IF EXISTS univ_ticker_list; CREATE TABLE univ_ticker_list(cik INTEGER, ticker TEXT, source TEXT, PRIMARY KEY(cik, ticker, source))")
    con.executemany("INSERT OR IGNORE INTO univ_ticker_list VALUES(?,?,?)", cur + fsn)
    con.commit()
    t = sorted({x[1] for x in cur + fsn})
    print("CIKs", len(cs), "current tickers", len(cur), "fsn (cik,ticker)", len(fsn), "unique tickers", len(t))
    return t


def save(tk, df):
    p = os.path.join(D, "%s.csv" % tk)
    if df is None or df.empty:
        open(p, "w").close()
    else:
        df = df.reindex(columns=COLS)
        df.index = [str(x.date()) if hasattr(x, "date") else str(x)[:10] for x in df.index]
        df.index.name = "Date"
        df.to_csv(p)
    return p


def download(con):
    import yfinance as yf
    os.makedirs(D, exist_ok=True)
    tickers = [r[0] for r in con.execute("SELECT DISTINCT ticker FROM univ_ticker_list ORDER BY ticker")]
    # reuse same-day caches from the identity samples
    for src in ("yf_identity", "yf_identity_hist"):
        for p in glob.glob(os.path.join(S.BASE, "raw", src, DAY, "*.csv")):
            q = os.path.join(D, os.path.basename(p))
            if not os.path.exists(q):
                shutil.copyfile(p, q)
    todo = [t for t in tickers if not os.path.exists(os.path.join(D, "%s.csv" % t))]
    print(S.now_utc(), "tickers", len(tickers), "to download", len(todo), flush=True)
    empties_in_row = 0
    for i in range(0, len(todo), BATCH):
        b = todo[i:i + BATCH]
        ys = {t: t.replace(".", "-") for t in b}
        try:
            df = yf.download(list(ys.values()), period="max", auto_adjust=False, actions=True, group_by="ticker",
                             threads=True, progress=False, timeout=30)
        except Exception as ex:
            print("batch error", repr(ex)[:200], flush=True); time.sleep(30); continue
        if df is not None and not df.empty and not isinstance(df.columns, pd.MultiIndex) and len(ys) == 1:
            df.columns = pd.MultiIndex.from_product([[list(ys.values())[0]], df.columns])
        n_data = 0
        for t, y in ys.items():
            sub = None
            if df is not None and not df.empty and y in df.columns.get_level_values(0):
                sub = df[y].dropna(how="all", subset=[c for c in ("Close",) if c in df[y].columns])
            save(t, sub)
            n_data += int(sub is not None and not sub.empty)
        empties_in_row = empties_in_row + 1 if n_data == 0 else 0
        print(S.now_utc(), "batch", i // BATCH + 1, "of", (len(todo) + BATCH - 1) // BATCH, "with data", n_data, "/", len(b), flush=True)
        if empties_in_row >= 3:
            print("STOP: 3 consecutive empty batches (possible rate limit)", flush=True); return
        time.sleep(2)


def load(con):
    con.executescript("DROP TABLE IF EXISTS px_univ; CREATE TABLE px_univ(ticker TEXT, date TEXT, open REAL, close REAL, volume REAL, "
                      "div REAL, split REAL, PRIMARY KEY(ticker, date)); DROP TABLE IF EXISTS px_univ_meta; "
                      "CREATE TABLE px_univ_meta(ticker TEXT PRIMARY KEY, n_rows INTEGER, first_bar TEXT, last_bar TEXT, sha256 TEXT)")
    n = 0
    for p in sorted(glob.glob(os.path.join(D, "*.csv"))):
        tk = os.path.basename(p)[:-4]
        sha = S.sha256_file(p)
        con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                    ("yfinance:%s:max" % tk, DAY, sha, os.path.relpath(p, S.BASE), "yf_universe"))
        if os.path.getsize(p) == 0:
            con.execute("INSERT OR REPLACE INTO px_univ_meta VALUES(?,?,?,?,?)", (tk, 0, None, None, sha)); continue
        df = pd.read_csv(p, index_col=0)
        df = df[df["Close"].notna()]
        if df.empty:
            con.execute("INSERT OR REPLACE INTO px_univ_meta VALUES(?,?,?,?,?)", (tk, 0, None, None, sha)); continue
        rows = list(zip([tk] * len(df), df.index.astype(str), df["Open"], df["Close"], df["Volume"],
                        df.get("Dividends", pd.Series(0, index=df.index)).fillna(0), df.get("Stock Splits", pd.Series(0, index=df.index)).fillna(0)))
        con.executemany("INSERT OR REPLACE INTO px_univ VALUES(?,?,?,?,?,?,?)", rows)
        con.execute("INSERT OR REPLACE INTO px_univ_meta VALUES(?,?,?,?,?)", (tk, len(df), str(df.index[0]), str(df.index[-1]), sha))
        n += 1
        if n % 500 == 0:
            con.commit(); print(S.now_utc(), "loaded", n, flush=True)
    con.commit()
    print("loaded tickers with data", n, "rows", con.execute("SELECT COUNT(*) FROM px_univ").fetchone()[0])


if __name__ == "__main__":
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    m = sys.argv[1] if len(sys.argv) > 1 else "list"
    {"list": build_list, "download": download, "load": load}[m](con)
