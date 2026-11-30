"""Spec v1.7 step B: 200-rule placebo on the TRAIN partition with Jegadeesh-Titman calendar-time returns.
Same universe/gates (gate_panel pass), same cohorts (formation = first NYSE session of each month 2013-01..2019-12, entry at
the open, 12 month-end marks, mid-hold exit -> RF), same random rules as placebo.py (seed 1000+k, leg fraction U(0.05,0.30),
one score per (cik, 10-K accession)). Calendar month m (2013-01..2020-11) return = equal-weight mean of the active cohorts'
month-m returns. Long_only = CT(long, 10 bps in/out) - CT(benchmark, no cost); long_short = CT(long, costs) - CT(short,
costs added) - 50 bps/yr borrow. t: Newey-West lag 3 (sensitivity lag 0, 6); alpha t: FF Mkt-RF, SMB, HML, RMW, lag 3.
Output: placebo_null_ct table, placebo_ct_summary.json, placebo_log row. Usage: python placebo_ct.py"""
import bisect, json
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
import spine_db as S
import univ_common as U
import slice1b_rules as R
import ct_rules as C

N_RULES, N_SHUFFLE = 200, 100
FIRST, LAST, OUT_END = "2013-01", "2019-12", "2020-12-31"


def month_ends(sess):
    me = {}
    for s in sess:
        me[s[:7]] = s
    return me


def build_panel(con, sess, forms, first=FIRST):
    me = month_ends(sess)
    months = sorted(m for m in me if first <= m <= "2020-11")
    midx = {m: i for i, m in enumerate(months)}
    ff = dict(con.execute("SELECT month, rf FROM ff_factors_monthly"))
    rfi, acc = {}, 1.0
    by = {}
    for s in sess:
        by.setdefault(s[:7], []).append(s)
    for s in sess:
        r = ff.get(s[:7])
        acc *= (1 + r) ** (1 / len(by[s[:7]])) if r is not None else 1.0
        rfi[s] = acc
    gp = pd.read_sql("SELECT g.*, x.equity FROM gate_panel g LEFT JOIN xbrl_items x ON x.cik=g.cik AND x.accn=g.accn "
                     "WHERE g.form_date BETWEEN ? AND ? AND g.status='pass'", con, params=(forms[0], forms[-1]))
    P = U.Prices(con, tickers=set(gp.ticker.dropna()), start="2012-12-01")
    cum = {}
    for tk, d in P.d.items():
        c = d["close"]; dv = np.nan_to_num(d["div"])
        f = np.ones_like(c); f[1:] = (c[1:] + dv[1:]) / c[:-1]
        cum[tk] = np.cumprod(f)
    rows, paths, exits, leak = [], [], [], dict(filing_after_t=0, shares_after_t=0, mark_after_outcome=0, no_entry_bar=0)
    for t in forms:
        m0 = t[:7]
        ends = [me[m] for m in months[midx[m0]:midx[m0] + 12]]
        assert len(ends) == 12, t
        leak["mark_after_outcome"] += int(ends[-1] > OUT_END)
        g = gp[gp.form_date == t]
        leak["filing_after_t"] += int((g.filing_date >= t).sum())
        leak["shares_after_t"] += int((g.shares_filed >= t).sum())
        for r in g.itertuples():
            d = P.d[r.ticker]
            p, ex = C.stock_path(d["date"], d["open"], d["close"], cum[r.ticker], t, ends, rfi)
            if p is None:
                leak["no_entry_bar"] += 1; continue
            if ex:
                exits.append((t, int(r.cik), r.ticker, ex, ends[-1]))
            be = r.equity if R.book_equity_ok(r.equity) else None
            rows.append((t, midx[m0], int(r.cik), r.accn, r.ticker, r.mcap, r.mdv, be, be / r.mcap if be else None))
            paths.append(p)
    panel = pd.DataFrame(rows, columns=["t", "m0", "cik", "accn", "ticker", "mcap", "mdv", "be", "bm"])
    panel["inA"] = True; panel["inB"] = False
    for t, g in panel.groupby("t"):
        gb = g[g.bm.notna()]
        if len(gb):
            panel.loc[gb.index[gb.bm >= gb.bm.quantile(0.8)], "inB"] = True
    return panel, np.vstack(paths), months, exits, leak


def ff_matrix(con, months):
    ff = pd.read_sql("SELECT month, mkt_rf, smb, hml, rmw FROM ff_factors_monthly", con).set_index("month")
    return C.align_factors(months, ff.to_dict("index"))


