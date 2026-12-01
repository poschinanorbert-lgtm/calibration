"""t123u step 2: synthetic tests for the placebo-gate machinery (windows, zero-filled panel, StepM/SPA glue, Wolf legs)."""
import unittest
import numpy as np, pandas as pd
from m01 import placebo_v2 as P


class TestPlaceboMachinery(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(P.window(1990, "B"), (pd.Period("1991-01", "M"), pd.Period("2020-12", "M")))
        self.assertEqual(P.window(1990, "A"), (pd.Period("2013-01", "M"), pd.Period("2020-12", "M")))
        self.assertEqual(P.window(2014, "A"), (pd.Period("2015-01", "M"), pd.Period("2020-12", "M")))

    def _ls(self, k=12, mu=None, seed=1):
        rng = np.random.default_rng(seed)
        idx = pd.period_range("1980-01", "2020-12", freq="M")
        x = rng.standard_normal((len(idx), k)) * 0.03
        if mu is not None:
            x += mu
        return pd.DataFrame(x, index=idx, columns=["s%d" % i for i in range(k)])

    def test_panel_zero_fill_and_untestable(self):
        ls = self._ls(3)
        years = {"s0": 1990, "s1": 2000, "s2": 2019}      # s2: 2020-01..2020-12 = 12 months -> untestable
        panel, info = P.build_panel(ls, years, "B")
        self.assertEqual(list(panel.columns), ["s0", "s1"])
        self.assertFalse(info["s2"]["testable"])
        self.assertEqual(panel.index[0], pd.Period("1991-01", "M"))
        self.assertTrue((panel.loc[:"2000-12", "s1"] == 0).all())
        self.assertEqual(info["s0"]["usable_months"], 360)

    def test_stepm_finds_planted_signal_not_nulls(self):
        mu = np.zeros(12); mu[0] = 0.02                    # strong planted mean, others exact null
        ls = self._ls(12, mu)
        years = {c: 1985 for c in ls.columns}
        panel, _ = P.build_panel(ls, years, "B")
        ft = P.family_tests(panel, reps=500)
        self.assertIn("s0", ft["selected"])
        self.assertLessEqual(ft["n_selected"], 2)
        self.assertEqual(ft["block_size"], int(np.sqrt(len(panel))))

    def test_wolf_legs_runs(self):
        rng = np.random.default_rng(3)
        idx = pd.period_range("2000-01", "2020-12", freq="M")
        rows = []
        for m in idx:
            r5, r1 = rng.normal(0.01, 0.04), rng.normal(0.0, 0.04)
            rows += [("x", "05", m, r5), ("x", "01", m, r1), ("x", "LS", m, r5 - r1)]
        df = pd.DataFrame(rows, columns=["signalname", "port", "m", "ret"])
        out = P.wolf_legs(df, {"x": 1999}, "B", M=499)
        self.assertEqual(out["x"]["long_port"], "05")
        self.assertLess(out["x"]["max_abs_LS_minus_hi_lo"], 1e-12)
        self.assertTrue(0 < out["x"]["p_two_sided"] <= 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
