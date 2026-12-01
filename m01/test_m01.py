"""M0.1 test suite. Synthetic data only (no real returns). Usage (repo root): python -m unittest -v m01.test_m01"""
import os, json, math, copy, zipfile, tempfile, unittest, hashlib
import numpy as np
from hypothesis import given, settings, strategies as st, HealthCheck
from m01 import config as K, verdict as V, sr_boot as SB, asof as A, engine as E, kf_loader as KL, synth, impl_ours, ref_purepy, diff_harness as D

HERE = os.path.dirname(os.path.abspath(__file__))


def _w(p, s):
    with open(p, "w") as fh:
        fh.write(s)

HS = settings(max_examples=200, deadline=None, derandomize=True, database=None, suppress_health_check=[HealthCheck.too_slow])
FC_OK = dict(kind="treynor_mazuy", estimate=0.05, ci_low=0.01)
GOOD = dict(rule_type="timing", usable_months=120, point_estimate=0.20, ci_low=0.05, ci_high=0.35, fdr_q=0.05, mde=0.08)


class TestVerdict(unittest.TestCase):
    def v(self, **kw):
        d = dict(GOOD); d.update(kw)
        fc = d.pop("factor_check", FC_OK)
        return V.verdict(factor_check=fc, **d)

    def test_untestable_months(self):
        r = self.v(usable_months=23); self.assertEqual((r["verdict"], r["step"]), ("untestable", 1))
        self.assertEqual(self.v(usable_months=24)["verdict"], "pass")

    def test_untestable_beats_fail(self):
        self.assertEqual(self.v(usable_months=10, ci_high=0.0, ci_low=-0.5)["verdict"], "untestable")

    def test_breadth_single_stock(self):
        kw = dict(rule_type="single_stock", factor_check=dict(kind="factor_umd_alpha", estimate=0.1, ci_low=0.01))
        self.assertEqual(self.v(leg_breadth_median=19, leg_breadth_p10=12, **kw)["verdict"], "untestable")
        self.assertEqual(self.v(leg_breadth_median=25, leg_breadth_p10=9, **kw)["verdict"], "untestable")
        self.assertEqual(self.v(leg_breadth_median=None, leg_breadth_p10=None, **kw)["verdict"], "untestable")
        self.assertEqual(self.v(leg_breadth_median=20, leg_breadth_p10=10, **kw)["verdict"], "pass")

    def test_breadth_industry(self):
        kw = dict(rule_type="industry", factor_check=dict(kind="factor_umd_alpha", estimate=0.1, ci_low=0.01))
        self.assertEqual(self.v(leg_breadth_median=9, **kw)["verdict"], "untestable")
        self.assertEqual(self.v(leg_breadth_median=10, **kw)["verdict"], "pass")

    def test_breadth_timing_not_applicable(self):
        self.assertIsNone(V.breadth_ok("timing", None, None))
        self.assertEqual(self.v(leg_breadth_median=1)["verdict"], "pass")

    def test_fail(self):
        r = self.v(ci_low=-0.3, ci_high=0.099, point_estimate=-0.1); self.assertEqual((r["verdict"], r["step"]), ("fail", 2))
        self.assertNotEqual(self.v(ci_low=-0.3, ci_high=0.10, point_estimate=-0.1)["verdict"], "fail")   # boundary ci_high == SESOI

    def test_pass_and_underpowered_flag(self):
        self.assertEqual(self.v()["verdict"], "pass")
        self.assertEqual(self.v(mde=0.10)["verdict"], "pass")             # MDE == SESOI -> no flag
        r = self.v(mde=0.11); self.assertEqual((r["verdict"], r["step"]), ("pass_underpowered", 3))
        self.assertEqual(self.v(point_estimate=0.10)["verdict"], "pass")   # boundary point == SESOI

    def test_factor_explained(self):
        r = self.v(factor_check=dict(kind="treynor_mazuy", estimate=0.0, ci_low=-0.1)); self.assertEqual((r["verdict"], r["step"]), ("factor_explained", 4))
        self.assertEqual(self.v(factor_check=dict(kind="henriksson_merton", estimate=0.2, ci_low=0.0))["verdict"], "factor_explained")
        self.assertEqual(self.v(rule_type="industry", leg_breadth_median=12,
                                factor_check=dict(kind="factor_umd_alpha", estimate=-0.01, ci_low=-0.2))["verdict"], "factor_explained")
        self.assertEqual(self.v(mde=0.5, factor_check=dict(kind="treynor_mazuy", estimate=-1, ci_low=-2))["verdict"], "factor_explained")

    def test_underpowered(self):
        self.assertEqual(self.v(ci_low=0.0)["verdict"], "underpowered")
        self.assertEqual(self.v(fdr_q=0.10)["verdict"], "underpowered")
        self.assertEqual(self.v(point_estimate=0.099)["verdict"], "underpowered")
        r = self.v(ci_low=-0.2, factor_check=None); self.assertEqual((r["verdict"], r["step"]), ("underpowered", 5))

    def test_errors(self):
        with self.assertRaises(ValueError):
            self.v(factor_check=None)
        with self.assertRaises(ValueError):
            self.v(factor_check=dict(kind="factor_umd_alpha", estimate=1, ci_low=1))
        with self.assertRaises(ValueError):
            self.v(ci_low=float("nan"))
        with self.assertRaises(ValueError):
            self.v(ci_low=0.5, ci_high=0.4)
        with self.assertRaises(ValueError):
            self.v(rule_type="sector")
        with self.assertRaises(ValueError):
            self.v(factor_check=dict(kind="treynor_mazuy", estimate=float("inf"), ci_low=0.1))

    def test_action_mapping(self):
        exp = {"pass": "validated_candidate", "pass_underpowered": "monitor_only", "underpowered": "monitor_only",
               "factor_explained": "rejected_redundant", "fail": "rejected_fail", "untestable": "excluded_insufficient_data"}
        for k, v in exp.items():
            self.assertEqual(V.action(k), v)

    @HS
    @given(st.integers(0, 600), st.floats(-2, 2), st.floats(-2, 2), st.floats(0, 3), st.floats(0, 1), st.floats(0, 1), st.floats(-1, 1), st.floats(-1, 1))
    def test_total_and_ordered(self, m, pe, lo, w, q, mde, fe, fl):
        hi = lo + w
        r = V.verdict("timing", m, pe, lo, hi, q, mde, factor_check=dict(kind="treynor_mazuy", estimate=fe, ci_low=fl))
        self.assertIn(r["verdict"], K.VERDICT_ACTION)
        if m < 24:
            self.assertEqual(r["verdict"], "untestable")
        elif hi < K.SESOI_DSR_ANNUAL:
            self.assertEqual(r["verdict"], "fail")
        if r["verdict"] in ("pass", "pass_underpowered"):
            self.assertTrue(lo > 0 and q < 0.10 and pe >= K.SESOI_DSR_ANNUAL and fe > 0 and fl > 0)


