"""t136u: SYNTHETIC tests for the v2.3 DRAFT code (no real OSAP, Ken French or FRED value is read)."""
import os, io, json, shutil, sqlite3, hashlib, zipfile, tempfile, subprocess, unittest, datetime as dt
import numpy as np, pandas as pd
import statsmodels.api as sm
from m01 import k1_cost as K, ls_v23 as L, longonly_v23 as LO, tier1 as T1, kf_loader as KL, kf_slice as KS, unlock_verify as U


def _sig(months, n=50, seed=1):
    rng = np.random.default_rng(seed)
    return pd.DataFrame([(p, m, rng.normal()) for m in months for p in range(n)], columns=["permno", "yyyymm", "signal"])


def _hs(months, n=50, v=0.005):
    return pd.DataFrame([(p, m, v) for m in months for p in range(n)], columns=["permno", "yyyymm", "hs"])


class TestOsapAssignment(unittest.TestCase):
    def test_rebal_months(self):
        self.assertEqual(K.rebal_months(12, 6), [6])
        self.assertEqual(K.rebal_months(3, 6), [3, 6, 9, 12])
        self.assertEqual(K.rebal_months(1, 6), list(range(1, 13)))
        self.assertEqual(K.rebal_months(None, None), list(range(1, 13)))
        self.assertEqual(K.rebal_months(36, 6), [6])
        self.assertEqual(K.rebal_months(6, 12), [6, 12])

    def test_continuous_lowest_first_and_median_ties(self):
        s = pd.DataFrame({"permno": range(5), "yyyymm": 202001, "signal": [1.0, 2.0, 2.0, 2.0, 3.0]})
        a = K.assign_legs(s, 0.5).set_index("permno")["leg"]
        self.assertEqual(list(a.values), [-1.0, -1.0, -1.0, -1.0, 1.0])     # ties at the median go short (assigned first)

    def test_degenerate_month_and_inf(self):
        s = pd.DataFrame({"permno": range(10), "yyyymm": 202001, "signal": [0.0] * 10})
        self.assertTrue(K.assign_legs(s, 0.2)["leg"].isna().all())
        s2 = pd.DataFrame({"permno": range(10), "yyyymm": 202001, "signal": [-np.inf] + list(range(8)) + [np.inf]})
        a = K.assign_legs(s2, 0.2).set_index("permno")["leg"]
        self.assertEqual(a[0], -1.0); self.assertEqual(a[9], 1.0)

    def test_discrete_extreme_categories(self):
        s = pd.DataFrame({"permno": range(6), "yyyymm": 202001, "signal": [0, 0, 1, 1, 2, 2]}).astype(float)
        a = K.assign_legs(s, 0.2, "discrete").set_index("permno")["leg"]
        self.assertEqual(list(a.values), [-1.0, -1.0, 0.0, 0.0, 1.0, 1.0])

    def test_annual_schedule_holds_assignment(self):
        months = [202005, 202006, 202007, 202008]
        s = _sig(months)
        s.loc[s.yyyymm == 202007, "signal"] *= -1            # signal flips in a non-updating month: must be ignored
        mem = K.osap_membership(s, 0.2, period=12, start_month=6)
        self.assertNotIn(202005, set(mem.yyyymm))             # before the first updating month: no assignment
        g = {m: set(map(tuple, mem[mem.yyyymm == m][["permno", "leg"]].values)) for m in (202006, 202007, 202008)}
        self.assertEqual(g[202006], g[202007]); self.assertEqual(g[202006], g[202008])
        k = K.k1_osap(s, _hs(months), 0.2, period=12, start_month=6)
        self.assertAlmostEqual(k.loc[202007, "total"], 0.0); self.assertAlmostEqual(k.loc[202008, "total"], 0.0)
        self.assertAlmostEqual(k.loc[202006, "turn_long"], 1.0)  # entry: one unit of weight bought

    def test_monthly_matches_v22_k1(self):
        months = [202001, 202002, 202003]
        s = _sig(months, seed=4); hs = _hs(months)
        a = K.k1_osap(s, hs, 0.2, sign=-1.0, period=1)
        b = K.k1_by_leg(s, hs, 0.2, sign=-1.0)
        self.assertTrue(np.allclose(a["total"].values, b["total"].values))

    def test_turnover_full_swap(self):
        s = pd.DataFrame({"permno": [1, 2, 1, 2], "yyyymm": [202001, 202001, 202002, 202002], "signal": [1.0, 0.0, 0.0, 1.0]})
        k = K.k1_osap(s, _hs([202001, 202002], 3), 0.5)
        self.assertAlmostEqual(k.loc[202002, "turn_long"], 2.0)


