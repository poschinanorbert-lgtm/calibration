"""Shared loaders for Slice 1B: NYSE sessions, monthly formation dates, Yahoo universe prices (px_univ), dei cover shares,
point-in-time universe at a formation date. No returns are computed here."""
import os, json, zipfile, bisect, datetime as dt
import numpy as np
import pandas as pd
import spine_db as S

DAY = "2026-11-30"
LOOKBACK_MONTHS = 15


def sessions(start="2011-01-01", end="2026-11-27"):
    import pandas_market_calendars as mcal
    s = mcal.get_calendar("NYSE").schedule(start_date=start, end_date=end)
    return [d.strftime("%Y-%m-%d") for d in s.index]


def formation_dates(sess, first="2013-01", last="2025-11"):
    """First NYSE session of each month."""
    out, seen = [], set()
    for d in sess:
        m = d[:7]
        if first <= m <= last and m not in seen:
            seen.add(m); out.append(d)
    return out


def months_back(d, m):
    d = dt.date.fromisoformat(d)
    y, mo = d.year, d.month - m
    while mo <= 0:
        mo += 12; y -= 1
    return dt.date(y, mo, min(d.day, 28)).isoformat()


class Prices:
    """ticker -> arrays (dates as 'YYYY-MM-DD' strings, open, close, volume, div, split) from px_univ."""
    def __init__(self, con, tickers=None, start="2011-06-01"):
        q = "SELECT ticker, date, open, close, volume, div, split FROM px_univ WHERE date >= ? ORDER BY ticker, date"
        df = pd.read_sql(q, con, params=(start,))
        if tickers is not None:
            df = df[df.ticker.isin(set(tickers))]
        self.d = {}
        for tk, g in df.groupby("ticker", sort=False):
            self.d[tk] = dict(date=g["date"].to_numpy(), open=g["open"].to_numpy(float), close=g["close"].to_numpy(float),
                              vol=g["volume"].to_numpy(float), div=g["div"].to_numpy(float), split=g["split"].to_numpy(float))
        meta = pd.read_sql("SELECT ticker, n_rows, first_bar, last_bar FROM px_univ_meta", con)
        self.meta = {r.ticker: (r.n_rows, r.first_bar, r.last_bar) for r in meta.itertuples()}
        allsplits = pd.read_sql("SELECT ticker, date, split FROM px_univ WHERE split > 0", con)
        self.splits = {tk: list(zip(g.date, g.split)) for tk, g in allsplits.groupby("ticker")}

    def has(self, tk):
        return tk in self.d

    def idx_before(self, tk, day):
        """index of last bar with date < day, or -1"""
        a = self.d[tk]["date"]
        return bisect.bisect_left(a, day) - 1

    def split_factor_after(self, tk, day):
        f = 1.0
        for d, r in self.splits.get(tk, []):
            if d > day and r and r > 0:
                f *= float(r)
        return f


def dei_shares(day=DAY):
    """cik -> sorted list of (filed, accn, value) for dei:EntityCommonStockSharesOutstanding; accessions with more than one
    distinct value (multi-class) are kept with value None."""
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", day, "companyfacts.zip"))
    out = {}
    for n in z.namelist():
        b = z.read(n)
        if b'EntityCommonStockSharesOutstanding' not in b:
            continue
        d = json.loads(b)
        vals = d.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
        acc = {}
        for v in vals:
            acc.setdefault(v["accn"], [v.get("filed"), set()])[1].add(v["val"])
        out[int(n[3:13])] = sorted((f, a, (next(iter(s)) if len(s) == 1 else None)) for a, (f, s) in acc.items() if f)
    return out


class Universe:
    """Point-in-time universe at formation date t: latest 10-K filed in (t-15m, t) (strictly before t: acceptance + 1 trading
    day <= t), minus CIKs with a 20-F/40-F in the same window, minus SIC 6000-6999 / 4900-4999 (current SIC)."""
    def __init__(self, con):
        self.k = pd.read_sql("SELECT cik, accn, filing_date, report_date FROM sec_10k", con).sort_values("filing_date")
        self.fo = pd.read_sql("SELECT cik, filing_date FROM sec_foreign_form", con)
        sic = pd.read_sql("SELECT cik, sic FROM sec_filer", con)
        self.excl_sic = set(sic[(sic.sic.between(6000, 6999)) | (sic.sic.between(4900, 4999))].cik.astype(int))

    def at(self, t):
        lo = months_back(t, LOOKBACK_MONTHS)
        k = self.k[(self.k.filing_date > lo) & (self.k.filing_date < t)].groupby("cik").tail(1)
        fo = set(self.fo[(self.fo.filing_date > lo) & (self.fo.filing_date < t)].cik.astype(int))
        k = k[~k.cik.isin(fo) & ~k.cik.isin(self.excl_sic)]
        return k
