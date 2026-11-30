"""Spec v1.8 sanity: corr(Ken French Mkt-RF, SPY monthly excess return) on YYYY-MM-aligned months. SPY daily history from
yfinance (auto_adjust=False, actions), cached + SHA-256 in source_doc; monthly CRSP-style TR from month-end closes.
Usage: python spy_check.py"""
import os, json
import numpy as np
import pandas as pd
import spine_db as S
import ct_rules as C

DAY = "2026-11-30"


def main():
    con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
    p = os.path.join(S.BASE, "raw", "yf_spy", DAY, "SPY.csv")
    if not os.path.exists(p):
        import yfinance as yf
        os.makedirs(os.path.dirname(p), exist_ok=True)
        h = yf.Ticker("SPY").history(period="max", auto_adjust=False, actions=True)
        h.index = [str(x.date()) for x in h.index]; h.index.name = "Date"
        h.to_csv(p)
    sha = S.sha256_file(p)
    con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                ("yfinance:SPY:max", DAY, sha, os.path.relpath(p, S.BASE), "yf_spy")); con.commit()
    h = pd.read_csv(p, index_col=0)
    c = h["Close"].to_numpy(float); dv = h["Dividends"].fillna(0).to_numpy(float)
    tr = np.cumprod(np.r_[1.0, (c[1:] + dv[1:]) / c[:-1]])
    s = pd.Series(tr, index=h.index)
    me = s.groupby(s.index.str[:7]).last()
    mret = me.pct_change().dropna()
    ff = pd.read_sql("SELECT month, mkt_rf, smb, hml, rmw, rf FROM ff_factors_monthly", con).set_index("month")
    out = {"spy_csv_sha256": sha, "spy_first": h.index[0], "spy_last": h.index[-1]}
    for lab, a, b in (("train_2013-01..2020-11", "2013-01", "2020-11"), ("full_overlap", mret.index[0], ff.index.max())):
        months = [m for m in mret.index if a <= m <= b and m in ff.index]
        X = C.align_factors(months, ff.to_dict("index"))
        spy_ex = mret.loc[months].to_numpy() - ff.loc[months, "rf"].to_numpy()
        out[lab] = dict(n_months=len(months), first=months[0], last=months[-1], corr=float(np.corrcoef(X[:, 0], spy_ex)[0, 1]))
        # misalignment check: shifting factors by one month must lower the correlation sharply
        out[lab]["corr_factor_shift_minus1"] = float(np.corrcoef(X[1:, 0], spy_ex[:-1])[0, 1])
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(S.BASE, "spy_check.json"), "w"), indent=1)
    assert out["train_2013-01..2020-11"]["corr"] > 0.95, "corr(Mkt-RF, SPY excess) <= 0.95"


if __name__ == "__main__":
    main()
