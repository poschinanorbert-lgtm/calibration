"""Step 4 of FROZEN_SPEC_v2 s8 under FROZEN_SPEC_v2.2 (owner GO t129u, pt129u "go step 4"): first train run of the REAL
OSAP predictors (212, SignalDoc Cat.Signal == 'Predictor') plus the combinations C1-C3 (v2 s4; D3: inputs Year <= 2005,
tested 2006-01..2020-12; Option A: Year <= 2012, 2013-01..2020-12, v2 s2a). Every file is read through m01.partition_guard
(train: cut 2020-12). Verdicts are exploratory_only (v2 s8 step 4). Nothing from validation / final_confirm is loaded.
PRIMARY (v2.2 s16): one-sided NW-HAC mean LS test, NET 1x (gross - K1 - 10 bps/month), Holm FWER 0.05 over the family.
Sensitivities NET 2x, GROSS; robustness arch SPA one-model bootstrap p (10,000 reps) + Holm; SECONDARY (s17, gross): Wolf
legs + Holm, zero-filled StepM, SPA. Long-only log (s18) and index-fund baseline (v2.1 s14) need Ken French values, read
only through m01.kf_loader (pre-freeze two-key guard); if the guard refuses, they are logged as BLOCKED, never bypassed.
Usage (repo root): python -m m01.step4 OUT_DIR   |   python -m m01.step4 OUT_DIR --longonly-only"""
import os, sys, csv, json, time
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests
from m01 import partition_guard as G, placebo_v2 as P, placebo_v22 as V, k1_cost as K, kf_loader as KL
from m01.config import MIN_USABLE_MONTHS

PORTS_FILE = os.path.join(P.RAW, "OSAP_PredictorPortsFull.parquet")
PORTS_SHA = "76599d94beab94cc8973d8a126e8efbed98ee79f677738c55b2389f17387ba96"   # m01/data_pin_t116u.json
KF_ZIP = os.path.join(G.BASE, "raw", "kf", "2026-12-01", "F-F_Research_Data_Factors_CSV.zip")
KF_ZIP_SHA = "b03d39e4bb253dda0f14893db3b78e64b40b8d6549a0fc0fd4111dae84c98618"  # m01/kf_pinning.json ff3_monthly
FWER = 0.05
COMBOS = {"B": dict(max_year=2005, start="2006-01"), "A": dict(max_year=2012, start="2013-01")}
C2_LOOKBACK, C3_LOOKBACK = 120, 12
LONG_SECTION = 0   # first section of F-F_Research_Data_Factors.csv = monthly factors (kf_pinning.json sections[0])


def predictor_doc(path=P.SIGNALDOC):
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Cat.Signal"] == "Predictor":
                out[r["Acronym"]] = dict(year=int(r["Year"]), q=float(r["LS Quantile"]) if r["LS Quantile"] else V.DEFAULT_Q,
                                         q_from_doc=bool(r["LS Quantile"]), sign=float(r["Sign"]), authors=r["Authors"],
                                         journal=r["Journal"], longdesc=r["LongDescription"], cat_economic=r["Cat.Economic"],
                                         stock_weight=r["Stock Weight"], portfolio_period=r["Portfolio Period"])
    return out


