"""K1 cost proxy (FROZEN_SPEC_v2.md s6 K1 + s10 D2). Approximation, accuracy vs Chen & Velikov (2023) UNVERIFIED.
Per month t and leg (long = top quantile q, short = bottom quantile q of the signal among stocks with a signal),
equal weights 1/N_leg. Traded weight = |w_t - w_{t-1}| per stock (entries, exits and rebalancing); each traded unit pays
the stock's half spread = 0.5 x BidAskSpread (Corwin-Schultz, OSAP; CV p.973: 'each time a position is entered or exited,
we assume the effective half spread is paid'). Weight drift between rebalances is ignored (approximation).
K1_t = sum over both legs of traded weight x half spread. Net = gross - multiple x K1 - short_cost_bps/1e4."""
import numpy as np
import pandas as pd


def membership(sig, q):
    """sig: DataFrame permno, yyyymm, signal. Returns DataFrame permno, yyyymm, leg (+1 long top-q, -1 short bottom-q).
    Breakpoints = cross-sectional q and 1-q quantiles (pandas 'linear'); ties at a breakpoint are included
    (a stock at both breakpoints, possible only when q = 0.5, goes to the long leg)."""
    if not 0 < q <= 0.5:
        raise ValueError("q must be in (0, 0.5]")
    s = sig.dropna(subset=["signal"])
    # t128u repair: breakpoints from FINITE values only (OSAP signals contain +/-inf; linear interpolation with inf gives
    # NaN breakpoints and empty legs). +inf / -inf stocks still sort to the extremes and join the long / short leg.
    fin = s["signal"].where(np.isfinite(s["signal"]))
    lo = fin.groupby(s["yyyymm"]).transform(lambda x: x.quantile(q))
    hi = fin.groupby(s["yyyymm"]).transform(lambda x: x.quantile(1 - q))
    leg = np.where(s["signal"] >= hi, 1, np.where(s["signal"] <= lo, -1, 0))
    out = s.assign(leg=leg)
    out = out[out.leg != 0]
    return out[["permno", "yyyymm", "leg"]].reset_index(drop=True)


def weights(mem):
    """Equal weights within each leg-month, signed by leg (long +1/N_long, short -1/N_short)."""
    n = mem.groupby(["yyyymm", "leg"])["permno"].transform("count")
    return mem.assign(w=mem["leg"] / n)


def half_spreads(spreads, spread_col="BidAskSpread"):
    """spreads: DataFrame permno, yyyymm, BidAskSpread. Missing -> cross-sectional median of the month (imputation is our
    choice, documented). Returns DataFrame permno, yyyymm, hs = 0.5 x spread."""
    s = spreads[["permno", "yyyymm", spread_col]].copy()
    med = s.groupby("yyyymm")[spread_col].transform("median")
    s[spread_col] = s[spread_col].fillna(med)
    return s.assign(hs=0.5 * s[spread_col])[["permno", "yyyymm", "hs"]]


def k1_series(sig, spreads, q, spread_col="BidAskSpread", legs=(1, -1)):
    """Monthly K1 cost (fraction of $1 per leg) for one signal, indexed by SIGNAL month (trade at the end of that month).
    First month = full entry. legs=(1,) gives the long-only cost. Vectorised (t128u); a stock leaving the portfolio is
    charged in the month it leaves. A month with no spread data at all gives NaN (not 0)."""
    w = weights(membership(sig, q))
    w = w[w["leg"].isin(legs)][["permno", "yyyymm", "w"]]
    months = np.sort(w["yyyymm"].unique())
    if len(months) == 0:
        return pd.Series(dtype=float, name="k1")
    pos = np.searchsorted(months, w["yyyymm"].values)
    prev = w.assign(yyyymm=np.where(pos + 1 < len(months), months[np.minimum(pos + 1, len(months) - 1)], -1))
    prev = prev[prev["yyyymm"] != -1].rename(columns={"w": "w_prev"})
    m = w.merge(prev, on=["permno", "yyyymm"], how="outer")
    m["dw"] = (m["w"].fillna(0.0) - m["w_prev"].fillna(0.0)).abs()
    hs = half_spreads(spreads, spread_col)
    med = hs.groupby("yyyymm")["hs"].median()
    m = m.merge(hs, on=["permno", "yyyymm"], how="left")
    m["hs"] = m["hs"].fillna(m["yyyymm"].map(med))
    k = (m["dw"] * m["hs"]).groupby(m["yyyymm"]).sum(min_count=1)
    k[m.groupby("yyyymm")["hs"].apply(lambda s: s.isna().all())] = np.nan
    return k.reindex(months).rename("k1")


