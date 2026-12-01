"""v2.3 DRAFT (t136u): Tier 1 market-timing rules (SPEC_v2.3_DRAFT.md s22). NOT RUN: main() refuses unless the owner's
unlock verifies (unlock_verify.verify('tier1')) and SPEC_v2.3.md is frozen. Market data ONLY via kf_slice.load_slice.
Asset = US market total return (Mkt-RF + RF); cash = RF. Position decided at the close of period t, held over t+1.
Cost = COST_ONE_WAY (10 bps, m01/config.py) x multiple x |pos_t+1 - pos_t|. Benchmark = buy-and-hold market.
Test (DR-M0.1 s2/s6, locked t114u): one-sided studentized circular-block-bootstrap dSR test, m01/sr_boot.dsr_test
(rule excess vs buy-and-hold excess, monthly); Holm FWER 0.05 over the Tier 1 family; SESOI dSR >= 0.10/yr."""
import os, sys, json, math
import numpy as np
import pandas as pd
from m01 import placebo_v2 as P, placebo_v22 as V, sr_boot as SB, kf_slice as KS, unlock_verify as U, step4 as S4
from scipy.stats import binom
from m01.config import COST_ONE_WAY, SESOI_DSR_ANNUAL, BOOT_SEED

RULES = {  # name: (frequency, post-publication window start, trial_log id)
    "T1_Faber_SMA10m": ("monthly", "2008-01", "rule_11"),
    "T2_BLL_SMA200d": ("daily", "1993-01", "rule_02"),
    "T3_TSMOM_12m_longflat": ("monthly", "2013-01", "rule_03"),
}
CONTROL = "C0_coin_flip"          # trial_log rule_04, control: reported, not in the Holm family
MULTIPLES = {"net1x": 1.0, "net2x": 2.0, "net4x": 4.0, "gross": 0.0}


def total_index(mkt_rf, rf):
    return (1.0 + mkt_rf + rf).cumprod()


def pos_sma(index, n):
    """1 if the close is above its n-period simple moving average (current close included, Faber 2007), else 0;
    returned SHIFTED by one period (the position held over t+1 uses information up to t only). NaN until n closes."""
    sma = index.rolling(n, min_periods=n).mean()
    raw = (index > sma).astype(float).where(sma.notna())
    return raw.shift(1)


def pos_tsmom(mkt_rf, n=12):
    """1 if the cumulative excess return over the last n months is > 0, else 0 (long/flat version of Moskowitz, Ooi &
    Pedersen 2012 12-month lookback; their strategy goes short instead of flat). Shifted by one period."""
    cum = (1.0 + mkt_rf).rolling(n, min_periods=n).apply(np.prod, raw=True) - 1.0
    return (cum > 0).astype(float).where(cum.notna()).shift(1)


def pos_coin(index, seed=BOOT_SEED):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.integers(0, 2, len(index)).astype(float), index=index)


def strategy(pos, mkt_rf, rf, multiple):
    """Return of the switching strategy; first period with a position pays a full entry if pos = 1."""
    p = pos.dropna()
    r = p * (mkt_rf.reindex(p.index) + rf.reindex(p.index)) + (1 - p) * rf.reindex(p.index)
    turn = p.diff().abs()
    if len(p):
        turn.iloc[0] = abs(p.iloc[0])          # entry from cash
    return r - COST_ONE_WAY * multiple * turn, turn


def to_monthly(daily_r):
    return (1.0 + daily_r).groupby(daily_r.index.to_period("M")).prod() - 1.0


def rule_returns(name, mon, day=None):
    """Monthly strategy returns per cost variant, plus monthly turnover."""
    freq = RULES[name][0] if name in RULES else "monthly"
    if freq == "daily":
        idx = total_index(day["mkt_rf"], day["rf"]); pos = pos_sma(idx, 200)
        out = {}
        for v, m in MULTIPLES.items():
            r, turn = strategy(pos, day["mkt_rf"], day["rf"], m)
            out[v] = to_monthly(r)
        out["turnover"] = turn.groupby(turn.index.to_period("M")).sum()
        out["in_market"] = pos.dropna().groupby(pos.dropna().index.to_period("M")).mean()
        return out
    if name == "T1_Faber_SMA10m":
        pos = pos_sma(total_index(mon["mkt_rf"], mon["rf"]), 10)
    elif name == "T3_TSMOM_12m_longflat":
        pos = pos_tsmom(mon["mkt_rf"], 12)
    else:
        pos = pos_coin(mon.index)
    out = {}
    for v, m in MULTIPLES.items():
        out[v], turn = strategy(pos, mon["mkt_rf"], mon["rf"], m)
    out["turnover"] = turn; out["in_market"] = pos.dropna()
    return out


