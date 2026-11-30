"""Slice 0 fetch: Ken French 5 factors (2x3, monthly, incl. RF) + Yahoo prices/splits/dividends (auto_adjust=False)
for SPY, AAPL, MSFT, KO. Raw files are cached per UTC fetch date under raw\\spine\\<date>\\ and never overwritten.
Loading is first-snapshot-wins (INSERT OR IGNORE): later snapshots cannot silently change frozen rows; drift is counted."""
import io, os, re, sys, time, zipfile
import requests
import pandas as pd
import spine_db as S

FF_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip"
TICKERS = ["SPY", "AAPL", "MSFT", "KO"]
FETCH_DATE = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")


def log(*a):
    print(*a, flush=True)


def get_bytes(url, tries=3):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and r.content:
                return r.content
            last = "HTTP %s" % r.status_code
        except Exception as e:
            last = e
        time.sleep(3 * (i + 1))
    raise RuntimeError("download failed %s: %s" % (url, last))


def parse_ff_monthly(text):
    """Dynamic section detection: find the first header line containing Mkt-RF, read YYYYMM rows,
    stop at the first line that is not a monthly row (blank line / 'Annual Factors' section)."""
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if "Mkt-RF" in l)
    header = [h.strip() for h in lines[start].split(",")]
    cols = {name: header.index(name) for name in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF")}
    rows = []
    for l in lines[start + 1:]:
        parts = [p.strip() for p in l.split(",")]
        if not re.fullmatch(r"\d{6}", parts[0] if parts else ""):
            break                                   # end of the monthly section
        vals = {}
        for name, j in cols.items():
            v = float(parts[j])
            vals[name] = None if abs(v - (-99.99)) < 1e-9 or abs(v - (-999)) < 1e-9 else v / 100.0
        rows.append((parts[0][:4] + "-" + parts[0][4:], vals["Mkt-RF"], vals["SMB"], vals["HML"], vals["RMW"],
                     vals["CMA"], vals["RF"]))
    return rows


def fetch_ff(con):
    name = "F-F_Research_Data_5_Factors_2x3_CSV.zip"
    p = S.cached_raw(FETCH_DATE, name)
    data = open(p, "rb").read() if p else get_bytes(FF_URL)
    sid = S.store_raw(con, FETCH_DATE, name, data, FF_URL, "ken_french_5f_2x3_zip")
    z = zipfile.ZipFile(io.BytesIO(open(os.path.join(S.RAW_SPINE, FETCH_DATE, name), "rb").read()))
    csvname = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
    rows = parse_ff_monthly(z.read(csvname).decode("latin-1"))
    before = con.total_changes
    con.executemany("INSERT OR IGNORE INTO ff_factors_monthly VALUES(?,?,?,?,?,?,?,?)", [r + (sid,) for r in rows])
    con.commit()
    log("  Ken French 5F 2x3 monthly: %d rows %s..%s (%d new)" % (len(rows), rows[0][0], rows[-1][0], con.total_changes - before))


def yf_call(fn, what):
    last = None
    for i in range(3):
        try:
            return fn()
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise RuntimeError("yfinance failed for %s: %s" % (what, last))


def download_blobs(t):
    """Fresh Yahoo download serialized exactly as stored in raw\\spine (prices, splits, dividends CSV bytes)."""
    import yfinance as yf
    tk = yf.Ticker(t)
    if True:
        h = yf_call(lambda: tk.history(period="max", auto_adjust=False, actions=False), t + " history")
        if h is None or h.empty:
            raise RuntimeError("no Yahoo history for %s" % t)
        h = h.copy()
        h.index = h.index.strftime("%Y-%m-%d")
        h.index.name = "Date"
        sp = yf_call(lambda: tk.splits, t + " splits")
        dv = yf_call(lambda: tk.dividends, t + " dividends")
        blobs = {
            "prices": h[["Open", "High", "Low", "Close", "Adj Close", "Volume"]].to_csv(float_format="%.10g").encode(),
            "splits": pd.DataFrame({"date": [d.strftime("%Y-%m-%d") for d in sp.index], "ratio": sp.values}).to_csv(index=False, float_format="%.10g").encode(),
            "dividends": pd.DataFrame({"date": [d.strftime("%Y-%m-%d") for d in dv.index], "dividend": dv.values}).to_csv(index=False, float_format="%.10g").encode(),
        }
    return blobs


def fetch_ticker(con, t):
    names = {"prices": "%s_prices.csv" % t, "splits": "%s_splits.csv" % t, "dividends": "%s_dividends.csv" % t}
    if not all(S.cached_raw(FETCH_DATE, n) for n in names.values()):
        blobs = download_blobs(t)
    else:
        blobs = {k: open(S.cached_raw(FETCH_DATE, n), "rb").read() for k, n in names.items()}
    url = "yfinance:%s (auto_adjust=False; Ticker.splits; Ticker.dividends)" % t
    ids = {k: S.store_raw(con, FETCH_DATE, names[k], blobs[k], url, "yahoo_" + k) for k in names}
    px = pd.read_csv(os.path.join(S.RAW_SPINE, FETCH_DATE, names["prices"]))
    px = px.rename(columns={"Adj Close": "AdjClose"})
    px = px[pd.to_datetime(px["Date"]) < pd.Timestamp(FETCH_DATE)]    # today's bar is not final
    sp = pd.read_csv(os.path.join(S.RAW_SPINE, FETCH_DATE, names["splits"]))
    dv = pd.read_csv(os.path.join(S.RAW_SPINE, FETCH_DATE, names["dividends"]))
    drift = 0
    old = dict(((d, round(c, 6)) for d, c in con.execute("SELECT date, close FROM price_daily WHERE ticker=?", (t,))))
    for d, c in zip(px["Date"], px["Close"]):
        if d in old and abs(old[d] - round(c, 6)) > 1e-6:
            drift += 1
    before = con.total_changes
    con.executemany("INSERT OR IGNORE INTO price_daily VALUES(?,?,?,?,?,?,?,?,?)",
                    [(t, r.Date, r.Open, r.High, r.Low, r.Close, r.AdjClose, int(r.Volume), ids["prices"])
                     for r in px.itertuples(index=False)])
    con.executemany("INSERT OR IGNORE INTO corp_action VALUES(?,?,?,?,?)",
                    [(t, d, "split", float(v), ids["splits"]) for d, v in zip(sp["date"], sp["ratio"])] +
                    [(t, d, "dividend", float(v), ids["dividends"]) for d, v in zip(dv["date"], dv["dividend"])])
    con.commit()
    log("  %s: %d bars %s..%s, %d splits, %d dividends (%d new rows; %d closes differ from frozen rows)"
        % (t, len(px), px.Date.iloc[0], px.Date.iloc[-1], len(sp), len(dv), con.total_changes - before, drift))


def refetch_check(con, t):
    """Download the ticker again and compare with today's frozen raw files. Identical -> status 'match'.
    Different -> the new bytes go to raw\\spine\\<date>\\refetch_<HHMMSS>\\ (new files, nothing overwritten) and a
    row-level diff is written to revision_log (status 'revised'). The frozen DB rows are never changed."""
    import io as _io
    names = {"prices": "%s_prices.csv" % t, "splits": "%s_splits.csv" % t, "dividends": "%s_dividends.csv" % t}
    fresh = download_blobs(t)
    stamp = pd.Timestamp.now(tz="UTC").strftime("%H%M%S")
    for k, n in names.items():
        old_p = S.cached_raw(FETCH_DATE, n)
        old_b = open(old_p, "rb").read()
        oh, nh = S.sha256_bytes(old_b), S.sha256_bytes(fresh[k])
        status, new_path, ro, rn, changed, maxdiff, dates = "match", None, None, None, 0, 0.0, ""
        o = pd.read_csv(_io.BytesIO(old_b)); nw = pd.read_csv(_io.BytesIO(fresh[k]))
        ro, rn = len(o), len(nw)
        if oh != nh:
            status = "revised"
            key = o.columns[0]
            m = o.set_index(key).join(nw.set_index(key), how="outer", lsuffix="_old", rsuffix="_new")
            diffs = []
            for c in o.columns[1:]:
                a, b = m[c + "_old"], m[c + "_new"]
                d = (a - b).abs()
                both_nan = a.isna() & b.isna()
                bad = ((d > 1e-9) | (a.isna() != b.isna())) & ~both_nan
                diffs.append(bad)
                if d.notna().any():
                    maxdiff = max(maxdiff, float(d.max()))
            any_bad = pd.concat(diffs, axis=1).any(axis=1)
            changed = int(any_bad.sum())
            dates = ",".join(list(map(str, m.index[any_bad]))[:50])
            d = os.path.join(S.snapshot_dir(FETCH_DATE), "refetch_" + stamp)
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, n)
            with open(p, "xb") as fh:
                fh.write(fresh[k])
            new_path = os.path.relpath(p, S.BASE)
        con.execute("INSERT INTO revision_log(ticker,file,checked_utc,status,old_sha256,new_sha256,rows_old,rows_new,rows_changed,"
                    "max_abs_diff,changed_dates,new_path) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (t, n, S.now_utc(), status, oh, nh, ro, rn, changed, maxdiff, dates, new_path))
        log("  re-fetch %s %s: %s (rows %d -> %d, %d changed, max |diff| %.3g%s)"
            % (t, n, status, ro, rn, changed, maxdiff, (", dates " + dates[:120]) if dates else ""))
    con.commit()


def main():
    if "--refetch-check" in sys.argv:
        con = S.connect()
        refetch_check(con, sys.argv[sys.argv.index("--refetch-check") + 1])
        return
    con = S.connect()
    log("fetch_spine %s (fetch date %s)" % (S.now_utc(), FETCH_DATE))
    log("  journal_mode:", con.execute("PRAGMA journal_mode").fetchone()[0])
    fetch_ff(con)
    for t in TICKERS:
        fetch_ticker(con, t)
    for t in ("KO", "MSFT"):
        ev, sh, sp, exc = S.log_dividend_checks(con, t)
        log("  %s dividend checks: %d ex-dates, excluded %s, %d date shifts %s, %d special (>25%% of prior close)"
            % (t, len(ev), exc, len(sh), sh, len(sp)))
    log("fetch_spine done")


if __name__ == "__main__":
    main()