def net_returns(gross, k1, multiple=1.0, short_cost_bps=0.0):
    """gross, k1: Series indexed by month (aligned; missing K1 -> NaN net). Returns gross - multiple*K1 - short cost."""
    k = k1.reindex(gross.index)
    return gross - multiple * k - short_cost_bps / 1e4


def _k1_from_weights(w, hs, med):
    """Body of k1_series for given signed weights w (permno, yyyymm, w) and precomputed half spreads hs
    (permno, yyyymm, hs) with month medians med. Indexed by signal month."""
    months = np.sort(w["yyyymm"].unique())
    if len(months) == 0:
        return pd.Series(dtype=float, name="k1")
    pos = np.searchsorted(months, w["yyyymm"].values)
    prev = w.assign(yyyymm=np.where(pos + 1 < len(months), months[np.minimum(pos + 1, len(months) - 1)], -1))
    prev = prev[prev["yyyymm"] != -1].rename(columns={"w": "w_prev"})
    m = w.merge(prev, on=["permno", "yyyymm"], how="outer")
    m["dw"] = (m["w"].fillna(0.0) - m["w_prev"].fillna(0.0)).abs()
    m = m.merge(hs, on=["permno", "yyyymm"], how="left")
    m["hs"] = m["hs"].fillna(m["yyyymm"].map(med))
    k = (m["dw"] * m["hs"]).groupby(m["yyyymm"]).sum(min_count=1)
    k[m.groupby("yyyymm")["hs"].apply(lambda s: s.isna().all())] = np.nan
    return k.reindex(months).rename("k1")


def k1_by_leg(sig, hs, q, sign=1.0):
    """t129u (step 4): K1 per leg from ONE membership pass. sig: permno, yyyymm, signal (raw OSAP Predictors.parquet value);
    sign = SignalDoc 'Sign' (Release Notes 2026.10 lines 75-77: Predictors.parquet is unsigned; signed = signal x Sign, higher
    = higher mean return), so the long leg = top q of sign x signal. hs = half_spreads(spreads) computed once by the caller.
    Returns DataFrame (index = signal month) with columns long, short, total; total = long + short equals
    k1_series(sign x signal, ...) (both legs: a stock moving long -> short pays exit + entry in either form)."""
    s = sig.assign(signal=sig["signal"] * float(sign))
    w = weights(membership(s, q))
    med = hs.groupby("yyyymm")["hs"].median()
    out = {name: _k1_from_weights(w[w["leg"] == leg][["permno", "yyyymm", "w"]], hs, med)
           for leg, name in ((1, "long"), (-1, "short"))}
    df = pd.DataFrame(out)
    df["total"] = df["long"].add(df["short"], fill_value=0.0)
    df.loc[df["long"].isna() & df["short"].isna(), "total"] = np.nan
    return df


# ---- v2.3 DRAFT (t136u): OSAP-native portfolio assignment and signal-updating schedule ---------------------------------
# Source (read only, GPL-2.0, not copied): OpenSourceAP/CrossSection Portfolios/Code/01_PortfolioFunction.R
#   lines 86-93 defaults (EW, Sign 1, startmonth 6, portperiod 1, q_cut 0.2, continuous); lines 121-190 single_sort
#   (breakpoints q .. 1-q, months with last break - first break <= 0 dropped, lowest '<= break1' assigned first, highest
#   '>= last break'); lines 205-212 discrete (one port per sorted unique value; long = max, short = min); lines 221-243
#   ('rebalancing months' = startmonth + k*portperiod mod 12; assignments NA elsewhere, then filled forward per permno).
# NOT reproducible from OSAP downloads: VW weights (melag from CRSP, line 266/278), CRSP 'Filter' strings (prc, exchcd,
# shrcd, me; lines 46-51) and NYSE breakpoints (exchcd, lines 125-128).