def to_return_month(k):
    """Signal-month (yyyymm int) index -> return-month Period index (= signal month + 1, v2.2 s19)."""
    idx = pd.PeriodIndex([pd.Period(year=int(m) // 100, month=int(m) % 100, freq="M") for m in k.index]) + 1
    return pd.Series(k.values, index=idx)


def k1_predictors(doc, log):
    """K1 (both legs, signed signal) and long-leg K1 per predictor, by return month. None = no firm-level signal."""
    spr, st1 = G.load_firm_parquet(V.PREDICTOR_FIRM, "train", ["permno", "BidAskSpread"], expected_sha256=V.PREDICTOR_FIRM_SHA)
    log["spread_stamp"] = st1
    hs = K.half_spreads(spr)
    del spr
    names = set(G.parquet_columns(V.PREDICTOR_FIRM))
    tot, lng = {}, {}
    for s, d in sorted(doc.items()):
        if s not in names:
            tot[s] = lng[s] = None
            continue
        sig, _ = G.load_firm_parquet(V.PREDICTOR_FIRM, "train", ["permno", s], check_sha=False)
        k = K.k1_by_leg(sig.rename(columns={s: "signal"}), hs, d["q"], d["sign"])
        tot[s] = to_return_month(k["total"]); lng[s] = to_return_month(k["long"])
    log["no_firm_signal"] = sorted(s for s, v in tot.items() if v is None)
    return tot, lng


def long_legs(df):
    """Highest-numbered portfolio per signal (OSAP LS = highest - lowest), decimal. Returns (DataFrame, max |LS - (hi-lo)|)."""
    out, dev = {}, {}
    for s, g in df.groupby("signalname"):
        num = sorted(p for p in g["port"].unique() if p != "LS")
        w = g.pivot_table(index="m", columns="port", values="ret").sort_index()
        out[s] = w[num[-1]] / 100.0
        if "LS" in w:
            dev[s] = float((w["LS"] - (w[num[-1]] - w[num[0]])).abs().max())
    return pd.DataFrame(out), dev


def build_long(longret, k1_long, doc, opt):
    """In-window long-leg gross and net (gross - long-leg K1; no short cost), same K1 imputation as V.build_series."""
    fam = pd.DataFrame({s: v for s, v in k1_long.items() if v is not None})
    fam_m = fam.median(axis=1); fam_all = float(np.nanmedian(fam.values))
    out = {}
    for s in longret.columns:
        a, b = P.window(doc[s]["year"], opt)
        g = longret[s][(longret.index >= a) & (longret.index <= b)].dropna()
        k = k1_long[s].reindex(g.index) if k1_long.get(s) is not None else fam_m.reindex(g.index)
        k = (k.fillna(k.median()) if k.notna().any() else k).fillna(fam_all)
        out[s] = dict(gross=g, net=g - k)
    return out


def combos(series, ls_full, doc, opt, variants=None, exclude=()):
    """C1 1/N, C2 trailing-120m-mean weights (positive part, normalised; OUR ADAPTATION v2 s4), C3 factor momentum (hold
    components with positive trailing 12-month gross sum, equal weight; none held -> 0). Weights use gross LS returns of
    months <= t-1 only; they are applied to each variant's component series (component K1 + short cost; switching cost
    between components NOT charged and netting across components ignored: approximation)."""
    c = COMBOS[opt]
    # v2.3 DRAFT: variants / exclude (no_cost_data components) are optional; defaults reproduce step 4 exactly
    elig = sorted(s for s in series if doc[s]["year"] <= c["max_year"] and s not in set(exclude))
    months = pd.period_range(c["start"], P.TRAIN_END, freq="M")
    full = pd.period_range(ls_full.index.min(), P.TRAIN_END, freq="M")
    Gf = ls_full[elig].reindex(full)
    m2 = Gf.shift(1).rolling(C2_LOOKBACK, min_periods=MIN_USABLE_MONTHS).mean().reindex(months)
    m3 = Gf.shift(1).rolling(C3_LOOKBACK, min_periods=C3_LOOKBACK).sum().reindex(months)
    out = {k: {} for k in ("C1", "C2", "C3")}
    diag = dict(eligible=len(elig), start=c["start"], end=str(P.TRAIN_END))
    for var in (variants or V.VARIANTS):
        R = pd.DataFrame({s: series[s][var] for s in elig}).reindex(months)
        ok = R.notna()
        out["C1"][var] = R.mean(axis=1).dropna()
        w2 = m2.clip(lower=0).where(ok, 0.0).fillna(0.0)
        tot2 = w2.sum(axis=1)
        out["C2"][var] = ((w2.mul(R.fillna(0.0)).sum(axis=1)) / tot2.where(tot2 > 0)).fillna(0.0)
        h3 = ((m3 > 0) & ok).astype(float)
        n3 = h3.sum(axis=1)
        out["C3"][var] = ((h3 * R.fillna(0.0)).sum(axis=1) / n3.where(n3 > 0)).fillna(0.0)
        if var == "gross":
            diag.update(C1_mean_n=float(ok.sum(axis=1).mean()), C2_months_all_nonpositive=int((tot2 <= 0).sum()),
                        C3_mean_n_held=float(n3.mean()), C3_months_none_held=int((n3 == 0).sum()))
    return out, diag


def holm(pvals, alpha=FWER):
    """dict name -> p. Returns (selected sorted list, dict name -> Holm-adjusted p) via statsmodels multipletests."""
    names = sorted(pvals)
    if not names:
        return [], {}
    rej, padj, _, _ = multipletests([pvals[n] for n in names], alpha=alpha, method="holm")
    return sorted(n for n, r in zip(names, rej) if r), {n: float(p) for n, p in zip(names, padj)}


def run_tests(rule_series, testable, boot_reps):
    res = {}
    for var in V.VARIANTS:
        st = {s: V.nw_test(rule_series[s][var].values) for s in testable}
        bp = {s: V.boot_p(rule_series[s][var].values, boot_reps) for s in testable}
        sel, padj = holm({s: st[s]["p"] for s in testable})
        selb, padjb = holm(bp)
        res[var] = dict(primary_holm_nw=dict(n_selected=len(sel), selected=sel, n_raw_p_lt_005=sum(st[s]["p"] < 0.05 for s in testable)),
                        robustness_holm_boot=dict(n_selected=len(selb), selected=selb, n_raw_p_lt_005=sum(p < 0.05 for p in bp.values())),
                        per_rule={s: dict(st[s], p_holm=padj[s], p_boot=bp[s], p_boot_holm=padjb[s]) for s in testable})
    return res


def market_train():
    """Total US market return Mkt-RF + RF (decimal), months <= train cutoff. Values only via kf_loader.load_values
    (raises PreFreezeAccessError unless decisions/UNFREEZE_M1.flag is approved AND unfreeze=True)."""
    sha = G.sha256_file(KF_ZIP)
    if sha != KF_ZIP_SHA:
        raise ValueError("KF sha256 mismatch")
    rows = KL.load_values(KF_ZIP, LONG_SECTION, unfreeze=True)
    end = G.cutoff("train"); lim = end.year * 100 + end.month
    d = {}
    for line in rows:
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 5 and p[0].isdigit() and len(p[0]) == 6 and int(p[0]) <= lim:
            d[pd.Period(year=int(p[0]) // 100, month=int(p[0]) % 100, freq="M")] = (float(p[1]) + float(p[4])) / 100.0, float(p[4]) / 100.0
    mkt = pd.Series({k: v[0] for k, v in d.items()}).sort_index()
    rf = pd.Series({k: v[1] for k, v in d.items()}).sort_index()
    if len(mkt) and mkt.index.max() > pd.Period(end, "M"):
        raise AssertionError("guard failure")
    return mkt, rf, dict(file=os.path.basename(KF_ZIP), sha256=sha, max_month=str(mkt.index.max()) if len(mkt) else None)


def long_only_and_baseline(out_dir, rules=None):
    """s18 long-only excess (long-leg net minus market) for every predictor and the index-fund baseline per window; reads
    the long-leg CSVs written by main(). BLOCKED (logged) if the kf_loader guard refuses."""
    res = dict(spec_section="FROZEN_SPEC_v2.2 s18 + v2.1 s14", kf_file=os.path.basename(KF_ZIP), kf_sha256_pinned=KF_ZIP_SHA)
    try:
        mkt, rf, stamp = market_train()
    except KL.PreFreezeAccessError as e:
        res.update(status="BLOCKED", reason=str(e),
                   to_unblock="owner creates decisions/UNFREEZE_M1.flag with a line 'unfreeze_approved_by: <id>', then "
                              "python -m m01.step4 %s --longonly-only" % out_dir)
        with open(os.path.join(out_dir, "step4_longonly.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
        return res
    res.update(status="computed", kf_stamp=stamp, options={})
    for opt in ("B", "A"):
        L = pd.read_csv(os.path.join(out_dir, "step4_longleg_net_%s.csv" % opt), index_col=0)
        L.index = pd.PeriodIndex(L.index, freq="M")
        per = {}
        for s in (rules or L.columns):
            x = L[s].dropna()
            ex = (x - mkt.reindex(x.index)).dropna()
            if len(ex) >= MIN_USABLE_MONTHS:
                per[s] = dict(V.nw_test(ex.values), start=str(ex.index.min()), end=str(ex.index.max()))
        res["options"][opt] = dict(long_only_excess=per, index_baseline=baseline(mkt, rf, L.apply(lambda c: c.dropna().index.min())))
    with open(os.path.join(out_dir, "step4_longonly.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    return res


def baseline(mkt, rf, starts):
    """Index-fund baseline (v2.1 s14): total market return over each distinct window start .. 2020-12 (gross of fund fees
    and tax: fees/tax enter in the final report)."""
    out = {}
    for a in sorted(set(starts.dropna())):
        m = mkt[(mkt.index >= a) & (mkt.index <= P.TRAIN_END)]
        ex = m - rf.reindex(m.index)
        out[str(a)] = dict(T=len(m), mean_total=float(m.mean()), mean_excess=float(ex.mean()),
                           sharpe_annual=float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)),
                           cum_total=float((1 + m).prod() - 1))
    return out


def main(out_dir, spec_sha, boot_reps=V.BOOT_REPS):
    t0 = time.time(); os.makedirs(out_dir, exist_ok=True)
    doc = predictor_doc()
    years = {s: d["year"] for s, d in doc.items()}
    df, stamp = G.load_parquet(PORTS_FILE, "train", columns=["signalname", "port", "date", "ret"], expected_sha256=PORTS_SHA)
    df["m"] = pd.to_datetime(df["date"]).dt.to_period("M")
    assert set(df.signalname.unique()) == set(doc), "predictor set mismatch"
    ls = V.ls_decimal(df)
    longret, dev = long_legs(df)
    log = dict(return_units="OSAP ret in percent (Release Notes 2026.10 line 81) -> decimal before costs",
               signal_sign="Predictors.parquet unsigned (Release Notes lines 75-77): long leg = top q of Sign x signal",
               n_q_from_doc=sum(d["q_from_doc"] for d in doc.values()), n_q_default_0p2=sum(not d["q_from_doc"] for d in doc.values()),
               max_abs_LS_minus_hi_lo=max(dev.values()))
    k1, k1l = k1_predictors(doc, log)
    log["k1_runtime_s"] = round(time.time() - t0, 1)
    res = dict(spec="FROZEN_SPEC_v2.2.md sha256 %s (commit c740135)" % spec_sha, order="t129u (pt129u 'go step 4')",
               label="exploratory_only (FROZEN_SPEC_v2 s8 step 4)", data_stamp=stamp, cost_log=log, fwer=FWER,
               boot_reps=boot_reps, options={})
    for opt in ("B", "A"):
        series, info = V.build_series(ls, k1, doc, opt)
        cmb, cdiag = combos(series, ls, doc, opt)
        rules = dict(series); rules.update(cmb)
        for c, v in cmb.items():
            info[c] = dict(start=COMBOS[opt]["start"], end=str(P.TRAIN_END), T=len(v["gross"]), testable=len(v["gross"]) >= MIN_USABLE_MONTHS,
                           k1_source="components")
        testable = sorted(s for s in rules if info[s]["testable"])
        tests = run_tests(rules, testable, boot_reps)
        lg = build_long(longret, k1l, doc, opt)
        pd.DataFrame({s: v["net"] for s, v in lg.items()}).sort_index().to_csv(os.path.join(out_dir, "step4_longleg_net_%s.csv" % opt))
        wl = P.wolf_legs(df, years, opt)
        selw, padjw = holm({s: r["p_one_sided"] for s, r in wl.items() if "p_one_sided" in r})
        panel, _ = P.build_panel(ls, years, opt)
        for c, v in cmb.items():
            panel[c] = v["gross"].reindex(panel.index).fillna(0.0)
        ft = P.family_tests(panel)
        res["options"][opt] = dict(role="PRIMARY" if opt == "B" else "sensitivity", n_family=len(rules), n_testable=len(testable),
                                   combos=cdiag, tests=tests, info=info,
                                   secondary_gross=dict(wolf_legs_holm=dict(n_selected=len(selw), selected=selw,
                                                                            per_rule={s: dict(r, p_holm=padjw.get(s)) for s, r in wl.items()}),
                                                        stepm_zero_filled=dict(n_selected=ft["n_selected"], selected=ft["selected"]),
                                                        spa=ft["spa_pvalues"], panel_T=ft["T"]))
        print(opt, {v: t["primary_holm_nw"]["n_selected"] for v, t in tests.items()}, flush=True)
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "step4_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    summ = {k: v for k, v in res.items() if k != "options"}
    summ["options"] = {o: dict(n_family=v["n_family"], n_testable=v["n_testable"], combos=v["combos"],
                               tests={var: {kk: vv for kk, vv in t.items() if kk != "per_rule"} for var, t in v["tests"].items()},
                               secondary_gross={k: ({kk: vv for kk, vv in x.items() if kk != "per_rule"} if isinstance(x, dict) else x)
                                                for k, x in v["secondary_gross"].items()})
                       for o, v in res["options"].items()}
    with open(os.path.join(out_dir, "step4_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))
    lo = long_only_and_baseline(out_dir)
    print("long-only:", lo["status"])


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(G.BASE, "m01", "step4_out")
    if "--longonly-only" in sys.argv:
        print(json.dumps(long_only_and_baseline(out)["status"]))
    else:
        main(out, open(os.path.join(G.BASE, "FROZEN_SPEC_v2.2.sha256")).read().split()[0])
