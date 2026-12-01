"""v2.3 DRAFT (t136u): long-short re-run with the v2.3 cost model (SPEC_v2.3_DRAFT.md s21). NOT RUN: main() refuses until
SPEC_v2.3.md is frozen and recorded in trial_log (unlock_verify.require_frozen_spec). Needs no Ken French data.
Changes vs step 4 (v2.2): K1 from OSAP-native assignment + signal-updating schedule (k1_cost.k1_osap); no family-median
imputation: Price, Size, STreversal are 'no_cost_data' (net p = 1 in Holm, break-even reported); cost multiples 1x/2x/4x
(short cost 10/20/40 bps/month); combinations exclude no_cost_data components."""
import os, sys, csv, json, time
import numpy as np
import pandas as pd
from m01 import partition_guard as G, placebo_v2 as P, placebo_v22 as V, k1_cost as K, step4 as S4, unlock_verify as U
from m01.config import MIN_USABLE_MONTHS

VARIANTS = {"net1x": (1.0, 10.0), "net2x": (2.0, 20.0), "net4x": (4.0, 40.0), "gross": (0.0, 0.0)}
NET = ("net1x", "net2x", "net4x")
OSAP_DEFAULT_Q = 0.2          # 01_PortfolioFunction.R line 92
MAX_TURN_LS = 4.0             # upper bound of monthly traded weight, both legs (each leg fully sold + bought: 2 + 2)


def doc23(path=P.SIGNALDOC):
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Cat.Signal"] != "Predictor":
                continue
            f = lambda k: float(r[k]) if r[k] not in ("", None) else None
            out[r["Acronym"]] = dict(year=int(r["Year"]), q=f("LS Quantile") or OSAP_DEFAULT_Q, sign=f("Sign") or 1.0,
                                     cat_form=r["Cat.Form"] or "continuous", period=f("Portfolio Period"),
                                     start_month=f("Start Month"), stock_weight=r["Stock Weight"] or "EW",
                                     filter=r["Filter"] or None, q_filter=r["Quantile Filter"] or None,
                                     authors=r["Authors"], journal=r["Journal"], longdesc=r["LongDescription"])
    return out


def cost_flags(d, has_signal):
    fl = []
    if not has_signal:
        return ["no_cost_data"]
    if d["stock_weight"] == "VW":
        fl.append("EW_proxy_for_VW")
    if d["filter"]:
        fl.append("crsp_filter_not_applied")
    if d["q_filter"]:
        fl.append("nyse_breakpoints_not_applied")
    return fl


def k1_v23(doc, log, predictor_firm=V.PREDICTOR_FIRM, sha=V.PREDICTOR_FIRM_SHA):
    """dict rule -> DataFrame by RETURN month (signal month + 1) with long, short, total, turn_long, turn_short; None =
    no_cost_data."""
    spr, st = G.load_firm_parquet(predictor_firm, "train", ["permno", "BidAskSpread"], expected_sha256=sha)
    log["spread_stamp"] = st
    hs = K.half_spreads(spr)
    del spr
    names = set(G.parquet_columns(predictor_firm))
    out = {}
    for s, d in sorted(doc.items()):
        if s not in names:
            out[s] = None
            continue
        sig, _ = G.load_firm_parquet(predictor_firm, "train", ["permno", s], check_sha=False)
        k = K.k1_osap(sig.rename(columns={s: "signal"}), hs, d["q"], d["sign"], d["cat_form"], d["period"], d["start_month"])
        k.index = S4.to_return_month(k["total"]).index
        out[s] = k
    log["no_cost_data"] = sorted(s for s, v in out.items() if v is None)
    return out


