"""t106u diagnostic (measurement only; no spec change, no rule change, no returns). Read-only on spine.db (sqlite mode=ro).
Population: fs_inputs 10-Ks filed 2012-01-01..2019-11-30 (the 10-Ks behind train formations 2013-01..2019-12; fs_inputs was
already built only for filers whose sec_filer.sic (SEC submissions) is NULL or outside 6000-6999 / 4900-4999).
SIC per accession from SEC Financial Statement & Notes data sets (raw/sec_fsn/<q>/<q>_notes.zip, sub.tsv field 'sic').
F arm for counts: with_imputed_zero / raw (as in the v1.8 report); dlev also shown for without_imputed_zero.
Outputs: f_missingness_diag.json, f_missingness_diag.md. Usage: python f_missingness_diag.py"""
import os, re, json, glob, zipfile, sqlite3, collections, io
import numpy as np
import pandas as pd
import fscore as F
import xbrl_items as X

BASE = os.path.dirname(os.path.abspath(__file__))
LO, HI = "2012-01-01", "2019-11-30"
NO_PRICE = ("unmapped", "rejected_identity_only", "no_price_delisted", "no_price_at_t")
COGS_FAMILY = re.compile(r"^(GrossProfit|CostOf)")
REVCOST = re.compile(r"(Revenue|Sales|Cost|Expense)")


def fin(s):
    return s is not None and 6000 <= s <= 6999


def util(s):
    return s is not None and 4900 <= s <= 4999


def fsn_sic():
    m, src = {}, []
    for zp in sorted(glob.glob(os.path.join(BASE, "raw", "sec_fsn", "*", "*_notes.zip"))):
        z = zipfile.ZipFile(zp)
        name = [n for n in z.namelist() if n.lower().endswith("sub.tsv")][0]
        d = pd.read_csv(io.BytesIO(z.read(name)), sep="\t", usecols=["adsh", "sic"], dtype={"adsh": str}, encoding="latin-1")
        for a, s in zip(d.adsh, d.sic):
            if s == s:
                m[a] = int(s)
        src.append(os.path.basename(zp))
    return m, src