class TestLsV23(unittest.TestCase):
    def _inputs(self):
        idx = pd.period_range("2010-01", "2020-12", freq="M")
        ret = pd.DataFrame({"a": 0.01, "nc": 0.02}, index=idx)
        k = pd.DataFrame({"long": 0.001, "short": 0.001, "total": 0.002, "turn_long": 0.4, "turn_short": 0.4}, index=idx)
        doc = {s: dict(year=2009, stock_weight="EW", filter=None, q_filter=None) for s in ("a", "nc")}
        return ret, {"a": k, "nc": None}, doc

    def test_no_imputation_and_multiples(self):
        ret, k1, doc = self._inputs()
        s, info = L.build_series_v23(ret, k1, doc, "B")
        self.assertTrue(np.allclose(s["a"]["net4x"].values, 0.01 - 0.008 - 0.004))
        self.assertIsNone(s["nc"]["net1x"]); self.assertEqual(info["nc"]["cost_flags"], ["no_cost_data"])
        lo, _ = L.build_series_v23(ret, k1, doc, "B", col="long", short_cost=False)
        self.assertTrue(np.allclose(lo["a"]["net2x"].values, 0.01 - 0.002))

    def test_holm_counts_no_cost_data(self):
        ret, k1, doc = self._inputs()
        rng = np.random.default_rng(2)
        ret = ret + rng.normal(0, 0.01, ret.shape)
        s, info = L.build_series_v23(ret, k1, doc, "B")
        t = L.tests_v23(s, info, boot_reps=199)
        self.assertEqual(t["net1x"]["primary_holm_nw"]["n_family"], 2)
        self.assertEqual(t["net1x"]["per_rule"]["nc"]["p"], 1.0)
        self.assertIsNotNone(t["gross"]["per_rule"]["nc"]["t"])

    def test_break_even(self):
        b = L.break_even(0.011, 0.002, 0.5)
        self.assertAlmostEqual(b["budget_per_month"], 0.01); self.assertAlmostEqual(b["one_way_cost"], 0.02)
        self.assertAlmostEqual(L.break_even(0.011, None, None)["one_way_cost_lower_bound_at_max_turnover"], 0.0025)

    def test_cost_flags(self):
        d = dict(stock_weight="VW", filter="abs(prc)>5", q_filter="NYSE")
        self.assertEqual(L.cost_flags(d, True), ["EW_proxy_for_VW", "crsp_filter_not_applied", "nyse_breakpoints_not_applied"])

    def test_draft_not_runnable(self):
        with self.assertRaises(U.UnlockError):
            U.require_frozen_spec(spec_file="SPEC_v2.3_DOES_NOT_EXIST.md")


