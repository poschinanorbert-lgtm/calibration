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
    lo = s.groupby("yyyymm")["signal"].transform(lambda x: x.quantile(q))
    hi = s.groupby("yyyymm")["signal"].transform(lambda x: x.quantile(1 - q))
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


def k1_series(sig, spreads, q, spread_col="BidAskSpread"):
    """Monthly K1 cost (fraction of $1 per leg) for one signal. First month = full entry of both legs."""
    w = weights(membership(sig, q))
    months = sorted(w["yyyymm"].unique())
    hs = half_spreads(spreads, spread_col)
    hs_all_med = hs.groupby("yyyymm")["hs"].median()
    out = {}
    prev = pd.Series(dtype=float)
    for m in months:
        cur = w[w.yyyymm == m].set_index("permno")["w"]
        allp = cur.index.union(prev.index)
        dw = (cur.reindex(allp).fillna(0.0) - prev.reindex(allp).fillna(0.0)).abs()
        h = hs[hs.yyyymm == m].set_index("permno")["hs"].reindex(allp)
        if h.isna().any():
            h = h.fillna(hs_all_med.get(m, np.nan))
        out[m] = float((dw * h).sum())
        prev = cur
    return pd.Series(out, name="k1").sort_index()


def net_returns(gross, k1, multiple=1.0, short_cost_bps=0.0):
    """gross, k1: Series indexed by month (aligned; missing K1 -> NaN net). Returns gross - multiple*K1 - short cost."""
    k = k1.reindex(gross.index)
    return gross - multiple * k - short_cost_bps / 1e4
