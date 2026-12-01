"""v2.3 DRAFT (t136u): long-only family (SPEC_v2.3_DRAFT.md s20). NOT RUN: main() refuses unless the owner's unlock
verifies (unlock_verify.verify('longonly')) and SPEC_v2.3.md is frozen. Market data ONLY via kf_slice.load_slice.
PRIMARY: one-sided CAPM alpha of (R_long - RF) on Mkt-RF, OLS with Newey-West HAC (Bartlett, lag floor(4 (T/100)^(2/9))),
statsmodels; Holm FWER 0.05 over all 215 rules (no_cost_data: net p = 1). Variant: NET 1x primary; 2x, 4x, gross reported.
DIAGNOSTIC: arch StepM (zero-filled, as v2 s11) on the CAPM-hedged series (R_long - RF - beta_hat (Mkt-RF)).
DESCRIPTIVE: raw long-minus-market excess (mean, NW t), beta, MDE (FROZEN_SPEC.yaml line 104 formula), max drawdown,
break-even one-way cost."""
import os, sys, json, math, time
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from m01 import partition_guard as G, placebo_v2 as P, placebo_v22 as V, step4 as S4, ls_v23 as L, kf_slice as KS, unlock_verify as U
from m01.config import MIN_USABLE_MONTHS

MAX_TURN_LONG = 2.0           # upper bound of monthly traded weight of one leg (sell 1 + buy 1)


def capm(y, x):
    """y, x aligned 1-d arrays (excess returns). Returns alpha, beta, NW t of alpha, one-sided p (H1 alpha > 0), lag, T,
    residual sd."""
    y = np.asarray(y, float); x = np.asarray(x, float); T = len(y); lag = V.nw_lag(T)
    r = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": lag})
    t = float(r.tvalues[0])
    return dict(T=T, lag=lag, alpha=float(r.params[0]), beta=float(r.params[1]), t=t, p=float(norm.sf(t)),
                resid_sd=float(np.std(r.resid, ddof=2)))


def max_drawdown(r):
    w = np.cumprod(1.0 + np.asarray(r, float))
    peak = np.maximum.accumulate(np.concatenate([[1.0], w]))[1:]
    return float((w / peak - 1.0).min())


def mde(x):
    """registered_MDE = 2.8 * sigma_annual / sqrt(T_years) (FROZEN_SPEC.yaml line 104), x monthly."""
    x = np.asarray(x, float)
    return float(2.8 * x.std(ddof=1) * math.sqrt(12) / math.sqrt(len(x) / 12.0))


def evaluate(series, info, mkt, variants=tuple(L.VARIANTS)):
    """series: rule -> {variant: Series of long-leg total return (decimal) or None}. mkt: DataFrame mkt_rf, rf by Period."""
    names = sorted(s for s in series if info[s]["testable"])
    res, hedged = {}, {}
    for var in variants:
        per = {}
        for s in names:
            r = series[s].get(var)
            if r is None:
                per[s] = dict(no_cost_data=True, p=1.0)
                continue
            m = mkt.reindex(r.index).dropna()
            r = r.reindex(m.index)
            c = capm((r - m["rf"]).values, m["mkt_rf"].values)
            ex = r - (m["mkt_rf"] + m["rf"])
            c.update(raw_excess=V.nw_test(ex.values), mde_raw_excess=mde(ex.values),
                     mde_alpha=float(2.8 * c["resid_sd"] * math.sqrt(12) / math.sqrt(c["T"] / 12.0)),
                     max_drawdown=max_drawdown(r.values), mean_total=float(r.mean()))
            per[s] = c
            if var == "net1x":
                hedged[s] = (r - m["rf"]) - c["beta"] * m["mkt_rf"]
        sel, padj = S4.holm({s: per[s]["p"] for s in names})
        for s in names:
            per[s]["p_holm"] = padj[s]
        res[var] = dict(primary_holm_capm=dict(n_family=len(names), n_selected=len(sel), selected=sel), per_rule=per)
    return res, hedged


def stepm_hedged(hedged):
    if not hedged:
        return None
    panel = pd.DataFrame(hedged)
    panel = panel[panel.index <= P.TRAIN_END].fillna(0.0)
    return P.family_tests(panel)


def break_even_long(gross_alpha, turnover_mean):
    if turnover_mean:
        return dict(budget_per_month=gross_alpha, one_way_cost=gross_alpha / turnover_mean)
    return dict(budget_per_month=gross_alpha, one_way_cost_lower_bound_at_max_turnover=gross_alpha / MAX_TURN_LONG)


def main(out_dir):
    spec_sha = U.require_frozen_spec()
    info_unlock = U.verify("longonly"); U.record_run(info_unlock)
    t0 = time.time(); os.makedirs(out_dir, exist_ok=True)
    mkt = KS.load_slice("monthly")
    doc = L.doc23()
    df, stamp = G.load_parquet(S4.PORTS_FILE, "train", columns=["signalname", "port", "date", "ret"], expected_sha256=S4.PORTS_SHA)
    df["m"] = pd.to_datetime(df["date"]).dt.to_period("M")
    ls = V.ls_decimal(df)
    longret, _ = S4.long_legs(df)
    log = {}
    k1 = L.k1_v23(doc, log)
    res = dict(spec="SPEC_v2.3.md sha256 %s" % spec_sha, unlock=info_unlock, label="exploratory_posthoc", data_stamp=stamp,
               options={})
    for opt in ("B", "A"):
        series, info = L.build_series_v23(longret, k1, doc, opt, col="long", short_cost=False)
        nc = [s for s in series if "no_cost_data" in info[s]["cost_flags"]]
        cmb, cdiag = S4.combos({s: v for s, v in series.items() if s not in nc}, ls, doc, opt, variants=list(L.VARIANTS), exclude=nc)
        for c, v in cmb.items():
            series[c] = v
            info[c] = dict(T=len(v["gross"]), testable=len(v["gross"]) >= MIN_USABLE_MONTHS, cost_flags=["components"])
        ev, hedged = evaluate(series, info, mkt)
        ft = stepm_hedged(hedged)
        be = {s: break_even_long(ev["gross"]["per_rule"][s]["alpha"], info[s].get("turnover_mean"))
              for s in ev["gross"]["per_rule"] if "alpha" in ev["gross"]["per_rule"][s]}
        res["options"][opt] = dict(n_family=len(series), combos=cdiag, tests=ev, info=info, break_even=be,
                                   stepm_hedged_net1x=dict(n_selected=ft["n_selected"], selected=ft["selected"]) if ft else None)
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "longonly_v23_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    return res


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(G.BASE, "m01", "v23_out"))
