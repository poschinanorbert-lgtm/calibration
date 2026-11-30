"""Appends the spec v1.8 section to coverage_report.md from placebo_ct_summary*.json, spy_check.json and
piotroski_train_results.json (measured values only). Usage: python v18_report.py"""
import json, os
import pandas as pd
import spine_db as S

B = S.BASE


def main():
    L = ["", "## Spec v1.8 (t104u) - one-sided placebo gate, factor check, Piotroski on TRAIN (exploratory_only)", ""]
    sp = json.load(open(os.path.join(B, "spy_check.json")))
    tr = sp["train_2013-01..2020-11"]
    L.append("Factor sanity: corr(Mkt-RF, SPY monthly TR excess of RF), %s..%s, n=%d: **%.4f** (factor shifted -1 month: %.4f); "
             "1993-02..2026-09: %.4f. SPY csv sha256 %s." % (tr["first"], tr["last"], tr["n_months"], tr["corr"],
                                                            tr["corr_factor_shift_minus1"], sp["full_overlap"]["corr"], sp["spy_csv_sha256"]))
    L.append("Alpha regression already used Mkt-RF, SMB, HML, RMW in v1.7 (not market-only); months now aligned by exact YYYY-MM key (ct_rules.align_factors).")
    L += ["", "| window | variant | right tail t>1.96 lag0 / lag3 / lag6 | alpha-t right tail | p95 signed t (lag3) | p95 signed alpha t | gate |", "|---|---|---|---|---|---|---|"]
    for f, w in (("placebo_ct_summary.json", "train"), ("placebo_ct_summary_sens1719.json", "sens 2017-19")):
        d = json.load(open(os.path.join(B, f)))
        for k, v in d.items():
            if isinstance(v, dict) and "lag3" in v:
                L.append("| %s | %s | %.1f%% / %.1f%% / %.1f%% | %.1f%% | %.2f | %.2f | %s |" % (
                    w, k, *(100 * v["lag%d" % l]["right_tail_share_t_gt_1_96"] for l in (0, 3, 6)),
                    100 * v["alpha_t_lag3"]["right_tail_share_t_gt_1_96"], v["lag3"]["p95_signed_t"], v["alpha_t_lag3"]["p95_signed_t"],
                    "STOP" if v.get("gate_right_tail_gt_10pct") else "ok"))
    p = json.load(open(os.path.join(B, "piotroski_train_results.json")))
    r = pd.DataFrame(p["results"])
    L += ["", "Piotroski (top B/M quintile, BE>0), labels: %s; %s" % (p["label"], p["universe_label"]), "",
          "| window | variant | imputed | asc842 | n months | net excess %/yr | t lag3 | p_emp | alpha %/yr | alpha t | alpha p | med mcap long / short ($M) | thin long / short | verdict | fragile |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda x, s="%.2f": "n/a" if x is None or x != x else s % x
    for x in r.itertuples():
        L.append("| %s | %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s / %s | %s / %s | %s | %s |" % (
            x.window, x.variant, x.imputed_arm, x.asc842_arm, x.n_months, fmt(getattr(x, "net_excess_annual", None) * 100 if getattr(x, "net_excess_annual", None) == getattr(x, "net_excess_annual", None) else None),
            fmt(getattr(x, "t_lag3", None)), fmt(getattr(x, "p_empirical", None), "%.3f"),
            fmt(getattr(x, "alpha_annual", None) * 100 if getattr(x, "alpha_annual", None) == getattr(x, "alpha_annual", None) else None),
            fmt(getattr(x, "alpha_t", None)), fmt(getattr(x, "alpha_p_one_sided", None), "%.3f"),
            fmt(x.median_mcap_long / 1e6 if x.median_mcap_long else None, "%.0f"), fmt(x.median_mcap_short / 1e6 if x.median_mcap_short == x.median_mcap_short and x.median_mcap_short else None, "%.0f"),
            fmt(100 * x.thin_pct_long, "%.1f%%"), fmt(100 * x.thin_pct_short if x.thin_pct_short == x.thin_pct_short and x.thin_pct_short is not None else None, "%.1f%%"),
            x.verdict, x.fragile))
    L += ["", "F-bucket no_price attrition (eligible filer-months, with_imputed_zero/raw arm):", ""]
    a = pd.DataFrame(p["fbucket_attrition"])
    for x in a[(a.imputed_arm == "with_imputed_zero") & (a.asc842_arm == "raw")].itertuples():
        L.append("- %s %s: %d / %d = %.1f%%" % (x.window, x.bucket, x.no_price, x.filer_months, 100 * x.rate))
    L.append("")
    with open(os.path.join(B, "coverage_report.md"), "a", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