class TestLongOnly(unittest.TestCase):
    def test_capm_matches_statsmodels_and_recovers(self):
        rng = np.random.default_rng(7)
        x = rng.normal(0.006, 0.045, 600); y = 0.004 + 1.2 * x + rng.normal(0, 0.02, 600)
        c = LO.capm(y, x)
        ref = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": c["lag"]})
        self.assertAlmostEqual(c["t"], float(ref.tvalues[0]), places=10)
        self.assertAlmostEqual(c["beta"], 1.2, delta=0.05); self.assertLess(c["p"], 0.01)
        self.assertGreater(LO.capm(-0.004 + 1.2 * x + rng.normal(0, 0.02, 600), x)["p"], 0.99)

    def test_mdd_and_mde(self):
        self.assertAlmostEqual(LO.max_drawdown([0.1, -0.5, 0.2]), -0.5)
        x = np.r_[np.ones(60) * 0.01, -np.ones(60) * 0.01]
        self.assertAlmostEqual(LO.mde(x), 2.8 * x.std(ddof=1) * np.sqrt(12) / np.sqrt(10))

    def test_evaluate_no_cost_and_hedged(self):
        idx = pd.period_range("2001-01", "2020-12", freq="M")
        rng = np.random.default_rng(3)
        mkt = pd.DataFrame({"mkt_rf": rng.normal(0.006, 0.045, len(idx)), "rf": 0.002}, index=idx)
        r = pd.Series(0.003 + 0.002 + 1.1 * mkt["mkt_rf"].values + rng.normal(0, 0.02, len(idx)), index=idx)
        series = {"a": {v: r for v in ("gross", "net1x", "net2x", "net4x")}, "nc": {"gross": r, "net1x": None, "net2x": None, "net4x": None}}
        info = {"a": dict(testable=True), "nc": dict(testable=True)}
        ev, hedged = LO.evaluate(series, info, mkt)
        self.assertEqual(ev["net1x"]["primary_holm_capm"]["n_family"], 2)
        self.assertTrue(ev["net1x"]["per_rule"]["nc"]["no_cost_data"])
        self.assertAlmostEqual(ev["gross"]["per_rule"]["a"]["beta"], 1.1, delta=0.08)
        self.assertEqual(list(hedged), ["a"])


class TestTier1(unittest.TestCase):
    def _mon(self, n=400, seed=5):
        idx = pd.period_range("1980-01", periods=n, freq="M")
        rng = np.random.default_rng(seed)
        return pd.DataFrame({"mkt_rf": rng.normal(0.005, 0.045, n), "rf": 0.003}, index=idx)

    def test_sma_no_lookahead_and_current_close(self):
        mon = self._mon()
        idx = T1.total_index(mon["mkt_rf"], mon["rf"])
        p = T1.pos_sma(idx, 10)
        idx2 = idx.copy(); idx2.iloc[200:] *= 0.1                 # change the future from period 200 on
        p2 = T1.pos_sma(idx2, 10)
        self.assertTrue(p.iloc[:201].equals(p2.iloc[:201]))      # positions up to 200 use closes <= 199 only
        t = 50
        exp = float(idx.iloc[t] > idx.iloc[t - 9:t + 1].mean())
        self.assertEqual(p.iloc[t + 1], exp)
        self.assertTrue(p.iloc[:10].isna().all())

    def test_tsmom_and_strategy_costs(self):
        mon = self._mon()
        p = T1.pos_tsmom(mon["mkt_rf"], 12)
        t = 100
        self.assertEqual(p.iloc[t + 1], float(np.prod(1 + mon["mkt_rf"].iloc[t - 11:t + 1]) - 1 > 0))
        pos = pd.Series([1.0, 1.0, 0.0, 1.0], index=mon.index[:4])
        r, turn = T1.strategy(pos, mon["mkt_rf"], mon["rf"], 2.0)
        self.assertEqual(list(turn.values), [1.0, 0.0, 1.0, 1.0])
        self.assertAlmostEqual(r.iloc[2], 0.003 - 0.002)
        self.assertAlmostEqual(r.iloc[1], mon["mkt_rf"].iloc[1] + 0.003)

    def test_to_monthly_compounds(self):
        d = pd.Series([0.01, 0.02, -0.01], index=pd.to_datetime(["2020-01-02", "2020-01-03", "2020-02-03"]))
        m = T1.to_monthly(d)
        self.assertAlmostEqual(m.iloc[0], 1.01 * 1.02 - 1); self.assertAlmostEqual(m.iloc[1], -0.01)

    def test_evaluate_runs_and_baseline_fee(self):
        mon = self._mon(n=492, seed=9)
        day_idx = pd.bdate_range("1980-01-01", "2020-12-31")
        rng = np.random.default_rng(1)
        day = pd.DataFrame({"mkt_rf": rng.normal(0.0003, 0.01, len(day_idx)), "rf": 0.0001}, index=day_idx)
        res = T1.evaluate(mon, day)
        self.assertEqual(set(res["holm"]["net1x"]["p_holm"]), set(T1.RULES))
        self.assertEqual(res["T1_Faber_SMA10m"]["net1x"]["start"], "2008-01")
        b = T1.index_baseline(mon, 0.0003, "2008-01")
        m = (mon["mkt_rf"] + mon["rf"])[mon.index >= pd.Period("2008-01", "M")]
        self.assertAlmostEqual(b["mean_net"], float(m.mean()) - 0.0003 / 12)
        g = T1.placebo_gate(mon, n=3)
        self.assertEqual((g["n"], g["limit"]), (3, 1)); self.assertIn(g["verdict"], ("PASS", "FAIL"))
        self.assertEqual(int(__import__("scipy").stats.binom.ppf(0.95, 200, 0.05)), 15)


