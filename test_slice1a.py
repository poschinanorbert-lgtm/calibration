"""Slice 1A tests: GrossProfit / LongTermDebt rules (synthetic), ticker rules (synthetic), and known-answer tests against
3 real 10-K filings (values extracted from each filing's own XBRL instance + HTML by kat_10k_fetch.py, not companyfacts)."""
import os, json, zipfile, unittest
import spine_db as S
import xbrl_items as X
import ticker_recovery as T

A, END, START = "0000000000-24-000001", "2023-12-31", "2023-01-01"


def fact(val, accn=A, start=START, end=END, form="10-K"):
    d = dict(val=val, accn=accn, end=end, form=form)
    if start:
        d["start"] = start
    return d


def facts(**tags):
    return {"us-gaap": {t: {"units": {"USD": v}} for t, v in tags.items()}}


class TestGrossProfit(unittest.TestCase):
    def test_direct_first(self):
        r = X.gross_profit(facts(GrossProfit=[fact(40)], Revenues=[fact(100)], CostOfRevenue=[fact(70)]), A, END)
        self.assertEqual((r["gp"], r["gp_source"]), (40, "direct"))

    def test_computed_same_accession_and_period(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostOfRevenue=[fact(70)]), A, END)
        self.assertEqual((r["gp"], r["gp_source"], r["revenue_tag"], r["cogs_tag"]), (30, "computed", "Revenues", "CostOfRevenue"))

    def test_cogs_order(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostOfRevenue=[fact(70)], CostOfGoodsAndServicesSold=[fact(60)], CostOfGoodsSold=[fact(50)]), A, END)
        self.assertEqual((r["cogs_tag"], r["gp"]), ("CostOfGoodsAndServicesSold", 40))

    def test_never_costs_and_expenses(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostsAndExpenses=[fact(70)]), A, END)
        self.assertEqual((r["gp"], r["gp_source"]), (None, "null"))

    def test_period_mismatch_null(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostOfRevenue=[fact(70, start="2023-01-02")]), A, END)
        self.assertEqual((r["gp"], r["gp_reason"]), (None, "revenue_cogs_period_mismatch"))

    def test_other_accession_not_used(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostOfRevenue=[fact(70, accn="0000000000-24-000002")]), A, END)
        self.assertIsNone(r["gp"])

    def test_negative_cogs_flag_null_no_flip(self):
        r = X.gross_profit(facts(Revenues=[fact(100)], CostOfRevenue=[fact(-70)]), A, END)
        self.assertEqual((r["gp"], r["flags"]), (None, ["negative_cogs"]))

    def test_negative_revenue_nulls_direct_too(self):
        r = X.gross_profit(facts(Revenues=[fact(-100)], GrossProfit=[fact(10)]), A, END)
        self.assertEqual((r["gp"], r["gp_reason"]), (None, "negative_revenue"))

    def test_gp_bounds(self):
        self.assertIsNone(X.gross_profit(facts(Revenues=[fact(100)], GrossProfit=[fact(101)]), A, END)["gp"])
        self.assertIsNone(X.gross_profit(facts(Revenues=[fact(100)], GrossProfit=[fact(-101)]), A, END)["gp"])
        self.assertEqual(X.gross_profit(facts(Revenues=[fact(100)], GrossProfit=[fact(-100)]), A, END)["gp"], -100)

    def test_ambiguous_does_not_fall_through(self):
        r = X.gross_profit(facts(Revenues=[fact(100), fact(90)], SalesRevenueNet=[fact(100)], CostOfRevenue=[fact(70)]), A, END)
        self.assertIsNone(r["gp"])

    def test_quarter_duration_ignored(self):
        r = X.gross_profit(facts(GrossProfit=[fact(10, start="2023-10-01")]), A, END)
        self.assertEqual(r["gp_source"], "null")


def inst(val, accn=A):
    return fact(val, accn=accn, start=None)


