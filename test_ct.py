"""Spec v1.7 tests: calendar-time portfolio, mid-hold exit inside it, HAC t, empirical p, verdicts."""
import unittest
import numpy as np
import spine_db as S
import ct_rules as C


class TestCalendarTime(unittest.TestCase):
    def test_cohort_month_returns_costs(self):
        r = C.cohort_month_returns([1.0, 1.1, 1.21, 1.21])
        np.testing.assert_allclose(r, [0.1 - 0.001, 0.1, 0.0 - 0.001])

    def test_ew_buy_and_hold(self):
        np.testing.assert_allclose(C.ew_path([[1, 2, 2], [1, 1, 0.5]]), [1, 1.5, 1.25])

    def test_calendar_time_average_of_active_cohorts(self):
        s, n = C.calendar_time([(0, np.array([0.1, 0.2])), (1, np.array([0.0, -0.1]))], 4)
        np.testing.assert_allclose(s[:3], [0.1, 0.1, -0.1]); self.assertTrue(np.isnan(s[3]))
        self.assertEqual(list(n), [1, 2, 1, 0])

    def test_stock_path_mid_hold_exit(self):
        d = ["2020-01-02", "2020-01-31", "2020-02-10"]
        o = np.array([10.0, 10, 10]); c = np.array([10.0, 11, 12])
        cum = np.cumprod([1.0, 11 / 10, 12 / 11])
        rfi = {"2020-01-31": 1.0, "2020-02-10": 1.001, "2020-02-28": 1.002, "2020-03-31": 1.004}
        p, ex = C.stock_path(d, o, c, cum, "2020-01-02", ["2020-01-31", "2020-02-28", "2020-03-31"], rfi)
        np.testing.assert_allclose(p, [1, 1.1, 1.2 * 1.002 / 1.001, 1.2 * 1.004 / 1.001])
        self.assertEqual(ex, "2020-02-10")
        self.assertEqual(C.stock_path(d, o, c, cum, "2020-01-03", ["2020-01-31"], rfi), (None, None))

    def test_hac_t_matches_manual_nw(self):
        import slice1b_rules as R
        x = np.random.default_rng(1).normal(0.002, 0.02, 84)
        self.assertAlmostEqual(C.hac_t(x, None, 3)[0], R.nw_t(x, 3), places=8)
        self.assertAlmostEqual(C.hac_t(x, None, 0)[0], R.nw_t(x, 0), places=8)

    def test_alpha_t_recovers_intercept(self):
        rng = np.random.default_rng(2)
        X = rng.normal(0, 0.04, (120, 4)); y = 0.01 + X @ np.array([1.0, 0.5, 0.2, 0.1]) + rng.normal(0, 0.001, 120)
        t, a = C.hac_t(y, X, 3)
        self.assertAlmostEqual(a, 0.01, places=3); self.assertGreater(t, 10)

    def test_p_empirical(self):
        self.assertAlmostEqual(C.p_empirical(2.5, [1, 2, 3, 4]), 3 / 5)
        self.assertAlmostEqual(C.p_empirical(-9, [1, 2]), 1 / 3)


class TestVerdict(unittest.TestCase):
    def test_verdicts(self):
        base = dict(excess_ci_low=0.01, excess_ci_high=0.08, fdr_q=0.05, alpha_p=0.01, abs_t=3.0, abs_alpha_t=3.0,
                    null_p95_t=2.0, null_p95_alpha_t=2.0, mde_annual=0.03)
        self.assertEqual(C.verdict(**base), "pass")
        self.assertEqual(C.verdict(**dict(base, abs_alpha_t=1.5)), "factor_explained")
        self.assertEqual(C.verdict(**dict(base, alpha_p=0.2)), "factor_explained")
        self.assertEqual(C.verdict(**dict(base, abs_t=1.9)), "underpowered")          # empirical gate blocks pass
        self.assertEqual(C.verdict(**dict(base, excess_ci_low=-0.05, excess_ci_high=0.02)), "fail")
        self.assertEqual(C.verdict(**dict(base, excess_ci_low=-0.05, excess_ci_high=0.04, mde_annual=0.03)), "underpowered")

    def test_mde(self):
        self.assertAlmostEqual(C.mde(0.10, 4.0), 0.14)

    def test_no_price_attrition(self):
        self.assertEqual(C.no_price_attrition(["pass", "no_price_delisted", "unmapped", "below_mcap"]), (0.5, 2, 4))
        self.assertEqual(C.no_price_attrition([]), (None, 0, 0))

    def test_label(self):
        self.assertIn("survivor-only price universe", C.SURVIVOR_LABEL)


if __name__ == "__main__":
    S.require_frozen_spec()
    unittest.main(verbosity=2)
