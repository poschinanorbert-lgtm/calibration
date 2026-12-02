"""Tests for the claim form and quote checker (stdlib unittest). Run from the repo root: python -m unittest -v bsd.test_bsd
Synthetic sources live in temp dirs. A few tests read the real Faber files (all committed in bsd/) and the existing report."""
import copy, hashlib, os, tempfile, unittest
import yaml
from pydantic import ValidationError
from bsd import quotes as Q, schema as S, card as CARD, check as CHECK

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FABER = os.path.join(BASE, "bsd", "claims", "faber_10m_sma_timing.yaml")
CARD_FILE = os.path.join(BASE, "bsd", "CLAIM_CARD_faber.md")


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
        self.bad(lambda d: d.update(status="frozen"))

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
        d = raw(); d["tricks"][0].update(status="detected", test_ref="T1_test_v1")
        S.Claim.model_validate(d)                                   # allowed once a test is named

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


if __name__ == "__main__":
    unittest.main()