class TestDebt(unittest.TestCase):
    def test_total_first_no_sum(self):
        r = X.debt(facts(LongTermDebt=[inst(50)], LongTermDebtNoncurrent=[inst(40)], LongTermDebtCurrent=[inst(10)],
                         LongTermDebtAndCapitalLeaseObligations=[inst(5)]), A, END)
        self.assertEqual((r["ltd"], r["ltd_tag"], r["debt_basis"]), (50, "LongTermDebt", "total"))

    def test_parts_when_current_reported(self):
        r = X.debt(facts(LongTermDebtNoncurrent=[inst(40)], LongTermDebtCurrent=[inst(10)]), A, END)
        self.assertEqual((r["ltd"], r["debt_basis"]), (50, "total_from_parts"))

    def test_noncurrent_only(self):
        r = X.debt(facts(LongTermDebtNoncurrent=[inst(40)]), A, END)
        self.assertEqual((r["ltd"], r["debt_basis"]), (40, "noncurrent_only"))

    def test_capital_lease_tag_cutoff(self):
        pre = X.debt(facts(LongTermDebtAndCapitalLeaseObligations=[inst(30, )], OperatingLeaseLiability=[inst(5)]), A, END)
        self.assertEqual((pre["ltd"], pre["debt_basis"]), (None, None))          # 2023-12-31 > cutoff and operating lease present -> skipped
        self.assertTrue(pre["debt_reason"].startswith("dcl_skipped_operating_lease_present"))
        ok = X.debt(facts(LongTermDebtAndCapitalLeaseObligations=[inst(30)]), A, END)
        self.assertEqual((ok["ltd"], ok["debt_basis"]), (30, "noncurrent_incl_capital_lease"))   # no operating-lease tag
        e = "2017-12-31"
        old = X.debt(facts(LongTermDebtAndCapitalLeaseObligations=[dict(val=30, accn=A, end=e, form="10-K")],
                           OperatingLeaseLiability=[dict(val=5, accn=A, end=e, form="10-K")]), A, e)
        self.assertEqual(old["debt_basis"], "noncurrent_incl_capital_lease")                     # before cutoff

    def test_delta_lev_allowed(self):
        for arm in X.ARMS:
            self.assertTrue(X.delta_lev_allowed("total", "total", arm))
            self.assertFalse(X.delta_lev_allowed("total", "noncurrent_only", arm))
            self.assertFalse(X.delta_lev_allowed(None, "total", arm))
        w, wo = "with_imputed_zero", "without_imputed_zero"
        self.assertTrue(X.delta_lev_allowed("noncurrent_only", "imputed_zero", w))
        self.assertTrue(X.delta_lev_allowed("imputed_zero", "imputed_zero", w))
        self.assertTrue(X.delta_lev_allowed("imputed_zero", "total", w))       # patch 1c: zero->real only in the with arm
        self.assertFalse(X.delta_lev_allowed("imputed_zero", "total", wo))
        self.assertFalse(X.delta_lev_allowed("noncurrent_only", "imputed_zero", wo))
        self.assertFalse(X.delta_lev_allowed("imputed_zero", "imputed_zero", wo))
        self.assertRaises(ValueError, X.delta_lev_allowed, "total", "total", "bogus")

    def test_asc842_transition(self):
        self.assertEqual(X.asc842_transition(dict(rou=None, ollc=None), dict(rou=100, ollc=None)), 1)
        self.assertEqual(X.asc842_transition(dict(rou=0, ollc=0), dict(rou=0, ollc=7)), 1)
        self.assertEqual(X.asc842_transition(dict(rou=90, ollc=None), dict(rou=100, ollc=None)), 0)
        self.assertEqual(X.asc842_transition(dict(rou=None, ollc=None), dict(rou=None, ollc=None)), 0)

    def base(self, **extra):
        d = dict(Assets=[inst(1000)], LiabilitiesCurrent=[inst(200)], Liabilities=[inst(240)])
        d.update(extra)
        return facts(**d)

    def test_imputed_zero(self):
        r = X.debt(self.base(), A, END)                      # (240-200)/1000 = 0.04 < 0.05
        self.assertEqual((r["ltd"], r["debt_source"], r["debt_basis"]), (0.0, "imputed_zero", "imputed_zero"))

    def test_noncurrent_too_big(self):
        r = X.debt(self.base(Liabilities=[inst(250)]), A, END)   # 0.05 not < 0.05
        self.assertEqual(r["debt_source"], "null")

    def test_short_debt_blocks_imputation(self):
        self.assertEqual(X.debt(self.base(ShortTermBorrowings=[inst(10)]), A, END)["debt_source"], "null")   # 1% not < 1%
        self.assertEqual(X.debt(self.base(LongTermDebtCurrent=[inst(9.99)]), A, END)["debt_source"], "imputed_zero")

    def test_total_liabilities_from_lse_minus_se(self):
        f = facts(Assets=[inst(1000)], LiabilitiesCurrent=[inst(200)], LiabilitiesAndStockholdersEquity=[inst(1000)], StockholdersEquity=[inst(760)])
        r = X.debt(f, A, END)
        self.assertEqual((r["total_liab"], r["debt_source"]), (240, "imputed_zero"))

    def test_missing_inputs_null(self):
        self.assertEqual(X.debt(facts(Assets=[inst(1000)], Liabilities=[inst(240)]), A, END)["debt_source"], "null")

    def test_transitions(self):
        self.assertEqual(X.transition("real", "imputed_zero"), "real_to_zero")
        self.assertEqual(X.transition("imputed_zero", "real"), "zero_to_real")
        self.assertEqual(X.transition("real", "real"), "real_to_real")
        self.assertEqual(X.transition("imputed_zero", "imputed_zero"), "zero_to_zero")
        self.assertEqual(X.transition("null", "real"), "any_null")


