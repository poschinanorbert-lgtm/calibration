import json
"""Slice 0 tests (stdlib unittest). Run: python test_spine.py
kat_dividend_plus_split uses the FROZEN tolerance 1e-5 and is NOT loosened; on failure it prints which formula
reproduces Yahoo's AdjClose so the spec owner can decide."""
import csv, io, os, re, sqlite3, statistics, sys, tempfile, unittest, zipfile
import pandas as pd
import spine_db as S

TOL = 1e-5
BASE = S.BASE


_CON = None


def con():
    global _CON
    if _CON is None:
        _CON = S.connect()
    return _CON


def prices(t):
    c = con()
    px = pd.read_sql_query("SELECT date, close, adj_close FROM price_daily WHERE ticker=? ORDER BY date", c, params=(t,))
    dv = pd.read_sql_query("SELECT date, value FROM corp_action WHERE ticker=? AND kind='dividend'", c, params=(t,))
    sp = pd.read_sql_query("SELECT date, value FROM corp_action WHERE ticker=? AND kind='split'", c, params=(t,))
    px = px.set_index("date")
    px["div"] = dv.set_index("date")["value"].reindex(px.index).fillna(0.0)
    px["prev_close"] = px["close"].shift(1)
    px["prev_adj"] = px["adj_close"].shift(1)
    px["tr_ratio"] = (px["close"] + px["div"]) / px["prev_close"]           # spec: TR_t/TR_{t-1}
    px["adj_ratio"] = px["adj_close"] / px["prev_adj"]
    px["yahoo_ratio"] = px["close"] / (px["prev_close"] - px["div"])        # Yahoo's multiplicative (1 - D/C_{t-1}) factor
    return px, dv, sp


# ---------------- partitions ----------------
def check_partitions(rows):
    """Returns a list of violations. Rows with empty dates (live_forward = TBD) are only checked for ordering once dated."""
    errs, dated = [], []
    for r in rows:
        if not r["decision_start"]:
            continue
        ds, de, oe = (pd.Timestamp(r[k]) for k in ("decision_start", "decision_end", "outcome_end"))
        if not ds <= de:
            errs.append("%s: decision_start after decision_end" % r["partition"])
        if de + pd.DateOffset(months=12) > oe:
            errs.append("%s: decision_end + 12m (%s) > outcome_end (%s)" % (r["partition"], (de + pd.DateOffset(months=12)).date(), oe.date()))
        dated.append((ds, de, oe, r["partition"]))
    dated.sort()
    for a, b in zip(dated, dated[1:]):
        if not a[2] < b[0]:
            errs.append("%s outcome_end %s overlaps %s decision_start %s" % (a[3], a[2].date(), b[3], b[0].date()))
    return errs


def load_partitions(path=os.path.join(BASE, "partitions.csv")):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class TestPartitions(unittest.TestCase):
    def test_committed_partitions_embargo(self):
        rows = load_partitions()
        self.assertEqual([r["partition"] for r in rows], ["train", "validation", "final_confirm", "live_forward"])
        self.assertEqual(check_partitions(rows), [])
        lf = rows[-1]
        self.assertEqual(lf["tag"], "clean")
        self.assertEqual(lf["decision_start"], "", "live_forward start must stay TBD until the remote git push")

    def test_negative_bad_rows_are_caught(self):
        good = load_partitions()
        short = [dict(r) for r in good]
        short[0]["outcome_end"] = "2020-06-30"                      # 12m outcome window does not fit
        self.assertTrue(any("decision_end + 12m" in e for e in check_partitions(short)))
        leak = [dict(r) for r in good]
        leak[1]["decision_start"] = "2020-07-01"                    # validation decisions start inside train outcomes
        self.assertTrue(any("overlaps" in e for e in check_partitions(leak)))


