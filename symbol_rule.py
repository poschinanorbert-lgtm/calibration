"""Slice 1B step 1a/1b: symbol acceptance for FSN point-in-time tickers + attrition tag no_price_delisted.
FSN TradingSymbol values are upper-cased; accepted only if ticker-shaped AND one of:
  (i) matches company_tickers.json / submissions for the same CIK (ticker_history_rec), or
  (ii) passes the Yahoo identity check: first bar <= first filed date under that ticker + 30 days AND no public-float flag
       (0.25x-4x) among the checks that could be computed (if none could be computed: accepted_identity_firstbar_only), or
  (iii) Yahoo has no price data at all -> no_price_delisted (kept in the universe, tagged, never dropped).
Otherwise rejected_identity. Usage: python symbol_rule.py"""
import os, json, zipfile
import pandas as pd
import spine_db as S
import ticker_recovery as T
import univ_common as U

ACCEPT = ("accepted_company_tickers", "accepted_identity", "accepted_identity_firstbar_only")


def classify(in_current, has_price, first_bar_ok, n_float_checks, n_float_flags):
    if in_current:
        return "accepted_company_tickers"
    if not has_price:
        return "no_price_delisted"
    if not first_bar_ok:
        return "rejected_identity"
    if n_float_flags > 0:
        return "rejected_identity"
    return "accepted_identity" if n_float_checks > 0 else "accepted_identity_firstbar_only"


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    cur = set((int(c), t) for c, t in con.execute("SELECT cik, ticker FROM ticker_history_rec"))
    fr = pd.read_sql("SELECT cik, ticker, valid_from, valid_to FROM fsn_ticker_range WHERE status='ok'", con)
    lower = set((int(c), v.upper()) for c, v in con.execute("SELECT cik, value FROM fsn_trading_symbol WHERE ticker_norm IS NOT NULL AND value=lower(value) AND value!=upper(value)"))
    meta = {r[0]: r[1:] for r in con.execute("SELECT ticker, n_rows, first_bar, last_bar FROM px_univ_meta")}
    P = U.Prices(con, tickers=set(fr.ticker))
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", U.DAY, "companyfacts.zip"))
    names = set(z.namelist())
    rows = []
    for r in fr.itertuples():
        cik, tk = int(r.cik), r.ticker
        m = meta.get(tk)
        has_price = bool(m and m[0])
        fb_ok = bool(has_price and T.identity_pass(m[1], r.valid_from))
        nchk = nflag = 0
        if has_price and fb_ok and (cik, tk) not in cur and "CIK%010d.json" % cik in names:
            dei = json.loads(z.read("CIK%010d.json" % cik)).get("facts", {}).get("dei", {})
            pf = [v for v in dei.get("EntityPublicFloat", {}).get("units", {}).get("USD", []) if v.get("form") == "10-K" and r.valid_from <= v.get("filed", "") <= r.valid_to]
            sh = {}
            for v in dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", []):
                if v.get("form") == "10-K":
                    sh.setdefault(v["accn"], set()).add(v["val"])
            h = pd.DataFrame({"Close": P.d[tk]["close"], "Stock Splits": P.d[tk]["split"]}, index=P.d[tk]["date"]) if P.has(tk) else None
            for v in pf:
                s = sh.get(v["accn"])
                if not s or len(s) > 1 or not v["val"] or v["val"] <= 0 or h is None:
                    continue
                cu, cd = T.unsplit_close(h, v["end"])
                if cu is None:
                    continue
                nchk += 1
                nflag += int(T.float_ratio(cu, next(iter(s)), v["val"])[1])
        st = classify((cik, tk) in cur, has_price, fb_ok, nchk, nflag)
        rows.append((cik, tk, r.valid_from, r.valid_to, m[1] if m else None, int(has_price), int(fb_ok), nchk, nflag, int((cik, tk) in lower), st))
    con.executescript("DROP TABLE IF EXISTS symbol_status; CREATE TABLE symbol_status(cik INTEGER, ticker TEXT, valid_from TEXT, valid_to TEXT, "
                      "first_bar TEXT, has_price INTEGER, first_bar_ok INTEGER, float_checks INTEGER, float_flags INTEGER, orig_lowercase INTEGER, "
                      "status TEXT, PRIMARY KEY(cik, ticker))")
    con.executemany("INSERT INTO symbol_status VALUES(?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    df = pd.DataFrame(rows, columns=["cik", "ticker", "vf", "vt", "fb", "hp", "fbok", "nchk", "nflag", "lower", "status"])
    print(df.groupby(["status"]).size().to_string())
    print("originally-lowercase values: accepted", int(df[(df.lower == 1) & df.status.isin(ACCEPT)].shape[0]),
          "| no_price_delisted", int(df[(df.lower == 1) & (df.status == "no_price_delisted")].shape[0]),
          "| rejected", int(df[(df.lower == 1) & (df.status == "rejected_identity")].shape[0]), "| total", int(df.lower.sum()))


if __name__ == "__main__":
    main()