class TestBootstrap(unittest.TestCase):
    def test_block_rule(self):
        for T, b in ((8, 2), (27, 3), (28, 4), (95, 5), (240, 7), (1000, 10)):
            self.assertEqual(SB.block_length(T), b)

    def test_sharpe_known(self):
        x = 0.01 + 0.02 * np.array([1.0, -1.0] * 50)
        self.assertAlmostEqual(SB.sharpe(x), 0.5 * math.sqrt(12), places=12)

    def test_gradient_matches_finite_difference(self):
        m = np.array([0.01, 0.006, 0.0021, 0.0019])
        g = SB._grad(*m); h = 1e-7
        for i in range(4):
            up, dn = m.copy(), m.copy(); up[i] += h; dn[i] -= h
            self.assertAlmostEqual(g[i], (SB._dsr(*up) - SB._dsr(*dn)) / (2 * h), delta=1e-4 * max(1, abs(g[i])))

    def test_psi_blocks_known(self):
        y = np.zeros((6, 4)); y[:, 0] = [1, 1, -1, -1, 2, 0]
        self.assertAlmostEqual(SB._psi_blocks(y, 2)[0, 0], 2.0, places=14)

    def test_determinism_and_B_floor(self):
        rg = np.random.default_rng(1); a, b = rg.normal(0.01, 0.04, 120), rg.normal(0.005, 0.04, 120)
        self.assertEqual(SB.dsr_test(a, b, seed=7), SB.dsr_test(a, b, seed=7))
        self.assertNotEqual(SB.dsr_test(a, b, seed=7)["ci_low"], SB.dsr_test(a, b, seed=8)["ci_low"])
        with self.assertRaises(ValueError):
            SB.dsr_test(a, b, B=9999)

    def test_known_large_effect(self):
        rg = np.random.default_rng(2)
        a, b = rg.normal(0.02, 0.04, 600), rg.normal(0.0, 0.04, 600)
        true = (0.02 / 0.04) * math.sqrt(12)
        r = SB.dsr_test(a, b)
        self.assertLess(r["p_one_sided"], 0.01)
        self.assertTrue(r["ci_low"] < true < r["ci_high"], (r["ci_low"], true, r["ci_high"]))

    def test_size_and_coverage_iid(self):
        """100 synthetic replications, T=240, B=10,000. Size: H0 (equal true SR) rejection rate at 5% one-sided <= 0.11.
        Coverage: two-sided 95% CI covers true dSR = (0.01/0.04 - 0.005/0.04)*sqrt(12) in 88%..99.5% of replications."""
        rej, cov = 0, 0
        true = (0.01 / 0.04 - 0.005 / 0.04) * math.sqrt(12)
        for k in range(100):
            rg = np.random.default_rng(100 + k)
            a0, b0 = rg.normal(0.006, 0.04, 240), rg.normal(0.006, 0.04, 240)
            rej += SB.dsr_test(a0, b0, seed=k)["p_one_sided"] < 0.05
            a1, b1 = rg.normal(0.01, 0.04, 240), rg.normal(0.005, 0.04, 240)
            r = SB.dsr_test(a1, b1, seed=k)
            cov += r["ci_low"] <= true <= r["ci_high"]
        print("\n[size/coverage] rejections %d/100, coverage %d/100" % (rej, cov))
        self.assertLessEqual(rej, 11)
        self.assertTrue(88 <= cov <= 99, cov)

    def test_mde(self):
        self.assertAlmostEqual(SB.mde_dsr(0.1), (1.6448536269514722 + 0.8416212335729143) * 0.1, places=12)


