"""Builds diag111_report.md from diag111_step2..5.json (values printed from files; MDE computed here).
MDE_annual = 2.8 * sigma_m * sqrt(12) / sqrt(T/12)   (2.8 = z_0.975 + z_0.80 = 1.960 + 0.842; two-sided alpha 0.05, power 0.80;
iid monthly assumption - overlapping cohorts / autocorrelation NOT accounted, so this is a best case). Usage: python diag111_report.py"""
import json, math, os
B = os.path.dirname(os.path.abspath(__file__))
J = lambda s: json.load(open(os.path.join(B, "diag111_%s.json" % s)))


def main():
    L = ["# t111u read-only diagnostics", ""]
    s2 = J("step2")
    L += ["## Step 2 - rule_09 / rule_10 leg counts (train, top B/M quintile among gate-pass rows with BE>0)", "",
          "pass rows %d, top-B/M rows %d, formations %d, calendar months %d. Cohort K = stocks entering a leg at one formation; calendar K = positions summed over the up to 12 active cohorts (a stock can appear in several cohorts)." % (
              s2["n_pass_rows"], s2["n_topBM_rows"], s2["n_formations"], s2["n_calendar_months"]), "",
          "| arm | F missing in top B/M | cohort K_long min/med/p90/max | cohort K_short min/med/p90/max | cohorts K_short=0 | calendar K_long (95 m) | calendar K_short (95 m) | usable months rule_09 | usable months rule_10 | calendar K_long / K_short in rule_09 usable months |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda s: "%g / %g / %.1f / %g" % (s["min"], s["median"], s["p90"], s["max"]) if s else "n/a"
    for k, v in s2.items():
        if "|" in k:
            L.append("| %s | %d | %s | %s | %d of %d | %s | %s | %d | %d | %s ; %s |" % (k, v["n_F_missing_in_topBM"], f(v["cohort_K_long"]), f(v["cohort_K_short"]),
                     v["cohorts_with_K_short_0"], s2["n_formations"], f(v["calendar_K_long_all95"]), f(v["calendar_K_short_all95"]),
                     v["usable_months_rule09"], v["usable_months_rule10"], f(v["calendar_K_long_usable09"]), f(v["calendar_K_short_usable09"])))
    s3 = J("step3")
    Ts = sorted({95} | {v["usable_months_rule09"] for k, v in s2.items() if "|" in k}, reverse=True)
    L += ["", "## Step 3 - random-draw placebo sigma (train %s..%s, %d months, %d draws per K)" % (s3["months"][0], s3["months"][1], s3["n_months"], s3["draws"]), "",
          "Method: " + s3["method"], "", "MDE_annual = 2.8 x sigma_m x sqrt(12) / sqrt(T/12); alpha 0.05 two-sided, power 0.80; iid best case.", "",
          "| base | K | sigma_m long_only median (p10-p90) | sigma_m long_short median (p10-p90) | " + " | ".join("MDE LO T=%d" % t for t in Ts) + " | " + " | ".join("MDE LS T=%d" % t for t in Ts) + " | note |",
          "|---|---|---|---|" + "---|" * (2 * len(Ts)) + "---|"]
    for b, lab in (("inA", "gated universe"), ("inB", "top B/M quintile")):
        r = s3[b]
        for K in (4, 10, 30, 100):
            v = r["K%d" % K]
            lo, ls = v["sigma_m_long_only"], v["sigma_m_long_short"]
            mde = lambda s, T: "%.2f%%" % (100 * 2.8 * s * math.sqrt(12) / math.sqrt(T / 12))
            note = "cohort size %s; LS legs capped at half the cohort in %d cohorts" % (r["cohort_size_min_median_max"], v["long_short_leg_size_capped_at_half_base"]) if v["long_short_leg_size_capped_at_half_base"] else ""
            L.append("| %s | %d | %.4f (%.4f-%.4f) | %.4f (%.4f-%.4f) | %s | %s | %s |" % (lab, K, lo["median"], lo["p10"], lo["p90"], ls["median"], ls["p10"], ls["p90"],
                     " | ".join(mde(lo["median"], t) for t in Ts), " | ".join(mde(ls["median"], t) for t in Ts), note))
    s4 = J("step4")
    L += ["", "## Step 4a - coverage inside the gated universe (gate_panel status=pass), by formation year; signal-missing %% of rows that have a prior 10-K", "",
          "| year | filer-months | distinct 10-Ks | F computable %% | no prior 10-K with that end | no comparative Assets instant | roa | cfo | droa | accrual | dlev | dcr | eq_offer | dgm | dturn |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for y, v in s4["coverage_pass_by_formation_year"].items():
        L.append("| %s | %d | %d | %.1f | %d | %d | %s |" % (y, v["filer_months"], v["distinct_10K"], v["F_computable_pct"], v.get("prev:no_prior_10K_with_that_end", 0),
                 v.get("prev:no_prior_comparative_instant", 0), " | ".join(str(v["miss_%s_pct_of_with_prev" % s]) for s in ("roa", "cfo", "droa", "accrual", "dlev", "dcr", "eq_offer", "dgm", "dturn"))))
    L += ["", "## Step 4b - no_price decomposition by cause (gate_panel filer-months 2013-01..2019-12, F = with_imputed_zero/raw)", ""]
    for k, v in s4["definitions"].items():
        L.append("- %s: %s" % (k, v))
    cats = ["i_not_in_company_tickers", "ii_in_file_yahoo_empty", "iii_mapping_risk_ticker_other_cik", "iii_mapping_risk_yahoo_starts_after_filing", "iv_in_file_but_ticker_never_queried", "iv_other"]
    L += ["", "| F bucket | eligible filer-months | no_price %% | no_price n | " + " | ".join(cats) + " | iv_other by gate status |", "|---|---|---|---|" + "---|" * len(cats) + "---|"]
    for b in ("F0-1", "F2-7", "F8-9", "F_missing"):
        v = s4["no_price_decomposition"][b]
        L.append("| %s | %d | %.1f | %d | %s | %s |" % (b, v["all_eligible_filer_months"], v["no_price_pct"], v["n_no_price_filer_months"], " | ".join(v.get(c, "0") for c in cats), v["iv_other_by_gate_status"]))
    s5 = J("step5")
    L += ["", "## Step 5 - the %d 'no comparative Assets instant (350-380 d)' filings (t106u non-financial population), causes from companyfacts" % s5["n"], "",
          "| cause | count |", "|---|---|"] + ["| %s | %d |" % (k, v) for k, v in sorted(s5["causes"].items(), key=lambda z: -z[1])]
    L += ["", "comparative_outside_350_380d offsets (days before current end, first comparative): " + ", ".join("%s: %d" % kv for kv in s5["comparative_offset_days_hist"].items()), ""]
    for k, v in s5["examples"].items():
        L.append("- %s e.g. %s" % (k, "; ".join("CIK %s %s end %s" % tuple(x) for x in v)))
    open(os.path.join(B, "diag111_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