def rebal_months(period=None, start_month=None):
    """Signal-updating calendar months, OSAP 01_PortfolioFunction.R lines 225-230 (defaults: period 1, start month 6)."""
    p = 1 if period is None or (isinstance(period, float) and np.isnan(period)) else int(period)
    s = 6 if start_month is None or (isinstance(start_month, float) and np.isnan(start_month)) else int(start_month)
    m = [(s + k * p) % 12 for k in range(13)]
    return sorted(set(12 if x == 0 else x for x in m))


def assign_legs(sig, q, cat_form="continuous", support=None):
    """sig: permno, yyyymm, signal (already multiplied by Sign). Returns all signal rows with leg in {-1, 0, +1} or NaN
    (NaN = month with degenerate breakpoints). Continuous: breakpoints from FINITE values (t128u), lowest assigned first."""
    s = sig.dropna(subset=["signal"])[["permno", "yyyymm", "signal"]].copy()
    if cat_form == "discrete":
        sup = np.sort(s["signal"].unique()) if support is None else np.sort(np.asarray(support))
        s["leg"] = np.where(s["signal"] == sup[-1], 1.0, np.where(s["signal"] == sup[0], -1.0, 0.0))
        return s
    if not 0 < q <= 0.5:
        raise ValueError("q must be in (0, 0.5]")
    fin = s["signal"].where(np.isfinite(s["signal"]))
    g = fin.groupby(s["yyyymm"])
    lo = g.transform(lambda x: x.quantile(q))
    hi = g.transform(lambda x: x.quantile(1 - q))
    leg = np.where(s["signal"] <= lo, -1.0, np.where(s["signal"] >= hi, 1.0, 0.0))
    bad = (hi - lo <= 0) if q <= 1 / 3 else pd.Series(False, index=s.index)
    s["leg"] = np.where(bad | lo.isna(), np.nan, leg)
    return s


def osap_membership(sig, q, cat_form="continuous", period=None, start_month=None, support=None):
    """Legs kept only in signal-updating months, then filled forward per permno over that permno's signal rows
    (OSAP lines 232-243). Returns permno, yyyymm, leg (+1 long / -1 short), middle rows dropped."""
    a = assign_legs(sig, q, cat_form, support)
    rm = rebal_months(period, start_month)
    a.loc[~(a["yyyymm"] % 100).isin(rm), "leg"] = np.nan
    a = a.sort_values(["permno", "yyyymm"])
    a["leg"] = a.groupby("permno")["leg"].ffill()
    a = a[a["leg"].notna() & (a["leg"] != 0)]
    return a.assign(leg=a["leg"].astype(int))[["permno", "yyyymm", "leg"]].reset_index(drop=True)


def _turnover_from_weights(w):
    """Sum over stocks of |w_t - w_{t-1}| per signal month (same alignment as _k1_from_weights)."""
    months = np.sort(w["yyyymm"].unique())
    if len(months) == 0:
        return pd.Series(dtype=float, name="turnover")
    pos = np.searchsorted(months, w["yyyymm"].values)
    prev = w.assign(yyyymm=np.where(pos + 1 < len(months), months[np.minimum(pos + 1, len(months) - 1)], -1))
    prev = prev[prev["yyyymm"] != -1].rename(columns={"w": "w_prev"})
    m = w.merge(prev, on=["permno", "yyyymm"], how="outer")
    dw = (m["w"].fillna(0.0) - m["w_prev"].fillna(0.0)).abs()
    return dw.groupby(m["yyyymm"]).sum().reindex(months).rename("turnover")


def k1_osap(sig, hs, q, sign=1.0, cat_form="continuous", period=None, start_month=None, support=None):
    """v2.3 K1: OSAP-native assignment + updating schedule, EQUAL weights (VW not reproducible: no market cap in the OSAP
    firm-level files). Returns DataFrame by signal month: long, short, total (cost fractions) and turn_long, turn_short."""
    s = sig.assign(signal=sig["signal"] * float(sign))
    w = weights(osap_membership(s, q, cat_form, period, start_month, support))
    med = hs.groupby("yyyymm")["hs"].median()
    out = {}
    for leg, name in ((1, "long"), (-1, "short")):
        wl = w[w["leg"] == leg][["permno", "yyyymm", "w"]]
        out[name] = _k1_from_weights(wl, hs, med)
        out["turn_" + name] = _turnover_from_weights(wl)
    df = pd.DataFrame(out)
    df["total"] = df["long"].add(df["short"], fill_value=0.0)
    df.loc[df["long"].isna() & df["short"].isna(), "total"] = np.nan
    return df