# ---------------- infrastructure ----------------
class TestHygiene(unittest.TestCase):
    def test_tamper_guard_on_temp_copy(self):
        """The real FROZEN_SPEC.yaml is never modified: a temp copy is altered and must be refused."""
        self.assertEqual(S.require_frozen_spec(), S.sha256_file(S.SPEC))
        with tempfile.TemporaryDirectory() as d:
            y, h = os.path.join(d, "FROZEN_SPEC.yaml"), os.path.join(d, "FROZEN_SPEC.sha256")
            with open(S.SPEC, "rb") as f:
                data = f.read()
            with open(y, "wb") as f:
                f.write(data)
            with open(S.SPEC_SHA) as f, open(h, "w") as g:
                g.write(f.read())
            S.require_frozen_spec(y, h)                                  # untouched copy passes
            with open(y, "ab") as f:
                f.write(b"\n# sneaky edit\n")
            with self.assertRaises(S.SpecTampered):
                S.require_frozen_spec(y, h)
            with open(h, "w") as g:
                g.write(S.sha256_file(y) + "  FROZEN_SPEC.yaml\n")      # explicit re-freeze
            S.require_frozen_spec(y, h)

    def test_ko_refetch_logged(self):
        rows = con().execute("SELECT file, status, rows_changed, max_abs_diff, changed_dates FROM revision_log WHERE ticker='KO' "
                             "ORDER BY id DESC LIMIT 3").fetchall()
        print("\n  KO re-fetch: %s" % rows)
        self.assertEqual(len(rows), 3, "KO re-fetch check did not run")
        for f, st, n, mx, dates in rows:
            self.assertIn(st, ("match", "revised"))
            if st == "revised":
                self.assertTrue(dates)


class TestInfra(unittest.TestCase):
    def test_wal(self):
        con()
        c = sqlite3.connect(S.DB)                                  # fresh connection: WAL must be persistent
        self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")

    def test_trial_log_seed(self):
        rows = con().execute("SELECT id, name, source FROM trial_log ORDER BY id").fetchall()
        seed_ids = {r[0] for r in S.TRIAL_SEED}                    # t138u: seed rows unchanged; every other row must be
        self.assertEqual([r for r in rows if r[0] in seed_ids], S.TRIAL_SEED)   # in a committed freeze record
        rec = os.path.join(BASE, "m01", "trial_log_v23_frozen.json")
        reg = json.load(open(rec, encoding="utf-8"))["rows"] if os.path.exists(rec) else []
        self.assertEqual(sorted(tuple(r) for r in rows if r[0] not in seed_ids),
                         sorted((x["id"], x["name"], x["source"]) for x in reg))

    def test_raw_snapshot_immutable(self):
        with tempfile.TemporaryDirectory(dir=BASE) as d:          # same drive as BASE (relative source_doc paths)
            old = S.RAW_SPINE
            try:
                S.RAW_SPINE = d
                c = sqlite3.connect(":memory:"); c.executescript(S.SCHEMA); self.addCleanup(c.close)
                i1 = S.store_raw(c, "2000-01-01", "x.txt", b"first", "u", "test")
                i2 = S.store_raw(c, "2000-01-01", "x.txt", b"second", "u", "test")   # must not overwrite
                self.assertEqual(i1, i2)
                self.assertEqual(open(os.path.join(d, "2000-01-01", "x.txt"), "rb").read(), b"first")
                with open(os.path.join(d, "2000-01-01", "x.txt"), "wb") as f:        # simulate tampering
                    f.write(b"tampered")
                with self.assertRaises(RuntimeError):
                    S.store_raw(c, "2000-01-01", "x.txt", b"first", "u", "test")
            finally:
                S.RAW_SPINE = old

    def test_source_docs_hash_match(self):
        for path, h in con().execute("SELECT path, sha256 FROM source_doc"):
            self.assertEqual(S.sha256_file(os.path.join(BASE, path)), h, path)