def build_series_v23(ret, k1, doc, opt, col="total", short_cost=True):
    """In-window variant series per rule. ret: DataFrame (decimal) by Period. K1 gaps inside the window: the rule's own
    window median (as v2.2). no_cost_data rules: gross only (net variants None)."""
    series, info = {}, {}
    for s in ret.columns:
        a, b = P.window(doc[s]["year"], opt)
        g = ret[s][(ret.index >= a) & (ret.index <= b)].dropna()
        kk = k1.get(s)
        info[s] = dict(year=doc[s]["year"], start=str(a), end=str(b), T=len(g), testable=len(g) >= MIN_USABLE_MONTHS,
                       cost_flags=cost_flags(doc[s], kk is not None))
        v = {"gross": g}
        if kk is not None:
            k = kk[col].reindex(g.index)
            info[s]["k1_imputed_months"] = int(k.isna().sum())
            k = k.fillna(k.median()) if k.notna().any() else k
            tcol = "turn_long" if col == "long" else None
            turn = (kk["turn_long"] if col == "long" else kk["turn_long"].add(kk["turn_short"], fill_value=0)).reindex(g.index)
            info[s].update(k1_mean=float(k.mean()) if len(k) else None, turnover_mean=float(turn.mean()) if turn.notna().any() else None)
            for var, (m, bps) in VARIANTS.items():
                if var != "gross":
                    v[var] = g - m * k - (bps / 1e4 if short_cost else 0.0)
        else:
            for var in NET:
                v[var] = None
        series[s] = v
    return series, info


def break_even(gross_mean, k1_mean, turnover_mean, short_cost_bps=10.0, max_turn=MAX_TURN_LS):
    """Monthly cost budget at which the net mean is 0 (= gross mean - short cost) and the break-even ONE-WAY cost per
    unit traded (budget / turnover). For no_cost_data the turnover is unknown: a LOWER bound at the maximum turnover."""
    budget = gross_mean - short_cost_bps / 1e4
    out = dict(budget_per_month=budget, k1_multiple=(budget / k1_mean) if k1_mean else None)
    if turnover_mean:
        out["one_way_cost"] = budget / turnover_mean
    else:
        out["one_way_cost_lower_bound_at_max_turnover"] = budget / max_turn
    return out


def tests_v23(series, info, boot_reps=V.BOOT_REPS):
    names = sorted(s for s in series if info[s]["testable"])
    res = {}
    for var in VARIANTS:
        st, bp = {}, {}
        for s in names:
            x = series[s].get(var)
            if x is None:
                st[s] = dict(T=info[s]["T"], mean=None, t=None, p=1.0, no_cost_data=True); bp[s] = 1.0
            else:
                st[s] = V.nw_test(x.values); bp[s] = V.boot_p(x.values, boot_reps)
        sel, padj = S4.holm({s: st[s]["p"] for s in names})
        selb, padjb = S4.holm(bp)
        res[var] = dict(primary_holm_nw=dict(n_family=len(names), n_selected=len(sel), selected=sel),
                        robustness_holm_boot=dict(n_selected=len(selb), selected=selb),
                        per_rule={s: dict(st[s], p_holm=padj[s], p_boot=bp[s], p_boot_holm=padjb[s]) for s in names})
    return res


def main(out_dir, boot_reps=V.BOOT_REPS):
    spec_sha = U.require_frozen_spec()
    t0 = time.time(); os.makedirs(out_dir, exist_ok=True)
    doc = doc23()
    df, stamp = G.load_parquet(S4.PORTS_FILE, "train", columns=["signalname", "port", "date", "ret"], expected_sha256=S4.PORTS_SHA)
    df["m"] = pd.to_datetime(df["date"]).dt.to_period("M")
    ls = V.ls_decimal(df)
    log = {}
    k1 = k1_v23(doc, log)
    res = dict(spec="SPEC_v2.3.md sha256 %s" % spec_sha, label="exploratory_posthoc", data_stamp=stamp, cost_log=log, options={})
    for opt in ("B", "A"):
        series, info = build_series_v23(ls, k1, doc, opt)
        nc = [s for s in series if "no_cost_data" in info[s]["cost_flags"]]
        cser = {s: v for s, v in series.items() if s not in nc}
        cmb, cdiag = S4.combos(cser, ls, doc, opt, variants=list(VARIANTS), exclude=nc)
        for c, v in cmb.items():
            series[c] = v
            info[c] = dict(start=S4.COMBOS[opt]["start"], end=str(P.TRAIN_END), T=len(v["gross"]), testable=len(v["gross"]) >= MIN_USABLE_MONTHS,
                           cost_flags=["components"])
        tests = tests_v23(series, info, boot_reps)
        be = {s: break_even(tests["gross"]["per_rule"][s]["mean"], info[s].get("k1_mean"), info[s].get("turnover_mean"))
              for s in tests["gross"]["per_rule"]}
        res["options"][opt] = dict(n_family=len(series), combos=cdiag, tests=tests, info=info, break_even=be)
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "ls_v23_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    return res


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(G.BASE, "m01", "v23_out"))
