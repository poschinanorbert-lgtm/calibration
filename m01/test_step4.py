"""t129u: synthetic tests for step 4 code (m01/step4.py, k1_cost.k1_by_leg). No real data is read."""
import os, json, tempfile, unittest
from unittest import mock
import numpy as np, pandas as pd
from statsmodels.stats.multitest import multipletests
from m01 import k1_cost as K, step4 as S, kf_loader as KL


def _panel(seed=3, n=60, months=(202001, 202002, 202003, 202004)):
    rng = np.random.default_rng(seed)
    rows = [(p, m, rng.normal()) for m in months for p in range(n)]
    sig = pd.DataFrame(rows, columns=["permno", "yyyymm", "signal"])
    spr = pd.DataFrame([(p, m, abs(rng.normal(0.01, 0.003))) for m in months for p in range(n)],
                       columns=["permno", "yyyymm", "BidAskSpread"])
    return sig, spr


class TestK1ByLeg(unittest.TestCase):
    def test_total_equals_k1_series(self):
        sig, spr = _panel()
        sig.loc[3, "signal"] = np.inf; sig.loc[7, "signal"] = -np.inf
        for sign in (1.0, -1.0):
            k = K.k1_by_leg(sig, K.half_spreads(spr), 0.2, sign)
            ref = K.k1_series(sig.assign(signal=sig.signal * sign), spr, 0.2)
            self.assertTrue(np.allclose(k["total"].values, ref.values, atol=1e-14))
            refl = K.k1_series(sig.assign(signal=sig.signal * sign), spr, 0.2, legs=(1,))
            self.assertTrue(np.allclose(k["long"].values, refl.values, atol=1e-14))

    def test_sign_swaps_legs(self):
        sig, spr = _panel(5)
        hs = K.half_spreads(spr)
        a, b = K.k1_by_leg(sig, hs, 0.2, 1.0), K.k1_by_leg(sig, hs, 0.2, -1.0)
        self.assertTrue(np.allclose(a["long"].values, b["short"].values))
        self.assertTrue(np.allclose(a["total"].values, b["total"].values))


class TestStep4Pieces(unittest.TestCase):
    def test_long_legs_highest_port_decimal(self):
        m = pd.period_range("2019-01", periods=3, freq="M")
        rows = []
        for i, mm in enumerate(m):
            rows += [("x", "01", mm, 1.0 + i), ("x", "05", mm, 3.0), ("x", "10", mm, 4.0 + i), ("x", "LS", mm, 3.0)]
        df = pd.DataFrame(rows, columns=["signalname", "port", "m", "ret"])
        L, dev = S.long_legs(df)
        self.assertTrue(np.allclose(L["x"].values, [0.04, 0.05, 0.06]))
        self.assertAlmostEqual(dev["x"], 0.0)

    def test_holm_matches_statsmodels(self):
        p = {"a": 0.001, "b": 0.02, "c": 0.03, "d": 0.5}
        sel, padj = S.holm(p)
        rej, ref, _, _ = multipletests([p[k] for k in sorted(p)], alpha=0.05, method="holm")
        self.assertEqual(sel, [k for k, r in zip(sorted(p), rej) if r])
        self.assertTrue(np.allclose([padj[k] for k in sorted(p)], ref))

    def _combo_inputs(self):
        full = pd.period_range("1990-01", "2020-12", freq="M")
        ls = pd.DataFrame({"pos": 0.01, "neg": -0.01, "late": 0.02}, index=full)
        doc = {"pos": dict(year=1995), "neg": dict(year=2000), "late": dict(year=2010)}
        w = pd.period_range("2006-01", "2020-12", freq="M")
        series = {s: {v: ls[s].reindex(w) - (0.001 if v != "gross" else 0.0) for v in ("net1x", "net2x", "gross")} for s in doc}
        return ls, doc, series

    def test_combos_eligibility_and_weights(self):
        ls, doc, series = self._combo_inputs()
        out, diag = S.combos(series, ls, doc, "B")
        self.assertEqual(diag["eligible"], 2)                       # 'late' (Year 2010) excluded under D3
        self.assertTrue(np.allclose(out["C1"]["gross"].values, 0.0))   # mean of +0.01 and -0.01
        self.assertTrue(np.allclose(out["C2"]["gross"].values, 0.01))  # only positive trailing mean gets weight
        self.assertTrue(np.allclose(out["C3"]["gross"].values, 0.01))  # only positive trailing 12m held
        self.assertTrue(np.allclose(out["C3"]["net1x"].values, 0.009))
        self.assertEqual(len(out["C1"]["gross"]), 180)

    def test_combos_no_lookahead(self):
        ls, doc, series = self._combo_inputs()
        ls2 = ls.copy(); ls2.loc[pd.Period("2010-06", "M"), "neg"] = 5.0   # a huge month-t return must not affect weights at t
        a, _ = S.combos(series, ls, doc, "B"); b, _ = S.combos(series, ls2, doc, "B")
        t = pd.Period("2010-06", "M")
        self.assertAlmostEqual(a["C3"]["gross"][t], b["C3"]["gross"][t])
        self.assertAlmostEqual(a["C2"]["gross"][t], b["C2"]["gross"][t])

    def test_build_long_net(self):
        idx = pd.period_range("2010-01", "2020-12", freq="M")
        L = pd.DataFrame({"a": 0.02, "b": 0.02}, index=idx)
        k = {"a": pd.Series(0.003, index=idx), "b": None}
        out = S.build_long(L, k, {"a": dict(year=2009), "b": dict(year=2014)}, "B")
        self.assertTrue(np.allclose(out["a"]["net"].values, 0.017))
        self.assertTrue(np.allclose(out["b"]["net"].values, 0.017))   # family median
        self.assertEqual(str(out["b"]["net"].index.min()), "2015-01")

    def test_long_only_blocked_without_unfreeze(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(S, "market_train", side_effect=KL.PreFreezeAccessError("locked")):
            r = S.long_only_and_baseline(d)
            self.assertEqual(r["status"], "BLOCKED")
            with open(os.path.join(d, "step4_longonly.json"), encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["status"], "BLOCKED")

    def test_kf_loader_refuses_without_flag(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(KL.PreFreezeAccessError):
                KL.load_values("unused.zip", 0, unfreeze=True, flag=os.path.join(d, "UNFREEZE_M1.flag"))

    def test_long_only_excess_and_baseline(self):
        idx = pd.period_range("2015-01", "2020-12", freq="M")
        mkt = pd.Series(0.01 + 0.002 * np.cos(np.arange(len(idx))), index=idx); rf = pd.Series(0.001, index=idx)
        with tempfile.TemporaryDirectory() as d:
            for opt in ("B", "A"):
                pd.DataFrame({"a": 0.012 + 0.001 * np.sin(np.arange(len(idx)))}, index=idx.astype(str)).to_csv(
                    os.path.join(d, "step4_longleg_net_%s.csv" % opt))
            with mock.patch.object(S, "market_train", return_value=(mkt, rf, {})):
                r = S.long_only_and_baseline(d)
        self.assertEqual(r["status"], "computed")
        x = np.arange(72)
        self.assertAlmostEqual(r["options"]["B"]["long_only_excess"]["a"]["mean"], float(np.mean(0.002 + 0.001 * np.sin(x) - 0.002 * np.cos(x))))
        b = r["options"]["B"]["index_baseline"]["2015-01"]
        self.assertAlmostEqual(b["mean_total"], float(np.mean(0.01 + 0.002 * np.cos(x)))); self.assertEqual(b["T"], 72)


if __name__ == "__main__":
    unittest.main(verbosity=2)