class TestAsOf(unittest.TestCase):
    recs = st.lists(st.tuples(st.sampled_from(["px", "fs", "sh"]), st.integers(0, 50), st.floats(-1e6, 1e6, allow_nan=False)), max_size=60)

    @HS
    @given(recs, st.integers(-5, 55))
    def test_view_excludes_future(self, recs, t):
        v = A.AsOfStore(recs).asof(t)
        got = sorted((k, ts, val) for k in ("px", "fs", "sh") for ts, val in v.history(k))
        self.assertEqual(got, sorted((k, ts, val) for k, ts, val in recs if ts <= t))

    @HS
    @given(recs, st.integers(0, 50), st.lists(st.tuples(st.sampled_from(["px", "fs"]), st.integers(1, 30), st.floats(-1e6, 1e6, allow_nan=False)), max_size=20))
    def test_future_data_cannot_change_signal(self, recs, t, future):
        rule = lambda v: (v.latest("px"), len(v.history("fs")), v.max_known_ts())
        s1 = A.AsOfStore(recs); s2 = A.AsOfStore(list(recs) + [(k, t + d, x) for k, d, x in future])
        self.assertEqual(A.signals_asof(rule, s1, [t]), A.signals_asof(rule, s2, [t]))

    def test_view_read_only(self):
        v = A.AsOfStore([("px", 1, 1.0)]).asof(1)
        with self.assertRaises(AttributeError):
            v.t = 5

    def test_known_answer_lag(self):
        self.assertTrue(E.check_lag(E.lagged_excess))

    def test_known_answer_fails_on_same_day(self):
        with self.assertRaises(AssertionError):
            E.check_lag(E.same_day_excess_BUGGY)

    def test_asof_rule_through_engine(self):
        ret = [0.01, -0.01] * 6
        store = A.AsOfStore([("ret", d, r) for d, r in enumerate(ret)])
        sig = A.signals_asof(lambda v: 1.0 if (v.latest("ret") or 0) > 0 else 0.0, store, list(range(len(ret))))
        xs = E.lagged_excess(ret, [0.0] * len(ret), sig, cost=0.0)[0]
        self.assertEqual(xs.tolist(), [-0.01 if s == 1 else 0.0 for s in sig[:-1]])

    @HS
    @given(st.lists(st.floats(-0.5, 0.5), min_size=3, max_size=40), st.data())
    def test_engine_prefix_property(self, ret, data):
        n = len(ret)
        sig = data.draw(st.lists(st.sampled_from([0.0, 0.5, 1.0]), min_size=n, max_size=n))
        rf = [0.001] * n
        xs = E.lagged_excess(ret, rf, sig, cost=0.001)[0]
        for t in range(n - 1):
            prev = sig[t - 1] if t else 0.0
            self.assertAlmostEqual(xs[t], sig[t] * (ret[t + 1] - rf[t + 1]) - 0.001 * abs(sig[t] - prev), places=15)
        k = data.draw(st.integers(1, n - 2))
        ret2 = ret[:k + 1] + [9.0] * (n - k - 1); sig2 = sig[:k] + [1.0 - x for x in sig[k:]]
        self.assertEqual(xs[:k].tolist(), E.lagged_excess(ret2, rf, sig2, cost=0.001)[0][:k].tolist())


