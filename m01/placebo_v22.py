"""FROZEN_SPEC_v2.2 s16-s18: placebo gate under v2.2. Placebos only, train only, every file via m01.partition_guard.
PRIMARY: one-sided H1 mean LS return > 0, Newey-West HAC t (statsmodels, Bartlett kernel, lag = floor(4 (T/100)^(2/9)),
Newey & West 1994), p = normal upper tail; Holm at FWER 0.05 across the 114 placebos. Variants: NET 1x (primary:
gross - K1 - 10 bps/month short cost), NET 2x (sensitivity: gross - 2 K1 - 20 bps), GROSS (reported).
ROBUSTNESS: arch studentized stationary-bootstrap p (SPA with one model, reps 10,000) + Holm.
SECONDARY (gross): Wolf leg-vs-leg Sharpe test + Holm, zero-filled StepM, SPA. Usage: python -m m01.placebo_v22 OUT_DIR"""
import os, sys, csv, json, math, time
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from arch.bootstrap import SPA
from m01 import partition_guard as G, placebo_v2 as P, k1_cost as K
from m01.placebo_v21 import holm_select
from m01.config import BOOT_SEED, MIN_USABLE_MONTHS

PLACEBO_FIRM = os.path.join(P.RAW, "OSAP_Placebos.parquet")
PLACEBO_FIRM_SHA = "319f5ced3b67c054163794fbc0d45d92cd1f83fb2aad5cdebfad8794f876d717"
PREDICTOR_FIRM = os.path.join(P.RAW, "OSAP_Predictors.parquet")
PREDICTOR_FIRM_SHA = "8ed1aae86e820bfe0233dcc49d8bee057e087c64afabd3a15dbe016d96171edd"
BOOT_REPS = 10_000
DEFAULT_Q = 0.2           # PlaceboPortsFull holds quintiles (ports 01-05) when SignalDoc 'LS Quantile' is blank
VARIANTS = {"net1x": (1.0, 10.0), "net2x": (2.0, 20.0), "gross": (0.0, 0.0)}   # (K1 multiple, short cost bps/month)


def ls_decimal(df):
    """t128u repair: OSAP 'ret' is the monthly return IN PERCENT (Release Notes 2026.10 line 81). K1 and short costs are
    decimals, so the LS series is converted to decimal (/100) before any cost is subtracted. t-statistics are unchanged."""
    return df[df.port == "LS"].pivot_table(index="m", columns="signalname", values="ret").sort_index() / 100.0


def nw_lag(T):
    return int(math.floor(4 * (T / 100.0) ** (2.0 / 9.0)))


def nw_test(x):
    """One-sided test of mean > 0 with Newey-West HAC SE (statsmodels). Returns dict(T, lag, mean, t, p)."""
    x = np.asarray(x, float)
    T = len(x); L = nw_lag(T)
    r = sm.OLS(x, np.ones(T)).fit(cov_type="HAC", cov_kwds={"maxlags": L})
    t = float(r.tvalues[0])
    return dict(T=T, lag=L, mean=float(x.mean()), t=t, p=float(norm.sf(t)))


def boot_p(x, reps=BOOT_REPS, seed=BOOT_SEED):
    """arch studentized stationary bootstrap p-value of mean > 0 (SPA with one model, block int(sqrt(T))). SPA truncates the
    statistic at 0, so for a negative mean p is P(T* >= 0) (about 0.2-0.5), not near 1; only small p matter for Holm."""
    x = np.asarray(x, float)
    s = SPA(np.zeros(len(x)), -x[:, None], reps=reps, bootstrap="stationary", studentize=True, seed=seed)
    s.compute()
    return float(s.pvalues["consistent"])


