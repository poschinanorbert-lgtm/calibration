"""t111u read-only diagnostics (no spec/rule change, no real-rule returns). spine.db opened with sqlite mode=ro.
Usage: python diag111.py step2|step3|step4|step5   -> diag111_<step>.json
step2: rule_09/rule_10 leg counts per formation cohort and per calendar month (top B/M quintile, gate pass, BE>0), 4 arms.
step3: random-draw placebo sigma of monthly calendar-time excess at K = 4, 10, 30, 100 (train), MDE table.
step4: coverage inside the gated universe per formation year; no_price decomposition by cause per F bucket.
step5: causes of 'no comparative Assets instant 350-380d' among the t106u non-financial population."""
import os, sys, json, time, sqlite3, zipfile, collections
import numpy as np
import pandas as pd
import fscore as F
import piotroski as PI

BASE = os.path.dirname(os.path.abspath(__file__))
FIRST_D, LAST_D = "2013-01-01", "2019-12-31"
NO_PRICE = ("unmapped", "rejected_identity_only", "no_price_delisted", "no_price_at_t")
ARMS = PI.ARMS


def ro():
    return sqlite3.connect("file:%s?mode=ro" % os.path.join(BASE, "spine.db"), uri=True)


def inputs(con):
    rec = F.load_inputs(con)
    for (c, a), v in rec.items():
        v["accn"] = a
    by = {}
    for (c, a), v in rec.items():
        by.setdefault(c, []).append(v)
    sp = pd.read_sql("SELECT ticker, date, split FROM px_univ WHERE split > 0", con)
    splits = {t: list(zip(g.date, g.split)) for t, g in sp.groupby("ticker")}
    return rec, by, splits


def pct(x, q):
    return float(np.percentile(x, q)) if len(x) else None


def step2(con):
    rec, by, splits = inputs(con)
    gp = pd.read_sql("SELECT g.form_date, g.cik, g.accn, g.ticker, g.mcap, x.equity FROM gate_panel g LEFT JOIN xbrl_items x "
                     "ON x.cik=g.cik AND x.accn=g.accn WHERE g.status='pass' AND g.form_date BETWEEN ? AND ?", con, params=(FIRST_D, LAST_D))
    gp["be"] = [e if (e is not None and e == e and e > 0) else None for e in gp.equity]
    gp["bm"] = [b / m if b else None for b, m in zip(gp.be, gp.mcap)]
    gp["inB"] = False
    for t, g in gp.groupby("form_date"):
        gb = g[g.bm.notna()]
        if len(gb):
            gp.loc[gb.index[gb.bm.astype(float) >= gb.bm.astype(float).quantile(0.8)], "inB"] = True
    B = gp[gp.inB].copy()
    forms = sorted(gp.form_date.unique())
    months = pd.period_range("2013-01", "2020-11", freq="M").astype(str).tolist()
    out = dict(n_pass_rows=len(gp), n_topBM_rows=len(B), n_formations=len(forms), n_calendar_months=len(months),
               note="top B/M = bm >= 80th pct within formation among pass rows with BE>0 (as placebo_ct.build_panel; panel there drops rows with no entry bar, 0 in train)")
    rows = list(zip(B.cik.astype(int), B.accn, B.ticker))
    for imp, asc in ARMS:
        Fs = np.array([np.nan if v is None else v for v in PI.fscores(rows, rec, by, splits, imp, asc)], float)
        B["F"] = Fs
        kl = B.assign(L=B.F >= 8, S=B.F <= 1).groupby("form_date")[["L", "S"]].sum().reindex(forms, fill_value=0)
        m0 = {f: months.index(f[:7]) for f in forms}
        cal_l = np.zeros(len(months)); cal_s = np.zeros(len(months)); act_l = np.zeros(len(months)); act_s = np.zeros(len(months))
        for f in forms:
            for k in range(12):
                i = m0[f] + k
                if i < len(months):
                    cal_l[i] += kl.loc[f, "L"]; cal_s[i] += kl.loc[f, "S"]
                    act_l[i] += kl.loc[f, "L"] > 0; act_s[i] += kl.loc[f, "S"] > 0
        use09 = (act_l > 0) & (act_s > 0); use10 = act_l > 0
        st = lambda x: dict(min=float(np.min(x)), median=float(np.median(x)), p90=pct(x, 90), max=float(np.max(x)))
        out["%s|%s" % (imp, asc)] = dict(
            n_F_missing_in_topBM=int(np.isnan(Fs).sum()),
            cohort_K_long=st(kl.L.to_numpy()), cohort_K_short=st(kl.S.to_numpy()),
            cohorts_with_K_long_0=int((kl.L == 0).sum()), cohorts_with_K_short_0=int((kl.S == 0).sum()),
            calendar_K_long_all95=st(cal_l), calendar_K_short_all95=st(cal_s),
            usable_months_rule09=int(use09.sum()), usable_months_rule10=int(use10.sum()),
            calendar_K_long_usable09=st(cal_l[use09]) if use09.any() else None,
            calendar_K_short_usable09=st(cal_s[use09]) if use09.any() else None)
    return out