def evaluate(mon, day, B=10_000):
    bh = mon["mkt_rf"] + mon["rf"]
    res = {}
    for name in list(RULES) + [CONTROL]:
        start = pd.Period(RULES[name][1] if name in RULES else "1993-01", "M")
        rr = rule_returns(name, mon, day)
        per = {}
        for v in MULTIPLES:
            r = rr[v][(rr[v].index >= start) & (rr[v].index <= P.TRAIN_END)].dropna()
            b = bh.reindex(r.index); f = mon["rf"].reindex(r.index)
            t = SB.dsr_test((r - f).values, (b - f).values, B=B)
            per[v] = dict(t, mde=SB.mde_dsr(t["se"]), mean_diff=V.nw_test((r - b).values),
                          max_drawdown=_mdd(r.values), max_drawdown_bh=_mdd(b.values), start=str(r.index.min()),
                          end=str(r.index.max()), meets_sesoi_point=bool(t["dsr"] >= SESOI_DSR_ANNUAL))
        tw = rr["turnover"]; tw = tw[(tw.index >= start) & (tw.index <= P.TRAIN_END)]
        per["switches_per_year"] = float(tw.sum() / max(len(tw) / 12.0, 1e-9))
        res[name] = per
    for v in MULTIPLES:
        sel, padj = S4.holm({n: res[n][v]["p_one_sided"] for n in RULES})
        res.setdefault("holm", {})[v] = dict(selected=sel, p_holm=padj)
    return res


PLACEBO_N, PLACEBO_P_SWITCH, PLACEBO_START = 200, 1.0 / 6.0, "1993-01"


def placebo_gate(mon, n=PLACEBO_N, p_switch=PLACEBO_P_SWITCH, B=10_000, start=PLACEBO_START):
    """Tier 1 placebo gate (v2.1 s14: TSMOM needs its own gate; FROZEN_SPEC.yaml s7: 200 random rules). Random
    in/out timing rules: Markov chain, switch probability 1/6 per month (about two switches a year, Faber 2007 reports
    'less than one round-trip trade per year'), seed BOOT_SEED + i, NET 1x, same dSR test and window 1993-01..2020-12.
    PASS iff #(one-sided p < 0.05) <= binom.ppf(0.95, n, 0.05)."""
    s = pd.Period(start, "M")
    m = mon[(mon.index >= s) & (mon.index <= P.TRAIN_END)]
    bh = m["mkt_rf"] + m["rf"]
    ps = []
    for i in range(n):
        rng = np.random.default_rng(BOOT_SEED + i)
        sw = rng.random(len(m)) < p_switch
        pos = (np.cumsum(sw) + rng.integers(0, 2)) % 2
        r, _ = strategy(pd.Series(pos.astype(float), index=m.index), m["mkt_rf"], m["rf"], 1.0)
        ps.append(SB.dsr_test((r - m["rf"]).values, (bh - m["rf"]).values, B=B)["p_one_sided"])
    k = int(sum(p < 0.05 for p in ps)); lim = int(binom.ppf(0.95, n, 0.05))
    return dict(n=n, n_p_lt_005=k, limit=lim, verdict="PASS" if k <= lim else "FAIL", p_switch=p_switch, start=start)


def _mdd(r):
    w = np.cumprod(1.0 + np.asarray(r, float))
    peak = np.maximum.accumulate(np.concatenate([[1.0], w]))[1:]
    return float((w / peak - 1.0).min())


def index_baseline(mon, fee_annual, start="1993-01"):
    """Index-fund baseline net of a pre-registered fee: total market return minus fee/12 per month."""
    s = pd.Period(start, "M")
    m = (mon["mkt_rf"] + mon["rf"])[(mon.index >= s) & (mon.index <= P.TRAIN_END)] - fee_annual / 12.0
    ex = m - mon["rf"].reindex(m.index)
    return dict(start=str(m.index.min()), T=len(m), fee_annual=fee_annual, mean_net=float(m.mean()),
                sharpe_annual=float(ex.mean() / ex.std(ddof=1) * math.sqrt(12)), max_drawdown=_mdd(m.values),
                cum_net=float((1 + m).prod() - 1))


def main(out_dir, fee_annual=0.0003):
    spec_sha = U.require_frozen_spec()
    info = U.verify("tier1"); U.record_run(info)
    os.makedirs(out_dir, exist_ok=True)
    mon, day = KS.load_slice("monthly"), KS.load_slice("daily")
    gate = placebo_gate(mon)
    res = dict(spec="SPEC_v2.3.md sha256 %s" % spec_sha, unlock=info, label="exploratory_posthoc", placebo_gate=gate,
               rules=evaluate(mon, day) if gate["verdict"] == "PASS" else "NOT RUN: Tier 1 placebo gate FAILED",
               index_baseline={s: index_baseline(mon, fee_annual, s) for s in sorted({v[1] for v in RULES.values()})})
    with open(os.path.join(out_dir, "tier1_v23_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    return res


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "v23_out"))