class TestTickers(unittest.TestCase):
    def test_overlap_unverified(self):
        h = T.classify([dict(ticker="X", cik=1, valid_from="2010-01-01", valid_to="2015-12-31"),
                        dict(ticker="X", cik=2, valid_from="2016-01-01", valid_to=None),
                        dict(ticker="Y", cik=3, valid_from=None, valid_to=None),
                        dict(ticker="Y", cik=4, valid_from=None, valid_to=None)])
        self.assertEqual([r["status"] for r in h], ["ok", "ok", "ticker_unverified", "ticker_unverified"])

    def test_identity(self):
        self.assertTrue(T.identity_pass("2014-03-31", "2014-03-01"))
        self.assertFalse(T.identity_pass("2014-04-01", "2014-03-01"))
        self.assertIsNone(T.identity_pass(None, "2014-03-01"))

    def test_float_ratio(self):
        self.assertFalse(T.float_ratio(10, 100, 250)[1])      # 4.0x -> not flagged
        self.assertTrue(T.float_ratio(10, 100, 249)[1])
        self.assertTrue(T.float_ratio(10, 100, 4001)[1])


class TestCoverParser(unittest.TestCase):
    def test_patterns_and_stoplist(self):
        import cover_fetch as CF
        self.assertEqual(CF.parse("traded on the NASDAQ Global Select Market (NASDAQ: ABCD) since")[:2], ("ABCD", "paren_exchange"))
        self.assertEqual(CF.parse('listed under the symbol "XYZ" on the')[:2], ("XYZ", "under_the_symbol"))
        self.assertEqual(CF.parse("(NYSE: THE) Trading Symbol(s) QRS")[:2], ("QRS", "trading_symbol_label"))
        self.assertEqual(CF.parse("no ticker on this page")[0], None)

    def test_cover_parser_known_answer_full_documents(self):
        """Real 10-Ks (cached full primary documents in raw\\cover_full_kat, fetched from EDGAR by kat_cover_probe.py):
        RadioShack 0000096289-14-000005 'trades under the symbol "RSH."'; LinkedIn 0001271024-16-000035 'under the symbol “LNKD”';
        Whole Foods 0000865436-16-000366 'under the symbol “WFM.”'."""
        import glob, cover_fetch as CF
        for accn, tk in (("0000096289-14-000005", "RSH"), ("0001271024-16-000035", "LNKD"), ("0000865436-16-000366", "WFM")):
            p = glob.glob(os.path.join(S.BASE, "raw", "cover_full_kat", accn + "_*"))
            if not p:
                self.skipTest("cached KAT document missing: %s" % accn)
            with open(p[0], "rb") as f:
                self.assertEqual(CF.parse(CF.to_text(f.read()))[0], tk, accn)