def placebo_doc():
    out = {}
    with open(P.SIGNALDOC, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Cat.Signal"] == "Placebo":
                out[r["Acronym"]] = dict(year=int(r["Year"]), q=float(r["LS Quantile"]) if r["LS Quantile"] else DEFAULT_Q)
    return out


def k1_all(doc, log):
    """K1 per placebo indexed by RETURN month (signal month + 1). Spreads and signals cut at 2020-12 by the guard."""
    spr, st1 = G.load_firm_parquet(PREDICTOR_FIRM, "train", ["permno", "BidAskSpread"], expected_sha256=PREDICTOR_FIRM_SHA)
    log["spread_stamp"] = st1
    log["spread_unit_check_median_by_year"] = {str(y): float(spr[spr.yyyymm // 100 == y]["BidAskSpread"].median())
                                               for y in (1965, 1990, 2010) if (spr.yyyymm // 100 == y).any()}
    names = set(G.parquet_columns(PLACEBO_FIRM))
    out, sha_done = {}, False
    for s, d in sorted(doc.items()):
        if s not in names:
            out[s] = None
            continue
        sig, st2 = G.load_firm_parquet(PLACEBO_FIRM, "train", ["permno", s], expected_sha256=None if sha_done else PLACEBO_FIRM_SHA,
                                       check_sha=not sha_done)
        if not sha_done:
            log["placebo_firm_stamp"] = st2; sha_done = True
        k = K.k1_series(sig.rename(columns={s: "signal"}), spr, d["q"])
        idx = pd.PeriodIndex([pd.Period(year=int(m) // 100, month=int(m) % 100, freq="M") for m in k.index]) + 1
        out[s] = pd.Series(k.values, index=idx)
    return out


def build_series(ls, k1, doc, opt):
    """In-window gross / net series per placebo. K1 gaps inside the window: the placebo's own window median; placebo
    without firm-level signals: the family median K1 of that month (else the family overall median)."""
    fam = pd.DataFrame({s: v for s, v in k1.items() if v is not None})
    fam_m = fam.median(axis=1); fam_all = float(np.nanmedian(fam.values))
    series, info = {}, {}
    for s in ls.columns:
        a, b = P.window(doc[s]["year"], opt)
        g = ls[s][(ls.index >= a) & (ls.index <= b)].dropna()
        if k1[s] is not None:
            k = k1[s].reindex(g.index); src = "own"
            k = k.fillna(k.median()) if k.notna().any() else k
        else:
            k = fam_m.reindex(g.index); src = "family_median"
        k = k.fillna(fam_all)
        info[s] = dict(year=doc[s]["year"], start=str(a), end=str(b), T=len(g), k1_source=src,
                       k1_imputed_months=int(k1[s].reindex(g.index).isna().sum()) if k1[s] is not None else len(g),
                       k1_mean=float(k.mean()) if len(k) else None, testable=len(g) >= MIN_USABLE_MONTHS)
        series[s] = {v: K.net_returns(g, k, m, bps) for v, (m, bps) in VARIANTS.items()}
    return series, info


def main(out_dir, spec_sha, boot_reps=BOOT_REPS):
    t0 = time.time(); os.makedirs(out_dir, exist_ok=True)
    doc = placebo_doc()
    years = {s: d["year"] for s, d in doc.items()}
    _, df, stamp = P.load_placebos()
    ls = ls_decimal(df)
    log = {"return_units": "OSAP ret is in percent (Release Notes 2026.10 line 81); LS converted to decimal before costs"}
    k1 = k1_all(doc, log)
    res = dict(spec="FROZEN_SPEC_v2.2.md sha256 %s" % spec_sha, data_stamp=stamp, cost_log=log, n_family=P.N_FAMILY,
               gate_max_selected=P.GATE_MAX_SELECTED, fwer=0.05, seed=BOOT_SEED, boot_reps=boot_reps,
               long_only_log="not computed at the gate: market benchmark = Ken French Mkt-RF + RF, locked by m01/kf_loader "
                             "pre-freeze guard; computed from step 4 onward (FROZEN_SPEC_v2.2 s18)", variants={})
    for opt in ("B", "A"):
        series, info = build_series(ls, k1, doc, opt)
        testable = [s for s in series if info[s]["testable"]]
        v = {}
        for var in VARIANTS:
            st = {s: nw_test(series[s][var].values) for s in testable}
            bp = {s: boot_p(series[s][var].values, boot_reps) for s in testable}
            sel = holm_select({s: st[s]["p"] for s in testable})
            selb = holm_select(bp)
            v[var] = dict(primary_holm_nw=dict(n_selected=len(sel), share=len(sel) / P.N_FAMILY, selected=sel,
                                               n_raw_p_lt_005=sum(st[s]["p"] < 0.05 for s in testable)),
                          robustness_holm_boot=dict(n_selected=len(selb), selected=selb,
                                                    n_raw_p_lt_005=sum(p < 0.05 for p in bp.values())),
                          per_placebo={s: dict(st[s], p_boot=bp[s]) for s in testable})
        wl = P.wolf_legs(df, years, opt)
        selw = holm_select({s: r["p_one_sided"] for s, r in wl.items() if "p_one_sided" in r})
        panel, _ = P.build_panel(ls, years, opt)
        ft = P.family_tests(panel)
        res["variants"][opt] = dict(role="GATE (net1x)" if opt == "B" else "sensitivity (not gated)",
                                    n_testable=len(testable), tests=v, per_placebo_info=info,
                                    secondary_gross=dict(wolf_legs_holm=dict(n_selected=len(selw), selected=selw),
                                                         stepm_zero_filled=dict(n_selected=ft["n_selected"], selected=ft["selected"]),
                                                         spa=ft["spa_pvalues"]))
    nb = res["variants"]["B"]["tests"]["net1x"]["primary_holm_nw"]["n_selected"]
    res["gate"] = dict(rule="PASS iff Holm-selected (NW one-sided p, NET 1x, Option B) <= 10 of 114", n_selected=nb,
                       verdict="PASS" if nb <= P.GATE_MAX_SELECTED else "FAIL")
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "placebo_gate_v22.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    summ = {k: v for k, v in res.items() if k != "variants"}
    summ["variants"] = {o: dict(role=v["role"], n_testable=v["n_testable"], secondary_gross=v["secondary_gross"],
                                tests={var: {kk: vv for kk, vv in t.items() if kk != "per_placebo"} for var, t in v["tests"].items()},
                                k1_mean_median=float(np.median([i["k1_mean"] for i in v["per_placebo_info"].values() if i["k1_mean"] is not None])),
                                k1_sources={src: sum(i["k1_source"] == src for i in v["per_placebo_info"].values()) for src in ("own", "family_median")})
                     for o, v in res["variants"].items()}
    with open(os.path.join(out_dir, "placebo_gate_v22_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    sha = open(os.path.join(G.BASE, "FROZEN_SPEC_v2.2.sha256")).read().split()[0]
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(G.BASE, "m01", "placebo_v22_out"), sha)
