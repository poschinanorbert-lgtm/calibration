"""Appends the spec v1.7 / calendar-time placebo section to coverage_report.md (measured numbers only)."""
import json, os
import pandas as pd
import spine_db as S
import ct_rules as C


def main():
    con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
    d = json.load(open(os.path.join(S.BASE, "placebo_ct_summary.json")))
    L = ["", "## Spec v1.7 calendar-time placebo (2026-11-30, user GO t103u)", "", "Label: " + C.SURVIVOR_LABEL, ""]
    gp = pd.read_sql("SELECT substr(form_date,1,4) AS year, status FROM gate_panel", con)
    rows = []
    for y, g in gp.groupby("year"):
        rate, n, tot = C.no_price_attrition(g.status)
        rows.append("| %s | %d | %d | %.1f%% | %d |" % (y, tot, n, 100 * rate, int((g.status == "pass").sum())))
    L += ["### no_price attrition per year (all monthly formations pooled; EDGAR eligible filer-months)", "",
          "| year | filer-months | no_price | rate | pass |", "|---|---|---|---|---|"] + rows + ["",
          "Per-F-bucket attrition: NOT computed (no F-scores built; step C not run).", ""]
    L += ["### Placebo, 200 random rules, train, calendar-time monthly returns (%d months %s..%s; months with 12 active cohorts: %d)" %
          (d["calendar_months"], d["first_month"], d["last_month"], d["universe_months_with_12_cohorts"]), "",
          "| variant | mean excess/yr | share abs t>1.96 lag0 | lag3 | lag6 | alpha-t share | p95 abs t lag3 | p99 | max | alpha p95 | BY rejections | gate >10% |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in ("universe_long_only", "universe_long_short", "topBMq_long_only", "topBMq_long_short"):
        x = d[v]
        L.append("| %s | %.2f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.2f | %.2f | %.2f | %.2f | %d | %s |" % (
            v, 100 * x["mean_excess_annual"], 100 * x["lag0"]["share_abs_t_gt_1_96"], 100 * x["lag3"]["share_abs_t_gt_1_96"],
            100 * x["lag6"]["share_abs_t_gt_1_96"], 100 * x["alpha_t_lag3"]["share_abs_t_gt_1_96"], x["lag3"]["p95_abs_t"],
            x["lag3"]["p99_abs_t"], x["lag3"]["max_abs_t"], x["alpha_t_lag3"]["p95_abs_t"], x["by_fdr_rejections_lag3"],
            "YES" if x["gate_share_gt_10pct"] else "no"))
    sides = pd.read_sql("SELECT variant, AVG(t_lag3) AS mean_t, SUM(t_lag3>1.96) AS pos, SUM(t_lag3<-1.96) AS neg FROM placebo_null_ct GROUP BY variant", con)
    L += ["", "Direction of lag-3 exceedances (positive / negative t):", ""] + \
         ["- %s: mean t %.3f, t>1.96: %d, t<-1.96: %d" % (r.variant, r.mean_t, r.pos, r.neg) for r in sides.itertuples()]
    L += ["", "Halt (label-shuffled max abs t, 100 replicates): universe observed %.2f vs p99 %.2f; topBMq observed %.2f vs p99 %.2f; HALT=%s." % (
        d["universe_halt"]["observed_max_abs_t"], d["universe_halt"]["shuffled_max_abs_t_p99"], d["topBMq_halt"]["observed_max_abs_t"],
        d["topBMq_halt"]["shuffled_max_abs_t_p99"], d["HALT"]),
        "", "GATE RESULT: STOP. universe_long_short lag-3 share = %.1f%% > 10%%. Step C (F-score inputs, Piotroski) NOT run." %
        (100 * d["universe_long_short"]["lag3"]["share_abs_t_gt_1_96"]), ""]
    with open(os.path.join(S.BASE, "coverage_report.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
