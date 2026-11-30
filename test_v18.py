"""Spec v1.8 tests: one-sided gate, empirical right-tail p, v1.8 verdict, factor alignment, F-score signals + 10-K KAT."""
import os, json, zipfile, unittest
import numpy as np
import spine_db as S
import ct_rules as C
import fscore as F


class TestOneSided(unittest.TestCase):
    def test_right_tail_and_gate(self):
        t = [-3, -2.5, -2.0, 0.1, 2.0, 1.95]
        self.assertAlmostEqual(C.right_tail_share(t), 1 / 6)
        self.assertTrue(C.gate_v18({"a": 0.05, "b": 0.11}))
        self.assertFalse(C.gate_v18({"a": 0.10, "b": 0.0}))

    def test_p_empirical_right(self):
        self.assertAlmostEqual(C.p_empirical_right(2.0, [-5, 1, 2, 3]), 3 / 5)
        self.assertAlmostEqual(C.p_empirical_right(-1.0, [-5, 1]), 2 / 3)

    def test_verdict_v18(self):
        b = dict(excess_ci_low=0.01, excess_ci_high=0.1, fdr_q=0.05, t=3.0, alpha_t=2.5, null_p95_t=1.5, null_p95_alpha_t=2.0, mde_annual=0.03)
        self.assertEqual(C.verdict_v18(**b), "pass")
        self.assertEqual(C.verdict_v18(**dict(b, alpha_t=1.9)), "factor_explained")
        self.assertEqual(C.verdict_v18(**dict(b, alpha_t=2.1, null_p95_alpha_t=2.2)), "factor_explained")
        self.assertEqual(C.verdict_v18(**dict(b, t=-3.0, excess_ci_low=-0.1, excess_ci_high=-0.01)), "fail")   # negative never passes
        self.assertEqual(C.verdict_v18(**dict(b, t=2.0, null_p95_t=2.1)), "underpowered")
        self.assertEqual(C.verdict_v18(**dict(b, excess_ci_low=-0.01, excess_ci_high=0.02, mde_annual=0.01)), "fail")

    def test_align_factors(self):
        ff = {"2020-01": dict(mkt_rf=0.01, smb=0.02, hml=0.03, rmw=0.04), "2020-02": dict(mkt_rf=-0.01, smb=0, hml=0, rmw=0)}
        np.testing.assert_allclose(C.align_factors(["2020-02", "2020-01"], ff), [[-0.01, 0, 0, 0], [0.01, 0.02, 0.03, 0.04]])
        self.assertRaises(KeyError, C.align_factors, ["2020-03"], ff)
        self.assertRaises(ValueError, C.align_factors, ["202001"], ff)
        self.assertEqual(C.FF_COLS, ("mkt_rf", "smb", "hml", "rmw"))

    def test_labels(self):
        self.assertEqual(C.EXPLORATORY_LABEL, "exploratory_only")
        self.assertIn("2017-01..2019-12", C.SENSITIVITY_LABEL)


def _inp(**k):
    base = dict(end="2020-12-31", prior_end="2019-12-31", ni=10.0, cfo=15.0, rev=100.0, gp=40.0, assets=110.0, assets_beg=100.0,
                ac=50.0, lc=25.0, ltd=20.0, debt_basis="total", rou=None, rou_beg=None, shares=100.0, equity=50.0)
    base.update(k); return base


class TestSignals(unittest.TestCase):
    def test_all_good(self):
        cur = _inp()
        prev = _inp(end="2019-12-31", prior_end="2018-12-31", ni=5.0, cfo=6.0, rev=90.0, gp=30.0, assets=100.0, assets_beg=95.0,
                    ac=40.0, lc=25.0, ltd=30.0, shares=100.0)
        s = F.signals(cur, prev)
        self.assertEqual(s["F"], 9, s)

    def test_missing_and_mismatch(self):
        cur = _inp(); prev = _inp(end="2019-12-31", prior_end="2018-12-31")
        self.assertIsNone(F.signals(_inp(cfo=None), prev)["F"])
        self.assertIsNone(F.signals(cur, _inp(end="2019-06-30"))["F"])            # prev must end at cur prior_end
        self.assertIsNone(F.signals(cur, None)["F"])

    def test_issuance_split_adjusted(self):
        cur = _inp(shares=200.0); prev = _inp(end="2019-12-31", prior_end="2018-12-31", shares=100.0)
        self.assertEqual(F.signals(cur, prev)["eq_offer"], 0)
        self.assertEqual(F.signals(cur, prev, split_factor=2.0)["eq_offer"], 1)

    def test_imputed_zero_arms(self):
        cur = _inp(ltd=10.0, debt_basis="total"); prev = _inp(end="2019-12-31", prior_end="2018-12-31", ltd=0.0, debt_basis="imputed_zero")
        self.assertIsNotNone(F.signals(cur, prev, "with_imputed_zero")["dlev"])
        self.assertIsNone(F.signals(cur, prev, "without_imputed_zero")["dlev"])
        self.assertIsNone(F.signals(cur, prev, "without_imputed_zero")["F"])

    def test_asc842_arm_changes_denominator(self):
        cur = _inp(rou=30.0, rou_beg=20.0, assets=110.0, assets_beg=100.0, ni=10.0)
        prev = _inp(end="2019-12-31", prior_end="2018-12-31", ni=9.0, assets_beg=91.0, rou=20.0, rou_beg=0.0)
        self.assertEqual(F.signals(cur, prev, asc_arm="raw")["droa"], 1)          # 10/100 > 9/91
        self.assertEqual(F.signals(cur, prev, asc_arm="asc842_adjusted")["droa"], 1)  # 10/80 > 9/91
        self.assertEqual(F._adj(100.0, 20.0, "asc842_adjusted"), 80.0)


