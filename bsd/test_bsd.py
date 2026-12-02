"""Tests for the claim form and quote checker (stdlib unittest). Run from the repo root: python -m unittest -v bsd.test_bsd
Synthetic sources live in temp dirs. A few tests read the real Faber files (all committed in bsd/) and the existing report."""
import copy, datetime, difflib, hashlib, json, os, re, sqlite3, tempfile, unittest
import yaml
from pydantic import ValidationError
from bsd import quotes as Q, schema as S, card as CARD, check as CHECK, dbguard, dbfingerprint as FP, tricks as TK, freeze as FZ

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FABER = os.path.join(BASE, "bsd", "claims", "faber_10m_sma_timing.yaml")
CARD_FILE = os.path.join(BASE, "bsd", "CLAIM_CARD_faber.md")
BUFFETT = os.path.join(BASE, "bsd", "claims", "buffett_90_10.yaml")
BUFFETT_CARD = os.path.join(BASE, "bsd", "CLAIM_CARD_buffett.md")
FW = os.path.join(BASE, "bsd", "claims", "fw_200d_sma.yaml")
FW_CARD = os.path.join(BASE, "bsd", "CLAIM_CARD_fw_200d.md")


def setUpModule():
    dbguard.install()          # from here on, opening spine.db / calib.db / predictions.db without mode=ro raises


def tearDownModule():
    dbguard.uninstall()


