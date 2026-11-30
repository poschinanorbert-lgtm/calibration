"""Slice 1B pure rule functions (unit-tested in test_slice1b.py). No data access except require_placebo_passed()."""
import bisect, json
import numpy as np

MCAP_MIN = 300_000_000.0
DVOL_MIN = 1_000_000.0
DVOL_WINDOW = 21            # FROZEN_SPEC v1.4 liquidity_formula: [t-21, t-1]
DVOL_MIN_BARS = 15          # DRAFT parameter (not in spec): bars required inside the 21-session window
STALE_SESSIONS = 5          # last bar before t must be within 5 NYSE sessions
THIN_COHORT = 10
COST_ONE_WAY = 0.001
BORROW_ANNUAL = 0.005
NW_LAG = 12
STRESS_SCENARIOS = (0.0, -0.30, -0.55, -1.00)   # assumed_stress_scenarios, NOT measured


def mkt_cap(adj_close_prev, dei_shares, split_factor_after_filing):
    """asof_mkt_cap = split-adjusted Yahoo close (last session before t) * dei cover shares * product of splits after the
    filing date. (Yahoo Close is split-adjusted to today, so close*F(after filing)*shares = unadjusted price * shares at t.)"""
    if adj_close_prev is None or dei_shares is None or not dei_shares > 0 or not adj_close_prev > 0:
        return None
    return float(adj_close_prev) * float(dei_shares) * float(split_factor_after_filing)


def median_dollar_volume(dates, close, vol, window_sessions):
    """median(close*volume) over bars whose date is in window_sessions (the 21 NYSE sessions before t).
    Returns (median, n_bars); median None when fewer than DVOL_MIN_BARS bars."""
    lo, hi = window_sessions[0], window_sessions[-1]
    i, j = bisect.bisect_left(dates, lo), bisect.bisect_right(dates, hi)
    dv = np.asarray(close[i:j], float) * np.asarray(vol[i:j], float)
    dv = dv[np.isfinite(dv)]
    n = int(dv.size)
    return (float(np.median(dv)) if n >= DVOL_MIN_BARS else None), n


def gate(mcap, mdv):
    """-> (pass_mcap, pass_liq, reason)"""
    if mcap is None:
        return False, False, "no_mcap"
    pm = mcap >= MCAP_MIN
    if mdv is None:
        return pm, False, "insufficient_bars" if pm else "below_mcap"
    pl = mdv >= DVOL_MIN
    return pm, pl, "pass" if (pm and pl) else ("below_mcap" if not pm else "below_liq")


def book_equity_ok(equity):
    """Book_Equity > 0 is required before the B/M sort (v1.5 #13)."""
    return equity is not None and np.isfinite(equity) and equity > 0


def asc842_adjusted_assets(assets, rou):
    """asc842_adjusted arm: total assets minus the operating-lease ROU asset (absent ROU -> unchanged)."""
    if assets is None:
        return None
    return assets - (rou if rou is not None and rou > 0 else 0.0)


def fragile(verdicts):
    """verdicts: {(imputed_arm, asc842_arm): label}. 'fragile' if the four runs disagree, else 'robust'.
    Requires exactly the 4 arms."""
    need = {(a, b) for a in ("with_imputed_zero", "without_imputed_zero") for b in ("raw", "asc842_adjusted")}
    if set(verdicts) != need:
        raise ValueError("fragile() needs all 4 arms")
    return "robust" if len(set(verdicts.values())) == 1 else "fragile"


def thin_cohort(n):
    return n < THIN_COHORT


def cohort_tr(dates, open_, close, div, entry, end, rf_daily):
    """12m buy-and-hold CRSP-style total return for one stock.
    entry: formation session t (buy at Open_t; no dividend on day t accrues to an open buyer).
    end: last session of the holding period. TR_d = TR_{d-1}*(Close_d + Div_d)/Close_{d-1}.
    Mid-hold exit: if the last Yahoo bar is before `end`, exit at that bar's TR and earn RF (rf_daily: dict session->daily rf)
    for the remaining sessions up to `end`. Returns dict(gross, tr_exit, rf_after, exit_date, mid_exit) or None if no bar at t."""
    i = bisect.bisect_left(dates, entry)
    if i >= len(dates) or dates[i] != entry or not (open_[i] > 0) or not (close[i] > 0):
        return None
    j = bisect.bisect_right(dates, end) - 1
    tr = close[i] / open_[i]
    for k in range(i + 1, j + 1):
        tr *= (close[k] + (div[k] if div[k] == div[k] else 0.0)) / close[k - 1]
    exit_date = dates[j]
    mid = exit_date < end
    rf = 1.0
    if mid:
        for s, r in rf_daily.items():
            if exit_date < s <= end:
                rf *= 1.0 + r
    return dict(gross=tr * rf, tr_exit=tr, rf_after=rf, exit_date=exit_date, mid_exit=mid)


def stressed_gross(res, scenario):
    """assumed_stress_scenarios: apply a delisting return `scenario` at a mid-hold exit (not measured; sensitivity only)."""
    if not res["mid_exit"]:
        return res["gross"]
    return res["tr_exit"] * (1.0 + scenario) * res["rf_after"]


def nw_t(x, lag=NW_LAG):
    """Newey-West (Bartlett) t-stat of the mean of x; no small-sample correction."""
    x = np.asarray(x, float)
    n = x.size
    e = x - x.mean()
    s = e @ e / n
    for l in range(1, lag + 1):
        s += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    return float(x.mean() / np.sqrt(s / n)) if s > 0 else float("nan")


def leg_excess(r_long, r_short, r_bench):
    """Per-formation 12m returns -> (long_only excess vs benchmark, long_short), costs per spec (10 bps one-way each side,
    round trip on each leg; 50 bps/yr borrow on the short leg over the 12m hold)."""
    rt = 2 * COST_ONE_WAY
    lo = (r_long - rt) - r_bench
    ls = (r_long - rt) - (r_short + rt) - BORROW_ANNUAL
    return lo, ls


def leg_medians(mcaps, dollar_vols):
    """Per-leg report fields: median as-of market cap and median 21d dollar volume of the stocks in a leg."""
    m = [x for x in mcaps if x is not None and np.isfinite(x)]
    d = [x for x in dollar_vols if x is not None and np.isfinite(x)]
    return (float(np.median(m)) if m else None), (float(np.median(d)) if d else None)


class PlaceboNotPassed(RuntimeError):
    pass


def require_placebo_passed(con, spec_sha256):
    """placebo-before-real ordering: a real rule may be evaluated only after a placebo run under the same frozen spec
    hash finished without HALT."""
    r = con.execute("SELECT halt FROM placebo_log WHERE spec_sha256=? ORDER BY run_utc DESC LIMIT 1", (spec_sha256,)).fetchone() \
        if con.execute("SELECT name FROM sqlite_master WHERE name='placebo_log'").fetchone() else None
    if r is None:
        raise PlaceboNotPassed("no placebo run logged for spec %s" % spec_sha256[:12])
    if r[0]:
        raise PlaceboNotPassed("latest placebo run for spec %s HALTED" % spec_sha256[:12])
    return True