# ---------------- Ken French ----------------
class TestFF(unittest.TestCase):
    def test_ff_parser(self):
        c = con()
        df = pd.read_sql_query("SELECT * FROM ff_factors_monthly ORDER BY month", c)
        print("\n  FF rows %d, %s..%s, null cells %d" % (len(df), df.month.iloc[0], df.month.iloc[-1],
                                                     int(df[["mkt_rf", "smb", "hml", "rmw", "cma", "rf"]].isna().sum().sum())))
        self.assertGreater(len(df), 700)
        self.assertEqual(df.month.iloc[0], "1963-07")
        vals = df[["mkt_rf", "smb", "hml", "rmw", "cma", "rf"]]
        self.assertFalse(((vals - (-0.9999)).abs() < 1e-9).any().any(), "-99.99 sentinel left in data")
        self.assertFalse(((vals - (-99.99)).abs() < 1e-9).any().any())
        self.assertTrue((vals["mkt_rf"].dropna().abs() < 0.5).all(), "values not in decimal")
        self.assertTrue(df["rf"].notna().all(), "RF missing")
        self.assertTrue((df["rf"] >= -0.01).all() and (df["rf"] < 0.02).all())
        # last monthly row in the raw file (independent scan) == last month in DB
        path = c.execute("SELECT path FROM source_doc WHERE kind='ken_french_5f_2x3_zip' ORDER BY id DESC LIMIT 1").fetchone()[0]
        z = zipfile.ZipFile(os.path.join(BASE, path))
        text = z.read([n for n in z.namelist() if n.lower().endswith(".csv")][0]).decode("latin-1")
        monthly = text.split("Annual")[0]
        last = re.findall(r"^\s*(\d{6})\s*,", monthly, flags=re.M)[-1]
        self.assertEqual(df.month.iloc[-1], last[:4] + "-" + last[4:])
        self.assertGreaterEqual(pd.Period(df.month.iloc[-1], "M"), pd.Timestamp.now().to_period("M") - 6, "FF data looks stale")