class TestPreFreezeGuard(unittest.TestCase):
    def _zip(self, d):
        p = os.path.join(d, "x_CSV.zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("x.csv", "This file was created using the 202609 CRSP database.\n\n,A,B\n192607,  1.00, 2.00\n192608,  3.00, 4.00\n\nAnnual\n,A,B\n1927, 5.0, 6.0\n")
        return p

    def test_values_refused_before_unfreeze(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._zip(d)
            with self.assertRaises(KL.PreFreezeAccessError):
                KL.load_values(p, 0)
            with self.assertRaises(KL.PreFreezeAccessError):
                KL.load_values(p, 0, unfreeze=True, flag=os.path.join(d, "none.flag"))
            f = os.path.join(d, "u.flag"); _w(f, "note only\n")
            with self.assertRaises(KL.PreFreezeAccessError):
                KL.load_values(p, 0, unfreeze=True, flag=f)
            with self.assertRaises(KL.PreFreezeAccessError):
                KL.load_values(p, 0, unfreeze=False, flag=f)

    def test_unfreeze_path_works_on_synthetic(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._zip(d); f = os.path.join(d, "u.flag"); _w(f, "unfreeze_approved_by: test\n")
            self.assertEqual(len(KL.load_values(p, 0, unfreeze=True, flag=f)), 2)

    def test_header_returns_dates_only(self):
        with tempfile.TemporaryDirectory() as d:
            h = KL.header(self._zip(d))
            self.assertEqual([(s["first_date"], s["last_date"]) for s in h["sections"]], [("192607", "192608"), ("1927", "1927")])
            for s in h["sections"]:
                self.assertEqual(set(s), {"title", "column_header_line", "first_date", "first_line", "n_rows", "last_date", "last_line"})
            self.assertFalse(any("1.00" in x["text"] or "5.0" in x["text"] for x in h["header_lines"]))

    def test_repo_flag_absent(self):
        self.assertFalse(KL.unfrozen())

    def test_pinned_files_hash(self):
        p0 = os.path.join(HERE, "kf_pinning.json")
        if not os.path.exists(p0):
            self.skipTest("kf_pinning.json not present")
        with open(p0) as fh:
            rec = json.load(fh)
        self.assertEqual(len(rec["files"]), 12); self.assertEqual(rec["missing"], [])
        day = rec["fetched_utc"][:10]
        for k, v in rec["files"].items():
            p = os.path.join(os.path.dirname(HERE), "raw", "kf", day, v["filename"])
            with open(p, "rb") as fh:
                self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), v["sha256"], k)


class TestDifferential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = synth.make()
        cls.a = impl_ours.run(p); cls.b = ref_purepy.run(p)

    def test_ours_vs_reference_match(self):
        r = D.compare(self.a, self.b)
        self.assertTrue(r["ok"], [c for c in r["checks"] if not c["ok"]])

    def test_harness_catches_1e9_drift(self):
        b = copy.deepcopy(self.b); b["dsr"] += 1e-9
        self.assertFalse(D.compare(self.a, b)["ok"])

    def test_harness_catches_lag_bug(self):
        b = copy.deepcopy(self.b)
        ret, rf = impl_ours.read(os.path.join(HERE, "synth", "diff_base.csv"))
        b["x_strategy"] = E.same_day_excess_BUGGY(ret, rf, np.array(b["signal"]))[0].tolist()
        self.assertFalse(D.compare(self.a, b)["ok"])

    def test_harness_catches_bootstrap_outlier(self):
        tol = json.load(open(os.path.join(HERE, "diff_tolerances.json")))["bootstrap_abs_tolerance"]
        b = copy.deepcopy(self.b); b["boot"]["ci_low"] = self.a["boot"]["ci_low"] + 1.01 * tol["ci_low"]
        self.assertFalse(D.compare(self.a, b)["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
