"""Spec v1.7 statistics: Jegadeesh-Titman calendar-time portfolios, FF4 alpha t, empirical placebo cutoffs, verdicts.
Pure functions (unit-tested in test_ct.py)."""
import numpy as np

SURVIVOR_LABEL = ("survivor-only price universe (~800-1,500 stocks/yr pass the gates; Yahoo has no prices for delisted "
                  "symbols, so delisted names are absent; no_price attrition reported alongside)")
NW_LAG_CT = 3
NW_LAG_SENS = (0, 6)
FF_COLS = ("mkt_rf", "smb", "hml", "rmw")
EMP_PCT = 95
COST_ONE_WAY = 0.001
BORROW_MONTHLY = 0.005 / 12


def cohort_month_returns(path, entry_cost=COST_ONE_WAY, exit_cost=COST_ONE_WAY):
    """path: values of an equal-weight buy-and-hold cohort at entry (=1, bought at the open of the formation session) and at
    each of its 12 month-ends -> 12 monthly returns. One-way cost charged in the first and in the last month."""
    p = np.asarray(path, float)
    r = p[1:] / p[:-1] - 1.0
    r[0] -= entry_cost
    r[-1] -= exit_cost
    return r


def ew_path(stock_paths):
    """Equal-weight buy-and-hold: average of the stocks' value paths (each starts at 1)."""
    return np.asarray(stock_paths, float).mean(axis=0)


def calendar_time(cohort_returns, n_months):
    """cohort_returns: list of (first_month_index, array of monthly returns). Calendar month m return = equal-weight mean
    over the cohorts active in m. Returns (series with NaN where no cohort is active, active-cohort count)."""
    s = np.zeros(n_months); n = np.zeros(n_months, int)
    for m0, r in cohort_returns:
        for k, x in enumerate(r):
            if 0 <= m0 + k < n_months:
                s[m0 + k] += x; n[m0 + k] += 1
    out = np.where(n > 0, s / np.maximum(n, 1), np.nan)
    return out, n


def stock_path(dates, open_, close, cum, entry, month_ends, rfi):
    """Value of one stock (1 at the open of `entry`) at each month-end session. Mid-hold exit: after the last Yahoo bar the
    value grows at RF (rfi: dict session -> cumulative RF index). Returns None if there is no bar on `entry`."""
    import bisect
    i = bisect.bisect_left(dates, entry)
    if i >= len(dates) or dates[i] != entry or not open_[i] > 0:
        return None, None
    last = len(dates) - 1
    out, exit_date = [1.0], None
    base = close[i] / open_[i] / cum[i]
    for e in month_ends:
        j = bisect.bisect_right(dates, e) - 1
        v = base * cum[j]
        if j == last and dates[j] < e:
            exit_date = dates[j]
            v *= rfi[e] / rfi[dates[j]]
        out.append(v)
    return np.array(out), exit_date


def hac_t(y, X=None, lag=NW_LAG_CT):
    """t of the intercept (mean if X is None) with Newey-West HAC, Bartlett kernel, no small-sample correction."""
    import statsmodels.api as sm
    y = np.asarray(y, float)
    Z = np.ones((y.size, 1)) if X is None else np.column_stack([np.ones(y.size), np.asarray(X, float)])
    f = sm.OLS(y, Z).fit(cov_type="HAC", cov_kwds={"maxlags": lag, "use_correction": False}) if lag > 0 else \
        sm.OLS(y, Z).fit(cov_type="HC0")
    return float(f.tvalues[0]), float(f.params[0])


def p_empirical(abs_t, null_abs_t):
    """(1 + #null >= |t|) / (1 + N)."""
    null = np.asarray(null_abs_t, float)
    return (1 + int((null >= abs(abs_t)).sum())) / (1 + null.size)