def step3(con):
    import placebo_ct as PC, univ_common as U, ct_rules as C
    sess = U.sessions()
    forms = U.formation_dates(sess, "2013-01", "2019-12")
    panel, PATH, months, exits, leak = PC.build_panel(con, sess, forms)
    nM = len(months)
    tv = panel.t.to_numpy()
    out = dict(n_months=nM, months=[months[0], months[-1]], panel_rows=len(panel), leak=leak, draws=200,
               method="each formation: K random stocks (without replacement) from the base cohort; EW buy-and-hold, 10 bps in/out; "
                      "long_only = CT(pick) - CT(base, no cost); long_short = CT(K long) - CT(K short, disjoint, costs added) - 50 bps/yr borrow; "
                      "sigma = sample std (ddof=1) of the monthly series; seeds 5000 + 1000*K + draw")
    for base in ("inA", "inB"):
        m = panel[base].to_numpy()
        coh = [(int(panel.m0.to_numpy()[ix[0]]), ix[m[ix]]) for ix in [np.where(tv == t)[0] for t in forms]]
        bench = C.calendar_time([(m0, C.cohort_month_returns(C.ew_path(PATH[ix]), 0, 0)) for m0, ix in coh], nM)[0]
        sizes = [len(ix) for _, ix in coh]
        res = dict(cohort_size_min_median_max=[int(min(sizes)), float(np.median(sizes)), int(max(sizes))])
        for K in (4, 10, 30, 100):
            slo, sls, short_k = [], [], []
            for d in range(200):
                rg = np.random.default_rng(5000 + 1000 * K + d)
                lo_c, sh_c, l2_c = [], [], []
                for m0, ix in coh:
                    p = rg.permutation(ix)
                    kk = min(K, len(ix) // 2)
                    lo_c.append((m0, C.cohort_month_returns(C.ew_path(PATH[p[:min(K, len(ix))]]))))
                    l2_c.append((m0, C.cohort_month_returns(C.ew_path(PATH[p[:kk]]))))
                    sh_c.append((m0, C.cohort_month_returns(C.ew_path(PATH[p[kk:2 * kk]]), -C.COST_ONE_WAY, -C.COST_ONE_WAY)))
                    short_k.append(kk)
                rl = C.calendar_time(lo_c, nM)[0]
                rl2 = C.calendar_time(l2_c, nM)[0]
                rs = C.calendar_time(sh_c, nM)[0]
                slo.append(np.std(rl - bench, ddof=1))
                sls.append(np.std(rl2 - rs - C.BORROW_MONTHLY, ddof=1))
            res["K%d" % K] = dict(sigma_m_long_only=dict(median=float(np.median(slo)), p10=pct(slo, 10), p90=pct(slo, 90)),
                                  sigma_m_long_short=dict(median=float(np.median(sls)), p10=pct(sls, 10), p90=pct(sls, 90)),
                                  cohorts_where_K_exceeds_base=int(sum(K > s for s in sizes)),
                                  long_short_leg_size_capped_at_half_base=int(sum(K > s // 2 for s in sizes)))
        out[base] = res
    return out


def ct_map():
    j = json.load(open(os.path.join(BASE, "raw", "sec", "2026-11-30", "company_tickers.json")))
    c2t, t2c = collections.defaultdict(set), collections.defaultdict(set)
    for v in j.values():
        c2t[int(v["cik_str"])].add(v["ticker"]); t2c[v["ticker"]].add(int(v["cik_str"]))
    return c2t, t2c


def step4(con):
    rec, by, splits = inputs(con)
    gp = pd.read_sql("SELECT form_date, cik, accn, ticker, filing_date, status FROM gate_panel WHERE form_date BETWEEN ? AND ?",
                     con, params=(FIRST_D, LAST_D))
    gp["cik"] = gp.cik.astype(int)
    keys = list(zip(gp.cik, gp.accn))
    sig, Fv, noprev = [], [], []
    cache = {}
    for (c, a), tk in zip(keys, gp.ticker):
        if (c, a) not in cache:
            r = rec.get((c, a))
            if r is None:
                cache[(c, a)] = ("no_fs_inputs_row", None)
            else:
                pv = F.prev_of(by, c, r)
                if pv is None:
                    cache[(c, a)] = ("no_prior_comparative_instant" if r["prior_end"] is None else "no_prior_10K_with_that_end", None)
                else:
                    sf = PI.split_factor_between(splits, tk, pv["filing_date"], r["filing_date"]) if tk else 1.0
                    cache[(c, a)] = ("ok", F.signals(r, pv, "with_imputed_zero", "raw", sf))
        Fv.append(cache[(c, a)])
    gp["prevstat"] = [x[0] for x in Fv]
    gp["F"] = [x[1]["F"] if x[1] else None for x in Fv]
    for s in F.SIGNALS:
        gp["m_" + s] = [(x[1] is None) or (x[1][s] is None) for x in Fv]
    gp["year"] = gp.form_date.str[:4]
    P = gp[gp.status == "pass"]
    cov = {}
    for y, g in P.groupby("year"):
        d = dict(filer_months=len(g), distinct_10K=int(g.accn.nunique()), F_computable_pct=round(100 * g.F.notna().mean(), 1))
        for k, v in g.prevstat.value_counts().items():
            d["prev:" + k] = int(v)
        okp = g[g.prevstat == "ok"]
        for s in F.SIGNALS:
            d["miss_" + s + "_pct_of_with_prev"] = round(100 * okp["m_" + s].mean(), 1) if len(okp) else None
        cov[y] = d
    # no_price decomposition
    c2t, t2c = ct_map()
    meta = dict(con.execute("SELECT ticker, first_bar FROM px_univ_meta WHERE n_rows > 0"))
    queried = {r[0] for r in con.execute("SELECT DISTINCT ticker FROM univ_ticker_list")}
    NP = gp[gp.status.isin(NO_PRICE)].copy()

    def cause(c, tk, fd):
        if c not in c2t:
            return "i_not_in_company_tickers"
        tks = c2t[c]
        q = [t for t in tks if t in queried]
        data = [t for t in tks if t in meta]
        if not q:
            return "iv_in_file_but_ticker_never_queried"
        if not data:
            return "ii_in_file_yahoo_empty"
        conflict = any(len(t2c[t] - {c}) > 0 for t in data) or (tk is not None and tk == tk and tk in t2c and c not in t2c[tk])
        late = min(meta[t] for t in data) > fd
        if conflict or late:
            return "iii_mapping_risk_" + ("ticker_other_cik" if conflict else "yahoo_starts_after_filing")
        return "iv_other"
    NP["cause"] = [cause(c, tk, fd) for c, tk, fd in zip(NP.cik, NP.ticker, NP.filing_date)]
    NP["bucket"] = ["F_missing" if f is None or f != f else ("F0-1" if f <= 1 else "F8-9" if f >= 8 else "F2-7") for f in NP.F]
    dec = {}
    for b, g in NP.groupby("bucket"):
        n = len(g)
        dec[b] = dict(n_no_price_filer_months=n, **{k: "%d (%.1f%%)" % (v, 100 * v / n) for k, v in g.cause.value_counts().items()})
        iv = g[g.cause == "iv_other"].status.value_counts()
        dec[b]["iv_other_by_gate_status"] = {k: int(v) for k, v in iv.items()}
    allb = gp.assign(bucket=["F_missing" if f is None or f != f else ("F0-1" if f <= 1 else "F8-9" if f >= 8 else "F2-7") for f in gp.F])
    for b, g in allb.groupby("bucket"):
        dec[b]["all_eligible_filer_months"] = len(g)
        dec[b]["no_price_pct"] = round(100 * g.status.isin(NO_PRICE).mean(), 1)
    return dict(coverage_pass_by_formation_year=cov, no_price_decomposition=dec,
                definitions={"i": "CIK not present in raw/sec/2026-11-30/company_tickers.json",
                             "ii": "CIK in file; at least one of its file tickers was sent to Yahoo (univ_ticker_list) and none has rows in px_univ_meta",
                             "iii": "CIK in file and a file ticker has Yahoo rows, but (a) a file ticker with data, or the gate_panel ticker, is listed for another CIK in the current file, or (b) the earliest Yahoo first_bar among its tickers is after the 10-K filing_date",
                             "iv": "everything else (file ticker with Yahoo data from before the filing date and no CIK conflict; split by gate_panel status), plus 'never queried' shown separately",
                             "F": "with_imputed_zero / raw arm, F of the 10-K used at that formation (gate_panel accn)",
                             "population": "gate_panel filer-months, formations 2013-01..2019-12 (gate_panel already excludes current-SIC 6000-6999/4900-4999 and foreign-form filers)"})


def step5(con):
    import f_missingness_diag as FD
    import datetime as dt
    rec = F.load_inputs(con)
    sicmap, _ = FD.fsn_sic()
    T = [(c, a) for (c, a), v in rec.items() if FD.LO <= v["filing_date"] <= FD.HI and not FD.fin(sicmap.get(a)) and v["prior_end"] is None]
    need = collections.defaultdict(list)
    for c, a in T:
        need[c].append(a)
    z = zipfile.ZipFile(os.path.join(BASE, "raw", "sec", "2026-11-30", "companyfacts.zip"))
    have = set(z.namelist())
    cnt = collections.Counter(); offs = collections.Counter(); ex = collections.defaultdict(list)
    for c, accs in need.items():
        n = "CIK%010d.json" % c
        facts = json.loads(z.read(n)).get("facts", {}) if n in have else {}
        units = facts.get("us-gaap", {}).get("Assets", {}).get("units", {})
        usd = units.get("USD", [])
        for a in accs:
            end = rec[(c, a)]["end"]
            e = dt.date.fromisoformat(end)
            mine = [v for v in usd if v.get("accn") == a and not v.get("start")]
            if n not in have:
                k = "no_companyfacts_file"
            elif not mine:
                k = "assets_tag_not_in_this_accession" + ("_but_non_USD_unit" if any(v.get("accn") == a for u, l in units.items() if u != "USD" for v in l) else "")
            else:
                ends = {v["end"] for v in mine}
                w = {x for x in ends if 350 <= (e - dt.date.fromisoformat(x)).days <= 380}
                others = sorted((e - dt.date.fromisoformat(x)).days for x in ends if x != end)
                if len(w) > 1:
                    k = "ambiguous_more_than_one_instant_in_350_380d"
                elif end not in ends and not others:
                    k = "assets_only_at_other_dates"
                elif not others:
                    k = "only_current_instant_no_comparative_tagged"
                else:
                    pos = [d for d in others if d > 0]
                    k = "comparative_outside_350_380d" if pos else "only_later_dates_tagged"
                    for d in pos[:1]:
                        offs["%d-%d" % (d // 30 * 30, d // 30 * 30 + 29)] += 1
            cnt[k] += 1
            if len(ex[k]) < 3:
                ex[k].append([c, a, end])
    return dict(n=len(T), causes=dict(cnt), comparative_offset_days_hist=dict(sorted(offs.items(), key=lambda z: int(z[0].split("-")[0]))),
                examples=dict(ex))


if __name__ == "__main__":
    st = sys.argv[1]
    t0 = time.time()
    con = ro()
    r = globals()[st](con)
    r["runtime_s"] = round(time.time() - t0, 1)
    json.dump(r, open(os.path.join(BASE, "diag111_%s.json" % st), "w"), indent=1, default=str)
    print(json.dumps(r, indent=1, default=str))
