"""t114u: confirm the code matches the owner-approved edge cases/defaults (decisions/DR-M0.1.md section 9).
Pure-function checks on m01/verdict.py; no data."""
import unittest
from m01 import verdict as V, config as K

FC = dict(kind="treynor_mazuy", estimate=0.2, ci_low=0.05)
BASE = dict(rule_type="timing", usable_months=120, point_estimate=0.3, ci_low=0.05, ci_high=0.6, fdr_q=0.01, mde=0.05)


def v(**kw):
    d = dict(BASE); d.update(kw)
    return V.verdict(**d)


class TestOwnerApprovedT114u(unittest.TestCase):
    def test_fail_iff_ci_high_below_sesoi_tie_falls_to_underpowered(self):
        self.assertEqual(K.SESOI_DSR_ANNUAL, 0.10)
        self.assertEqual(v(ci_low=-0.3, ci_high=0.0999999, point_estimate=-0.1)["verdict"], "fail")
        r = v(ci_low=-0.3, ci_high=0.10, point_estimate=-0.1, factor_check=FC)
        self.assertEqual((r["verdict"], r["step"]), ("underpowered", 5))

    def test_pass_requires_strict_q(self):
        self.assertEqual(v(fdr_q=0.0999999, factor_check=FC)["verdict"], "pass")
        r = v(fdr_q=0.10, factor_check=FC)
        self.assertEqual((r["verdict"], r["step"]), ("underpowered", 5))

    def test_missing_factor_check_on_pass_candidate_is_hard_error(self):
        for rt, extra in (("timing", {}), ("industry", dict(leg_breadth_median=10)),
                          ("single_stock", dict(leg_breadth_median=20, leg_breadth_p10=10))):
            with self.assertRaises(ValueError):
                v(rule_type=rt, factor_check=None, **extra)

    def test_single_stock_default_check_is_factor_plus_umd(self):
        # The code carries only the check label; the factor set (Mkt-RF, SMB, HML, RMW + UMD) is recorded in DR-M0.1 s9.
        self.assertEqual(V.FACTOR_KINDS["single_stock"], ("factor_umd_alpha",))
        ok = dict(rule_type="single_stock", leg_breadth_median=20, leg_breadth_p10=10)
        self.assertEqual(v(factor_check=dict(kind="factor_umd_alpha", estimate=0.1, ci_low=0.01), **ok)["verdict"], "pass")
        with self.assertRaises(ValueError):
            v(factor_check=dict(kind="treynor_mazuy", estimate=0.1, ci_low=0.01), **ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
