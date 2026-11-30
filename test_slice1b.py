"""Slice 1B tests: gates, cohort machinery, mid-hold exit, stress, thin cohort, book equity, ASC 842 arm, fragile dual-run,
placebo-before-real guard, symbol acceptance rule, point-in-time universe, Newey-West. Synthetic data only."""
import sqlite3, unittest
import numpy as np
import pandas as pd
import spine_db as S
import slice1b_rules as R
import symbol_rule as SR
import univ_common as U


class TestGates(unittest.TestCase):
    def test_mkt_cap_split_after_filing(self):
        # shares 100 at filing, 2:1 split after filing; Yahoo close (split-adjusted) 50 -> unadjusted 100 * 100 shares
        self.assertEqual(R.mkt_cap(50.0, 100.0, 2.0), 10000.0)
        self.assertIsNone(R.mkt_cap(None, 100.0, 1.0))
        self.assertIsNone(R.mkt_cap(10.0, None, 1.0))
        self.assertIsNone(R.mkt_cap(10.0, 0.0, 1.0))

    def test_median_dollar_volume_window(self):
        dates = ["2020-01-%02d" % d for d in range(1, 31)]
        close = np.ones(30) * 10; vol = np.arange(30) * 1000.0
        win = dates[8:29]                          # 21 sessions, the bar on dates[29] (= t) must not be used
        m, n = R.median_dollar_volume(dates, close, vol, win)
        self.assertEqual(n, 21)
        self.assertEqual(m, float(np.median(np.arange(8, 29) * 1000.0 * 10)))
        m2, n2 = R.median_dollar_volume(dates[:10], close[:10], vol[:10], win)
        self.assertIsNone(m2); self.assertEqual(n2, 2)

    def test_gate_reasons(self):
        self.assertEqual(R.gate(3e8, 1e6), (True, True, "pass"))
        self.assertEqual(R.gate(2.99e8, 5e6)[2], "below_mcap")
        self.assertEqual(R.gate(5e8, 9.9e5)[2], "below_liq")
        self.assertEqual(R.gate(5e8, None)[2], "insufficient_bars")
        self.assertEqual(R.gate(None, 5e6)[2], "no_mcap")


class TestMachinery(unittest.TestCase):
    def test_cohort_tr_dividend_and_open_entry(self):
        d = ["2020-01-02", "2020-01-03", "2020-01-06"]
        o = np.array([9.0, 10, 10]); c = np.array([10.0, 11, 11]); dv = np.array([5.0, 0, 1.0])
        r = R.cohort_tr(d, o, c, dv, "2020-01-02", "2020-01-06", {})
        # day t dividend not earned by an open buyer; then (11+0)/10, (11+1)/11
        self.assertAlmostEqual(r["gross"], 10 / 9 * 11 / 10 * 12 / 11, places=12)
        self.assertFalse(r["mid_exit"])
        self.assertIsNone(R.cohort_tr(d, o, c, dv, "2020-01-01", "2020-01-06", {}))

    def test_mid_hold_exit_rf(self):
        d = ["2020-01-02", "2020-01-03"]
        o = np.array([10.0, 10]); c = np.array([10.0, 12])
        rf = {"2020-01-03": 0.01, "2020-01-06": 0.01, "2020-01-07": 0.02}
        r = R.cohort_tr(d, o, c, np.zeros(2), "2020-01-02", "2020-01-07", rf)
        self.assertTrue(r["mid_exit"]); self.assertEqual(r["exit_date"], "2020-01-03")
        self.assertAlmostEqual(r["gross"], 1.2 * 1.01 * 1.02, places=12)   # RF only after the exit date
        self.assertAlmostEqual(R.stressed_gross(r, -0.30), 1.2 * 0.7 * 1.01 * 1.02, places=12)
        self.assertAlmostEqual(R.stressed_gross(r, -1.0), 0.0, places=12)
        self.assertEqual(R.STRESS_SCENARIOS, (0.0, -0.30, -0.55, -1.00))

    def test_stress_ignores_full_holds(self):
        r = dict(gross=1.1, tr_exit=1.1, rf_after=1.0, mid_exit=False)
        self.assertEqual(R.stressed_gross(r, -0.55), 1.1)

    def test_thin_cohort(self):
        self.assertTrue(R.thin_cohort(9)); self.assertFalse(R.thin_cohort(10))

    def test_leg_costs(self):
        lo, ls = R.leg_excess(1.10, 1.05, 1.08)
        self.assertAlmostEqual(lo, 1.10 - 0.002 - 1.08)
        self.assertAlmostEqual(ls, (1.10 - 0.002) - (1.05 + 0.002) - 0.005)

    def test_leg_medians(self):
        self.assertEqual(R.leg_medians([1.0, 3.0, None, 2.0], [5.0, float("nan"), 7.0]), (2.0, 6.0))
        self.assertEqual(R.leg_medians([], []), (None, None))

    def test_nw_matches_statsmodels(self):
        import statsmodels.api as sm
        x = np.random.default_rng(3).normal(0.01, 0.05, 84)
        f = sm.OLS(x, np.ones_like(x)).fit(cov_type="HAC", cov_kwds={"maxlags": 12, "use_correction": False})
        self.assertAlmostEqual(R.nw_t(x, 12), float(f.tvalues[0]), places=8)