# ---------------- known-answer tests ----------------
class TestKAT(unittest.TestCase):
    def test_kat_aapl_2020_split(self):
        px, dv, sp = prices("AAPL")
        self.assertIn("2020-08-31", set(sp.date), "AAPL 4:1 split missing")
        self.assertAlmostEqual(float(sp.set_index("date").loc["2020-08-31", "value"]), 4.0)
        pre = px.loc["2020-08-28"]
        unadj = pre.close * 4
        print("\n  AAPL 2020-08-28 Yahoo Close %.4f (x4 = %.2f unadjusted), 2020-08-31 Close %.4f" % (pre.close, unadj, px.loc["2020-08-31"].close))
        self.assertTrue(120 <= pre.close <= 135, pre.close)
        self.assertTrue(480 <= unadj <= 520, unadj)
        win = px.loc["2020-08-24":"2020-09-08", "tr_ratio"]
        print("  TR daily ratio 2020-08-24..09-08: min %.4f max %.4f; whole history min %.4f max %.4f"
              % (win.min(), win.max(), px.tr_ratio.min(), px.tr_ratio.max()))
        self.assertTrue(((win > 0.8) & (win < 1.25)).all())
        self.assertTrue(((px.tr_ratio.dropna() > 0.4) & (px.tr_ratio.dropna() < 2.0)).all(), "4x/2x-like jump somewhere in AAPL TR")

    # ---- kat_dividend_plus_split (spec 1.3 e-h, 1.4 j-l) ----
    def test_kat_dividend_plus_split(self):
        """After known_feed_exclusions: zero date shifts, zero same-day collisions (strict, hard-fail inside helper),
        Close_{t-1} > Div_t, specials logged, NYSE continuity, and feed integrity
        Close_t/(Close_{t-1}-Div_t) == AdjClose_t/AdjClose_{t-1} within 1e-5 on every ex-date."""
        all_excluded = []
        for t in ("KO", "MSFT"):
            ev, shifts, specials, excluded = S.log_dividend_checks(con(), t)
            all_excluded += excluded
            gaps = [abs(e["yahoo"] - e["adj_ratio"]) for e in ev]
            crsp_gaps = [abs(e["crsp"] - e["adj_ratio"]) for e in ev]
            n_ok = sum(g < TOL for g in gaps)
            print("\n  %s: %d ex-dates; feed integrity %d/%d within 1e-5 (max %.3e, median %.3e); "
                  "CRSP-vs-AdjClose (expected to differ) max %.3e; excluded %s; shifts %s; specials %s"
                  % (t, len(ev), n_ok, len(ev), max(gaps), statistics.median(gaps), max(crsp_gaps), excluded, shifts, specials))
            self.assertEqual([(e["date"], g) for e, g in zip(ev, gaps) if g >= TOL], [], "%s feed-integrity failures" % t)
            self.assertEqual(shifts, [])
            self.assertTrue(all(e["prev_close"] > e["div"] for e in ev))
        self.assertEqual([x[:3] for x in all_excluded], [("KO", "2001-09-12", 0.18)])
        self.assertEqual(con().execute("SELECT COUNT(*) FROM dividend_date_shift").fetchone()[0], 0)
        print("  special_dividend_review rows: %d" % con().execute("SELECT COUNT(*) FROM special_dividend_review").fetchone()[0])

    def test_spec_exclusions_exact(self):
        ex = S.load_exclusions()
        self.assertEqual([(e["ticker"], str(e["raw_ex_date"]), e["raw_amount"]) for e in ex], [("KO", "2001-09-12", 0.18)])

    def _mem(self, divs, prices=(("2024-01-04", 100.0), ("2024-01-05", 100.0), ("2024-01-08", 99.0))):
        c = sqlite3.connect(":memory:"); c.executescript(S.SCHEMA); self.addCleanup(c.close)
        c.executemany("INSERT INTO price_daily(ticker,date,close,adj_close) VALUES('ZZ',?,?,1.0)", list(prices))
        c.executemany("INSERT INTO corp_action VALUES('ZZ',?,'dividend',?,NULL)", list(divs))
        return c

    def test_guard_hard_fails_when_dividend_exceeds_prev_close(self):
        c = self._mem([("2024-01-05", 120.0)])
        with self.assertRaises(S.DividendDataError):
            S.dividend_inputs(c, "ZZ", exclusions=[])

    def test_guard_weekend_shift_and_collision_hard_fail(self):
        c = self._mem([("2024-01-06", 0.5)])                                  # Saturday -> shift -> hard-fail
        with self.assertRaises(S.DividendDataError):
            S.dividend_inputs(c, "ZZ", exclusions=[])
        ev, shifts, _, _ = S.dividend_inputs(c, "ZZ", exclusions=[], strict=False)   # mapping itself is correct
        self.assertEqual(shifts, [("ZZ", "2024-01-06", "2024-01-08", 0.5)])
        self.assertEqual(ev[0]["prev_date"], "2024-01-05")
        c2 = self._mem([("2024-01-06", 0.5), ("2024-01-08", 0.25)])          # collision on 01-08 -> hard-fail
        with self.assertRaises(S.DividendDataError):
            S.dividend_inputs(c2, "ZZ", exclusions=[])
        c3 = self._mem([("2024-01-08", 0.25)])
        c3.execute("DELETE FROM price_daily WHERE date='2024-01-05'")        # gap at t-1 must fail
        with self.assertRaises(S.DividendDataError):
            S.dividend_inputs(c3, "ZZ", exclusions=[])

    def test_exclusion_applied(self):
        c = self._mem([("2024-01-06", 0.5), ("2024-01-08", 0.25)])
        ex = [{"ticker": "ZZ", "raw_ex_date": "2024-01-06", "raw_amount": 0.5, "reason": "synthetic phantom"}]
        ev, shifts, _, excluded = S.dividend_inputs(c, "ZZ", exclusions=ex)
        self.assertEqual(excluded, [("ZZ", "2024-01-06", 0.5, "synthetic phantom")])
        self.assertEqual(shifts, [])
        self.assertEqual([(e["date"], e["div"]) for e in ev], [("2024-01-08", 0.25)])

    def test_stale_exclusion_fails(self):
        c = self._mem([("2024-01-08", 0.25)])
        ex = [{"ticker": "ZZ", "raw_ex_date": "2024-01-06", "raw_amount": 0.5, "reason": "no such record"}]
        with self.assertRaisesRegex(S.DividendDataError, "stale exclusion"):
            S.dividend_inputs(c, "ZZ", exclusions=ex)

    def test_near_miss_amount_not_excluded(self):
        c = self._mem([("2024-01-06", 0.500001), ("2024-01-08", 0.25)])
        ex = [{"ticker": "ZZ", "raw_ex_date": "2024-01-06", "raw_amount": 0.5, "reason": "amount differs by 1e-6"}]
        with self.assertRaisesRegex(S.DividendDataError, "stale exclusion"):   # no exact match -> nothing excluded
            S.dividend_inputs(c, "ZZ", exclusions=ex)
        c2 = self._mem([("2024-01-06", 0.500001)])
        with self.assertRaisesRegex(S.DividendDataError, "non-trading"):       # and the record itself still fails loudly
            S.dividend_inputs(c2, "ZZ", exclusions=[])

    def test_crsp_constants_from_raw_csv(self):
        """Literals typed from the raw\\spine\\2026-11-30 CSVs (Close_{t-1}, Close_t, Div_t); expected ratios computed by hand."""
        cases = {  # (ticker, date): expected CRSP ratio
            ("MSFT", "2004-11-15"): 1.01668335307,   # (27.38999939 + 3.08) / 29.96999931   special dividend
            ("KO", "2012-08-13"): 0.997588495523,    # 39.29999924 / 39.39500046            2:1 split crossing, no div
            ("KO", "2019-03-14"): 0.997403711449,    # (45.70000076 + 0.40) / 46.22000122   ordinary dividend
        }
        self.assertAlmostEqual(S.crsp_ratio(29.96999931, 27.38999939, 3.08), 1.01668335307, delta=1e-9)
        for (t, d), exp in cases.items():
            ratio, px = S.crsp_tr_series(con(), t, "2000-01-01", "2025-12-31")
            ri = px.index.get_loc(d)
            got = float(ratio.iloc[ri] / ratio.iloc[ri - 1])
            print("\n  %s %s CRSP ratio %.12f expected %.12f diff %.2e" % (t, d, got, exp, abs(got - exp)))
            self.assertAlmostEqual(got, exp, delta=1e-9)

    def test_ko_2013_2025_drift(self):
        tr, px = S.crsp_tr_series(con(), "KO", "2013-01-01", "2025-12-31")
        years = (pd.Timestamp(px.index[-1]) - pd.Timestamp(px.index[0])).days / 365.25
        crsp = tr.iloc[-1] / tr.iloc[0]
        yahoo = px["adj_close"].iloc[-1] / px["adj_close"].iloc[0]
        drift = crsp ** (1 / years) - yahoo ** (1 / years)
        print("\n  KO %s..%s (%.2f y): CRSP TR x%.4f (%.3f%%/yr), Yahoo AdjClose x%.4f (%.3f%%/yr), drift %+.4f%%/yr"
              % (px.index[0], px.index[-1], years, crsp, (crsp ** (1 / years) - 1) * 100, yahoo, (yahoo ** (1 / years) - 1) * 100, drift * 100))
        self.assertLess(abs(drift), 0.01)

    def test_dividends_are_split_adjusted(self):
        """KO 2012-08-13 2:1 split: the last pre-split dividend (ex 2012-06-13, $0.51 paid per old share) must appear
        halved (0.255) in Yahoo's split-adjusted dividend series, and Close/TR must not jump on the split date.
        MSFT 2003-02-18 2:1 split: MSFT's first-ever dividend (ex 2003-02-19, $0.08) came one day AFTER the split, so
        there is no pre-split MSFT dividend to adjust; we check it is unchanged (0.08) and that TR has no split jump."""
        cases = [("KO", "2012-08-13", 2.0, "2012-06-13", 0.255, "raw $0.51 / 2"),
                 ("MSFT", "2003-02-18", 2.0, "2003-02-19", 0.08, "first dividend, post-split, no adjustment")]
        for t, sd, ratio, dd, expected, why in cases:
            px, dv, sp = prices(t)
            s = sp.set_index("date")["value"]
            self.assertIn(sd, s.index, "%s split %s missing" % (t, sd))
            self.assertAlmostEqual(float(s[sd]), ratio)
            d = dv.set_index("date")["value"]
            self.assertIn(dd, d.index, "%s dividend %s not found" % (t, dd))
            print("\n  %s split %s %g:1; dividend %s = %.4f (expected %.4f: %s)" % (t, sd, ratio, dd, d[dd], expected, why))
            self.assertAlmostEqual(float(d[dd]), expected, delta=1e-4)
            r, cr = px.loc[sd, "tr_ratio"], px.loc[sd, "close"] / px.loc[sd, "prev_close"]
            print("  %s close ratio on split date %.4f, TR ratio %.4f" % (t, cr, r))
            self.assertTrue(0.8 < r < 1.25 and 0.8 < cr < 1.25, "split jump in %s" % t)
        # all KO dividends before the 2012 split must be split-adjusted: yield vs prior close stays sane (< 5%)
        px, dv, sp = prices("KO")
        ex = px[px["div"] > 0].dropna(subset=["prev_close"])
        y = ex["div"] / ex["prev_close"]
        print("  KO ex-date dividend/prev_close: max %.4f (%s)" % (y.max(), y.idxmax()))
        self.assertLess(y.max(), 0.05)


def setUpModule():
    S.require_frozen_spec()          # startup tamper guard


if __name__ == "__main__":
    S.require_frozen_spec()
    unittest.main(verbosity=2)
