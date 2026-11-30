"""Slice 1A (DRAFT v1.5 item 3c): ticker recovery + Yahoo identity check (sample only) + public-float flag.
No returns, no F-scores. Usage: python ticker_recovery.py [day]
Sources, in rule order: (1) dei:TradingSymbol per 10-K from companyfacts (point-in-time); (2) submissions/company_tickers (current only)."""
import os, sys, json, zipfile, time, datetime as dt
import pandas as pd

IDENTITY_SLACK_DAYS = 30
FLOAT_LO, FLOAT_HI = 0.25, 4.0
UNIVERSE_FIRST_FILED = "2012-03-31"     # first 10-K filing date that can enter the 2013-06-30 formation (15-month lookback)

SCHEMA = """
CREATE TABLE IF NOT EXISTS ticker_history_rec(ticker TEXT, cik INTEGER, valid_from TEXT, valid_to TEXT, source TEXT, status TEXT,
  PRIMARY KEY(ticker, cik, source));
CREATE TABLE IF NOT EXISTS yahoo_identity(ticker TEXT PRIMARY KEY, cik INTEGER, first_bar TEXT, first_10k_filed TEXT, pass INTEGER,
  n_rows INTEGER, sha256 TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS public_float_check(ticker TEXT, cik INTEGER, accn TEXT, float_date TEXT, public_float REAL, shares REAL,
  close_unsplit REAL, close_date TEXT, ratio REAL, flag INTEGER, note TEXT, PRIMARY KEY(ticker, accn));
CREATE TABLE IF NOT EXISTS ticker_recovery_meta(k TEXT PRIMARY KEY, v TEXT);
"""


def ranges_overlap(a, b):
    """(from, to) with None = open. Overlap iff a.from <= b.to and b.from <= a.to."""
    lo = lambda x: x or "0000-00-00"
    hi = lambda x: x or "9999-99-99"
    return lo(a[0]) <= hi(b[1]) and lo(b[0]) <= hi(a[1])


def classify(history):
    """history: list of dict(ticker, cik, valid_from, valid_to). Same ticker on different CIKs is kept only if the
    ranges do not overlap; otherwise every row of that ticker is ticker_unverified."""
    by = {}
    for h in history:
        by.setdefault(h["ticker"], []).append(h)
    for t, rows in by.items():
        bad = any(a["cik"] != b["cik"] and ranges_overlap((a["valid_from"], a["valid_to"]), (b["valid_from"], b["valid_to"]))
                  for i, a in enumerate(rows) for b in rows[i + 1:])
        for r in rows:
            r["status"] = "ticker_unverified" if bad else "ok"
    return history


def identity_pass(first_bar, first_10k_filed):
    if not first_bar or not first_10k_filed:
        return None
    return dt.date.fromisoformat(first_bar) <= dt.date.fromisoformat(first_10k_filed) + dt.timedelta(days=IDENTITY_SLACK_DAYS)


def float_ratio(close_unsplit, shares, public_float):
    r = close_unsplit * shares / public_float
    return r, not (FLOAT_LO <= r <= FLOAT_HI)


def unsplit_close(hist, date):
    """Yahoo Close is split-adjusted to today; multiply by the splits dated after `date`. hist index = date strings."""
    h = hist[hist.index <= date]
    if h.empty:
        return None, None
    d = h.index[-1]
    f = 1.0
    for sd, ratio in hist.loc[hist.index > d, "Stock Splits"].items():
        if ratio and ratio > 0:
            f *= float(ratio)
    return float(h["Close"].iloc[-1]) * f, d


