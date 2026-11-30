"""Spec v1.8 step 5: Piotroski F-score on the TRAIN partition ONLY (decisions 2013-01..2019-12, outcomes <= 2020-11) and the
2017-01..2019-12 sensitivity window. Universe: gated, top B/M quintile among Book_Equity > 0 (placebo base set B).
long_only = CT(F 8-9) - CT(EW top B/M quintile); long_short = CT(F 8-9) - CT(F 0-1) - borrow. 4 arms:
{with, without imputed_zero} x {raw, asc842_adjusted}. Labels: exploratory_only + survivor-only. Refuses to run unless a
placebo for the current frozen spec is logged without HALT. Validation / final_confirm partitions are never read.
Usage: python piotroski.py"""
import json
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
import spine_db as S
import univ_common as U
import slice1b_rules as R
import ct_rules as C
import fscore as F
import placebo_ct as PC

ARMS = [(i, a) for i in ("with_imputed_zero", "without_imputed_zero") for a in ("raw", "asc842_adjusted")]
MIN_MONTHS = 24   # below this no t / alpha / CI is computed; verdict underpowered with a note
WINDOWS = [("train", "2013-01", "2019-12", ""), ("sens1719", "2017-01", "2019-12", "_sens1719")]


def split_factor_between(splits, tk, d0, d1):
    f = 1.0
    for d, r in splits.get(tk, []):
        if d0 < d <= d1 and r and r > 0:
            f *= float(r)
    return f


def fscores(rows, rec, by_cik, splits, imp, asc):
    out = []
    for cik, accn, tk in rows:
        cur = rec.get((cik, accn))
        if cur is None:
            out.append(None); continue
        prev = F.prev_of(by_cik, cik, cur)
        sf = split_factor_between(splits, tk, prev["filing_date"], cur["filing_date"]) if (prev and tk) else 1.0
        out.append(F.signals(cur, prev, imp, asc, sf)["F"])
    return out


