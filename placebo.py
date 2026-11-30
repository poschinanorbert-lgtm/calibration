"""Slice 1B step 5: placebo harness on the TRAIN partition (decisions 2013-01..2019-12, outcomes <= 2020-12-31).
Same universe + gates (gate_panel status='pass'), same machinery (entry at Open of the formation session, 12m CRSP-style TR to
the last session before the formation 12 months later, mid-hold exit -> RF), same benchmark (equal-weight gated universe =
base set A; secondary base set B = equal-weight top B/M quintile among Book_Equity>0, as the Piotroski benchmark).
Random rule k (seed 1000+k): leg fraction f_k ~ U(0.05, 0.30); one uniform score per (cik, 10-K accession) so the 'signal'
persists across the 12 monthly formations that use the same filing; long = top f_k of the base set, short = bottom f_k.
Excess per formation: long_only = (R_long - 20bps) - R_bench; long_short = (R_long - 20bps) - (R_short + 20bps) - 50bps.
t = Newey-West (lag 12) on the 84 monthly overlapping cohort values. Halt (operationalised, see report): 100 label-shuffled
replicates (returns permuted across members of the base set within each formation) of the same 200 rules -> distribution of
max|t|; HALT if the unshuffled max|t| exceeds its 99th percentile. Usage: python placebo.py"""
import bisect, json, hashlib
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
import spine_db as S
import univ_common as U
import slice1b_rules as R

N_RULES, N_SHUFFLE = 200, 100
FIRST, LAST, OUT_END = "2013-01", "2019-12", "2020-12-31"