def _zip(path, lines, name="F.csv"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(name, "\n".join(lines) + "\n")


class TestKfSlice(unittest.TestCase):
    LINES = ["This file was created ...", "", ",Mkt-RF,SMB,HML,RF", "202011,  1.00, 0.1, 0.2, 0.01",
             "202012,  2.00, 0.1, 0.2, 0.02", "202101,  3.00, 0.1, 0.2, 0.03", "202102,NOT_A_NUMBER", "", " Annual Factors"]

    def test_stream_stops_at_cut_and_refuses_without_flag(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "k.zip"); _zip(z, self.LINES)
            flag = os.path.join(d, "UNFREEZE_M1.flag")
            with self.assertRaises(KL.PreFreezeAccessError):
                list(KL.stream_first_section(z, 202012, unfreeze=True, flag=flag))
            with open(flag, "w") as fh:
                fh.write("unfreeze_approved_by: test\n")
            with self.assertRaises(KL.PreFreezeAccessError):
                list(KL.stream_first_section(z, 202012, unfreeze=False, flag=flag))
            rows = list(KL.stream_first_section(z, 202012, unfreeze=True, flag=flag))
            self.assertEqual([r[0] for r in rows], ["202011", "202012"])

    def test_slice_one_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "k.zip"); _zip(z, self.LINES)
            flag = os.path.join(d, "f.flag")
            with open(flag, "w") as fh:
                fh.write("unfreeze_approved_by: test\n")
            sha = KS._sha(z); out = os.path.join(d, "s", "mktrf_rf_through_2020.csv")
            with self.assertRaises(PermissionError):
                KS.slice_one(z, sha, 202101, out, "yyyymm", flag)
            with self.assertRaises(ValueError):
                KS.slice_one(z, "0" * 64, 202012, out, "yyyymm", flag)
            r = KS.slice_one(z, sha, 202012, out, "yyyymm", flag)
            self.assertEqual((r["rows"], r["last_date"]), (2, "202012"))
            pin = os.path.join(d, "pin.json")
            with open(pin, "w") as fh:
                json.dump({"files": {"monthly": dict(r, file="mktrf_rf_through_2020.csv")}}, fh)
            df = KS.load_slice("monthly", os.path.join(d, "s"), pin)
            self.assertTrue(np.allclose(df["mkt_rf"].values, [0.01, 0.02])); self.assertTrue(np.allclose(df["rf"].values, [0.0001, 0.0002]))


