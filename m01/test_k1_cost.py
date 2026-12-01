"""t123u step 2: synthetic tests for m01/k1_cost.py (hand-computed). No real data."""
import unittest
import numpy as np, pandas as pd
from m01 import k1_cost as K


def sig(rows):
    return pd.DataFrame(rows, columns=["permno", "yyyymm", "signal"])


def spr(rows):
    return pd.DataFrame(rows, columns=["permno", "yyyymm", "BidAskSpread"])


class TestK1(unittest.TestCase):
    def test_membership_quintile(self):
        s = sig([(i, 202001, float(i)) for i in range(1, 11)])
        m = K.membership(s, 0.2)
        self.assertEqual(sorted(m[m.leg == 1].permno), [9, 10])
        self.assertEqual(sorted(m[m.leg == -1].permno), [1, 2])

    def test_constant_membership_zero_cost_after_entry(self):
        s = sig([(p, m, float(p)) for m in (202001, 202002, 202003) for p in (1, 2, 3, 4)])
        sp = spr([(p, m, 0.02) for m in (202001, 202002, 202003) for p in (1, 2, 3, 4)])
        k = K.k1_series(s, sp, 0.25)
        self.assertAlmostEqual(k[202001], 2 * 1.0 * 0.01)   # enter long (w=1) and short (|w|=1), hs = 0.01
        self.assertAlmostEqual(k[202002], 0.0)
        self.assertAlmostEqual(k[202003], 0.0)

    def test_full_swap(self):
        s = sig([(1, 202001, 1.0), (2, 202001, 2.0), (1, 202002, 2.0), (2, 202002, 1.0)])
        sp = spr([(1, 202001, 0.02), (2, 202001, 0.04), (1, 202002, 0.02), (2, 202002, 0.04)])
        k = K.k1_series(s, sp, 0.5)
        # month 2: stock 1 goes -1 -> +1 (|dw| = 2, hs 0.01), stock 2 goes +1 -> -1 (|dw| = 2, hs 0.02)
        self.assertAlmostEqual(k[202002], 2 * 0.01 + 2 * 0.02)
        self.assertAlmostEqual(k[202001], 1 * 0.01 + 1 * 0.02)

    def test_partial_replacement_equal_weights(self):
        s1 = [(p, 202001, float(p)) for p in range(1, 9)]          # long 7,8 ; short 1,2 (q = 0.25)
        s2 = [(p, 202002, float(p)) for p in range(1, 9) if p != 8] + [(9, 202002, 100.0)]  # 8 exits, 9 enters long
        sp = spr([(p, m, 0.01) for m in (202001, 202002) for p in range(1, 10)])
        k = K.k1_series(sig(s1 + s2), sp, 0.25)
        # long leg: 7 stays (0.5 -> 0.5), 8 exits 0.5, 9 enters 0.5 -> traded 1.0; short: 1,2 unchanged
        self.assertAlmostEqual(k[202002], 1.0 * 0.005)

    def test_missing_spread_imputed_by_month_median(self):
        s = sig([(1, 202001, 1.0), (2, 202001, 2.0), (3, 202001, 3.0)])
        sp = spr([(1, 202001, np.nan), (2, 202001, 0.02), (3, 202001, 0.06)])
        h = K.half_spreads(sp).set_index("permno")["hs"]
        self.assertAlmostEqual(h[1], 0.5 * 0.04)

    def test_net_1x_2x_and_short_cost(self):
        g = pd.Series([0.010, 0.020], index=[202001, 202002])
        k = pd.Series([0.002, 0.001], index=[202001, 202002])
        n1 = K.net_returns(g, k, 1.0, 10)
        n2 = K.net_returns(g, k, 2.0, 20)
        self.assertTrue(np.allclose(n1.values, [0.010 - 0.002 - 0.001, 0.020 - 0.001 - 0.001]))
        self.assertTrue(np.allclose(n2.values, [0.010 - 0.004 - 0.002, 0.020 - 0.002 - 0.002]))
        self.assertTrue(np.isnan(K.net_returns(g, k.iloc[:1]).iloc[1]))

    def test_long_only_leg_and_exit_charged(self):
        s1 = [(p, 202001, float(p)) for p in range(1, 9)]
        s2 = [(p, 202002, float(p)) for p in range(1, 9) if p != 8] + [(9, 202002, 100.0)]
        sp = spr([(p, m, 0.01) for m in (202001, 202002) for p in range(1, 10)])
        k = K.k1_series(sig(s1 + s2), sp, 0.25, legs=(1,))
        self.assertAlmostEqual(k[202001], 1.0 * 0.005)      # long leg entry only
        self.assertAlmostEqual(k[202002], 1.0 * 0.005)      # 8 exits 0.5 + 9 enters 0.5

    def test_month_without_spreads_is_nan(self):
        s = sig([(1, 202001, 1.0), (2, 202001, 2.0), (1, 202002, 1.0), (2, 202002, 2.0)])
        sp = spr([(1, 202001, 0.02), (2, 202001, 0.02)])
        k = K.k1_series(s, sp, 0.5)
        self.assertAlmostEqual(k[202001], 0.02)
        self.assertTrue(np.isnan(k[202002]))

    def test_infinite_signals_sort_to_extremes(self):
        s = sig([(i, 202001, float(i)) for i in range(1, 9)] + [(9, 202001, np.inf), (10, 202001, -np.inf)])
        m = K.membership(s, 0.2)
        self.assertIn(9, set(m[m.leg == 1].permno))
        self.assertIn(10, set(m[m.leg == -1].permno))
        self.assertTrue(len(m[m.leg == 1]) >= 2 and len(m[m.leg == -1]) >= 2)

    def test_bad_q(self):
        with self.assertRaises(ValueError):
            K.membership(sig([(1, 202001, 1.0)]), 0.6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