class TestEquityLeaseFragile(unittest.TestCase):
    def test_book_equity(self):
        self.assertTrue(R.book_equity_ok(1.0))
        for v in (0.0, -5.0, None, float("nan")):
            self.assertFalse(R.book_equity_ok(v))

    def test_asc842_adjusted(self):
        self.assertEqual(R.asc842_adjusted_assets(100.0, 20.0), 80.0)
        self.assertEqual(R.asc842_adjusted_assets(100.0, None), 100.0)
        self.assertIsNone(R.asc842_adjusted_assets(None, 5.0))

    def test_fragile(self):
        arms = [(a, b) for a in ("with_imputed_zero", "without_imputed_zero") for b in ("raw", "asc842_adjusted")]
        self.assertEqual(R.fragile({k: "promising" for k in arms}), "robust")
        v = {k: "promising" for k in arms}; v[arms[3]] = "unproven"
        self.assertEqual(R.fragile(v), "fragile")
        self.assertRaises(ValueError, R.fragile, {arms[0]: "x"})


class TestPlaceboGuard(unittest.TestCase):
    def test_order(self):
        con = sqlite3.connect(":memory:")
        self.assertRaises(R.PlaceboNotPassed, R.require_placebo_passed, con, "abc")
        con.execute("CREATE TABLE placebo_log(run_utc TEXT, spec_sha256 TEXT, partition TEXT, n_rules INTEGER, halt INTEGER, summary TEXT)")
        con.execute("INSERT INTO placebo_log VALUES('2026-01-01T00:00:00Z','abc','train',200,1,'{}')")
        self.assertRaises(R.PlaceboNotPassed, R.require_placebo_passed, con, "abc")
        con.execute("INSERT INTO placebo_log VALUES('2026-01-02T00:00:00Z','abc','train',200,0,'{}')")
        self.assertTrue(R.require_placebo_passed(con, "abc"))
        self.assertRaises(R.PlaceboNotPassed, R.require_placebo_passed, con, "other_spec")


class TestSymbolRule(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(SR.classify(True, False, False, 0, 0), "accepted_company_tickers")
        self.assertEqual(SR.classify(False, False, False, 0, 0), "no_price_delisted")
        self.assertEqual(SR.classify(False, True, False, 0, 0), "rejected_identity")
        self.assertEqual(SR.classify(False, True, True, 2, 1), "rejected_identity")
        self.assertEqual(SR.classify(False, True, True, 2, 0), "accepted_identity")
        self.assertEqual(SR.classify(False, True, True, 0, 0), "accepted_identity_firstbar_only")


class TestUniverse(unittest.TestCase):
    def test_point_in_time_universe(self):
        con = sqlite3.connect(":memory:")
        con.executescript("CREATE TABLE sec_10k(cik INTEGER, accn TEXT, form TEXT, filing_date TEXT, report_date TEXT);"
                          "CREATE TABLE sec_foreign_form(cik INTEGER, accn TEXT, form TEXT, filing_date TEXT);"
                          "CREATE TABLE sec_filer(cik INTEGER, name TEXT, sic INTEGER, state_inc TEXT, sub_tickers TEXT);")
        con.executemany("INSERT INTO sec_10k VALUES(?,?,?,?,?)", [
            (1, "a1", "10-K", "2019-03-01", "2018-12-31"), (1, "a2", "10-K", "2020-03-01", "2019-12-31"),
            (2, "b1", "10-K", "2018-09-01", "2018-06-30"),                       # older than 15 months at 2020-03-02
            (3, "c1", "10-K", "2020-03-02", "2019-12-31"),                       # filed ON t -> not usable
            (4, "d1", "10-K", "2019-06-01", "2019-03-31"), (5, "e1", "10-K", "2019-06-01", "2019-03-31"),
            (6, "f1", "10-K", "2019-06-01", "2019-03-31")])
        con.execute("INSERT INTO sec_foreign_form VALUES(6,'f2','20-F','2019-08-01')")
        con.executemany("INSERT INTO sec_filer VALUES(?,?,?,?,?)", [(1, "", 3571, "", ""), (2, "", 2834, "", ""), (3, "", 2834, "", ""),
                        (4, "", 6022, "", ""), (5, "", 4911, "", ""), (6, "", 2834, "", "")])
        u = U.Universe(con).at("2020-03-02")
        self.assertEqual(list(u.cik), [1])
        self.assertEqual(list(u.accn), ["a2"])

    def test_formation_dates(self):
        f = U.formation_dates(["2019-12-31", "2020-01-02", "2020-01-03", "2020-02-03"], "2020-01", "2020-02")
        self.assertEqual(f, ["2020-01-02", "2020-02-03"])


if __name__ == "__main__":
    S.require_frozen_spec()
    unittest.main(verbosity=2)