def main(day):
    import spine_db as S
    con = S.connect()
    con.executescript(SCHEMA)
    base = os.path.join(S.BASE, "raw", "sec", day)
    # (1) dei:TradingSymbol availability in companyfacts
    z = zipfile.ZipFile(os.path.join(base, "companyfacts.zip"))
    n_files, n_ts, dei_keys = 0, 0, {}
    for name in z.namelist():
        b = z.read(name)
        n_files += 1
        if b'"TradingSymbol"' in b:
            n_ts += 1
    con.execute("INSERT OR REPLACE INTO ticker_recovery_meta VALUES('companyfacts_files',?)", (str(n_files),))
    con.execute("INSERT OR REPLACE INTO ticker_recovery_meta VALUES('companyfacts_files_with_TradingSymbol',?)", (str(n_ts),))
    print(S.now_utc(), "companyfacts files", n_files, "with dei:TradingSymbol", n_ts, flush=True)
    # (2) current-only tickers: submissions + company_tickers.json; dates unknown -> open range (NULL, NULL)
    with open(os.path.join(base, "company_tickers.json"), encoding="utf-8") as f:
        ct = json.load(f)
    hist = {}
    for v in ct.values():
        hist[(v["ticker"].upper(), int(v["cik_str"]))] = "company_tickers"
    for cik, tj in con.execute("SELECT cik, sub_tickers FROM sec_filer"):
        for t in json.loads(tj or "[]"):
            hist.setdefault((t.upper(), cik), "submissions")
    rows = classify([dict(ticker=t, cik=c, valid_from=None, valid_to=None, source=s) for (t, c), s in hist.items()])
    con.execute("DELETE FROM ticker_history_rec")
    con.executemany("INSERT INTO ticker_history_rec VALUES(?,?,?,?,?,?)",
                    [(r["ticker"], r["cik"], r["valid_from"], r["valid_to"], r["source"], r["status"]) for r in rows])
    con.commit()
    # Yahoo identity on the same 300-ticker sample as step 0 (cov_yahoo_sample), full history, cached + hashed
    import yfinance as yf
    sample = con.execute("SELECT ticker, cik FROM cov_yahoo_sample ORDER BY ticker").fetchall()
    first10k = dict(con.execute("SELECT cik, MIN(filing_date) FROM sec_10k WHERE filing_date >= ? GROUP BY cik", (UNIVERSE_FIRST_FILED,)).fetchall())
    ydir = os.path.join(S.BASE, "raw", "yf_identity", day)
    os.makedirs(ydir, exist_ok=True)
    done = set(r[0] for r in con.execute("SELECT ticker FROM yahoo_identity WHERE error IS NULL"))
    for i, (tk, cik) in enumerate(sample):
        p = os.path.join(ydir, "%s.csv" % tk)
        if tk not in done:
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
                            ("yfinance:%s:max" % tk, day, sha, os.path.relpath(p, S.BASE), "yf_identity_sample"))
                fb = str(h.index[0]) if len(h) else None
                ok = identity_pass(fb, first10k.get(cik))
                con.execute("INSERT OR REPLACE INTO yahoo_identity VALUES(?,?,?,?,?,?,?,?)",
                            (tk, cik, fb, first10k.get(cik), None if ok is None else int(ok), len(h), sha, None))
            except Exception as ex:
                con.execute("INSERT OR REPLACE INTO yahoo_identity VALUES(?,?,?,?,?,?,?,?)",
                            (tk, cik, None, first10k.get(cik), None, 0, None, repr(ex)[:300]))
            con.commit()
        if i % 50 == 0:
            print(S.now_utc(), "identity", i, len(sample), flush=True)
    # Public-float flag (flag only, never drop)
    names = set(z.namelist())
    con.execute("DELETE FROM public_float_check")
    for tk, cik in sample:
        p = os.path.join(ydir, "%s.csv" % tk)
        name = "CIK%010d.json" % cik
        if not os.path.exists(p) or name not in names:
            continue
        h = pd.read_csv(p, index_col=0)
        if h.empty:
            continue
        h.index = h.index.astype(str)
        dei = json.loads(z.read(name)).get("facts", {}).get("dei", {})
        pf = [v for v in dei.get("EntityPublicFloat", {}).get("units", {}).get("USD", []) if v.get("form") == "10-K"
              and UNIVERSE_FIRST_FILED <= v.get("filed", "") <= "2025-06-30"]
        sh = {}
        for v in dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", []):
            if v.get("form") == "10-K":
                sh.setdefault(v["accn"], set()).add(v["val"])
        for v in pf:
            s = sh.get(v["accn"])
            note = None
            if not s:
                note = "no_dei_shares"
            elif len(s) > 1:
                note = "multiple_share_values(%d)" % len(s)
            elif not v["val"] or v["val"] <= 0:
                note = "public_float_nonpositive"
            cu, cd = unsplit_close(h, v["end"])
            if cu is None and not note:
                note = "no_yahoo_bar_before_float_date"
            if note:
                con.execute("INSERT OR REPLACE INTO public_float_check VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (tk, cik, v["accn"], v["end"], v["val"], None, cu, cd, None, None, note))
                continue
            shares = next(iter(s))
            ratio, flag = float_ratio(cu, shares, v["val"])
            con.execute("INSERT OR REPLACE INTO public_float_check VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (tk, cik, v["accn"], v["end"], v["val"], shares, cu, cd, ratio, int(flag), None))
    con.commit()
    print(S.now_utc(), "ticker_recovery done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-11-30")