def main():
    con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
    spec_sha = open(S.SPEC_SHA, encoding="ascii").read().split()[0].lower()
    R.require_placebo_passed(con, spec_sha)
    sess = U.sessions()
    rec = F.load_inputs(con)
    by_cik = {}
    for (cik, accn), v in rec.items():
        by_cik.setdefault(cik, []).append(v)
    sp = pd.read_sql("SELECT ticker, date, split FROM px_univ WHERE split > 0", con)
    splits = {t: list(zip(g.date, g.split)) for t, g in sp.groupby("ticker")}
    null = pd.read_sql("SELECT * FROM placebo_null_ct", con)
    results, attr_rows, leak = [], [], dict(cur_filed_after_t=0, prev_not_before_cur=0)
    for wname, first, last, tag in WINDOWS:
        forms = U.formation_dates(sess, first, last)
        panel, PATH, months, exits, lk = PC.build_panel(con, sess, forms, first)
        X = PC.ff_matrix(con, months)
        nM = len(months)
        B = panel.inB.to_numpy()
        rows = list(zip(panel.cik.astype(int), panel.accn, panel.ticker))
        tvals = panel.t.to_numpy()
        for (cik, accn, tk), t in zip(rows, tvals):
            cur = rec.get((cik, accn))
            if cur:
                leak["cur_filed_after_t"] += int(cur["filing_date"] >= t)
                pv = F.prev_of(by_cik, cik, cur)
                if pv:
                    leak["prev_not_before_cur"] += int(pv["filing_date"] >= cur["filing_date"])
        cohorts = [(t, np.where(tvals == t)[0]) for t in forms]
        m0 = {t: int(panel.m0.to_numpy()[ix[0]]) for t, ix in cohorts}
        bench = C.calendar_time([(m0[t], C.cohort_month_returns(C.ew_path(PATH[ix[B[ix]]]), 0, 0)) for t, ix in cohorts if B[ix].any()], nM)[0]
        nb = null[null.variant.str.endswith(tag) if tag else ~null.variant.str.contains("_sens")]
        for imp, asc in ARMS:
            Fs = np.array([np.nan if v is None else v for v in fscores(rows, rec, by_cik, splits, imp, asc)], float)
            L = B & (Fs >= 8); Sh = B & (Fs <= 1)
            lo_c, sh_c, nl, ns, mcl, mcs, dvl = [], [], [], [], [], [], []
            for t, ix in cohorts:
                li, si = ix[L[ix]], ix[Sh[ix]]
                nl.append(len(li)); ns.append(len(si))
                if len(li):
                    lo_c.append((m0[t], C.cohort_month_returns(C.ew_path(PATH[li])))); mcl.append(np.median(panel.mcap.to_numpy()[li]))
                    dvl.append(np.median(panel.mdv.to_numpy()[li]))
                if len(si):
                    sh_c.append((m0[t], C.cohort_month_returns(C.ew_path(PATH[si]), -C.COST_ONE_WAY, -C.COST_ONE_WAY)))
                    mcs.append(np.median(panel.mcap.to_numpy()[si]))
            rl = C.calendar_time(lo_c, nM)[0]; rs = C.calendar_time(sh_c, nM)[0]
            for vname, y in (("long_only", rl - bench), ("long_short", rl - rs - C.BORROW_MONTHLY)):
                ok = ~np.isnan(y)
                yy, XX = y[ok], X[ok]
                nv = nb[nb.variant == "topBMq_%s%s" % (vname, tag)]
                row = dict(window=wname, variant=vname, imputed_arm=imp, asc842_arm=asc, n_months=int(ok.sum()),
                           median_mcap_long=float(np.median(mcl)) if mcl else None,
                           median_mcap_short=float(np.median(mcs)) if (mcs and vname == "long_short") else None,
                           median_dvol_long=float(np.median(dvl)) if dvl else None,
                           thin_pct_long=float(np.mean(np.array(nl) < R.THIN_COHORT)),
                           thin_pct_short=float(np.mean(np.array(ns) < R.THIN_COHORT)) if vname == "long_short" else None,
                           median_n_long=float(np.median(nl)), median_n_short=float(np.median(ns)),
                           n_cohorts=len(cohorts), n_cohorts_long_nonempty=int(sum(1 for x in nl if x > 0)),
                           n_cohorts_short_nonempty=int(sum(1 for x in ns if x > 0)),
                           n_F_missing_in_B=int((B & np.isnan(Fs)).sum()), n_B=int(B.sum()),
                           placebo_p95_t=float(np.percentile(nv.t_lag3, 95)), placebo_p95_alpha_t=float(np.percentile(nv.alpha_t_lag3, 95)),
                           note="")
                if ok.sum() < MIN_MONTHS:
                    row.update(note="n_months < %d: statistics not computed" % MIN_MONTHS)
                    results.append(row); continue
                t3 = R.nw_t(yy, 3); t0 = R.nw_t(yy, 0); t6 = R.nw_t(yy, 6)
                at, a = C.hac_t(yy, XX, 3)
                lo_ci, hi_ci = C.block_bootstrap_ci(yy)
                sig_a = yy.std(ddof=1) * np.sqrt(12)
                row.update(net_excess_annual=float(yy.mean() * 12), excess_ci_low=lo_ci * 12, excess_ci_high=hi_ci * 12,
                           t_lag3=t3, t_lag0=t0, t_lag6=t6, p_one_sided=float(norm.sf(t3)),
                           p_empirical=C.p_empirical_right(t3, nv.t_lag3),
                           alpha_annual=a * 12, alpha_t=at, alpha_p_one_sided=float(norm.sf(at)),
                           alpha_p_empirical=C.p_empirical_right(at, nv.alpha_t_lag3),
                           mde_annual=float(C.mde(sig_a, ok.sum() / 12)))
                results.append(row)
            # F-bucket no_price attrition over ALL eligible EDGAR filers of the window (gate_panel), this arm
            gp = pd.read_sql("SELECT cik, accn, ticker, status FROM gate_panel WHERE form_date BETWEEN ? AND ?", con,
                             params=(forms[0], forms[-1]))
            gF = fscores(list(zip(gp.cik.astype(int), gp.accn, gp.ticker)), rec, by_cik, splits, imp, asc)
            gp["bucket"] = ["F_missing" if v is None else ("F0-1" if v <= 1 else ("F8-9" if v >= 8 else "F2-7")) for v in gF]
            for b, g in gp.groupby("bucket"):
                rate, n, tot = C.no_price_attrition(g.status)
                attr_rows.append(dict(window=wname, imputed_arm=imp, asc842_arm=asc, bucket=b, filer_months=tot, no_price=n, rate=rate))
        print(S.now_utc(), wname, "done", flush=True)
    res = pd.DataFrame(results)
    # BY FDR across every real test run here (one-sided p), then verdicts + fragile
    has = res.p_one_sided.notna()
    res["fdr_q"] = np.nan
    res.loc[has, "fdr_q"] = multipletests(res.loc[has, "p_one_sided"], method="fdr_by")[1]
    res["verdict"] = [C.verdict_v18(r.excess_ci_low, r.excess_ci_high, r.fdr_q, r.t_lag3, r.alpha_t, r.placebo_p95_t,
                                    r.placebo_p95_alpha_t, r.mde_annual) if h else "underpowered"
                      for r, h in zip(res.itertuples(), has)]
    res["fragile"] = ""
    for (w, v), g in res.groupby(["window", "variant"]):
        lab = R.fragile({(r.imputed_arm, r.asc842_arm): r.verdict for r in g.itertuples()})
        res.loc[g.index, "fragile"] = lab
    res["label"] = [C.EXPLORATORY_LABEL if w == "train" else C.EXPLORATORY_LABEL + "; " + C.SENSITIVITY_LABEL for w in res.window]
    res["universe_label"] = C.SURVIVOR_LABEL
    res["spec_sha256"] = spec_sha
    con.execute("DROP TABLE IF EXISTS piotroski_train_results"); res.to_sql("piotroski_train_results", con, index=False)
    att = pd.DataFrame(attr_rows)
    con.execute("DROP TABLE IF EXISTS piotroski_fbucket_attrition"); att.to_sql("piotroski_fbucket_attrition", con, index=False)
    con.commit()
    out = dict(spec_sha256=spec_sha, label=C.EXPLORATORY_LABEL, universe_label=C.SURVIVOR_LABEL, date_leak_checks=leak,
               results=res.to_dict("records"), fbucket_attrition=att.to_dict("records"))
    json.dump(out, open(S.BASE + "\\piotroski_train_results.json", "w"), indent=1, default=float)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    print(json.dumps(leak))
    print(res[["window", "variant", "imputed_arm", "asc842_arm", "n_months", "net_excess_annual", "t_lag3", "p_empirical", "alpha_annual",
               "alpha_t", "alpha_p_one_sided", "median_mcap_long", "median_mcap_short", "thin_pct_long", "thin_pct_short", "median_n_long",
               "median_n_short", "fdr_q", "verdict", "fragile", "note"]].to_string())


if __name__ == "__main__":
    main()