def main():
    con = sqlite3.connect("file:%s?mode=ro" % os.path.join(BASE, "spine.db"), uri=True)
    out, md = {}, []
    rec = F.load_inputs(con)
    for (c, a), v in rec.items():
        v["accn"] = a
    by = {}
    for (c, a), v in rec.items():
        by.setdefault(c, []).append(v)
    T = [(c, a) for (c, a), v in rec.items() if LO <= v["filing_date"] <= HI]
    out["population_n"] = len(T)
    sicmap, src = fsn_sic()
    out["fsn_quarters"] = [src[0], src[-1], len(src)]
    filer_sic = dict(con.execute("SELECT cik, sic FROM sec_filer"))
    fsic = {k: sicmap.get(k[1]) for k in T}
    # ---------- 1) SIC
    s1 = dict(n=len(T), fsn_sic_missing=sum(v is None for v in fsic.values()),
              fsn_6000_6999=sum(fin(v) for v in fsic.values()), fsn_4900_4999=sum(util(v) for v in fsic.values()),
              filer_sic_null=sum(filer_sic.get(c) is None for c, a in T))
    s1["fsn_missing_and_filer_sic_null"] = sum(fsic[k] is None and filer_sic.get(k[0]) is None for k in T)
    s1["fsn_missing_but_filer_sic_fin"] = sum(fsic[k] is None and fin(filer_sic.get(k[0])) for k in T)
    s1["fsn_fin_but_filer_sic_null"] = sum(fin(fsic[k]) and filer_sic.get(k[0]) is None for k in T)
    # same counts on ALL sec_10k 10-K filings in the window (before the sec_filer SIC filter), for context
    allk = con.execute("SELECT cik, accn FROM sec_10k WHERE form='10-K' AND filing_date BETWEEN ? AND ?", (LO, HI)).fetchall()
    s1["all_sec10k_10K_n"] = len(allk)
    s1["all_sec10k_fsn_6000_6999"] = sum(fin(sicmap.get(a)) for c, a in allk)
    s1["all_sec10k_fsn_4900_4999"] = sum(util(sicmap.get(a)) for c, a in allk)
    s1["all_sec10k_fsn_missing"] = sum(sicmap.get(a) is None for c, a in allk)
    s1["all_sec10k_filer_sic_6000_6999"] = sum(fin(filer_sic.get(c)) for c, a in allk)
    s1["all_sec10k_filer_sic_4900_4999"] = sum(util(filer_sic.get(c)) for c, a in allk)
    out["1_sic"] = s1
    # ---------- 2) missingness among non-financials (FSN sic not 6000-6999; FSN-missing kept, also shown separately)
    NF = [k for k in T if not fin(fsic[k])]
    xi = {(int(r[0]), r[1]): r[2:] for r in con.execute("SELECT cik, accn, debt_source, debt_reason, gp_reason, revenue_tag, cogs_tag FROM xbrl_items")}
    miss = collections.Counter(); miss_wo = collections.Counter(); lev = collections.Counter(); prevcat = collections.Counter()
    Fval, Fval_wo, rows = {}, {}, []
    for k in NF:
        cur = rec[k]
        pv = F.prev_of(by, k[0], cur)
        if pv is None:
            prevcat["no_comparative_assets_instant_350_380d" if cur["prior_end"] is None else "no_earlier_10K_with_that_period_end"] += 1
            Fval[k] = Fval_wo[k] = None; rows.append((k, None, None)); continue
        s = F.signals(cur, pv, "with_imputed_zero", "raw"); s2 = F.signals(cur, pv, "without_imputed_zero", "raw")
        Fval[k], Fval_wo[k] = s["F"], s2["F"]
        rows.append((k, pv, s))
        for x in F.SIGNALS:
            miss[x] += s[x] is None; miss_wo[x] += s2[x] is None
        if s["dlev"] is None or s2["dlev"] is None:
            bp, bc = pv["debt_basis"], cur["debt_basis"]
            assets_ok = None not in (cur["assets"], cur["assets_beg"], pv["assets"], pv["assets_beg"])
            if bp is None or bc is None:
                reasons = [str((xi.get((k[0], acc)) or (None, None))[1] or "")
                           for acc, b in ((pv["accn"], bp), (k[1], bc)) if b is None]
                amb = any(r.startswith("ambiguous") for r in reasons); neg = any(r.startswith("negative") for r in reasons)
                key = "no_debt_basis(t-1 or t): " + ("ambiguous_tag" if amb else "negative_ltd" if neg else "no_debt_tag_and_imputed_test_failed_or_no_inputs")
            elif bp != bc and not (bp == "imputed_zero" or bc == "imputed_zero"):
                key = "basis_mismatch_%s->%s" % (bp, bc)
            elif bp == "imputed_zero" or bc == "imputed_zero":
                key = "imputed_zero_pair_%s->%s" % (bp, bc)
            elif not assets_ok:
                key = "same_basis_but_assets_missing"
            else:
                key = "other"
            arm = ("both_arms" if (s["dlev"] is None and s2["dlev"] is None) else
                   "without_arm_only" if s2["dlev"] is None else "with_arm_only")
            lev[(arm, key)] += 1
    s2o = dict(n_nonfin=len(NF), n_nonfin_fsn_sic_missing=sum(fsic[k] is None for k in NF),
               no_prior_year_10K=sum(prevcat.values()), no_prior_year_detail=dict(prevcat),
               signal_missing_with_imputed_raw=dict(miss), signal_missing_without_imputed_raw=dict(miss_wo),
               F_computable_with_imputed_raw=sum(v is not None for v in Fval.values()),
               F_computable_without_imputed_raw=sum(v is not None for v in Fval_wo.values()),
               F_computable_nonfin_and_FSN_sic_known=sum(Fval[k] is not None and fsic[k] is not None for k in NF),
               leverage_missing_breakdown={"%s | %s" % a: n for a, n in sorted(lev.items(), key=lambda z: -z[1])})
    out["2_nonfin_missingness"] = s2o
    # ---------- 3) gross-margin missing non-financials
    gmm = [(k, pv, s) for k, pv, s in rows if s is not None and s["dgm"] is None]
    cat = collections.Counter(); cands = []
    need = collections.defaultdict(set)
    for k, pv, s in gmm:
        need[k[0]].add(k[1]); need[k[0]].add(pv_acc(rec, k[0], pv))
    tags_by_acc = scan_tags(need)
    tagcount = collections.Counter(); tagcount_all = collections.Counter()
    for k, pv, s in gmm:
        cur = rec[k]; pa = pv_acc(rec, k[0], pv)
        rev_both = cur["rev"] is not None and pv["rev"] is not None
        tc, tp = tags_by_acc.get((k[0], k[1]), set()), tags_by_acc.get((k[0], pa), set())
        cogs_any = any(COGS_FAMILY.match(t) for t in tc | tp)
        if not rev_both:
            c = "revenue_missing_t_or_t-1 (REVENUE_TAGS rule)"
        elif cur["gp"] is not None and pv["gp"] is not None:
            c = "gp_present_both_but_ratio_undefined"
        elif not cogs_any:
            c = "no_cogs_business_model_candidate (revenue t and t-1, no GrossProfit*/CostOf* tag in either accession)"
            cands.append(k)
            for t in tc:
                if REVCOST.search(t):
                    tagcount[t] += 1
        else:
            c = "cogs_family_tag_present_but_rule_gave_no_gp"
        cat[c] += 1
    # for rule-gave-no-gp: which CostOf*/GrossProfit* tags exist
    other = collections.Counter()
    for k, pv, s in gmm:
        cur = rec[k]
        if cur["rev"] is not None and pv["rev"] is not None and not (cur["gp"] is not None and pv["gp"] is not None):
            for t in tags_by_acc.get((k[0], k[1]), set()):
                if COGS_FAMILY.match(t) and k not in cands:
                    other[t] += 1
    gpr = collections.Counter(str((xi.get(k) or (None,) * 5)[2]).split(";")[0] for k, pv, s in gmm if rec[k]["gp"] is None)
    out["3_gross_margin"] = dict(n_dgm_missing_nonfin=len(gmm), categories=dict(cat), n_no_cogs_candidates=len(cands),
                                 top15_revenue_cost_tags_in_candidates=tagcount.most_common(15),
                                 top15_cogs_family_tags_where_rule_gave_no_gp=other.most_common(15),
                                 xbrl_items_gp_reason_top=gpr.most_common(10),
                                 tag_scan_note="tags = us-gaap tags with any USD fact carrying the accession number (any period, any form row)")
    # ---------- 4) median assets
    A = pd.DataFrame([(k[0], k[1], rec[k]["filing_date"][:4], rec[k]["assets"], Fval[k] is not None) for k in NF],
                     columns=["cik", "accn", "year", "assets", "computable"])
    med = lambda s: float(s.median()) if s.notna().any() else None
    s4 = dict(overall=dict(computable=med(A[A.computable].assets), incomplete=med(A[~A.computable].assets),
                           n_computable=int(A.computable.sum()), n_incomplete=int((~A.computable).sum()),
                           n_incomplete_assets_null=int(A[~A.computable].assets.isna().sum())),
              by_filing_year={y: dict(computable=med(g[g.computable].assets), incomplete=med(g[~g.computable].assets),
                                      n_c=int(g.computable.sum()), n_i=int((~g.computable).sum())) for y, g in A.groupby("year")})
    out["4_median_assets"] = s4
    # ---------- 5) attrition
    gp = pd.read_sql("SELECT form_date, cik, accn, status FROM gate_panel WHERE form_date BETWEEN '2013-01-01' AND '2019-12-31'", con)
    gp["cik"] = gp.cik.astype(int)
    gp["fin"] = [fin(sicmap.get(a)) for a in gp.accn]
    def fv(c, a):
        r = rec.get((c, a))
        if r is None:
            return None
        if (c, a) in Fval:
            return Fval[(c, a)]
        pv = F.prev_of(by, c, r)
        return F.signals(r, pv, "with_imputed_zero", "raw")["F"] if pv else None
    gp["F"] = [fv(c, a) for c, a in zip(gp.cik, gp.accn)]
    gp["year"] = gp.form_date.str[:4]
    gp["np"] = gp.status.isin(NO_PRICE)
    ok = gp[~gp.fin & gp.F.notna()].copy()
    ok["bucket"] = np.where(ok.F <= 1, "F0-1", np.where(ok.F >= 8, "F8-9", "F2-7"))
    mat = {}
    for (y, b), g in ok.groupby(["year", "bucket"]):
        mat.setdefault(y, {})[b] = dict(n=len(g), pct_no_price=round(100 * g.np.mean(), 1))
    for b, g in ok.groupby("bucket"):
        mat.setdefault("all", {})[b] = dict(n=len(g), pct_no_price=round(100 * g.np.mean(), 1))
    out["5a_no_price_by_year_bucket_filer_months"] = mat
    out["5a_gate_panel_fsn_financial_rows"] = int(gp.fin.sum())
    # funnel per filing year over ALL sec_10k 10-K filings (filing level); price status = gate_panel status at the first
    # formation in which the accession appears (filings never in gate_panel in 2013-01..2019-12 are counted separately)
    first_status = gp.sort_values("form_date").drop_duplicates(["cik", "accn"]).set_index(["cik", "accn"]).status.to_dict()
    fun = {}
    K = pd.DataFrame(con.execute("SELECT cik, accn, filing_date FROM sec_10k WHERE form='10-K' AND filing_date BETWEEN ? AND ?",
                                 (LO, HI)).fetchall(), columns=["cik", "accn", "fd"])
    K["cik"] = K.cik.astype(int); K["year"] = K.fd.str[:4]
    K["fin"] = [fin(sicmap.get(a)) or (sicmap.get(a) is None and fin(filer_sic.get(c))) for c, a in zip(K.cik, K.accn)]
    K["util"] = [util(sicmap.get(a)) or (sicmap.get(a) is None and util(filer_sic.get(c))) for c, a in zip(K.cik, K.accn)]
    K["inF"] = [(c, a) in rec for c, a in zip(K.cik, K.accn)]
    K["Fok"] = [fv(c, a) is not None for c, a in zip(K.cik, K.accn)]
    K["st"] = [first_status.get((c, a)) for c, a in zip(K.cik, K.accn)]
    for y, g in K.groupby("year"):
        n = len(g); nf = g[~g.fin]; nfu = nf[~nf.util]
        okF = nfu[nfu.Fok]
        ing = okF[okF.st.notna()]
        fun[y] = dict(n_10K=n, pct_fin_sic=round(100 * g.fin.mean(), 1), pct_util_sic=round(100 * g.util.mean(), 1),
                      pct_missing_xbrl_inputs_of_nonfin_nonutil=round(100 * (~nfu.Fok).mean(), 1),
                      n_F_computable=len(okF), n_F_computable_in_gate_panel=len(ing),
                      pct_no_price_of_those=round(100 * ing.st.isin(NO_PRICE).mean(), 1) if len(ing) else None)
    out["5b_funnel_by_filing_year"] = fun
    out["notes"] = ["fin/util in 5b: FSN sic per accession, falling back to sec_filer sic when the accession is not in FSN",
                    "no_price statuses: " + ", ".join(NO_PRICE),
                    "gate_panel (formations) was built only from filers outside sec_filer SIC 6000-6999/4900-4999 and without foreign forms"]
    json.dump(out, open(os.path.join(BASE, "f_missingness_diag.json"), "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


def pv_acc(rec, cik, pv):
    return pv["accn"]


def scan_tags(need):
    z = zipfile.ZipFile(os.path.join(BASE, "raw", "sec", "2026-11-30", "companyfacts.zip"))
    have = set(z.namelist()); out = {}
    for cik, accs in need.items():
        n = "CIK%010d.json" % cik
        if n not in have:
            continue
        facts = json.loads(z.read(n)).get("facts", {}).get("us-gaap", {})
        for tag, d in facts.items():
            for v in d.get("units", {}).get("USD", []):
                if v.get("accn") in accs:
                    out.setdefault((cik, v["accn"]), set()).add(tag)
    return out


if __name__ == "__main__":
    main()