def main(first=FIRST, last=LAST, tag=""):
    con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
    spec_sha = open(S.SPEC_SHA, encoding="ascii").read().split()[0].lower()
    sess = U.sessions()
    forms = [f for f in U.formation_dates(sess, first, last)]
    panel, PATH, months, exits, leak = build_panel(con, sess, forms, first)
    X = ff_matrix(con, months)
    nM = len(months)
    keys = panel.cik.astype(str) + "|" + panel.accn
    uk = {k: n for n, k in enumerate(pd.unique(keys))}
    kid = keys.map(uk).to_numpy()
    cohort_rows = [np.where(panel.t.to_numpy() == t)[0] for t in forms]
    m0s = [int(panel.m0.to_numpy()[ix[0]]) for ix in cohort_rows]
    rules = []
    for k in range(N_RULES):
        rg = np.random.default_rng(1000 + k)
        rules.append((rg.uniform(0.05, 0.30), rg.random(len(uk))))

    def picks(base):
        m = panel[base].to_numpy()
        idxs = [ix[m[ix]] for ix in cohort_rows]
        pk = []
        for f, sc in rules:
            pr = []
            for idx in idxs:
                n = max(1, int(round(f * idx.size)))
                o = np.argsort(sc[kid[idx]], kind="stable")
                pr.append((idx[o[-n:]], idx[o[:n]]))
            pk.append(pr)
        return idxs, pk

    def series(idxs, pk, PM):
        bench = C.calendar_time([(m0, C.cohort_month_returns(C.ew_path(PM[ix]), 0, 0)) for m0, ix in zip(m0s, idxs)], nM)[0]
        out = []
        for pr in pk:
            lo_c, sh_c, nl = [], [], []
            for m0, (L, Sh) in zip(m0s, pr):
                lo_c.append((m0, C.cohort_month_returns(C.ew_path(PM[L]))))
                sh_c.append((m0, C.cohort_month_returns(C.ew_path(PM[Sh]), -C.COST_ONE_WAY, -C.COST_ONE_WAY)))
                nl.append(len(L))
            rl, ncoh = C.calendar_time(lo_c, nM)
            rs = C.calendar_time(sh_c, nM)[0]
            out.append((rl - bench, rl - rs - C.BORROW_MONTHLY, np.array(nl), ncoh))
        return out, bench

    out = {"label": C.SURVIVOR_LABEL, "spec_sha256": spec_sha, "partition": "train", "formations": len(forms),
           "calendar_months": nM, "first_month": months[0], "last_month": months[-1], "panel_rows": len(panel),
           "mid_hold_exits": len(exits), "date_leak_checks": leak}
    null_rows = []
    gate_fail = False
    for base, bname in (("inA", "universe"), ("inB", "topBMq")):
        idxs, pk = picks(base)
        res, bench = series(idxs, pk, PATH)
        out["%s_active_cohorts_min_max" % bname] = [int(res[0][3].min()), int(res[0][3].max())]
        out["%s_months_with_12_cohorts" % bname] = int((res[0][3] == 12).sum())
        for vi, vname in ((0, "long_only"), (1, "long_short")):
            T = {lag: np.array([R.nw_t(r[vi], lag) for r in res]) for lag in (0, 3, 6)}
            A = np.array([C.hac_t(r[vi], X, 3)[0] for r in res])
            ex = np.array([r[vi].mean() * 12 for r in res])
            p3 = 2 * norm.sf(np.abs(T[3]))
            key = "%s_%s%s" % (bname, vname, tag)
            d = dict(mean_excess_annual=float(ex.mean()), median_excess_annual=float(np.median(ex)), sd_excess_annual=float(ex.std(ddof=1)))
            for lag in (0, 3, 6):
                a = np.abs(T[lag])
                d["lag%d" % lag] = dict(share_abs_t_gt_1_96=float((a > 1.96).mean()), p95_abs_t=float(np.percentile(a, 95)),
                                        p99_abs_t=float(np.percentile(a, 99)), max_abs_t=float(a.max()))
            aa = np.abs(A)
            d["alpha_t_lag3"] = dict(share_abs_t_gt_1_96=float((aa > 1.96).mean()), p95_abs_t=float(np.percentile(aa, 95)),
                                     p99_abs_t=float(np.percentile(aa, 99)), max_abs_t=float(aa.max()))
            d["by_fdr_rejections_lag3"] = int(multipletests(p3, alpha=0.05, method="fdr_by")[0].sum())
            p_right = norm.sf(T[3])
            d["by_fdr_rejections_lag3_one_sided"] = int(multipletests(p_right, alpha=0.05, method="fdr_by")[0].sum())
            for lag in (0, 3, 6):
                d["lag%d" % lag]["right_tail_share_t_gt_1_96"] = C.right_tail_share(T[lag])
                d["lag%d" % lag]["p95_signed_t"] = float(np.percentile(T[lag], 95))
                d["lag%d" % lag]["p99_signed_t"] = float(np.percentile(T[lag], 99))
                d["lag%d" % lag]["max_signed_t"] = float(T[lag].max())
            d["alpha_t_lag3"]["right_tail_share_t_gt_1_96"] = C.right_tail_share(A)
            d["alpha_t_lag3"]["p95_signed_t"] = float(np.percentile(A, 95))
            d["alpha_t_lag3"]["p99_signed_t"] = float(np.percentile(A, 99))
            d["alpha_t_lag3"]["max_signed_t"] = float(A.max())
            d["gate_right_tail_gt_10pct"] = bool(d["lag3"]["right_tail_share_t_gt_1_96"] > C.RIGHT_TAIL_GATE)
            gate_fail |= d["gate_right_tail_gt_10pct"]
            out[key] = d
            for k, r in enumerate(res):
                null_rows.append((key, k, rules[k][0], float(ex[k]), float(T[0][k]), float(T[3][k]), float(T[6][k]), float(A[k]),
                                  int((r[2] < R.THIN_COHORT).sum())))
        out["%s_legs%s" % (bname, tag)] = dict(median_n_long=float(np.median([np.median(r[2]) for r in res])),
                                      thin_cohort_formations_total=int(sum((r[2] < R.THIN_COHORT).sum() for r in res)),
                                      base_set_median_size=float(np.median([len(i) for i in idxs])))
        # label-shuffled replicates (halt): long_only, lag 3
        mx = []
        for rep in range(N_SHUFFLE):
            rs = np.random.default_rng(50_000 + rep)
            PM = PATH.copy()
            for ix in idxs:
                PM[ix] = PATH[rs.permutation(ix)]
            rr, _ = series(idxs, pk, PM)
            mx.append(max(abs(R.nw_t(r[0], 3)) for r in rr))
        obs = out["%s_long_only%s" % (bname, tag)]["lag3"]["max_abs_t"]
        out["%s_halt%s" % (bname, tag)] = dict(observed_max_abs_t=obs, shuffled_max_abs_t_p50=float(np.median(mx)),
                                      shuffled_max_abs_t_p99=float(np.percentile(mx, 99)), halt=bool(obs > np.percentile(mx, 99)))
        print(S.now_utc(), bname, "done", flush=True)
    out["HALT"] = any(out["%s_halt%s" % (b, tag)]["halt"] for b in ("universe", "topBMq")) or any(leak[k] for k in ("filing_after_t", "shares_after_t", "mark_after_outcome"))
    out["GATE_STOP_right_tail_gt_10pct"] = gate_fail
    out["window"] = [first, last]
    con.executescript("CREATE TABLE IF NOT EXISTS placebo_null_ct(variant TEXT, rule INTEGER, leg_frac REAL, "
                      "mean_excess_annual REAL, t_lag0 REAL, t_lag3 REAL, t_lag6 REAL, alpha_t_lag3 REAL, thin_formations INTEGER);"
                      "CREATE TABLE IF NOT EXISTS placebo_log(run_utc TEXT, spec_sha256 TEXT, partition TEXT, n_rules INTEGER, halt INTEGER, summary TEXT);")
    con.execute("DELETE FROM placebo_null_ct WHERE variant IN (%s)" % ",".join("?" * 4),
                ["%s_%s%s" % (b, v, tag) for b in ("universe", "topBMq") for v in ("long_only", "long_short")])
    con.executemany("INSERT INTO placebo_null_ct VALUES(?,?,?,?,?,?,?,?,?)", null_rows)
    con.execute("INSERT INTO placebo_log VALUES(?,?,?,?,?,?)", (S.now_utc(), spec_sha, "train_calendar_time_v18" + tag, N_RULES,
                                                                 int(out["HALT"] or gate_fail), json.dumps(out)))
    con.commit()
    with open(S.BASE + "\\placebo_ct_summary%s.json" % tag, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "sens1719":
        main("2017-01", "2019-12", "_sens1719")
    else:
        main()