def rf_daily_map(con, sess):
    ff = dict(con.execute("SELECT month, rf FROM ff_factors_monthly"))
    by = {}
    for s in sess:
        by.setdefault(s[:7], []).append(s)
    out = {}
    for m, ss in by.items():
        key = m if m in ff else m.replace("-", "")
        r = ff.get(key)
        if r is None:
            continue
        for s in ss:
            out[s] = (1 + r) ** (1 / len(ss)) - 1
    return out


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    spec_sha = open(S.SPEC_SHA, encoding="ascii").read().split()[0].lower()
    sess = U.sessions()
    forms_all = U.formation_dates(sess, FIRST, "2020-12")
    forms = [f for f in forms_all if f[:7] <= LAST]
    ends = {f: sess[sess.index(forms_all[i + 12]) - 1] for i, f in enumerate(forms)}
    rfd = rf_daily_map(con, sess)
    missing_rf = [s for s in sess if FIRST <= s[:7] <= "2020-12" and s not in rfd]
    gp = pd.read_sql("SELECT g.*, x.equity FROM gate_panel g LEFT JOIN xbrl_items x ON x.cik=g.cik AND x.accn=g.accn "
                     "WHERE g.form_date BETWEEN ? AND ?", con, params=(forms[0], forms[-1]))
    P = U.Prices(con, tickers=set(gp.ticker.dropna()), start="2012-12-01")
    cum = {}
    for tk, d in P.d.items():
        c = d["close"]; dv = np.nan_to_num(d["div"])
        f = np.ones_like(c); f[1:] = (c[1:] + dv[1:]) / c[:-1]
        cum[tk] = np.cumprod(f)
    leak = dict(filing_after_t=0, entry_ne_t=0, end_after_outcome=0, exit_after_end=0, shares_after_t=0)
    rows, mids, noentry, checked = [], [], 0, 0
    rng_chk = np.random.default_rng(7)
    for t in forms:
        g = gp[(gp.form_date == t) & (gp.status == "pass")]
        end = ends[t]
        leak["end_after_outcome"] += int(end > OUT_END)
        leak["filing_after_t"] += int((g.filing_date >= t).sum())
        leak["shares_after_t"] += int((g.shares_filed >= t).sum())
        for r in g.itertuples():
            d = P.d[r.ticker]
            i = bisect.bisect_left(d["date"], t)
            if i >= len(d["date"]) or d["date"][i] != t or not d["open"][i] > 0:
                noentry += 1; continue
            j = bisect.bisect_right(d["date"], end) - 1
            tr = d["close"][i] / d["open"][i] * cum[r.ticker][j] / cum[r.ticker][i]
            mid = d["date"][j] < end
            rf = 1.0
            if mid:
                k0, k1 = bisect.bisect_right(sess, d["date"][j]), bisect.bisect_right(sess, end)
                for s in sess[k0:k1]:
                    rf *= 1 + rfd.get(s, 0.0)
                mids.append((t, r.cik, r.ticker, d["date"][j], tr, rf, end))
            leak["exit_after_end"] += int(d["date"][j] > end)
            if rng_chk.random() < 0.002:   # cross-check the vectorised TR against the reference implementation
                ref = R.cohort_tr(list(d["date"]), d["open"], d["close"], d["div"], t, end, {s: rfd[s] for s in sess if s in rfd})
                assert abs(ref["gross"] - tr * rf) < 1e-9 * max(1, abs(tr * rf)), (r.ticker, t, ref["gross"], tr * rf)
                checked += 1
            be = r.equity if R.book_equity_ok(r.equity) else None
            rows.append((t, int(r.cik), r.accn, r.ticker, tr * rf, r.mcap, r.mdv, be, be / r.mcap if be else None))
    panel = pd.DataFrame(rows, columns=["t", "cik", "accn", "ticker", "R", "mcap", "mdv", "be", "bm"])
    con.executescript("DROP TABLE IF EXISTS mid_hold_exits; CREATE TABLE mid_hold_exits(form_date TEXT, cik INTEGER, ticker TEXT, "
                      "exit_date TEXT, tr_exit REAL, rf_after REAL, cohort_end TEXT)")
    con.executemany("INSERT INTO mid_hold_exits VALUES(?,?,?,?,?,?,?)", mids)
    # base sets
    panel["inA"] = True
    panel["inB"] = False
    for t, g in panel.groupby("t"):
        gb = g[g.bm.notna()]
        if len(gb):
            cut = gb.bm.quantile(0.8)
            panel.loc[gb.index[gb.bm >= cut], "inB"] = True
    keys = panel.cik.astype(str) + "|" + panel.accn
    uk = {k: n for n, k in enumerate(pd.unique(keys))}
    kid = keys.map(uk).to_numpy()
    tid = panel.t.map({t: n for n, t in enumerate(forms)}).to_numpy()
    Rv = panel.R.to_numpy(); mc = panel.mcap.to_numpy(); dvv = panel.mdv.to_numpy()

    def picks(base, rules):
        m = panel[base].to_numpy()
        idxs = [np.where((tid == ti) & m)[0] for ti in range(len(forms))]
        out_p = []
        for f, sc in rules:
            pr = []
            for idx in idxs:
                if idx.size == 0:
                    pr.append(None); continue
                n = max(1, int(round(f * idx.size)))
                o = np.argsort(sc[kid[idx]], kind="stable")
                pr.append((idx, idx[o[-n:]], idx[o[:n]]))
            out_p.append(pr)
        return idxs, out_p

    def run(pk, Rv_use, rules, full=True):
        res = []
        for k, ((f, sc), pr) in enumerate(zip(rules, pk)):
            lo, ls, nl, medm, medd = [], [], [], [], []
            for x in pr:
                if x is None:
                    lo.append(np.nan); ls.append(np.nan); nl.append(0); continue
                idx, L, Sh = x
                a, b = R.leg_excess(Rv_use[L].mean(), Rv_use[Sh].mean(), Rv_use[idx].mean())
                lo.append(a); ls.append(b); nl.append(len(L))
                if full:
                    a1, b1 = R.leg_medians(mc[L], dvv[L]); medm.append(a1); medd.append(b1)
            res.append(dict(rule=k, f=f, lo=np.array(lo), ls=np.array(ls), n_long=np.array(nl),
                            med_mcap=np.median(medm) if full else None, med_dvol=np.median(medd) if full else None))
        return res

    rules = []
    for k in range(N_RULES):
        rg = np.random.default_rng(1000 + k)
        rules.append((rg.uniform(0.05, 0.30), rg.random(len(uk))))
    out = {"spec_sha256": spec_sha, "formations": len(forms), "first": forms[0], "last": forms[-1], "last_cohort_end": ends[forms[-1]],
           "panel_rows": len(panel), "no_entry_bar": noentry, "mid_hold_exits": len(mids), "tr_crosschecks": checked,
           "missing_rf_sessions": len(missing_rf), "date_leak_checks": leak}
    tlog = []
    for base in ("inA", "inB"):
        idxs, pk = picks(base, rules)
        res = run(pk, Rv, rules)
        for var in ("lo", "ls"):
            ex = np.array([np.nanmean(r[var]) for r in res])
            ts = np.array([R.nw_t(r[var][~np.isnan(r[var])]) for r in res])
            p = 2 * norm.sf(np.abs(ts))
            rej = multipletests(p, alpha=0.05, method="fdr_by")[0]
            key = "%s_%s" % ({"inA": "universe", "inB": "topBMq"}[base], {"lo": "long_only", "ls": "long_short"}[var])
            out[key] = dict(mean_excess=float(ex.mean()), median_excess=float(np.median(ex)), sd_excess=float(ex.std(ddof=1)),
                            t_mean=float(ts.mean()), t_sd=float(ts.std(ddof=1)), t_pct=[float(x) for x in np.percentile(ts, [1, 5, 25, 50, 75, 95, 99])],
                            share_abs_t_gt_1_96=float((np.abs(ts) > 1.96).mean()), n_abs_t_gt_1_96=int((np.abs(ts) > 1.96).sum()),
                            max_abs_t=float(np.abs(ts).max()), by_fdr_rejections=int(rej.sum()), min_p=float(p.min()))
            for r, e, tt, pp in zip(res, ex, ts, p):
                tlog.append((key, r["rule"], r["f"], float(e), float(tt), float(pp), int((r["n_long"] < R.THIN_COHORT).sum()),
                             float(r["med_mcap"]), float(r["med_dvol"])))
        out["%s_legs" % base] = dict(median_n_long=float(np.median([np.median(r["n_long"]) for r in res])),
                                     thin_cohort_formations_total=int(sum((r["n_long"] < R.THIN_COHORT).sum() for r in res)),
                                     median_leg_mcap=float(np.median([r["med_mcap"] for r in res])),
                                     median_leg_dollar_vol=float(np.median([r["med_dvol"] for r in res])),
                                     base_set_median_size=float(panel[panel[base]].groupby("t").size().median()))
        # label-shuffled replicates (halt test), long_only only
        obs = out["%s_long_only" % {"inA": "universe", "inB": "topBMq"}[base]]["max_abs_t"]
        mx = []
        for rep in range(N_SHUFFLE):
            rs = np.random.default_rng(50_000 + rep)
            Rsh = Rv.copy()
            for idx in idxs:
                Rsh[idx] = Rv[rs.permutation(idx)]
            rr = run(pk, Rsh, rules, full=False)
            mx.append(max(abs(R.nw_t(r["lo"][~np.isnan(r["lo"])])) for r in rr))
        p99 = float(np.percentile(mx, 99))
        out["%s_halt" % base] = dict(observed_max_abs_t=obs, shuffled_max_abs_t_p50=float(np.median(mx)), shuffled_max_abs_t_p99=p99,
                                     halt=bool(obs > p99))
        print(S.now_utc(), base, "done", flush=True)
    halt = any(out["%s_halt" % b]["halt"] for b in ("inA", "inB")) or any(v for v in leak.values())
    out["HALT"] = halt
    con.executescript("CREATE TABLE IF NOT EXISTS placebo_log(run_utc TEXT, spec_sha256 TEXT, partition TEXT, n_rules INTEGER, halt INTEGER, summary TEXT);"
                      "DROP TABLE IF EXISTS placebo_rules; CREATE TABLE placebo_rules(variant TEXT, rule INTEGER, leg_frac REAL, mean_excess REAL, "
                      "nw_t REAL, p REAL, thin_formations INTEGER, med_leg_mcap REAL, med_leg_dvol REAL)")
    con.executemany("INSERT INTO placebo_rules VALUES(?,?,?,?,?,?,?,?,?)", tlog)
    con.execute("INSERT INTO placebo_log VALUES(?,?,?,?,?,?)", (S.now_utc(), spec_sha, "train", N_RULES, int(halt), json.dumps(out)))
    con.commit()
    with open(S.BASE + "\\placebo_summary.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