class TestUnlockVerify(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        g = lambda *a: subprocess.run(["git", "-C", self.d, "-c", "user.email=t@t", "-c", "user.name=t"] + list(a),
                                      check=True, capture_output=True)
        self.g = g
        g("init", "-q")
        os.makedirs(os.path.join(self.d, "decisions")); os.makedirs(os.path.join(self.d, "m01"))
        self.spec = os.path.join(self.d, "SPEC_v2.3.md")
        with open(self.spec, "w") as fh:
            fh.write("frozen spec\n")
        self.sha = U._sha(self.spec)
        with open(U.sha_file(self.spec), "w") as fh:
            fh.write(self.sha + "  SPEC_v2.3.md\n")
        with open(os.path.join(self.d, "m01", "a.py"), "w") as fh:
            fh.write("x = 1\n")
        g("add", "-A"); g("commit", "-q", "-m", "spec+code")
        self.ac = subprocess.run(["git", "-C", self.d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.db = os.path.join(self.d, "spine.db")
        c = sqlite3.connect(self.db)
        c.execute("CREATE TABLE trial_log(id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, created_utc TEXT NOT NULL)")
        c.execute("INSERT INTO trial_log VALUES('spec_v2.3','SPEC_v2.3 FROZEN',?, '2026-12-02T00:00:00Z')", ("sha256:%s commit %s" % (self.sha, self.ac),))
        c.commit(); c.close()
        self.flag = os.path.join(self.d, "decisions", "UNFREEZE_M1.flag")
        self.write_flag(self.sha)
        g("add", "-A"); g("commit", "-q", "-m", "owner flag")
        self.ledger = os.path.join(self.d, "m01", "unlock_runs.jsonl")

    def tearDown(self):
        import shutil, stat
        shutil.rmtree(self.d, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))

    def write_flag(self, sha, scope="Ken French Mkt-RF and RF, dates <= 2020-12 only"):
        with open(self.flag, "w") as fh:
            fh.write("unfreeze_approved_by: pt999u\ndate: 2026-12-02\nspec_file: SPEC_v2.3.md\nspec_sha256: %s\n"
                     "analysis_commit: %s\nscope: %s\nreason: test\n" % (sha, self.ac, scope))

    def kw(self):
        return dict(repo=self.d, flag=self.flag, spine_db=self.db, ledger=self.ledger, analysis_files=["m01/a.py"],
                    now=dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=5))

    def test_pass_then_one_run(self):
        info = U.verify("slice", **self.kw())
        self.assertEqual(info["spec_sha256"], self.sha)
        U.record_run(info, ledger=self.ledger)
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **self.kw())
        U.verify("longonly", **self.kw())        # other purpose still allowed once

    def test_fail_uncommitted_flag_edit(self):
        self.write_flag(self.sha, scope="all dates")
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **self.kw())

    def test_fail_wrong_hash_and_missing_trial(self):
        self.write_flag("0" * 64); self.g("commit", "-qam", "bad flag")
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **self.kw())

    def test_fail_trial_log_missing(self):
        c = sqlite3.connect(self.db); c.execute("DELETE FROM trial_log"); c.commit(); c.close()
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **self.kw())

    def test_fail_analysis_changed(self):
        with open(os.path.join(self.d, "m01", "a.py"), "w") as fh:
            fh.write("x = 2\n")
        self.g("commit", "-qam", "code change after flag")
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **self.kw())

    def test_fail_flag_not_predating(self):
        kw = self.kw(); kw["now"] = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)
        with self.assertRaises(U.UnlockError):
            U.verify("slice", **kw)

    def test_fail_missing_key(self):
        with open(self.flag, "w") as fh:
            fh.write("unfreeze_approved_by: x\n")
        with self.assertRaises(U.UnlockError):
            U.parse_flag(self.flag)


class TestFlagBom(unittest.TestCase):
    def test_sha_file_convention(self):
        self.assertEqual(os.path.basename(U.sha_file(os.path.join("x", "SPEC_v2.3.md"))), "SPEC_v2.3.sha256")

    def test_bom_flag_parses(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "f.flag")
            keys = ["unfreeze_approved_by", "date", "spec_file", "spec_sha256", "analysis_commit", "scope", "reason"]
            with open(p, "w", encoding="utf-8-sig") as fh:
                fh.write("".join("%s: v\n" % k for k in keys))
            self.assertEqual(U.parse_flag(p)["unfreeze_approved_by"], "v")
            self.assertTrue(KL.unfrozen(p))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestTrialLogPending(unittest.TestCase):
    def test_rows_cover_all_families(self):
        from unittest import mock
        from m01 import trial_log_v23 as TL
        with mock.patch.object(TL.L, "doc23", return_value={"a": {}, "b": {}}):
            r = TL.rows("abc", "def")
        ids = [x["id"] for x in r]
        self.assertEqual(ids[0], "spec_v2.3"); self.assertTrue(r[0]["source"].startswith("sha256:abc"))
        self.assertEqual(len(r), 1 + 3 * 5 + 1)
        self.assertEqual(len(set(ids)), len(ids))


if __name__ == "__main__":
    unittest.main(verbosity=2)
