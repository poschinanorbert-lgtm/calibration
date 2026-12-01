"""t127u: synthetic tests for the v2.1 primary family test (Holm on own-window Wolf p-values). No real data."""
import unittest
import numpy as np, pandas as pd
from m01 import placebo_v21 as Q, placebo_v2 as P


class TestHolm(unittest.TestCase):
    def test_holm_hand_example(self):
        p = {"a": 0.001, "b": 0.012, "c": 0.04, "d": 0.5}
        # Holm: 0.001 <= 0.05/4; 0.012 <= 0.05/3; 0.04 > 0.05/2 -> stop
        self.assertEqual(Q.holm_select(p, 0.05), ["a", "b"])
        self.assertEqual(Q.holm_select({}, 0.05), [])

    def test_wolf_holm_planted_leg_difference(self):
        rng = np.random.default_rng(7)
        idx = pd.period_range("1995-01", "2020-12", freq="M")
        rows = []
        for s in range(8):
            mu = 0.03 if s == 0 else 0.0          # only s0 has a long leg with a much higher Sharpe
            for m in idx:
                hi, lo = rng.normal(mu, 0.04), rng.normal(0.0, 0.04)
                rows += [("s%d" % s, "05", m, hi), ("s%d" % s, "01", m, lo), ("s%d" % s, "LS", m, hi - lo)]
        df = pd.DataFrame(rows, columns=["signalname", "port", "m", "ret"])
        wl = P.wolf_legs(df, {"s%d" % s: 1994 for s in range(8)}, "B", M=999)
        sel = Q.holm_select({s: r["p_one_sided"] for s, r in wl.items()})
        self.assertIn("s0", sel)
        self.assertLessEqual(len(sel), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