KAT_FILE = os.path.join(S.BASE, "kat_10k_values.json")
# Expected values typed from each filing's own XBRL instance, cross-checked as text in the primary HTML (see kat_10k_values.json).
# Source documents (raw files + SHA-256 in raw\\sec_kat\\<accession>\\ and source_doc):
#  ITW  FY2023 10-K acc 0000049826-24-000008, itw-20231231_htm.xml / itw-20231231.htm (manufacturer, SIC 3560)
#  TGT  FY2023 10-K acc 0000027419-24-000032, period end 2024-02-03 (retailer, SIC 5331)
#  ADBE FY2023 10-K acc 0000796343-24-000006, period end 2023-12-01 (software, SIC 7372)
# Every number below appears in the instance (non-dimensional context, fiscal-year period) AND as text "in millions" in the primary HTML.
KAT_EXPECTED = {
    "0000049826-24-000008": dict(cik=49826, name="ITW", report_date="2023-12-31",
        revenue=16107000000.0, revenue_tag="RevenueFromContractWithCustomerExcludingAssessedTax",
        cogs=9316000000.0, cogs_tag="CostOfGoodsAndServicesSold", gp=16107000000.0 - 9316000000.0, gp_source="computed",
        ltd=7700000000.0, ltd_tag="LongTermDebt", debt_basis="total", debt_source="real"),   # 7,700 = 6,339 noncurrent + 1,361 current
    "0000027419-24-000032": dict(cik=27419, name="Target", report_date="2024-02-03",
        revenue=107412000000.0, revenue_tag="RevenueFromContractWithCustomerExcludingAssessedTax",
        cogs=77736000000.0, cogs_tag="CostOfGoodsAndServicesSold", gp=107412000000.0 - 77736000000.0, gp_source="computed",
        ltd=14151000000.0, ltd_tag="LongTermDebt", debt_basis="total", debt_source="real"),
    "0000796343-24-000006": dict(cik=796343, name="Adobe", report_date="2023-12-01",
        revenue=19409000000.0, revenue_tag="Revenues", gp=17055000000.0, gp_source="direct",
        ltd=3634000000.0, ltd_tag="LongTermDebt", debt_basis="total", debt_source="real"),
}
# Not covered (TODO): the imputed_zero path has no hand-read known-answer filing yet.


class TestKnownAnswer10K(unittest.TestCase):
    def test_kat_10k(self):
        if not KAT_EXPECTED:
            self.skipTest("TODO: KAT values not filled")
        z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", "2026-11-30", "companyfacts.zip"))
        for accn, e in KAT_EXPECTED.items():
            f = json.loads(z.read("CIK%010d.json" % e["cik"]))["facts"]
            g, d = X.gross_profit(f, accn, e["report_date"]), X.debt(f, accn, e["report_date"])
            with self.subTest(accn=accn, name=e["name"]):
                for k in ("revenue", "revenue_tag", "cogs", "cogs_tag", "gp", "gp_source"):
                    if k in e:
                        self.assertEqual(g[k], e[k], k)
                for k in ("ltd", "ltd_tag", "debt_source", "debt_basis", "total_liab"):
                    if k in e:
                        self.assertEqual(d[k], e[k], k)


if __name__ == "__main__":
    S.require_frozen_spec()
    unittest.main(verbosity=2)
