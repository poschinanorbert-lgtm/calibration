"""Tests for DRAFT spec v1.5 items 1 (re-fetch revision rule) and 6 (exclusion_applied audit).
Run with env CALIB_DRAFT_SPEC=FROZEN_SPEC_DRAFT_v1.5.yaml (run_draft_v15_tests.bat does this)."""
import os, sqlite3, unittest
import pandas as pd
import spine_db as S
import draft_v15 as D

DRAFT = os.path.join(S.BASE, "FROZEN_SPEC_DRAFT_v1.5.yaml")


def px(rows):
    return pd.DataFrame(rows, columns=["Date", "Close", "Adj Close"])


BASE_PX = [("2024-01-02", 100.0, 90.0), ("2024-01-03", 101.0, 91.0), ("2024-01-04", 102.0, 92.0)]


class TestRevisionRule(unittest.TestCase):
    def cmp(self, new, osp=(), nsp=(), od=(), nd=(), fz="2024-01-04", old=BASE_PX):
        return D.revision_compare(px(old), px(new), list(osp), list(nsp), list(od), list(nd), fz)

    def test_identical_is_match(self):
        self.assertEqual(self.cmp(BASE_PX)["status"], "match")

    def test_incomplete_day_and_adjclose_drift_ignored(self):
        new = [(d, c, a * 1.001) for d, c, a in BASE_PX] + [("2024-01-05", 50.0, 50.0)]   # AdjClose drift + live bar
        r = self.cmp(new)
        self.assertEqual(r["status"], "match", r)

    def test_close_change_threshold(self):
        small = [("2024-01-02", 100.005, 90.0)] + BASE_PX[1:]        # 5e-5 relative -> not a revision
        big = [("2024-01-02", 100.02, 90.0)] + BASE_PX[1:]           # 2e-4 relative -> revision
        self.assertEqual(self.cmp(small)["status"], "match")
        r = self.cmp(big)
        self.assertEqual(r["status"], "revised")
        self.assertEqual([e["kind"] for e in r["events"]], ["close_revised"])

    def test_new_split_after_frozen_max_is_one_expected_event(self):
        new = [(d, c / 2, a / 2) for d, c, a in BASE_PX]               # Yahoo re-scales history after a 2:1 split
        r = self.cmp(new, nsp=[("2024-01-08", 2.0)])
        self.assertEqual(r["status"], "match", r)
        self.assertEqual([e["kind"] for e in r["events"]], ["new_split_expected"])

    def test_split_on_frozen_date_is_revision(self):
        new = [("2024-01-02", 50.0, 45.0)] + BASE_PX[1:]
        r = self.cmp(new, nsp=[("2024-01-03", 2.0)])
        self.assertEqual(r["status"], "revised")
        self.assertIn("split_changed_on_frozen_date", [e["kind"] for e in r["events"]])

    def test_dividend_added_or_changed_on_frozen_date(self):
        self.assertEqual(self.cmp(BASE_PX, od=[("2024-01-03", 0.5)], nd=[("2024-01-03", 0.5)])["status"], "match")
        self.assertEqual(self.cmp(BASE_PX, nd=[("2024-01-03", 0.5)])["status"], "revised")
        self.assertEqual(self.cmp(BASE_PX, od=[("2024-01-03", 0.5)], nd=[("2024-01-03", 0.51)])["status"], "revised")
        self.assertEqual(self.cmp(BASE_PX, nd=[("2024-01-10", 0.5)])["status"], "match")   # after frozen max: not historical

    def test_real_ko_refetch_under_draft_rule(self):
        con = S.connect()
        r = D.refetch_check_v15(con, "KO", "2026-11-30")
        print("\n  KO draft-v1.5 re-fetch: status %s, frozen max %s, %d dates compared, max unsplit Close rel diff %.3e, "
              "events %s, snapshot %s" % (r["status"], r["frozen_max_date"], r["n_compared"], r["max_close_rel"],
                                          r["events"][:5], r["new_snapshot"]))
        self.assertIn(r["status"], ("match", "revised"))      # either is acceptable if logged; the value is reported


class TestExclusionAudit(unittest.TestCase):
    def test_inactive_without_draft(self):
        old = os.environ.pop("CALIB_DRAFT_SPEC", None)
        try:
            c = sqlite3.connect(":memory:")
            self.assertEqual(D.log_exclusions_applied(c, [("KO", "2001-09-12", 0.18, "x")]), 0)
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='exclusion_applied'").fetchone())
            c.close()
        finally:
            if old:
                os.environ["CALIB_DRAFT_SPEC"] = old

    def test_exclusion_applied_logged_with_spec_hash(self):
        con = S.connect()
        before = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='exclusion_applied'").fetchone()[0]
        n0 = con.execute("SELECT COUNT(*) FROM exclusion_applied").fetchone()[0] if before else 0
        S.log_dividend_checks(con, "KO")
        rows = con.execute("SELECT run_utc, ticker, raw_date, amount, spec_hash FROM exclusion_applied ORDER BY rowid DESC LIMIT 1").fetchall()
        n1 = con.execute("SELECT COUNT(*) FROM exclusion_applied").fetchone()[0]
        print("\n  exclusion_applied newest row: %s (rows %d -> %d)" % (rows[0], n0, n1))
        self.assertEqual(n1 - n0, 1)
        self.assertEqual(rows[0][1:4], ("KO", "2001-09-12", 0.18))
        self.assertEqual(rows[0][4], S.sha256_file(S.SPEC))

    def test_draft_refuses_wrong_base(self):
        import tempfile, shutil
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "draft.yaml")
            with open(DRAFT, encoding="utf-8") as f:
                txt = f.read().replace(S.sha256_file(S.SPEC), "0" * 64)
            with open(p, "w", encoding="utf-8") as f:
                f.write(txt)
            old = os.environ.get("CALIB_DRAFT_SPEC")
            os.environ["CALIB_DRAFT_SPEC"] = p
            try:
                with self.assertRaises(RuntimeError):
                    D.draft_spec()
            finally:
                os.environ["CALIB_DRAFT_SPEC"] = old or DRAFT


if __name__ == "__main__":
    os.environ.setdefault("CALIB_DRAFT_SPEC", DRAFT)
    S.require_frozen_spec()
    unittest.main(verbosity=2)
