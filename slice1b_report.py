"""Appends the Slice 1B section to coverage_report.md (measured numbers only; no Piotroski/legend returns)."""
import json, os
import pandas as pd
import spine_db as S

ORDER = ["unmapped", "rejected_identity_only", "no_price_delisted", "no_price_at_t", "no_shares", "multi_class", "no_mcap",
         "below_mcap", "insufficient_bars", "below_liq", "pass"]


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join("" if (isinstance(x, float) and pd.isna(x)) else (("%.4g" % x) if isinstance(x, float) else str(x)) for x in r) + " |")
    return "\n".join(out)


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    L = ["", "## Slice 1B (2026-11-30, user GO t101u) - steps 1-5; no Piotroski / legend returns computed", ""]
    ss = pd.read_sql("SELECT * FROM symbol_status", con)
    L += ["### 1b Symbol rule (all FSN (CIK, ticker) ranges with status ok)", "",
          md(ss.groupby("status").size().rename("n").reset_index()), ""]
    lw = ss[ss.orig_lowercase == 1].groupby("status").size().rename("n_originally_lowercase").reset_index()
    L += ["Originally-lowercase TradingSymbol values (upper-cased before matching):", "", md(lw), ""]
    gp = pd.read_sql("SELECT form_date, status, cik FROM gate_panel", con)
    jul = gp[gp.form_date.str[5:7] == "07"]
    tab = jul.pivot_table(index="form_date", columns="status", values="cik", aggfunc="count", fill_value=0)
    for c in ORDER:
        if c not in tab.columns:
            tab[c] = 0
    tab = tab[ORDER]
    tab.insert(0, "eligible_universe", tab.sum(axis=1))
    tab = tab.reset_index()
    L += ["### 1a + 3 Gates at the July formation of each year (first NYSE session of July)",
          "Status = first gate failed, in this order: mapping -> price at t -> dei shares -> market cap >= $300M -> median 21d dollar volume >= $1M. "
          "Every eligible CIK is counted in exactly one column; nothing is dropped silently. no_price_delisted = 1a attrition tag.", "", md(tab), ""]
    mon = gp.groupby("form_date").agg(n=("cik", "size"), n_pass=("status", lambda s: int((s == "pass").sum())),
                                      n_no_price_delisted=("status", lambda s: int((s == "no_price_delisted").sum()))).reset_index()
    mon["year"] = mon.form_date.str[:4]
    yr = mon.groupby("year").agg(months=("n", "size"), mean_eligible=("n", "mean"), mean_pass=("n_pass", "mean"),
                                 min_pass=("n_pass", "min"), max_pass=("n_pass", "max"), mean_no_price_delisted=("n_no_price_delisted", "mean")).reset_index()
    L += ["Monthly formations, per-year summary:", "", md(yr), ""]
    dt_ = con.execute("SELECT COUNT(*), SUM(delta_lev_allowed), SUM(delta_lev_allowed_without), "
                      "SUM(basis_prev='imputed_zero' AND basis IN ('total','total_from_parts','noncurrent_only','noncurrent_incl_capital_lease')) FROM debt_transition").fetchone()
    L += ["### 1c Delta-leverage arms (debt_transition pairs)", "",
          "pairs %d; allowed with_imputed_zero %d; allowed without_imputed_zero %d; imputed_zero->real pairs %d (allowed only in the with arm)." % dt_, ""]
    p = con.execute("SELECT summary FROM placebo_log ORDER BY run_utc DESC LIMIT 1").fetchone() if \
        con.execute("SELECT name FROM sqlite_master WHERE name='placebo_log'").fetchone() else None
    if p:
        L += ["### 5 Placebo harness (train partition) - summary JSON", "", "```", json.dumps(json.loads(p[0]), indent=1), "```", ""]
    with open(os.path.join(S.BASE, "coverage_report.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