# Hand-checked from each filing's own XBRL instance (values also found in the primary HTML; ITW 2024 cover shows
# "298.8 million"); companyfacts-derived inputs must equal these. Amounts in USD.
M = 1e6
KAT = {
    "ITW": dict(cik=49826, cur=("0000049826-24-000008", "2023-12-31"), prev=("0000049826-23-000008", "2022-12-31"),
                cur_v=dict(ni=2957 * M, cfo=3539 * M, rev=16107 * M, gp=(16107 - 9316) * M, assets=15518 * M, assets_beg=15422 * M,
                           ac=6235 * M, lc=4675 * M, ltd=7700 * M, debt_basis="total", rou=248 * M, rou_beg=212 * M, shares=298.8 * M),
                prev_v=dict(ni=3034 * M, cfo=2348 * M, rev=15932 * M, gp=(15932 - 9429) * M, assets=15422 * M, assets_beg=16077 * M,
                            ac=6270 * M, lc=4460 * M, ltd=6708 * M, debt_basis="total", rou=212 * M, rou_beg=222 * M, shares=305068141.0),
                signals=dict(roa=1, cfo=1, droa=1, accrual=1, dlev=0, dcr=0, eq_offer=1, dgm=1, dturn=1), F=7),
    "Target": dict(cik=27419, cur=("0000027419-24-000032", "2024-02-03"), prev=("0000027419-23-000015", "2023-01-28"),
                   cur_v=dict(ni=4138 * M, cfo=8621 * M, rev=107412 * M, gp=(107412 - 77736) * M, assets=55356 * M, assets_beg=53335 * M,
                              ac=17498 * M, lc=19304 * M, ltd=14151 * M, debt_basis="total", rou=3362 * M, rou_beg=2657 * M, shares=461690206.0),
                   prev_v=dict(ni=2780 * M, cfo=4018 * M, rev=109120 * M, gp=(109120 - 82229) * M, assets=53335 * M, assets_beg=53811 * M,
                               ac=17846 * M, lc=19500 * M, ltd=14141 * M, debt_basis="total", rou=2657 * M, rou_beg=2556 * M, shares=460363991.0),
                   signals=dict(roa=1, cfo=1, droa=1, accrual=1, dlev=1, dcr=0, eq_offer=0, dgm=1, dturn=0), F=6),
}


class TestFscoreKAT(unittest.TestCase):
    def test_two_10k_pairs(self):
        z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", "2026-11-30", "companyfacts.zip"))
        for name, k in KAT.items():
            facts = json.loads(z.read("CIK%010d.json" % k["cik"]))["facts"]
            cur = F.inputs(facts, *k["cur"]); prev = F.inputs(facts, *k["prev"])
            with self.subTest(company=name):
                self.assertEqual(cur["prior_end"], k["prev"][1])
                for which, got in (("cur_v", cur), ("prev_v", prev)):
                    for f, v in k[which].items():
                        if isinstance(v, str):
                            self.assertEqual(got[f], v, (which, f))
                        else:
                            self.assertAlmostEqual(got[f], v, delta=0.5, msg=(which, f))
                for imp in ("with_imputed_zero", "without_imputed_zero"):
                    for asc in ("raw", "asc842_adjusted"):
                        s = F.signals(cur, prev, imp, asc)
                        self.assertEqual({x: s[x] for x in F.SIGNALS}, k["signals"], (imp, asc))
                        self.assertEqual(s["F"], k["F"], (imp, asc))


if __name__ == "__main__":
    S.require_frozen_spec()
    unittest.main(verbosity=2)
