"""t128u: synthetic tests for the v2.2 primary test (NW HAC one-sided mean test + Holm) and the net-series builder."""
import math, unittest
import numpy as np, pandas as pd
import statsmodels.api as sm
from m01 import placebo_v22 as V


class TestV22(unittest.TestCase):
    def test_nw_lag_rule(self):
        self.assertEqual(V.nw_lag(100), 4)
        self.assertEqual(V.nw_lag(564), int(math.floor(4 * 5.64 ** (2 / 9))))

    def test_nw_test_matches_statsmodels_and_direction(self):
        rng = np.random.default_rng(11)
        x = rng.normal(0.01, 0.03, 300)
        r = V.nw_test(x)
        ref = sm.OLS(x, np.ones(300)).fit(cov_type="HAC", cov_kwds={"maxlags": V.nw_lag(300)})
        self.assertAlmostEqual(r["t"], float(ref.tvalues[0]), places=12)
        self.assertLess(r["p"], 0.01)
        self.assertGreater(V.nw_test(-x)["p"], 0.99)

    def test_boot_p_direction(self):
        rng = np.random.default_rng(5)
        self.assertLess(V.boot_p(rng.normal(0.02, 0.03, 240), reps=999), 0.01)
        # arch SPA statistic is max(0, t): a clearly negative mean gives p = P(T* >= 0), well above any Holm threshold
        self.assertGreater(V.boot_p(rng.normal(-0.02, 0.03, 240), reps=999), 0.1)

    def test_ls_decimal_units(self):
        df = pd.DataFrame({"signalname": ["a", "a", "a"], "port": ["LS", "01", "LS"],
                           "m": [pd.Period("2020-01", "M"), pd.Period("2020-01", "M"), pd.Period("2020-02", "M")],
                           "ret": [1.5, 9.0, -0.5]})
        out = V.ls_decimal(df)
        self.assertTrue(np.allclose(out["a"].values, [0.015, -0.005]))

    def test_build_series_costs_and_imputation(self):
        idx = pd.period_range("2010-01", "2020-12", freq="M")
        ls = pd.DataFrame({"a": 0.01, "b": 0.01}, index=idx)
        k1 = {"a": pd.Series(0.002, index=idx).where(idx != pd.Period("2015-06", "M")), "b": None}
        doc = {"a": dict(year=2009, q=0.2), "b": dict(year=2009, q=0.2)}
        s, info = V.build_series(ls, k1, doc, "B")
        self.assertTrue(np.allclose(s["a"]["gross"].values, 0.01))
        self.assertTrue(np.allclose(s["a"]["net1x"].values, 0.01 - 0.002 - 0.001))
        self.assertTrue(np.allclose(s["a"]["net2x"].values, 0.01 - 0.004 - 0.002))
        self.assertEqual(info["a"]["k1_imputed_months"], 1)
        self.assertEqual(info["b"]["k1_source"], "family_median")
        self.assertTrue(np.allclose(s["b"]["net1x"].values, 0.01 - 0.002 - 0.001))


if __name__ == "__main__":
    unittest.main(verbosity=2)
