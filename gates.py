"""Slice 1B step 1a + 3: point-in-time ticker mapping, attrition tags and the $300M market-cap / $1M median-dollar-volume
gates at every monthly formation date 2013-01..2025-11 (first NYSE session of the month). Output: gate_panel.
Timing: universe uses 10-Ks filed strictly before t; prices use bars strictly before t (close of the last session before t,
21-session window [t-21, t-1]); shares = latest dei:EntityCommonStockSharesOutstanding filed before t (any form), x splits
after that filing date. Tags (kept, never dropped): unmapped, no_price_delisted, no_price_at_t, rejected_identity_only,
multi_class, no_shares, below_mcap, below_liq, insufficient_bars, pass. Usage: python gates.py"""
import bisect
import pandas as pd
import spine_db as S
import univ_common as U
import slice1b_rules as R

ACCEPT = ("accepted_company_tickers", "accepted_identity", "accepted_identity_firstbar_only")


def main():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    sess = U.sessions()
    forms = U.formation_dates(sess)
    cur = {int(c): t for c, t in con.execute("SELECT cik, ticker FROM univ_ticker_list WHERE source='current'")}
    ss = pd.read_sql("SELECT cik, ticker, valid_from, valid_to, status FROM symbol_status", con)
    fsn = {}
    for r in ss.itertuples():
        fsn.setdefault(int(r.cik), []).append((r.valid_from, r.valid_to, r.ticker, r.status))
    P = U.Prices(con)
    print(S.now_utc(), "prices loaded", len(P.d), flush=True)
    SH = U.dei_shares()
    print(S.now_utc(), "dei shares CIKs", len(SH), flush=True)
    UV = U.Universe(con)
    out = []
    for t in forms:
        ti = sess.index(t)
        win = sess[ti - R.DVOL_WINDOW:ti]
        stale_lo = sess[ti - R.STALE_SESSIONS]
        lo15 = U.months_back(t, U.LOOKBACK_MONTHS)
        uni = UV.at(t)
        for k in uni.itertuples():
            cik = int(k.cik)
            tk, src, tag = None, None, None
            c = cur.get(cik)
            if c and P.has(c):
                i = P.idx_before(c, t)
                if i >= 0 and P.d[c]["date"][i] >= stale_lo:
                    tk, src = c, "current"
            if tk is None:
                cands = sorted([x for x in fsn.get(cik, []) if x[0] < t and x[1] >= lo15], key=lambda x: x[1], reverse=True)
                for vf, vt, ft, st in cands:
                    if st in ACCEPT and P.has(ft):
                        i = P.idx_before(ft, t)
                        if i >= 0 and P.d[ft]["date"][i] >= stale_lo:
                            tk, src = ft, "fsn"; break
                if tk is None:
                    sts = [x[3] for x in cands]
                    if "no_price_delisted" in sts:
                        tag = "no_price_delisted"
                    elif c or any(s in ACCEPT for s in sts):
                        tag = "no_price_at_t"
                    elif "rejected_identity" in sts:
                        tag = "rejected_identity_only"
                    else:
                        tag = "unmapped"
            row = dict(form_date=t, cik=cik, accn=k.accn, filing_date=k.filing_date, report_date=k.report_date, ticker=tk, ticker_source=src,
                       close_prev=None, shares=None, shares_filed=None, split_f=None, mcap=None, mdv=None, n_bars=None, status=tag)
            if tk is not None:
                d = P.d[tk]
                i = P.idx_before(tk, t)
                row["close_prev"] = float(d["close"][i])
                sh = [x for x in SH.get(cik, []) if x[0] < t]
                if not sh:
                    row["status"] = "no_shares"
                elif sh[-1][2] is None:
                    row["status"] = "multi_class"; row["shares_filed"] = sh[-1][0]
                else:
                    f = P.split_factor_after(tk, sh[-1][0])
                    row.update(shares=float(sh[-1][2]), shares_filed=sh[-1][0], split_f=f)
                    row["mcap"] = R.mkt_cap(row["close_prev"], row["shares"], f)
                    row["mdv"], row["n_bars"] = R.median_dollar_volume(d["date"], d["close"], d["vol"], win)
                    row["status"] = R.gate(row["mcap"], row["mdv"])[2]
            out.append(row)
        if t.endswith(("-01-02", "-01-03", "-01-04", "-01-05")):
            print(S.now_utc(), t, len(out), flush=True)
    df = pd.DataFrame(out)
    con.execute("DROP TABLE IF EXISTS gate_panel")
    df.to_sql("gate_panel", con, index=False)
    con.execute("CREATE INDEX IF NOT EXISTS ix_gate_panel ON gate_panel(form_date, status)")
    con.commit()
    # leak checks
    leaks = int(((df.filing_date >= df.form_date)).sum()) + int((df.shares_filed.notna() & (df.shares_filed >= df.form_date)).sum())
    print("gate_panel rows", len(df), "formations", len(forms), "timing violations", leaks)
    jul = df[df.form_date.str[5:7] == "07"]
    tab = jul.pivot_table(index=jul.form_date.str[:4], columns="status", values="cik", aggfunc="count", fill_value=0)
    tab["eligible"] = tab.sum(axis=1)
    print(tab.to_string())


if __name__ == "__main__":
    main()