def raw():
    with open(FABER, encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha(b):
    return hashlib.sha256(b).hexdigest()


class TestNormalize(unittest.TestCase):
    def test_whitespace_and_breaks(self):
        self.assertEqual(Q.normalize("Buy  when\n\n monthly\tprice\f> 10"), "Buy when monthly price > 10")

    def test_curly_quotes_and_dashes(self):
        self.assertEqual(Q.normalize("\u201cit\u2019s\u201d \u2013 10\u2212month \u2014 x"), "\"it's\" - 10-month - x")

    def test_ligature_nfkc_and_soft_hyphen(self):
        self.assertEqual(Q.normalize("\ufb01nance co\u00admpound"), "finance compound")

    def test_case_is_kept(self):
        self.assertNotEqual(Q.normalize("SMA"), Q.normalize("sma"))


class TestSchemaRules(unittest.TestCase):
    def test_real_claim_loads(self):
        c = S.load_claim(FABER)
        self.assertEqual(c.status, "draft_linked")
        self.assertEqual([t.status for t in c.tricks], ["not_assessable"] * 13)
        self.assertEqual(c.inherited_result.new_trials, 0)

    def bad(self, mutate, msg=None):
        d = raw(); mutate(d)
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        if msg:
            self.assertIn(msg, str(cm.exception))

    def test_frozen_status_is_rejected(self):
        self.bad(lambda d: d.update(status="frozen"), "freeze record")

    def test_partial_match_cannot_inherit(self):
        self.bad(lambda d: d["rule_link"].update(match_level="partial"), "may NOT inherit")

    def test_none_match_cannot_inherit_or_link(self):
        self.bad(lambda d: d["rule_link"].update(match_level="none"))

    def test_reuse_needs_inherited_result_and_vice_versa(self):
        def m1(d): d.pop("inherited_result")
        self.bad(m1, "iff")
        def m2(d): d["rule_link"]["reuse_verdict_allowed"] = False
        self.bad(m2, "iff")

    def test_inherited_rule_id_must_match_link(self):
        self.bad(lambda d: d["inherited_result"].update(rule_id="rule_03"), "must equal")

    def test_adapted_link_needs_differences(self):
        self.bad(lambda d: d["rule_link"].update(differences=[]), "differences")

    def test_new_trials_must_be_zero(self):
        self.bad(lambda d: d["inherited_result"].update(new_trials=1), "0 trials")

    def test_sealed_years_rejected(self):
        self.bad(lambda d: d["inherited_result"].update(window_end="2021-01"), "sealed")
        self.bad(lambda d: d["data_map"].update(data_end="2023-12"), "data_end")

    def test_status_draft_linked_needs_link(self):
        def m(d): d.pop("rule_link"); d.pop("inherited_result")
        self.bad(m, "rule_link")

    def test_tricks_must_be_t1_to_t13(self):
        self.bad(lambda d: d["tricks"].pop(), "T1..T13")
        def m(d): d["tricks"][0]["name"] = "wrong"
        self.bad(m, "must be named")

    def test_trick_decision_needs_pre_registered_test(self):
        self.bad(lambda d: d["tricks"][0].update(status="detected"), "test_ref")
        # a named test alone is no longer enough (pt169u): the threshold must also be frozen before data
        self.bad(lambda d: d["tricks"][0].update(status="detected", test_ref="T1_test_v1", numbers="n=156 (synthetic)"), "threshold frozen before data")
        d = raw(); d["tricks"][10].update(status="detected", test_ref="T11_test_v1", numbers="6 events (synthetic)")
        d["candidate_tags"] = [{"trick_id": "T11", "trigger_quote_ids": ["q11"], "threshold_frozen": True,
                                "threshold": "30 events / 120 months", "proposal": "test only"}]
        S.Claim.model_validate(d)                                   # allowed: trigger quote + frozen T11 threshold + test

    def test_ambiguity_limits(self):
        def m(d): d["ambiguities"][0]["readings"].append({"id": "r4", "text": "x"}); d["ambiguities"][0]["readings"].append({"id": "r5", "text": "y"})
        self.bad(m)
        self.bad(lambda d: d["ambiguities"][0].update(chosen="r9"), "chosen")
        def one(d): d["ambiguities"][0]["readings"] = d["ambiguities"][0]["readings"][:1]
        self.bad(one)

    def test_quote_rules(self):
        self.bad(lambda d: d["quotes"][0].update(text="Buy when ... SMA."), "ellipsis")
        self.bad(lambda d: d["quotes"][0].update(source_id="S9"), "unknown source")
        self.bad(lambda d: d["quotes"][0].update(text="too short"))
        def norule(d):
            for q in d["quotes"]: q["role"] = "context"
        self.bad(norule, "role 'rule'")

    def test_full_ceiling_not_allowed_on_substitute_data(self):
        self.bad(lambda d: d.update(verdict_ceiling="full"), "not allowed")

    def test_unknown_field_rejected(self):
        self.bad(lambda d: d.update(surprise=1))

    def test_bad_hash_rejected(self):
        self.bad(lambda d: d["sources"][0].update(text_sha256="abc"))


def make_world(tmp, text, quote_text="the cat sat on the mat", page=1, role="rule"):
    """Write a synthetic source + minimal claim dict whose only quote is quote_text."""
    os.makedirs(os.path.join(tmp, "src"))
    tp = os.path.join(tmp, "src", "s.txt")
    with open(tp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    d = raw()
    d["sources"] = [dict(id="S1", title="t", url="u", text_path="src/s.txt", text_sha256=sha(text.encode("utf-8")),
                         extractor="test", retrieved_utc="2026-12-02")]
    d["quotes"] = [dict(id="q1", source_id="S1", text=quote_text, pdf_page=page, role=role)]
    d["benchmark"]["source"] = "none"
    d["benchmark"]["source_quote_ids"] = []
    return d


class TestQuoteChecker(unittest.TestCase):
    TEXT = "Page one text.\fTHE CAT\nsat on  the mat today.\fLast page."

    def run_q(self, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_world(tmp, self.TEXT, **kw)
            return Q.verify_quotes(S.Claim.model_validate(d), tmp)[0]

    def test_exact_after_whitespace_normalization(self):
        # source has 'THE CAT' upper case: our quote must match case-sensitively
        r = self.run_q(quote_text="THE CAT sat on the mat today", page=2)
        self.assertTrue(r.ok, r.reason); self.assertEqual(r.pages, [2])

    def test_case_change_fails_and_is_named(self):
        r = self.run_q(quote_text="the cat sat on the mat today", page=2)
        self.assertFalse(r.ok); self.assertIn("letter case", r.reason)

    def test_one_word_changed_fails(self):
        r = self.run_q(quote_text="THE CAT sat on the rug today", page=2)
        self.assertFalse(r.ok); self.assertEqual(r.reason, "not found verbatim")

    def test_wrong_page_fails(self):
        r = self.run_q(quote_text="THE CAT sat on the mat today", page=3)
        self.assertFalse(r.ok); self.assertIn("not on the stated page", r.reason)

    def test_page_optional(self):
        r = self.run_q(quote_text="THE CAT sat on the mat today", page=None)
        self.assertTrue(r.ok)

    def test_text_hash_mismatch_fails_every_quote(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_world(tmp, self.TEXT, quote_text="THE CAT sat on the mat today", page=2)
            with open(os.path.join(tmp, "src", "s.txt"), "a", encoding="utf-8") as f:
                f.write("tampered")
            r = Q.verify_quotes(S.Claim.model_validate(d), tmp)[0]
        self.assertFalse(r.ok); self.assertIn("sha256 mismatch", r.reason)

    def test_missing_text_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_world(tmp, self.TEXT, quote_text="THE CAT sat on the mat today", page=2)
            os.remove(os.path.join(tmp, "src", "s.txt"))
            r = Q.verify_quotes(S.Claim.model_validate(d), tmp)[0]
        self.assertFalse(r.ok); self.assertIn("missing", r.reason)

    def test_pdf_hash_checked_when_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_world(tmp, self.TEXT, quote_text="THE CAT sat on the mat today", page=2)
            with open(os.path.join(tmp, "src", "s.pdf"), "wb") as f:
                f.write(b"pdfbytes")
            d["sources"][0].update(pdf_path="src/s.pdf", pdf_sha256=sha(b"pdfbytes"))
            self.assertTrue(Q.verify_quotes(S.Claim.model_validate(d), tmp)[0].ok)
            d["sources"][0]["pdf_sha256"] = sha(b"other")
            r = Q.verify_quotes(S.Claim.model_validate(d), tmp)[0]
        self.assertFalse(r.ok); self.assertIn("pdf sha256 mismatch", r.reason)


class TestInheritedCheck(unittest.TestCase):
    def world(self, tmp, line=2, tokens=None):
        body = "header\n| T1 | 0.17175 | [\u22120.31549, 1.00686] | 0.6953 |\nfooter\n"
        with open(os.path.join(tmp, "rep.md"), "w", encoding="utf-8", newline="") as f:
            f.write(body)
        d = raw()
        d["inherited_result"].update(source_file="rep.md", source_line=line, source_sha256=sha(body.encode("utf-8")),
                                     required_tokens=tokens or ["0.17175", "-0.31549", "1.00686", "0.6953"])
        return S.Claim.model_validate(d)

    def test_ok_with_unicode_minus_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(Q.verify_inherited(self.world(tmp), tmp), "")

    def test_wrong_number_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("tokens not on line", Q.verify_inherited(self.world(tmp, tokens=["0.99999"]), tmp))

    def test_wrong_line_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("tokens not on line", Q.verify_inherited(self.world(tmp, line=1), tmp))

    def test_line_out_of_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("beyond end", Q.verify_inherited(self.world(tmp, line=99), tmp))

    def test_file_changed_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self.world(tmp)
            with open(os.path.join(tmp, "rep.md"), "a", encoding="utf-8") as f:
                f.write("more")
            self.assertIn("sha256 mismatch", Q.verify_inherited(c, tmp))


class TestRealFaber(unittest.TestCase):
    def test_all_quotes_verbatim_on_stated_pages(self):
        c = S.load_claim(FABER)
        res = Q.verify_quotes(c, BASE)
        self.assertEqual(len(res), 16)
        self.assertTrue(all(r.ok for r in res), [(r.quote_id, r.reason) for r in res if not r.ok])

    def test_one_altered_word_in_a_real_quote_is_caught(self):
        d = raw(); d["quotes"][0]["text"] = "Buy when monthly price > 9-month SMA."
        r = Q.verify_quotes(S.Claim.model_validate(d), BASE)[0]
        self.assertFalse(r.ok)

    def test_inherited_result_matches_the_existing_report(self):
        self.assertEqual(Q.verify_inherited(S.load_claim(FABER), BASE), "")

    def test_provenance_hashes_match(self):
        self.assertEqual(Q.verify_provenance(S.load_claim(FABER), BASE), [])

    def test_full_check_passes(self):
        self.assertEqual(CHECK.run(FABER, BASE), [])

    def test_claim_card_is_in_sync_with_the_yaml(self):
        with open(CARD_FILE, encoding="utf-8", newline="") as f:
            on_disk = f.read().replace("\r\n", "\n")
        self.assertEqual(on_disk.rstrip("\n"), CARD.render(S.load_claim(FABER), BASE).rstrip("\n"))

    def test_card_says_not_frozen_and_zero_trials(self):
        t = CARD.render(S.load_claim(FABER), BASE)
        self.assertIn("NOT FROZEN", t); self.assertIn("0 new trials", t)

    def test_no_window_reaches_sealed_years(self):
        c = S.load_claim(FABER)
        self.assertLess(c.data_map.data_end, S.SEALED_FROM)
        self.assertLess(c.inherited_result.window_end, S.SEALED_FROM)


class TestDbGuard(unittest.TestCase):
    """Tests must FAIL LOUDLY if anything opens spine.db / calib.db / predictions.db for (possible) writing."""
    def test_guard_is_active_in_this_module(self):
        self.assertIs(sqlite3.connect, dbguard._guarded)

    def test_plain_open_of_protected_paths_raises_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("spine.db", "calib.db", "predictions.db"):
                p = os.path.join(d, name)
                dbguard.protect(p)
                self.addCleanup(dbguard.unprotect, p)
                with self.assertRaises(dbguard.DBWriteAttempt):
                    sqlite3.connect(p)
                self.assertFalse(os.path.exists(p))

    def test_a_temp_copy_named_spine_db_elsewhere_is_not_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            sqlite3.connect(os.path.join(d, "spine.db")).close()

    def test_relative_name_resolves_against_the_working_directory(self):
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(BASE)
        with self.assertRaises(dbguard.DBWriteAttempt):
            sqlite3.connect("spine.db")
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            sqlite3.connect("spine.db").close()
            os.chdir(old)

    def test_the_real_repo_databases_are_refused(self):
        for name in ("spine.db", "calib.db"):
            with self.assertRaises(dbguard.DBWriteAttempt):
                sqlite3.connect(os.path.join(BASE, name))

    def test_it_is_an_assertion_error_so_test_runners_flag_it(self):
        self.assertTrue(issubclass(dbguard.DBWriteAttempt, AssertionError))

    def test_uri_forms(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "spine.db")
            c = dbguard._orig(p); c.execute("create table t(x)"); c.commit(); c.close()
            dbguard.protect(p); self.addCleanup(dbguard.unprotect, p)
            uri = "file:" + p.replace("\\", "/")
            for bad in (uri, uri + "?mode=rw", uri + "?mode=rwc", uri + "?cache=shared"):
                with self.assertRaises(dbguard.DBWriteAttempt):
                    sqlite3.connect(bad, uri=True)
            uri = "file:///" + p.replace("\\", "/")          # Windows form file:///D:/...
            with self.assertRaises(dbguard.DBWriteAttempt):
                sqlite3.connect(uri, uri=True)
            for ok in (uri + "?mode=ro", uri + "?immutable=1"):
                sqlite3.connect(ok, uri=True).close()
            # uri given as the 7th positional argument
            with self.assertRaises(dbguard.DBWriteAttempt):
                sqlite3.connect(uri, 5.0, 0, "DEFERRED", True, None, True)

    def test_read_only_open_cannot_write(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "calib.db")
            c = dbguard._orig(p); c.execute("create table t(x)"); c.commit(); c.close()
            dbguard.protect(p); self.addCleanup(dbguard.unprotect, p)
            ro = sqlite3.connect("file:" + p.replace("\\", "/") + "?mode=ro", uri=True)
            with self.assertRaises(sqlite3.OperationalError):
                ro.execute("insert into t values (1)")
            ro.close()

    def test_other_names_and_memory_are_not_blocked(self):
        sqlite3.connect(":memory:").close()
        with tempfile.TemporaryDirectory() as d:
            sqlite3.connect(os.path.join(d, "scratch.db")).close()


class TestFingerprint(unittest.TestCase):
    def mk(self, d, rows):
        p = os.path.join(d, "x.db")
        c = dbguard._orig(p); c.execute("create table trial_log(a, b)")
        c.executemany("insert into trial_log values (?,?)", rows); c.commit(); c.close()
        return p

    def test_same_content_same_hash_order_independent_and_change_detected(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2, tempfile.TemporaryDirectory() as d3:
            a = FP.fingerprint(self.mk(d1, [(1, "x"), (2, "y")]), "trial_log")
            b = FP.fingerprint(self.mk(d2, [(2, "y"), (1, "x")]), "trial_log")
            c = FP.fingerprint(self.mk(d3, [(1, "x"), (2, "z")]), "trial_log")
            self.assertEqual(a, b)
            self.assertEqual(a[0], 2)
            self.assertNotEqual(a[1], c[1])

    def test_fingerprint_does_not_modify_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.mk(d, [(1, "x")])
            def digest():
                with open(p, "rb") as f:
                    return hashlib.sha256(f.read()).hexdigest()
            h = digest()
            FP.fingerprint(p, "trial_log")
            self.assertEqual(h, digest())


class TestRule11Conventions(unittest.TestCase):
    """The Faber claim's reading of A2/A3/A4/A6 against the code of frozen rule_11 (m01/tier1.py), run on MADE-UP numbers.
    No market data, no database, no trial. If any of these fails, the Faber link must become mapping_not_equivalent."""
    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np, pandas as pd
            from m01 import tier1
        except Exception as e:           # system python has no pyarrow: run with the venv python
            raise unittest.SkipTest("m01.tier1 not importable here (%s); run with venv\\Scripts\\python.exe" % e)
        cls.np, cls.pd, cls.T = np, pd, tier1

    def series(self, v):
        return self.pd.Series([float(x) for x in v], index=self.pd.period_range("2000-01", periods=len(v), freq="M"))

    def test_a2_current_month_is_in_the_average(self):
        # oldest close is huge: the average that includes the current month (last 10) is 1.05 -> signal ON;
        # the average of the 10 PREVIOUS closes is 1.9 -> signal would be OFF.
        v = [10] + [1] * 9 + [1.5, 1.5]
        pos = self.T.pos_sma(self.series(v), 10)
        self.assertEqual(pos.iloc[11], 1.0)      # position for month 11 comes from the close of month 10
        ex = self.series(v).shift(1).rolling(10, min_periods=10).mean()
        self.assertFalse(bool(self.series(v).iloc[10] > ex.iloc[10]))   # the other reading would say OFF

    def test_a3_equality_means_cash(self):
        pos = self.T.pos_sma(self.series([2.0] * 15), 10).dropna()
        self.assertGreater(len(pos), 0)
        self.assertTrue((pos == 0.0).all())

    def test_a4_index_is_total_return_compounded(self):
        m = self.series([0.01, -0.02]); r = self.series([0.001, 0.002])
        idx = self.T.total_index(m, r)
        self.assertAlmostEqual(idx.iloc[0], 1.011, places=12)
        self.assertAlmostEqual(idx.iloc[1], 1.011 * (1 - 0.02 + 0.002), places=12)

    def test_a6_signal_at_close_t_earns_month_t_plus_1(self):
        np = self.np
        idx = self.series(np.cumprod(1 + np.random.default_rng(0).normal(0.004, 0.04, 40)))
        pos = self.T.pos_sma(idx, 10)
        self.assertTrue(pos.iloc[:10].isna().all())          # needs 10 closes, then one more month to trade
        self.assertFalse(pos.iloc[10:].isna().any())
        for t in range(9, 39):
            ref = float(idx.iloc[t] > idx.iloc[t - 9:t + 1].mean())
            self.assertEqual(pos.iloc[t + 1], ref)
        idx2 = idx.copy(); idx2.iloc[-1] *= 5                # last close changes: its own position must not change
        self.assertEqual(self.T.pos_sma(idx2, 10).iloc[-1], pos.iloc[-1])
        m = self.series([0.02] * 3); rf = self.series([0.001] * 3)
        r, _ = self.T.strategy(self.series([1, 0, 1]), m, rf, 0.0)
        self.assertAlmostEqual(r.iloc[0], 0.021); self.assertAlmostEqual(r.iloc[1], 0.001)

    def test_the_faber_yaml_lists_exactly_these_conventions_as_equivalent(self):
        c = S.load_claim(FABER)
        self.assertEqual([x.id for x in c.rule_link.conventions_checked], ["A2", "A3", "A4", "A6"])
        self.assertTrue(all(x.equivalent for x in c.rule_link.conventions_checked))
        for x in c.rule_link.conventions_checked:
            cls, meth = x.executable_test.split(".")[-2:]
            self.assertTrue(hasattr(globals()[cls], meth), x.executable_test)


class TestMappingNotEquivalent(unittest.TestCase):
    def bad(self, mutate, msg):
        d = raw(); mutate(d)
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn(msg, str(cm.exception))

    def test_non_equivalent_convention_forces_mapping_not_equivalent(self):
        self.bad(lambda d: d["rule_link"]["conventions_checked"][0].update(equivalent=False), "mapping_not_equivalent")

    def test_mapping_not_equivalent_cannot_inherit(self):
        def m(d):
            d["rule_link"]["conventions_checked"][0]["equivalent"] = False
            d["rule_link"]["match_level"] = "mapping_not_equivalent"
        self.bad(m, "may NOT inherit")

    def test_mapping_not_equivalent_needs_a_real_difference(self):
        def m(d):
            d["rule_link"]["match_level"] = "mapping_not_equivalent"; d["rule_link"]["reuse_verdict_allowed"] = False; d.pop("inherited_result")
        self.bad(m, "at least one non-equivalent")

    def test_reuse_needs_conventions_checked(self):
        self.bad(lambda d: d["rule_link"].update(conventions_checked=[]), "conventions_checked")

    def test_convention_must_name_a_claim_ambiguity(self):
        self.bad(lambda d: d["rule_link"]["conventions_checked"][0].update(id="A99"), "not an ambiguity id")

    def test_valid_mapping_not_equivalent_claim_is_untested_on_the_card(self):
        d = raw()
        d["rule_link"]["conventions_checked"][0]["equivalent"] = False
        d["rule_link"].update(match_level="mapping_not_equivalent", reuse_verdict_allowed=False)
        d["rule_link"]["differences"].append("A2: the claim and rule_11 read the current month differently (made-up test case)")
        d.pop("inherited_result")
        c = S.Claim.model_validate(d)
        t = CARD.render(c, BASE)
        self.assertIn("**UNTESTED.**", t)
        self.assertIn("DIFFERENT", t)
        self.assertNotIn("Inherited result", t)


class TestAttribution(unittest.TestCase):
    def test_links_are_claude_recommendations_and_not_one_way(self):
        for path in (FABER, BUFFETT):
            rl = S.load_claim(path).rule_link
            self.assertEqual(rl.origin, "claude_recommendation", path)
            self.assertFalse(rl.one_way, path)
            self.assertFalse(rl.owner_approved, path)
            self.assertIn("Claude", rl.decided_by)


class TestBuffettSchemaRules(unittest.TestCase):
    def bad(self, mutate, msg):
        with open(BUFFETT, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        mutate(d)
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn(msg, str(cm.exception))

    def test_design_must_not_have_seen_returns(self):
        self.bad(lambda d: d["design"].update(returns_viewed_by_drafter=True), "no returns viewed")

    def test_design_window_cannot_reach_sealed_years(self):
        self.bad(lambda d: d["design"].update(window_end="2021-01", months=83), "sealed")

    def test_design_months_must_match_window(self):
        self.bad(lambda d: d["design"].update(months=81), "months")

    def test_untestable_part_must_say_what_would_make_it_testable(self):
        self.bad(lambda d: d["parts"][1].pop("needs"), "needs")

    def test_partly_testable_needs_both_kinds(self):
        def m(d):
            for p in d["parts"]:
                p["testability"] = "testable"
        self.bad(m, "at least one testable and one untestable")

    def test_part_quote_ids_must_exist(self):
        self.bad(lambda d: d["parts"][0].update(quote_ids=["zz"]), "unknown quote")


class TestRealBuffett(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = S.load_claim(BUFFETT)

    def test_full_check_passes(self):
        self.assertEqual(CHECK.run(BUFFETT, BASE), [])

    def test_all_seven_quotes_verbatim(self):
        res = Q.verify_quotes(self.c, BASE)
        self.assertEqual(len(res), 7)
        self.assertTrue(all(r.ok for r in res))

    def test_is_frozen_with_nothing_inherited(self):
        self.assertEqual(self.c.status, "frozen")
        self.assertTrue(self.c.freeze.owner_approved)
        self.assertEqual(self.c.freeze.approved_by, "t177u")
        self.assertIn("Europe/Bucharest", self.c.freeze.frozen_at)
        self.assertIsNone(self.c.inherited_result)
        self.assertEqual(self.c.rule_link.match_level, "none")
        self.assertFalse(self.c.rule_link.reuse_verdict_allowed)

    def test_card_is_in_sync_and_says_untested_and_no_returns_viewed(self):
        with open(BUFFETT_CARD, encoding="utf-8", newline="") as f:
            on_disk = f.read().replace("\r\n", "\n")
        t = CARD.render(self.c, BASE)
        self.assertEqual(on_disk.rstrip("\n"), t.rstrip("\n"))
        self.assertIn("**UNTESTED.**", t); self.assertIn("NO returns", t); self.assertIn("**FROZEN.**", t)
        self.assertNotIn("**DRAFT. NOT FROZEN.", t)
        self.assertIn("t177u", t)

    def test_testable_and_untestable_split(self):
        kinds = {p.id: p.testability for p in self.c.parts}
        self.assertEqual(kinds, {"P1": "testable", "P2": "untestable", "P3": "untestable"})
        self.assertIn("high-fee managers", next(p for p in self.c.parts if p.id == "P2").text)

    def test_no_benchmark_is_defined_and_ceiling_is_descriptive(self):
        self.assertTrue(self.c.benchmark.name.startswith("NONE DEFINED"))
        self.assertEqual(self.c.benchmark.source, "none")
        self.assertEqual(self.c.benchmark.source, "none")
        self.assertEqual(self.c.verdict_ceiling, "descriptive_only")

    def test_window_start_follows_the_letter_date_only(self):
        # first full month after the date printed in quote b7
        q = next(x for x in self.c.quotes if x.id == "b7").text
        dt = datetime.datetime.strptime(q, "%B %d, %Y")
        y, m = (dt.year + 1, 1) if dt.month == 12 else (dt.year, dt.month + 1)
        self.assertEqual(self.c.design.window_start, "%04d-%02d" % (y, m))
        self.assertEqual(self.c.design.window_end, "2020-12")
        self.assertEqual(self.c.design.months, 82)

    def test_design_is_fixed_and_counts_one_descriptive_trial(self):
        d = self.c.design
        self.assertTrue(d.fixed_before_any_data_run); self.assertFalse(d.returns_viewed_by_drafter)
        self.assertEqual(d.n_trials, 1)
        self.assertEqual([(x.id, x.kind) for x in d.trials], [("TR1", "descriptive")])
        rows = " ".join(d.sensitivity_rows)
        for s in ("2x", "4x", "0.00%", "0.10%", "monthly", "never"):
            self.assertIn(s, rows)
        self.assertIsNone(d.holm_family_id); self.assertIsNone(d.holm_family_size)
        self.assertIn("December", d.rebalance_execution); self.assertIn("No January-open fill", d.rebalance_execution)
        self.assertIn("reinvested", d.dividend_treatment); self.assertIn("No dividend cash sits in T-bills", d.dividend_treatment)
        self.assertIn("REPORT_t142u.md:119", d.fee_source); self.assertIn("NOT from the letter", d.fee_source)
        self.assertIn("NOT the S&P 500", d.equity_proxy)
        self.assertIn("NOT a debunking test", d.purpose_note)
        self.assertIn("owner", d.data_run_gate)

    def test_candidate_tags_t11_is_frozen_t9_is_not(self):
        tags = {ct.trick_id: ct for ct in self.c.candidate_tags}
        self.assertEqual(sorted(tags), ["T11", "T9"])
        self.assertFalse(tags["T9"].threshold_frozen); self.assertTrue(tags["T9"].missing)
        self.assertTrue(tags["T11"].threshold_frozen); self.assertTrue(tags["T11"].threshold)
        self.assertEqual(next(t.status for t in self.c.tricks if t.id == "T11"), "detected")
        self.assertEqual([t.status for t in self.c.tricks if t.id != "T11"], ["not_assessable"] * 12)

    def test_cost_model_matches_the_project_constants(self):
        self.assertEqual(self.c.cost_model.multiples, [1, 2, 4])
        try:
            from m01.config import COST_ONE_WAY
        except Exception as e:
            self.skipTest("m01.config not importable: %s" % e)
        self.assertAlmostEqual(self.c.cost_model.one_way_bps, COST_ONE_WAY * 1e4)
        with open(os.path.join(BASE, "m01", "v23_out", "REPORT_t142u.md"), encoding="utf-8") as f:
            line = f.read().split("\n")[118]
        self.assertIn("0.03%", line)

    def test_letter_really_is_silent_on_rebalancing(self):
        with open(os.path.join(BASE, self.c.sources[0].text_path), encoding="utf-8") as f:
            self.assertNotIn("rebalanc", f.read().lower())

    def test_no_window_reaches_sealed_years(self):
        self.assertLess(self.c.data_map.data_end, S.SEALED_FROM)
        self.assertLess(self.c.design.window_end, S.SEALED_FROM)


class TestDesignAndTagRules(unittest.TestCase):
    def load(self):
        with open(BUFFETT, encoding="utf-8") as f:
            return yaml.safe_load(f)

    def bad(self, mutate, msg):
        d = self.load(); mutate(d)
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn(msg, str(cm.exception))

    def test_a_row_without_its_own_headline_verdict_is_not_a_trial(self):
        def m(d):
            x = dict(d["design"]["trials"][0]); x.update(id="TR2", headline_verdict=False, cost_tier="2x")
            d["design"]["trials"].append(x); d["design"]["n_trials"] = 2
        self.bad(m, "sensitivity row, not a trial")

    def test_n_trials_must_match(self):
        self.bad(lambda d: d["design"].update(n_trials=3), "n_trials")

    def test_hypothesis_test_needs_a_holm_family(self):
        self.bad(lambda d: d["design"]["trials"][0].update(kind="hypothesis_test", holm_family="x", exclude_from_holm=False), "holm_family_id")

    def test_descriptive_trial_must_stay_out_of_holm(self):
        self.bad(lambda d: d["design"]["trials"][0].update(exclude_from_holm=False), "descriptive_only")
        self.bad(lambda d: d["design"]["trials"][0].update(holm_family="claims_allocation_v1"), "descriptive_only")

    def test_hypothesis_trial_cannot_be_excluded_from_holm(self):
        self.bad(lambda d: d["design"]["trials"][0].update(kind="hypothesis_test"), "cannot be excluded")

    def test_family_size_must_cover_its_tests(self):
        def m(d):
            d["design"]["trials"][0].update(kind="hypothesis_test", holm_family="claims_allocation_v1", exclude_from_holm=False)
            d["design"].update(holm_family_id="claims_allocation_v1", holm_family_size=0)
        self.bad(m, "holm_family_size")

    def test_no_tag_without_a_frozen_threshold(self):
        def m(d):
            d["candidate_tags"][1].update(threshold_frozen=False, threshold=None, missing=["x"])
            d["tricks"][10].update(status="detected", test_ref="T11_nmin_test", numbers="6 rebalances")
        self.bad(m, "threshold frozen before data")

    def test_candidate_tag_must_list_missing_thresholds(self):
        self.bad(lambda d: d["candidate_tags"][0].update(missing=[]), "missing thresholds")

    def test_candidate_tag_trigger_quote_must_exist(self):
        self.bad(lambda d: d["candidate_tags"][0].update(trigger_quote_ids=["zz"]), "unknown trigger quote")

    def test_frozen_threshold_must_be_written(self):
        self.bad(lambda d: d["candidate_tags"][0].update(threshold_frozen=True), "frozen threshold must be written")


class TestRule02Conventions(unittest.TestCase):
    """Financial Wisdom 200-day claim vs frozen rule_02 (m01/tier1.py), on MADE-UP daily numbers. No data, no DB, no trial."""
    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np, pandas as pd
            from m01 import tier1
        except Exception as e:
            raise unittest.SkipTest("m01.tier1 not importable here (%s); run with venv\\Scripts\\python.exe" % e)
        cls.np, cls.pd, cls.T = np, pd, tier1

    def days(self, v):
        return self.pd.Series([float(x) for x in v], index=self.pd.bdate_range("2001-01-01", periods=len(v)))

    def test_f1_band_is_zero(self):
        v = [100.0] * 199 + [100.0 * 1.001]            # close 0.1% above... its own average (which includes it)
        pos = self.T.pos_sma(self.days(v + [100.0]), 200)
        sma = sum(v) / 200
        self.assertGreater(v[-1], sma); self.assertLess(v[-1], sma * 1.01)   # inside a 1% band
        self.assertEqual(pos.iloc[200], 1.0)            # rule_02 is IN: no band

    def test_f2_daily_200_day(self):
        self.assertEqual(self.T.RULES["T2_BLL_SMA200d"][0], "daily")
        import inspect
        src = inspect.getsource(self.T.rule_returns)
        self.assertIn('pos = pos_sma(idx, 200)', src)

    def test_f3_fill_at_close_t(self):
        idx = self.days(np_cum(self.np, 260))
        pos = self.T.pos_sma(idx, 200)
        for t in range(199, 259):
            self.assertEqual(pos.iloc[t + 1], float(idx.iloc[t] > idx.iloc[t - 199:t + 1].mean()))
        m = self.days([0.01, 0.01]); rf = self.days([0.0001, 0.0001])
        r, _ = self.T.strategy(self.days([1, 0]), m, rf, 0.0)
        self.assertAlmostEqual(r.iloc[0], 0.0101); self.assertAlmostEqual(r.iloc[1], 0.0001)   # close-to-close, no open price used

    def test_f4_long_or_cash_never_short(self):
        pos = self.T.pos_sma(self.days(np_cum(self.np, 400)), 200).dropna()
        self.assertTrue(set(pos.unique()) <= {0.0, 1.0})

    def test_f5_rule_includes_today_claim_does_not(self):
        v = [1000.0] + [1.0] * 199 + [1.5, 1.5]
        pos = self.T.pos_sma(self.days(v), 200)
        self.assertEqual(pos.iloc[201], 1.0)            # rule: today's close is in the average -> IN
        prev = sum(v[0:200]) / 200                      # claim: 'previous 200 days' -> OUT
        self.assertFalse(v[200] > prev)

    def test_f6_rule_signal_is_on_total_return_index(self):
        import inspect
        self.assertIn('idx = total_index(day["mkt_rf"], day["rf"])', inspect.getsource(self.T.rule_returns))
        m = self.days([0.0, 0.0]); rf = self.days([0.0, 0.0])
        self.assertTrue((self.T.total_index(m, rf) == 1.0).all())


def np_cum(np, n):
    return np.cumprod(1 + np.random.default_rng(1).normal(0.0003, 0.01, n)) * 100


class TestRealFW(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = S.load_claim(FW)

    def test_full_check_passes(self):
        self.assertEqual(CHECK.run(FW, BASE), [])

    def test_nine_quotes_verbatim_at_their_timestamps(self):
        res = Q.verify_quotes(self.c, BASE)
        self.assertEqual(len(res), 9)
        self.assertTrue(all(r.ok and r.reason.startswith("verbatim at") for r in res), [(r.quote_id, r.reason) for r in res])

    def test_wrong_timestamp_is_caught(self):
        with open(FW, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["quotes"][0]["timestamp"] = "1:14"
        r = Q.verify_quotes(S.Claim.model_validate(d), BASE)[0]
        self.assertFalse(r.ok); self.assertIn("starts at 1:10", r.reason)

    def test_captions_need_a_timing_file(self):
        with open(FW, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["sources"][0].pop("timing_path")
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)

    def test_gate_failed_so_untested_and_nothing_inherited(self):
        rl = self.c.rule_link
        self.assertEqual(rl.linked_rule_id, "rule_02")
        self.assertEqual(rl.match_level, "mapping_not_equivalent")
        self.assertFalse(rl.reuse_verdict_allowed); self.assertIsNone(self.c.inherited_result)
        bad = sorted(x.id for x in rl.conventions_checked if not x.equivalent)
        self.assertEqual(bad, ["F5", "F6"])
        for x in rl.conventions_checked:
            cls, meth = x.executable_test.split(".")[-2:]
            self.assertTrue(hasattr(globals()[cls], meth), x.executable_test)

    def test_card_is_in_sync_and_warns_about_auto_captions(self):
        with open(FW_CARD, encoding="utf-8", newline="") as f:
            on_disk = f.read().replace("\r\n", "\n")
        t = CARD.render(self.c, BASE)
        self.assertEqual(on_disk.rstrip("\n"), t.rstrip("\n"))
        self.assertIn("**UNTESTED.**", t); self.assertIn("auto-generated captions", t); self.assertIn("DIFFERENT", t)

    def test_zero_trials_and_no_sealed_window(self):
        self.assertIsNone(self.c.design)
        self.assertLess(self.c.data_map.data_end, S.SEALED_FROM)


class TestDbCopyRedirect(unittest.TestCase):
    def test_redirect_points_spine_db_and_config_at_the_copies_and_can_be_undone(self):
        from bsd import guarded_run as G
        import spine_db, config
        old = (spine_db.DB, spine_db.connect.__defaults__, config.DB)
        def restore():
            spine_db.DB, spine_db.connect.__defaults__, config.DB = old
        self.addCleanup(restore)
        with tempfile.TemporaryDirectory() as d:
            sp, ca = os.path.join(d, "spine.db"), os.path.join(d, "calib.db")
            G.redirect({"spine.db": sp, "calib.db": ca})
            self.assertEqual(spine_db.DB, sp)
            self.assertEqual(spine_db.connect.__defaults__[0], sp)
            self.assertEqual(config.DB, ca)
        restore()
        self.assertEqual((spine_db.DB, spine_db.connect.__defaults__, config.DB), old)   # back to what it was before


class TestIntegrityScan(unittest.TestCase):
    def test_no_verdict_or_statistics_script_reads_the_audit_tables(self):
        from bsd import verify_db_integrity as V
        rd = V.readers(V.verdict_scripts(), set(V.AUDIT_TABLES) | {"trial_log"})
        for t in V.AUDIT_TABLES:
            self.assertNotIn(t, rd)
        self.assertIn("trial_log", rd)

    def test_reader_scan_and_streamed_hash(self):
        from bsd import verify_db_integrity as V
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "x.py")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write('q = "SELECT a FROM trial_log t JOIN gate_panel g"\nfrom os import path\n')
            hits = V.readers([f], {"trial_log", "gate_panel", "os"})
            self.assertEqual(sorted(hits), ["gate_panel", "os", "trial_log"])
            self.assertEqual(hits["trial_log"], ["%s:1" % f])

    def test_expected_trial_count_is_657(self):
        from bsd import verify_db_integrity as V
        self.assertEqual(V.EXPECTED_TRIALS, 657)
        n, h = FP.fingerprint(os.path.join(BASE, "spine.db"), "trial_log")   # read-only open
        self.assertEqual((n, h), (657, V.TRIAL_LOG_SHA))


class TestTrickThresholds(unittest.TestCase):
    """T11 is frozen (t177u); T9 and T12 stay draft. Pure functions; nothing here reads data."""
    def test_only_t11_is_frozen(self):
        self.assertFalse(TK.FROZEN)          # blanket flag: not every trick is frozen
        self.assertTrue(TK.T11_FROZEN)
        self.assertFalse(TK.T9_FROZEN)
        self.assertFalse(TK.T12_FROZEN)
        self.assertEqual(TK.T11_APPROVED_BY, "t177u")
        self.assertIn("Europe/Bucharest", TK.T11_FROZEN_AT)

    def test_frozen_t11_hash_matches_the_live_definition_and_the_record(self):
        """A silent change to the T11 numbers or the canonical text must fail this hash check."""
        payload = TK.t11_frozen_definition()
        h = hashlib.sha256(payload).hexdigest()
        self.assertEqual(h, TK.T11_SHA256)
        self.assertEqual(TK.T11_SHA256, "9005fb1daedd7fba91912fa849425ddb28d1f71bd8ecbec006d6e7017c0ef016")  # second pin
        with open(os.path.join(BASE, TK.T11_RECORD), encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual(rec["sha256"], TK.T11_SHA256)
        self.assertEqual(rec["approved_by"], "t177u")
        self.assertTrue(rec["owner_approved"])
        self.assertTrue(rec["one_way"])
        self.assertEqual(rec["definition_utf8"].encode("utf-8"), payload)
        self.assertEqual(rec["min_events"], TK.T11["min_events"])
        self.assertEqual(rec["min_months"], TK.T11["min_months"])
        self.assertIn("Europe/Bucharest", rec["frozen_at"])

    def test_changing_a_t11_number_would_break_the_hash(self):
        payload = TK.t11_frozen_definition()
        self.assertIn(b"min_events=30", payload)
        self.assertIn(b"min_months=120", payload)
        self.assertNotEqual(hashlib.sha256(payload.replace(b"min_events=30", b"min_events=29")).hexdigest(), TK.T11_SHA256)
        self.assertNotEqual(hashlib.sha256(payload.replace(b"min_months=120", b"min_months=119")).hexdigest(), TK.T11_SHA256)
        self.assertEqual(TK.T11, {"min_events": 30, "min_months": 120})

    def test_t9(self):
        self.assertFalse(TK.t9_triggers(None))
        self.assertFalse(TK.t9_triggers("same_class_proxy"))                    # Ken French vs S&P 500 is not a T9 trigger
        for kind in sorted(TK.T9_STRUCTURAL):
            self.assertTrue(TK.t9_triggers(kind), kind)
        with self.assertRaises(ValueError):
            TK.t9_triggers("unmeasured_tracking_error")

    def test_t11(self):
        self.assertTrue(TK.t11_triggers(6, 82, "periodic"))
        self.assertTrue(TK.t11_triggers(29, 500, "periodic"))
        self.assertFalse(TK.t11_triggers(30, 82, "periodic"))                   # periodic: the event floor decides
        self.assertTrue(TK.t11_triggers(2500, 60, "active"))                    # active: months floor also applies
        self.assertFalse(TK.t11_triggers(2500, 120, "active"))
        with self.assertRaises(ValueError):
            TK.t11_triggers(1, 1, "other")

    def test_t12_split_and_floor(self):
        self.assertIsNone(TK.t12_halves("2014-01", "2018-11"))                  # 59 months: skipped
        self.assertEqual(TK.t12_halves("2014-01", "2018-12"), (("2014-01", "2016-06"), ("2016-07", "2018-12")))   # 60 months
        self.assertEqual(TK.t12_halves("2014-03", "2020-12"), (("2014-03", "2017-07"), ("2017-08", "2020-12")))
        self.assertEqual(TK.t12_halves("2014-01", "2019-12")[0][1], "2016-12")
        h = TK.t12_halves("2014-02", "2020-12")                                  # 83 months: second half gets the extra month
        self.assertEqual((TK.months_between(*h[0]), TK.months_between(*h[1])), (41, 42))

    def test_t12_with_benchmark(self):
        self.assertTrue(TK.t12_triggers_with_benchmark(0.1, -0.1))
        self.assertTrue(TK.t12_triggers_with_benchmark(-0.1, 0.1))
        self.assertFalse(TK.t12_triggers_with_benchmark(0.1, 0.2))
        self.assertFalse(TK.t12_triggers_with_benchmark(0.0, -0.1))

    def test_t12_descriptive_proposal_was_dropped(self):
        self.assertFalse(hasattr(TK, "t12_descriptive_proposal"))

    def test_december_count_matches_an_independent_calendar_walk(self):
        def walk(start, end):
            y, m = map(int, start.split("-")); y1, m1 = map(int, end.split("-")); n = 0
            while (y, m) <= (y1, m1):
                n += (m == 12); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
            return n
        for a, b in [("2014-03", "2020-12"), ("2014-12", "2014-12"), ("2015-01", "2015-11"), ("1993-01", "2020-12")]:
            self.assertEqual(TK.december_closes(a, b), walk(a, b))
        self.assertEqual(TK.december_closes("2014-03", "2020-12"), 7)
        self.assertEqual(TK.december_rebalances_executed("2014-03", "2020-12"), 6)
        self.assertEqual(TK.december_rebalances_executed("2014-03", "2020-11"), 6)


class TestBuffettThresholdsAndPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = S.load_claim(BUFFETT)

    def test_rebalance_counts_from_the_calendar(self):
        d = self.c.design
        self.assertEqual((d.rebalance_events_calendar, d.rebalance_events_executed), (7, 6))
        self.assertIn("NOT traded", d.rebalance_execution)

    def test_trial_row_plan_never_writes_now_and_stays_out_of_holm(self):
        d = self.c.design
        self.assertEqual(d.trial_log_write, "only_when_run")
        self.assertIn("657 -> 658", d.trial_log_note); self.assertIn("descriptive_only", d.trial_log_note)
        tr = d.trials[0]
        self.assertEqual((tr.holm_family, tr.exclude_from_holm), ("descriptive_only", True))

    def test_draft_verdicts_come_from_the_functions_not_from_typed_text(self):
        d = self.c.design
        tags = {t.trick_id: t for t in self.c.candidate_tags}
        self.assertEqual(tags["T9"].would_trigger_now, TK.t9_triggers("same_class_proxy"))
        self.assertFalse(tags["T9"].would_trigger_now)
        self.assertEqual(tags["T11"].would_trigger_now, TK.t11_triggers(d.rebalance_events_executed, d.months, "periodic"))
        self.assertTrue(tags["T11"].would_trigger_now)
        self.assertNotIn("T12", tags)                                          # descriptive T12 proposal dropped
        t12 = next(x for x in self.c.tricks if x.id == "T12")
        self.assertEqual(t12.status, "not_assessable")
        self.assertIn("no benchmark", t12.not_checked_reason)
        self.assertGreaterEqual(d.months, TK.T12["min_months"])
        self.assertIsNotNone(TK.t12_halves(d.window_start, d.window_end))
        self.assertFalse(tags["T9"].threshold_frozen)
        self.assertTrue(tags["T11"].threshold_frozen)
        t11 = next(x for x in self.c.tricks if x.id == "T11")
        self.assertEqual(t11.status, "detected")

    def test_t9_trigger_quote_names_the_sp500_instrument(self):
        t9 = next(t for t in self.c.candidate_tags if t.trick_id == "T9")
        q = next(x for x in self.c.quotes if x.id == t9.trigger_quote_ids[0])
        self.assertIn("S&P 500", q.text)

    def test_better_than_high_fee_managers_stays_untestable(self):
        p2 = next(p for p in self.c.parts if p.id == "P2")
        self.assertEqual(p2.testability, "untestable")
        self.assertTrue(self.c.benchmark.name.startswith("NONE DEFINED"))

    def test_schema_rejects_wrong_calendar_counts(self):
        with open(BUFFETT, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["design"]["rebalance_events_calendar"] = 6
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)
        with open(BUFFETT, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["design"]["rebalance_events_executed"] = 7
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)

    def test_would_trigger_needs_evidence(self):
        with open(BUFFETT, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["candidate_tags"][0].pop("evidence")
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)


class TestWhisperAudioCheck(unittest.TestCase):
    """The 9 Financial Wisdom quotes against the AUDIO (Whisper clips). The audio itself is not in the repo."""
    @classmethod
    def setUpClass(cls):
        cls.c = S.load_claim(FW)
        q = cls.c.sources[0].quality
        with open(os.path.join(BASE, q.check_path), encoding="utf-8") as f:
            cls.r = json.load(f)

    @staticmethod
    def norm(s):
        s = s.lower().replace("&", " ").replace("-", " ").replace("'", "").replace("\u2019", "")
        s = re.sub(r"(\d),(\d{3})", r"\1 \2", s)
        return re.sub(r"[^a-z0-9 ]", " ", s).split()

    def test_quality_record_matches_the_check_file(self):
        q = self.c.sources[0].quality
        self.assertEqual(q.grade, "asr_audio_checked")
        self.assertEqual(q.audio_sha256, self.r["audio_sha256"])
        self.assertFalse(self.r["audio_committed"])
        self.assertEqual(len(q.models), len(self.r["models"]))
        for m, txt in zip(self.r["models"], q.models):
            self.assertIn(m["hf_revision"], txt); self.assertIn(m["faster_whisper"], txt)

    def test_every_quote_is_in_the_audio_for_both_models_except_the_name_spelling(self):
        quotes = {x.id: x.text for x in self.c.quotes}
        for m in self.r["models"]:
            self.assertEqual(sorted(c["quote_id"] for c in m["clips"]), sorted(quotes))
            for c in m["clips"]:
                qw, ww = self.norm(quotes[c["quote_id"]]), self.norm(c["whisper_text"])
                sm = difflib.SequenceMatcher(a=qw, b=ww, autojunk=False)
                bad = [(t, qw[i1:i2], ww[j1:j2]) for t, i1, i2, j1, j2 in sm.get_opcodes() if t in ("replace", "delete")]
                if c["quote_id"] == "f7":
                    self.assertEqual(bad, [("replace", ["faber"], ["farber"])], m["model"])
                else:
                    self.assertEqual(bad, [], (m["model"], c["quote_id"]))

    def test_no_audio_file_is_committed(self):
        for root, _, files in os.walk(os.path.join(BASE, "bsd")):
            for fn in files:
                self.assertNotIn(os.path.splitext(fn)[1].lower(), (".m4a", ".mp3", ".wav", ".webm", ".opus", ".mp4"), fn)

    def test_check_file_hash_is_enforced(self):
        with open(FW, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["sources"][0]["quality"]["check_sha256"] = "0" * 64
        r = Q.verify_quotes(S.Claim.model_validate(d), BASE)
        self.assertTrue(all((not x.ok) and "audio-check sha256 mismatch" in x.reason for x in r))

    def test_asr_audio_checked_needs_its_evidence_and_asr_needs_a_quality(self):
        with open(FW, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["sources"][0]["quality"]["models"] = []
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)
        with open(FW, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["sources"][0].pop("quality")
        with self.assertRaises(ValidationError):
            S.Claim.model_validate(d)

    def test_card_shows_the_audio_check(self):
        t = CARD.render(self.c, BASE)
        self.assertIn("ASR AUDIO CHECKED", t); self.assertIn("medium.en", t); self.assertIn("Farber", t)
        self.assertNotIn("[UNVERIFIED against the audio]", t)
        self.assertIn("a29b04bd15381511a9af671baec01072039215e3", t)
        self.assertIn("d1d751a5f8271d482d14ca55d9e2deeebbae577f", t)
        for q in self.c.quotes:
            self.assertIsNotNone(q.timestamp_end)
            self.assertIn("at %s-%s" % (q.timestamp, q.timestamp_end), t)




class TestRendererAndHierarchy(unittest.TestCase):
    """Every applicable trick prints as DETECTED / NOT DETECTED / NOT CHECKED: <reason>. Benchmark source is a fixed enum."""
    BADGE = re.compile(r"^- T\d+ \S+: (DETECTED \(.+\)|NOT DETECTED \(tested, threshold not crossed\)|NOT CHECKED: .+)$")

    def test_every_claim_prints_all_thirteen_tricks_and_none_is_omitted(self):
        for path, card in ((FABER, CARD_FILE), (BUFFETT, BUFFETT_CARD), (FW, FW_CARD)):
            c = S.load_claim(path)
            text = CARD.render(c, BASE)
            lines = [ln for ln in text.splitlines() if ln.startswith("- T") and " T" in ln[:6] or ln.startswith("- T")]
            # checklist lines only: those matching the badge pattern
            badges = [ln for ln in text.splitlines() if self.BADGE.match(ln)]
            self.assertEqual(len(badges), 13, path)
            self.assertEqual([ln.split()[1] if False else ln[2:ln.index(":")].split()[0] for ln in badges], list(S.TRICKS))
            self.assertEqual(badges, CARD.render_tricks(c))

    def test_schema_fails_if_a_trick_lacks_a_status_or_a_not_checked_reason(self):
        d = raw()
        d["tricks"][0].pop("status")
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("status", str(cm.exception).lower())
        d = raw()
        d["tricks"][2].pop("not_checked_reason", None)
        # T3 on Faber now has a reason; removing it must fail
        if "not_checked_reason" in d["tricks"][2]:
            d["tricks"][2]["not_checked_reason"] = ""
        else:
            d["tricks"][2]["status"] = "not_assessable"
            d["tricks"][2].pop("not_checked_reason", None)
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("not_checked_reason", str(cm.exception))

    def test_detected_without_numbers_fails(self):
        d = raw()
        d["tricks"][0].update(status="detected", test_ref="T1_test_v1")
        d["candidate_tags"] = [{"trick_id": "T1", "trigger_quote_ids": ["q11"], "threshold_frozen": True,
                                "threshold": "made-up", "proposal": "test"}]
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("numbers", str(cm.exception))

    def test_claimant_quote_needs_a_real_quote_id(self):
        d = raw()
        d["benchmark"]["source_quote_ids"] = ["q99"]
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("unknown quote", str(cm.exception))
        d = raw(); d["benchmark"]["source"] = "claimant_quote"; d["benchmark"]["source_quote_ids"] = []
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("source_quote_ids", str(cm.exception))

    def test_tester_default_rf_on_a_risky_claim_prints_the_caveat(self):
        d = raw()
        d["benchmark"].update(source="tester_default_rf", source_quote_ids=[], asset_risk="risky_or_equity_heavy",
                              name="3-month T-bills", description="fallback")
        c = S.Claim.model_validate(d)
        text = CARD.render(c, BASE)
        self.assertIn("Caveat: %s." % S.RF_CAVEAT, text)
        self.assertEqual(S.RF_CAVEAT, "beating T-bills does not show it beats holding the asset")
        # Buffett does not use this fallback, so its card must not print the caveat
        self.assertNotIn("Caveat: %s." % S.RF_CAVEAT, CARD.render(S.load_claim(BUFFETT), BASE))

    def test_buffett_proxy_note_is_the_exact_required_wording(self):
        c = S.load_claim(BUFFETT)
        self.assertEqual(c.data_map.proxy_status, "unverified_in_repo")
        self.assertEqual(c.data_map.data_notes, [TK.PROXY_NOTE_KF_VS_SP500_FUND])
        text = CARD.render(c, BASE)
        self.assertIn(TK.PROXY_NOTE_KF_VS_SP500_FUND, text)
        self.assertIn("Proxy status: **unverified_in_repo**.", text)
        self.assertEqual(c.benchmark.source, "none")

    def test_unverified_proxy_without_notes_fails(self):
        d = raw()
        d["data_map"]["proxy_status"] = "unverified_in_repo"
        d["data_map"]["data_notes"] = []
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("data_notes", str(cm.exception))




class TestBuffettT11Calendar(unittest.TestCase):
    """Pre-registered test for Buffett T11. Calendar counts only; no returns, no database, no data run."""
    def test_t11_is_detected_from_the_calendar_count(self):
        c = S.load_claim(BUFFETT)
        d = c.design
        self.assertEqual((d.rebalance_events_calendar, d.rebalance_events_executed, d.months), (7, 6, 82))
        self.assertTrue(TK.t11_triggers(d.rebalance_events_executed, d.months, "periodic"))
        t11 = next(x for x in c.tricks if x.id == "T11")
        self.assertEqual(t11.status, "detected")
        self.assertIn("6 traded December rebalances", t11.numbers)
        self.assertIn("82 months", t11.numbers)
        self.assertEqual(t11.test_ref, "bsd.test_bsd.TestBuffettT11Calendar.test_t11_is_detected_from_the_calendar_count")
        self.assertIn("- T11 small_sample: DETECTED (6 traded December rebalances, 82 months (periodic))", CARD.render(c, BASE))


class TestBuffettFreeze(unittest.TestCase):
    """The Buffett YAML and card are frozen (t177u). Later edits must fail the hash check."""
    YAML_SHA = "b5fecb3a5a0a60b0eb8ca92d307a94a4f024f9e3f664668b45cf94d14c512e6a"
    CARD_SHA = "6c75cf6b9fa1fd44a3b9ae1f118ea7452e68ae3a927ff9b90b0497428110fb89"

    def test_hashes_match_the_governance_record_and_the_second_pin(self):
        c = S.load_claim(BUFFETT)
        self.assertEqual(CHECK.run(BUFFETT, BASE), [])
        self.assertEqual(FZ.verify_claim_freeze(c, BUFFETT, BASE), [])
        self.assertEqual(FZ.sha256_file(BUFFETT), self.YAML_SHA)
        self.assertEqual(FZ.sha256_file(BUFFETT_CARD), self.CARD_SHA)
        with open(os.path.join(BASE, c.freeze.record_path), encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual(rec["yaml_sha256"], self.YAML_SHA)
        self.assertEqual(rec["card_sha256"], self.CARD_SHA)
        self.assertEqual(rec["approved_by"], "t177u")
        self.assertTrue(rec["owner_approved"])
        self.assertEqual(rec["t11_sha256"], TK.T11_SHA256)

    def test_editing_the_frozen_yaml_or_card_fails_the_hash_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("bsd/claims/buffett_90_10.yaml", "bsd/CLAIM_CARD_buffett.md", "bsd/frozen/buffett_90_10_t177u.json"):
                dest = os.path.join(tmp, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(os.path.join(BASE, rel), "rb") as f: data = f.read()
                if rel.endswith(".yaml"):
                    data = data + b"\n# later edit\n"
                open(dest, "wb").write(data)
            c = S.load_claim(os.path.join(tmp, "bsd", "claims", "buffett_90_10.yaml"))
            problems = FZ.verify_claim_freeze(c, os.path.join(tmp, "bsd", "claims", "buffett_90_10.yaml"), tmp)
            self.assertTrue(any("YAML sha256 mismatch" in p for p in problems), problems)
            # card edit
            with open(os.path.join(tmp, "bsd", "claims", "buffett_90_10.yaml"), "wb") as f:
                f.write(open(os.path.join(BASE, "bsd", "claims", "buffett_90_10.yaml"), "rb").read())
            with open(os.path.join(tmp, "bsd", "CLAIM_CARD_buffett.md"), "ab") as f:
                f.write(b"\n# later edit\n")
            c = S.load_claim(os.path.join(tmp, "bsd", "claims", "buffett_90_10.yaml"))
            problems = FZ.verify_claim_freeze(c, os.path.join(tmp, "bsd", "claims", "buffett_90_10.yaml"), tmp)
            self.assertTrue(any("card sha256 mismatch" in p for p in problems), problems)

    def test_an_unfrozen_trick_cannot_be_marked_threshold_frozen(self):
        with open(BUFFETT, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        d["candidate_tags"][0].update(threshold_frozen=True, threshold="made-up T9 freeze")
        with self.assertRaises(ValidationError) as cm:
            S.Claim.model_validate(d)
        self.assertIn("not frozen in bsd/tricks.py", str(cm.exception))

    def test_faber_and_fw_are_not_frozen(self):
        self.assertEqual(S.load_claim(FABER).status, "draft_linked")
        self.assertIsNone(S.load_claim(FABER).freeze)
        self.assertEqual(S.load_claim(FW).status, "draft")
        self.assertIn("NOT FROZEN", CARD.render(S.load_claim(FABER), BASE))
        self.assertIn("NOT FROZEN", CARD.render(S.load_claim(FW), BASE))


class TestRunTestsBat(unittest.TestCase):
    """run_tests.bat (owner-approved edit t172u) must run every suite through the DB-copy guard and nothing else."""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(BASE, "run_tests.bat"), encoding="ascii") as f:
            cls.t = f.read()
        cls.calls = [l for l in cls.t.splitlines() if l.startswith('"%PY%"')]

    def test_all_suites_go_through_guarded_run_on_copies(self):
        self.assertEqual(len(self.calls), 2)
        for l in self.calls:
            self.assertIn("-m bsd.guarded_run --db-copy ", l)
        self.assertNotRegex(self.t, r"(?m)^python ")                      # no direct, unguarded call

    def test_every_original_suite_and_bsd_are_still_run_exactly_once(self):
        targets = [w for l in self.calls for w in l.split("--db-copy ", 1)[1].split(" >>")[0].split()]
        want = ["test_spine.py", "test_draft_v15.py", "test_slice1a.py", "test_slice1b.py", "test_ct.py", "test_v18.py", "test_governance.py",
                "m01.test_m01", "m01.test_lw_sharpe", "m01.test_t114u", "m01.test_partition_guard", "m01.test_k1_cost", "m01.test_placebo_v2",
                "m01.test_placebo_v21", "m01.test_placebo_v22", "m01.test_step4", "m01.test_v23", "bsd.test_bsd"]
        self.assertEqual(sorted(targets), sorted(want))

    def test_draft_spec_env_is_only_set_around_the_draft_suite(self):
        lines = self.t.splitlines()
        i = next(k for k, l in enumerate(lines) if l.startswith("set CALIB_DRAFT_SPEC=%~dp0"))
        self.assertIn("test_draft_v15.py", lines[i + 1]); self.assertEqual(lines[i + 2], "set CALIB_DRAFT_SPEC=")
        self.assertEqual(sum(1 for l in lines if "CALIB_DRAFT_SPEC" in l and l.startswith("set")), 2)

    def test_fail_exit_code_log_and_documentation_kept(self):
        self.assertIn("exit /b %FAIL%", self.t); self.assertIn("run_tests_log.txt", self.t)
        self.assertIn("owner-approved", self.t)
        self.assertIn("run_tests.bat.bak_t172u", self.t)


if __name__ == "__main__":
    unittest.main()