def verdict(excess_ci_low, excess_ci_high, fdr_q, alpha_p, abs_t, abs_alpha_t, null_p95_t, null_p95_alpha_t, mde_annual,
            economic_floor=0.025):
    """Spec 6 four-way verdict + v1.7 empirical gate (pass/factor_explained also need |t| and |alpha t| above the placebo
    95th percentiles; excess figures are annualised)."""
    emp_t = abs_t > null_p95_t
    if excess_ci_low > 0 and fdr_q < 0.10 and emp_t:
        if alpha_p < 0.05 and abs_alpha_t > null_p95_alpha_t:
            return "pass"
        return "factor_explained"
    if excess_ci_high < max(mde_annual, economic_floor):
        return "fail"
    return "underpowered"


def mde(sigma_annual, t_years):
    """registered_MDE = 2.8 * sigma_annual / sqrt(T_years)."""
    return 2.8 * sigma_annual / np.sqrt(t_years)


def block_bootstrap_ci(x, block=12, reps=2000, seed=12345):
    """Moving-block bootstrap 95% CI of the mean (arch MovingBlockBootstrap)."""
    from arch.bootstrap import MovingBlockBootstrap
    x = np.asarray(x, float)
    bs = MovingBlockBootstrap(block, x, seed=seed)
    m = np.array([d[0][0].mean() for d in bs.bootstrap(reps)])
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


NO_PRICE_STATUSES = ("unmapped", "rejected_identity_only", "no_price_delisted", "no_price_at_t")


def no_price_attrition(statuses):
    """Share of eligible EDGAR 10-K filers (gate_panel rows) that cannot be priced (no ticker, rejected identity, no Yahoo
    data, or stale price) -> (rate, n_no_price, n_total)."""
    s = list(statuses)
    n = sum(1 for x in s if x in NO_PRICE_STATUSES)
    return (n / len(s) if s else None), n, len(s)


# ---------------- spec v1.8 (pre-real-rule calibration change) ----------------
EXPLORATORY_LABEL = "exploratory_only"
SENSITIVITY_LABEL = "sensitivity (formations 2017-01..2019-12; expected underpowered)"
RIGHT_TAIL_GATE = 0.10
T_CRIT = 1.96


def right_tail_share(t_signed, crit=T_CRIT):
    t = np.asarray(t_signed, float)
    return float((t > crit).mean())


def p_empirical_right(t, null_signed):
    """One-sided empirical p: (1 + #null >= t) / (1 + N)."""
    null = np.asarray(null_signed, float)
    return (1 + int((null >= t).sum())) / (1 + null.size)


def gate_v18(shares_by_variant):
    """STOP (True) if any main variant's right-tail share (t > +1.96, lag 3) exceeds 10%."""
    return any(v > RIGHT_TAIL_GATE for v in shares_by_variant.values())


def verdict_v18(excess_ci_low, excess_ci_high, fdr_q, t, alpha_t, null_p95_t, null_p95_alpha_t, mde_annual, economic_floor=0.025):
    """One-sided v1.8 verdict. pass: excess_ci_low > 0, fdr_q < 0.10, t > 1.96 and t > placebo p95 (signed), alpha t > 1.96
    and alpha t > placebo alpha p95 (signed). factor_explained: the excess conditions hold, the alpha conditions do not.
    fail: excess_ci_high < max(MDE, 0.025). underpowered: otherwise."""
    ex_ok = excess_ci_low > 0 and fdr_q < 0.10 and t > T_CRIT and t > null_p95_t
    if ex_ok:
        return "pass" if (alpha_t > T_CRIT and alpha_t > null_p95_alpha_t) else "factor_explained"
    if excess_ci_high < max(mde_annual, economic_floor):
        return "fail"
    return "underpowered"


def align_factors(months, ff_by_month):
    """Factor rows for exactly the portfolio months (YYYY-MM keys). Raises on any missing or mis-shaped key."""
    import re
    rows = []
    for m in months:
        if not re.fullmatch(r"\d{4}-\d{2}", m):
            raise ValueError("bad month key %r" % m)
        if m not in ff_by_month:
            raise KeyError("factor month %s missing" % m)
        rows.append([ff_by_month[m][c] for c in FF_COLS])
    return np.array(rows, float)
