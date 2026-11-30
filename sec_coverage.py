"""Slice 1 step 0: universe + XBRL coverage report ONLY (no returns, no F-scores, no market-cap gate).
Inputs: raw\\sec\\<day>\\{submissions.zip, companyfacts.zip, company_tickers.json} (sec_fetch.py, hashed in source_doc).
Phases (each cached in spine.db; re-run resumes): 1 parse submissions -> sec_filer, sec_10k, sec_foreign_form;
2 universe per year; 3 Yahoo sample (<=300 tickers, polite, cached raw); 4 XBRL fallback-tag coverage; 5 report.
Usage: python sec_coverage.py [day]"""
import os, sys, json, zipfile, random, time, datetime as dt
import pandas as pd
import spine_db as S

DAY = sys.argv[1] if len(sys.argv) > 1 else "2026-11-30"
SEC = os.path.join(S.BASE, "raw", "sec", DAY)
YEARS = range(2013, 2026)
FORMATION_MD = "06-30"         # one formation date per year reported (mid-year); the draft rule itself is monthly
LOOKBACK_MONTHS = 15
SAMPLE_N, SEED = 300, 20261130
FOREIGN_FORMS = {"20-F", "40-F"}

# Ordered fallback lists (DRAFT v1.5 item 3: first tag with a matching fact wins; never sum siblings)
ITEMS = {
    "NetIncome": [("us-gaap", "NetIncomeLoss"), ("us-gaap", "ProfitLoss"), ("us-gaap", "NetIncomeLossAvailableToCommonStockholdersBasic")],
    "Assets": [("us-gaap", "Assets")],
    "CFO": [("us-gaap", "NetCashProvidedByUsedInOperatingActivities"), ("us-gaap", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations")],
    "LongTermDebt": [("us-gaap", "LongTermDebtNoncurrent"), ("us-gaap", "LongTermDebt"), ("us-gaap", "LongTermDebtAndCapitalLeaseObligations"), ("us-gaap", "LongTermNotesPayable")],
    "CurrentAssets": [("us-gaap", "AssetsCurrent")],
    "CurrentLiabilities": [("us-gaap", "LiabilitiesCurrent")],
    "Shares": [("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding"), ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic")],
    "Revenue": [("us-gaap", "Revenues"), ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"), ("us-gaap", "SalesRevenueNet"), ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax")],
    "GrossProfit": [("us-gaap", "GrossProfit")],
    "COGS": [("us-gaap", "CostOfRevenue"), ("us-gaap", "CostOfGoodsAndServicesSold"), ("us-gaap", "CostOfGoodsSold")],
    "StockholdersEquity": [("us-gaap", "StockholdersEquity"), ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")],
}
INSTANT = {"Assets", "LongTermDebt", "CurrentAssets", "CurrentLiabilities", "StockholdersEquity"}
NONNEG = {"Assets", "AssetsCurrent", "LiabilitiesCurrent", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
          "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax", "CostOfRevenue", "CostOfGoodsAndServicesSold",
          "CostOfGoodsSold", "LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations", "LongTermNotesPayable",
          "EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS sec_filer(cik INTEGER PRIMARY KEY, name TEXT, sic INTEGER, state_inc TEXT, sub_tickers TEXT);
CREATE TABLE IF NOT EXISTS sec_10k(cik INTEGER, accn TEXT, form TEXT, filing_date TEXT, report_date TEXT, PRIMARY KEY(cik, accn));
CREATE TABLE IF NOT EXISTS sec_foreign_form(cik INTEGER, accn TEXT, form TEXT, filing_date TEXT, PRIMARY KEY(cik, accn));
CREATE TABLE IF NOT EXISTS cov_meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS cov_universe_year(year INTEGER PRIMARY KEY, formation_date TEXT, n_10k_filers INTEGER, n_excl_foreign INTEGER,
  n_excl_sic_fin INTEGER, n_excl_sic_util INTEGER, n_sic_missing INTEGER, n_eligible INTEGER, n_one_ticker INTEGER, pct_one_ticker REAL,
  n_multi_ticker INTEGER, n_no_ticker INTEGER, yahoo_sampled INTEGER, yahoo_with_data INTEGER, pct_yahoo REAL);
CREATE TABLE IF NOT EXISTS cov_yahoo_sample(ticker TEXT PRIMARY KEY, cik INTEGER, first_date TEXT, last_date TEXT, n_rows INTEGER, sha256 TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS cov_xbrl_item(year INTEGER, item TEXT, n_eligible INTEGER, n_with_companyfacts INTEGER, n_hit INTEGER, pct_hit REAL, tag_hits TEXT, PRIMARY KEY(year, item));
CREATE TABLE IF NOT EXISTS cov_xbrl_sign(tag TEXT PRIMARY KEY, n_values INTEGER, n_negative INTEGER);
"""


def log(msg):
    line = "%s %s" % (S.now_utc(), msg)
    print(line, flush=True)
    with open(os.path.join(S.BASE, "sec_coverage_progress.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def meta(con, k, v=None):
    if v is None:
        r = con.execute("SELECT v FROM cov_meta WHERE k=?", (k,)).fetchone()
        return r and r[0]
    con.execute("INSERT OR REPLACE INTO cov_meta VALUES(?,?)", (k, str(v))); con.commit()


def check_hashes(con):
    for f in ("submissions.zip", "companyfacts.zip", "company_tickers.json"):
        rel = os.path.relpath(os.path.join(SEC, f), S.BASE)
        row = con.execute("SELECT sha256 FROM source_doc WHERE path=?", (rel,)).fetchone()
        if not row:
            raise RuntimeError("%s not registered in source_doc" % rel)
        meta(con, "sha256_" + f, row[0])


def phase1(con):
    if meta(con, "phase1_done"):
        return
    con.executescript("DELETE FROM sec_filer; DELETE FROM sec_10k; DELETE FROM sec_foreign_form;")
    z = zipfile.ZipFile(os.path.join(SEC, "submissions.zip"))
    names = z.namelist()
    filers, k10, foreign = [], [], []

    def take(cik, cols):
        for accn, form, fd, rd in zip(cols.get("accessionNumber", []), cols.get("form", []), cols.get("filingDate", []), cols.get("reportDate", [])):
            if form == "10-K":
                k10.append((cik, accn, form, fd, rd))
            elif form in FOREIGN_FORMS:
                foreign.append((cik, accn, form, fd))

    for i, n in enumerate(names):
        if i % 100000 == 0:
            log("phase1 %d/%d" % (i, len(names)))
        b = z.read(n)
        if b'"10-K"' not in b and b'"20-F"' not in b and b'"40-F"' not in b:
            continue
        d = json.loads(b)
        if "-submissions-" in n:
            take(int(n[3:13]), d)
        else:
            cik = int(d["cik"])
            sic = int(d["sic"]) if str(d.get("sic") or "").isdigit() else None
            filers.append((cik, d.get("name"), sic, d.get("stateOfIncorporation"), json.dumps(d.get("tickers") or [])))
            take(cik, d.get("filings", {}).get("recent", {}))
    con.executemany("INSERT OR REPLACE INTO sec_filer VALUES(?,?,?,?,?)", filers)
    con.executemany("INSERT OR IGNORE INTO sec_10k VALUES(?,?,?,?,?)", k10)
    con.executemany("INSERT OR IGNORE INTO sec_foreign_form VALUES(?,?,?,?)", foreign)
    con.commit()
    meta(con, "phase1_done", S.now_utc())
    log("phase1 done: %d filers, %d 10-K, %d 20-F/40-F" % (len(filers), len(k10), len(foreign)))


def months_back(d, m):
    y, mo = d.year, d.month - m
    while mo <= 0:
        mo += 12; y -= 1
    return dt.date(y, mo, min(d.day, 28 if mo == 2 else 30))


def company_tickers():
    with open(os.path.join(SEC, "company_tickers.json"), encoding="utf-8") as f:
        d = json.load(f)
    m = {}
    for v in d.values():
        m.setdefault(int(v["cik_str"]), []).append(v["ticker"])
    return m


def universe(con, year):
    """Returns (counts dict, eligible DataFrame with cik, accn, report_date, tickers)."""
    t = dt.date(year, 6, 30)
    lo = months_back(t, LOOKBACK_MONTHS).isoformat()
    k = pd.read_sql("SELECT cik, accn, filing_date, report_date FROM sec_10k WHERE filing_date > ? AND filing_date <= ?", con, params=(lo, t.isoformat()))
    k = k.sort_values("filing_date").groupby("cik").tail(1)              # the latest 10-K known at t
    fo = set(r[0] for r in con.execute("SELECT DISTINCT cik FROM sec_foreign_form WHERE filing_date > ? AND filing_date <= ?", (lo, t.isoformat())))
    sic = dict(con.execute("SELECT cik, sic FROM sec_filer").fetchall())
    k["sic"] = k["cik"].map(sic)
    c = dict(formation_date=t.isoformat(), n_10k_filers=len(k))
    is_fo = k["cik"].isin(fo)
    fin = k["sic"].between(6000, 6999)
    util = k["sic"].between(4900, 4999)
    c.update(n_excl_foreign=int(is_fo.sum()), n_excl_sic_fin=int((fin & ~is_fo).sum()), n_excl_sic_util=int((util & ~is_fo).sum()),
             n_sic_missing=int(k["sic"].isna().sum()))
    e = k[~is_fo & ~fin & ~util].copy()
    c["n_eligible"] = len(e)
    return c, e


def phase2_3(con):
    tick = company_tickers()
    per_year, pool = {}, {}
    for y in YEARS:
        c, e = universe(con, y)
        nt = e["cik"].map(lambda x: len(tick.get(x, [])))
        c.update(n_one_ticker=int((nt == 1).sum()), n_multi_ticker=int((nt > 1).sum()), n_no_ticker=int((nt == 0).sum()))
        c["pct_one_ticker"] = round(100 * c["n_one_ticker"] / c["n_eligible"], 2) if c["n_eligible"] else None
        per_year[y] = (c, e)
        for cik in e.loc[nt == 1, "cik"]:
            pool.setdefault(int(cik), tick[int(cik)][0])
    # Yahoo sample: deterministic random sample of single-ticker CIKs eligible in any year
    rng = random.Random(SEED)
    sample = sorted(rng.sample(sorted(pool), min(SAMPLE_N, len(pool))))
    meta(con, "yahoo_pool_size", len(pool))
    done = set(r[0] for r in con.execute("SELECT ticker FROM cov_yahoo_sample"))
    import yfinance as yf
    ydir = os.path.join(S.BASE, "raw", "yf_sample", DAY)
    os.makedirs(ydir, exist_ok=True)
    for i, cik in enumerate(sample):
        tk = pool[cik]
        if tk in done:
            continue
        try:
            h = yf.Ticker(tk.replace(".", "-")).history(start="2012-01-01", end="2026-11-28", auto_adjust=False, actions=False)
            b = h.to_csv().encode()
            p = os.path.join(ydir, "%s.csv" % tk)
            if not os.path.exists(p):
                with open(p, "wb") as f:
                    f.write(b)
            row = (tk, cik, str(h.index.min().date()) if len(h) else None, str(h.index.max().date()) if len(h) else None, len(h), S.sha256_bytes(b), None)
            con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                        ("yfinance:%s" % tk, DAY, row[5], os.path.relpath(p, S.BASE), "yf_coverage_sample"))
        except Exception as ex:
            row = (tk, cik, None, None, 0, None, repr(ex)[:300])
        con.execute("INSERT OR REPLACE INTO cov_yahoo_sample VALUES(?,?,?,?,?,?,?)", row); con.commit()
        if i % 25 == 0:
            log("yahoo sample %d/%d" % (i, len(sample)))
        time.sleep(0.6)
    ys = pd.read_sql("SELECT * FROM cov_yahoo_sample", con)
    yfirst = dict(zip(ys["cik"], ys["first_date"]))
    con.execute("DELETE FROM cov_universe_year")
    for y, (c, e) in per_year.items():
        s = [cik for cik in e["cik"] if cik in yfirst]
        ok = [cik for cik in s if isinstance(yfirst[cik], str) and yfirst[cik] <= c["formation_date"]]
        c.update(yahoo_sampled=len(s), yahoo_with_data=len(ok), pct_yahoo=round(100 * len(ok) / len(s), 1) if s else None)
        con.execute("INSERT INTO cov_universe_year VALUES(:year,:formation_date,:n_10k_filers,:n_excl_foreign,:n_excl_sic_fin,:n_excl_sic_util,"
                    ":n_sic_missing,:n_eligible,:n_one_ticker,:pct_one_ticker,:n_multi_ticker,:n_no_ticker,:yahoo_sampled,:yahoo_with_data,:pct_yahoo)",
                    dict(c, year=y))
    con.commit()
    return per_year


def phase4(con, per_year):
    z = zipfile.ZipFile(os.path.join(SEC, "companyfacts.zip"))
    have = set(z.namelist())
    need = {}
    for y, (c, e) in per_year.items():
        for r in e.itertuples():
            need.setdefault(int(r.cik), []).append((y, r.accn, r.report_date))
    hits = {(y, it): {} for y in YEARS for it in ITEMS}
    n_cf = {y: 0 for y in YEARS}
    sign = {}
    for i, (cik, rows) in enumerate(sorted(need.items())):
        if i % 2000 == 0:
            log("phase4 %d/%d" % (i, len(need)))
        n = "CIK%010d.json" % cik
        if n not in have:
            continue
        facts = json.loads(z.read(n)).get("facts", {})
        idx = {}
        for item, tags in ITEMS.items():
            for tx, tag in tags:
                for unit, vals in facts.get(tx, {}).get(tag, {}).get("units", {}).items():
                    for v in vals:
                        if v.get("form") != "10-K":
                            continue
                        idx.setdefault((tag, v.get("accn")), []).append(v)
                        if tag in NONNEG and v.get("val") is not None:
                            s = sign.setdefault(tag, [0, 0]); s[0] += 1; s[1] += v["val"] < 0
        for y, accn, rd in rows:
            n_cf[y] += 1
            for item, tags in ITEMS.items():
                won = None
                for tx, tag in tags:
                    for v in idx.get((tag, accn), []):
                        if tx == "dei":
                            won = tag
                        elif v.get("end") == rd:
                            if not v.get("start"):                       # instant fact
                                if item in INSTANT or item == "Shares":
                                    won = tag
                            elif item not in INSTANT:                    # duration fact: fiscal year only
                                days = (dt.date.fromisoformat(v["end"]) - dt.date.fromisoformat(v["start"])).days
                                if 350 <= days <= 380:
                                    won = tag
                        if won:
                            break
                    if won:
                        break
                h = hits[(y, item)]
                h[won or "_none"] = h.get(won or "_none", 0) + 1
    con.execute("DELETE FROM cov_xbrl_item"); con.execute("DELETE FROM cov_xbrl_sign")
    for (y, item), h in hits.items():
        ne = per_year[y][0]["n_eligible"]
        nh = sum(v for k, v in h.items() if k != "_none")
        con.execute("INSERT INTO cov_xbrl_item VALUES(?,?,?,?,?,?,?)", (y, item, ne, n_cf[y], nh, round(100 * nh / ne, 2) if ne else None, json.dumps(h, sort_keys=True)))
    for tag, (nv, nn) in sign.items():
        con.execute("INSERT INTO cov_xbrl_sign VALUES(?,?,?)", (tag, nv, int(nn)))
    con.commit()
    log("phase4 done")


def report(con):
    u = pd.read_sql("SELECT * FROM cov_universe_year ORDER BY year", con)
    xi = pd.read_sql("SELECT * FROM cov_xbrl_item", con)
    sg = pd.read_sql("SELECT * FROM cov_xbrl_sign ORDER BY tag", con)
    ys = pd.read_sql("SELECT * FROM cov_yahoo_sample", con)
    piv = xi.pivot(index="year", columns="item", values="pct_hit")[list(ITEMS)]
    L = ["# Slice 1 step 0: universe + XBRL coverage report", "",
         "Generated %s UTC by sec_coverage.py. Draft rules from FROZEN_SPEC_DRAFT_v1.5.yaml (NOT frozen). No returns, no F-scores, no market-cap gate." % S.now_utc(), "",
         "## Inputs (SEC bulk, User-Agent 'Norbert Stahl norbert@loop.local', fetched %s)" % DAY]
    for f in ("submissions.zip", "companyfacts.zip", "company_tickers.json"):
        L.append("- %s sha256 %s" % (f, meta(con, "sha256_" + f)))
    L += ["", "## Universe per year (formation date = June 30; 10-K filed in prior %d months; latest 10-K per CIK)" % LOOKBACK_MONTHS, "",
          "Eligible = 10-K filers minus CIKs that filed a 20-F/40-F in the same window, minus SIC 6000-6999 and 4900-4999 (current SIC). "
          "One-ticker = exactly one ticker for the CIK in today's company_tickers.json; multi-ticker CIKs (multi-class etc.) are excluded by the draft rule. "
          "Yahoo = share of the sampled CIKs eligible that year whose Yahoo history starts on/before the formation date.", "",
          "| year | 10-K filers | excl 20-F/40-F | excl SIC 6xxx | excl SIC 49xx | SIC missing | eligible | one ticker | % | multi-ticker | no ticker | Yahoo sampled | with data | % |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in u.itertuples():
        L.append("| %d | %d | %d | %d | %d | %d | %d | %d | %s | %d | %d | %d | %d | %s |" % (r.year, r.n_10k_filers, r.n_excl_foreign, r.n_excl_sic_fin, r.n_excl_sic_util,
                 r.n_sic_missing, r.n_eligible, r.n_one_ticker, r.pct_one_ticker, r.n_multi_ticker, r.n_no_ticker, r.yahoo_sampled, r.yahoo_with_data, r.pct_yahoo))
    L += ["", "## Yahoo sample", "",
          "%d tickers sampled (seed %d) from %s single-ticker CIKs eligible in any year 2013-2025; %d returned data, %d empty/error. Raw CSVs cached in raw\\yf_sample\\%s with SHA-256 in source_doc."
          % (len(ys), SEED, meta(con, "yahoo_pool_size"), int((ys.n_rows > 0).sum()), int((ys.n_rows == 0).sum()), DAY), "",
          "## XBRL line-item hit rate (% of eligible filers whose latest 10-K has a fact for the item via the ordered fallback list)", "",
          "Match: same accession number, form 10-K, period end = 10-K reportDate; duration items 350-380 days; dei shares by accession only.", "",
          "| year | " + " | ".join(piv.columns) + " |", "|---|" + "---|" * len(piv.columns)]
    for y, row in piv.iterrows():
        L.append("| %d | " % y + " | ".join("%.1f" % v for v in row.values) + " |")
    L += ["", "### Which fallback tag won (all years pooled)", ""]
    for item in ITEMS:
        tot = {}
        for h in xi.loc[xi["item"] == item, "tag_hits"]:
            for k, v in json.loads(h).items():
                tot[k] = tot.get(k, 0) + v
        n = sum(tot.values())
        L.append("- %s: " % item + ", ".join("%s %d (%.1f%%)" % (k, v, 100 * v / n) for k, v in sorted(tot.items(), key=lambda kv: -kv[1])))
    gp = xi[xi["item"].isin(["GrossProfit", "COGS"])]
    L += ["", "GrossProfit/COGS: the table shows each separately; a filer can be covered by either (GrossProfit, or Revenue and COGS) - combined rate not computed here.",
          "", "### Sign check (10-K facts expected >= 0)", "", "| tag | values | negative |", "|---|---|---|"]
    for r in sg.itertuples():
        L.append("| %s | %d | %d |" % (r.tag, r.n_values, r.n_negative))
    L += ["", "## Limitations (read before using any number)", "",
          "- company_tickers.json is CURRENT-ONLY: CIKs that were delisted, acquired or renamed have no ticker there. The one-ticker % for early years is therefore biased low and survivor-biased; it is not a point-in-time mapping.",
          "- SIC is the CURRENT SIC in submissions, not point-in-time.",
          "- 'Domestic' is approximated as: filed a 10-K and no 20-F/40-F in the same window. State of incorporation/headquarters is not used.",
          "- Yahoo coverage is a %d-ticker sample of currently listed single-ticker CIKs, so it measures Yahoo history depth for survivors only, not coverage of the full historical universe." % len(ys),
          "- Market-cap / dollar-volume gates NOT computed: price coverage is a sample and incomplete.",
          "- XBRL: a missing tag is reported as a miss; e.g. a company with zero long-term debt may simply not report a LongTermDebt tag. Not yet distinguished.",
          "- Fallback lists are a draft; the known-answer test vs 3 hand-read 10-Ks is TODO.",
          "- Only form '10-K' counted (10-K/A, 10-KT excluded)."]
    with open(os.path.join(S.BASE, "coverage_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    log("coverage_report.md written")


def main():
    con = S.connect()
    con.executescript(SCHEMA)
    check_hashes(con)
    phase1(con)
    per_year = phase2_3(con)
    phase4(con, per_year)
    report(con)
    log("ALL DONE")


if __name__ == "__main__":
    main()
