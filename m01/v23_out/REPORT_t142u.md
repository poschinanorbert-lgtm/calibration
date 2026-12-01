# REPORT t142u — v2.3 train run (exploratory_posthoc, <= 2020-12)
Order t142u (owner GO pt142u "go v2.3 run"). Frozen spec: SPEC_v2.3.md sha256
928d5aed3f7bcdb9eec94d7a13ecaf2481b9f4169cea0eadbb8b28cf2d7c26cd (DigiCert RFC3161 on
SPEC_v2.3.sha256, gen_time 2026-12-01 19:12:22 Europe/Bucharest / 17:12:22 UTC, OpenSSL OK).
analysis_commit 2d341c81a21a73aa35662b31790f3cea06476add. Label: **exploratory_posthoc**.
Every number below is copied from the JSON/pin/ledger files in m01/v23_out/ (and m01/kf_slice_pin.json,
m01/unlock_runs.jsonl). Nothing was read from validation (2021-01..2023-12) or final_confirm (2024-01..2025-11).

## Flag, push, and the decisions\ lock
The owner created and committed `decisions\UNFREEZE_M1.flag` himself as
f03081e64a040dfe46586420411a83941d93733c (2026-12-01 19:29:11 Europe/Bucharest, author norbert@loop.local).
`git ls-remote origin HEAD` was f03081e… at the start of this run: the flag commit **was already pushed**.
The file was not edited. Its bytes match the t138u template (flag sha256
ee4911dd7478c09be0ad3feaa33c947ec7e7963ac7c7a3e5e61e26644e2d6011). Keys:
unfreeze_approved_by t138u; spec_file SPEC_v2.3.md; spec_sha256 928d5aed…; analysis_commit 2d341c8…;
scope contains `<= 2020-12`.
Preflight `unlock_verify.verify('slice')` (no ledger write) passed; analysis files had no diff versus 2d341c8.

On the lock question (pt142u: "the lock didn't break?"): `icacls D:\Stack\calibration\decisions` after the
flag commit still shows **inherited** ACLs, including `NT AUTHORITY\Authenticated Users:(I)(M)` (Modify).
The planned elevated icacls (owner Administrators, no inheritance, LOOP\posch RX only) is **not in effect**.
Creating and committing the flag did not apply that ACL and did not break a lock that was not on the folder.
The flag file itself is present, unmodified, and is the unlock the verifier accepted.

## Runs (each unlock purpose once)
Ledger m01/unlock_runs.jsonl, three lines, flag sha ee4911dd…, purposes in this order (times UTC, +2 h = Europe/Bucharest):
- slice     run_start 2026-12-01T17:39:10.780870+00:00 (19:39:10 Europe/Bucharest), runtime ~2 s
- longonly  run_start 2026-12-01T17:39:31.752108+00:00 (19:39:31), runtime_s 390.9 (longonly_v23_results.json)
- tier1     run_start 2026-12-01T17:46:24.465874+00:00 (19:46:24), wall ~51 s (tier1_v23_results.json)
Also, per SPEC_v2.3.md §21, the long-short family was re-run once (`python -m m01.ls_v23`); that entry point
does not call unlock_verify (no Ken French read). runtime_s 1880.6 (ls_v23_results.json).
Repairs during the run: 0. Analysis code was not edited.

### Slice
`python -m m01.kf_slice` wrote raw/kf/sliced/ (copies also in m01/v23_out/). Pin m01/kf_slice_pin.json:
| file | rows | first_date | last_date | sha256 of CSV | source sha256 |
|---|---|---|---|---|---|
| mktrf_rf_through_2020.csv | 1134 | 192607 | **202012** | 1d72452ed52035bda909fc1baf742c145a6e3bf4650d7ca1f8ea2fd5d7ec8d3c | b03d39e4…c98618 |
| mktrf_rf_through_2020_daily.csv | 24896 | 19260701 | **20201231** | ce2abc4e99a29552d7f82a12b789da356d1c9fef5595421f021d254c7c8fe69a | 96c23b88…cd9c89 |
Date-column check: both files strictly increasing; **0 rows after the cut**. stdout printed only row counts and last dates (no return values).

## (a) Long-only (PRIMARY: net1x CAPM alpha, Holm 5%, Option B)
Source: longonly_v23_results.json. data_stamp: OSAP_PredictorPortsFull.parquet, partition train, cutoff 2020-12-31,
max_date **2020-12-31**, rows 1,157,456, sha256 76599d94…87ba96. Family 215 series (212 predictors + C1–C3).
Holm n_family = testable rules (same rule as t129u): Option B 212 (untestable: Activism1, Activism2, PatentsRD);
Option A 210 (those three plus Governance, ProbInformedTrading). no_cost_data (net p = 1): Price, Size, STreversal.

| Option | Variant | Holm selected | raw p < 0.05 | BY-FDR selected (report-time, statsmodels fdr_by, SPEC §25) |
|---|---|---|---|---|
| **B (primary)** | **NET 1x** | **0 / 212** | 5 | **0** |
| B | NET 2x | 0 / 212 | 4 | 0 |
| B | NET 4x | 0 / 212 | 1 | 0 |
| B | GROSS | 1 / 212: DivYieldST | (see JSON) | 1: DivYieldST |
| A (sensitivity, nested in B) | NET 1x | 0 / 210 | 2 | 0 |
| A | NET 2x | 0 / 210 | 2 | 0 |
| A | NET 4x | 0 / 210 | 1 | 0 |
| A | GROSS | 1 / 210: realestate | 3 | 0 |

StepM diagnostic (arch, zero-filled, on the CAPM-hedged net1x series; never selects): B **0**; A **1 (realestate)**.

**No net-1x (or net-2x / net-4x) Holm survivor.** Top 5 Option-B net-1x near-misses, ranked by Holm p then raw p then t,
values from options.B.tests (alpha is CAPM intercept per month; raw Long–Market excess is mean of R_long,net − (Mkt-RF+RF);
mde is mde_alpha; net 2x column is the net-2x CAPM alpha). Windows are Option B (Jan(Year+1)..2020-12).

| Rule | Window | T | lag | flags | CAPM alpha / mo | beta | NW t | Holm p | raw Long–Mkt mean (t) | net-2x alpha | max DD | MDE_alpha |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| realestate | 2011-01..2020-12 | 120 | 4 | EW_proxy_for_VW | 0.004910 | 0.9879 | 2.928 | 0.3615 | 0.004771 (t 3.432) | 0.004580 | −0.1511 | 0.04302 |
| ShortInterest | 2002-01..2020-12 | 228 | 4 | (none) | 0.005462 | 0.9181 | 2.154 | 1.0 | 0.004855 (t 1.984) | 0.003901 | −0.5929 | 0.07242 |
| VolMkt | 1997-01..2020-12 | 288 | 4 | crsp_filter_not_applied | 0.003295 | 0.5416 | 1.857 | 1.0 | 8.942e−05 (t 0.045) | 0.002844 | −0.4263 | 0.03830 |
| VolumeTrend | 1997-01..2020-12 | 288 | 4 | (none) | 0.004332 | 0.9402 | 1.774 | 1.0 | 0.003913 (t 1.659) | 0.003664 | −0.5644 | 0.06320 |
| OperProfRD | 2017-01..2020-12 | 48 | 3 | EW_proxy_for_VW, nyse_breakpoints_not_applied | 0.005818 | 0.9505 | 1.773 | 1.0 | 0.005154 (t 1.799) | 0.005543 | −0.1558 | 0.08584 |

Full-precision values are in longonly_v23_summary.json / report_numbers.json. VolMkt's raw Long–Market excess is near zero
because beta is 0.54; the CAPM alpha is not a raw outperformance figure. OperProfRD has only 48 months; its MDE (0.0858)
is far above the point alpha (0.0058). None of these five has Holm p < 0.05; the smallest Holm p is realestate 0.3615.

GROSS-only Holm survivor, Option B (not a net survivor): DivYieldST, T 492, lag 5, gross alpha 0.008918, beta 0.7635,
t 5.446, Holm p 5.450e−06, raw Long–Mkt 0.007223 (t 4.635), max DD −0.5011, MDE_alpha 0.03985.

### Losing-side lines (v2.1 §13), cited or UNVERIFIED
Family-level pre-registered expectation (SPEC §20), already Crossref-verified in the frozen spec, still unused as a
selector: Stambaugh, Yu & Yuan (2012), JFE 104(2) 288-302, abstract verbatim: "Second, the short leg of each strategy
is more profitable following high sentiment. Finally, sentiment exhibits no relation to returns on the long legs of the
strategies." The stronger claim "most anomaly profit comes from the short leg" is not in that abstract: **UNVERIFIED**.
The net-1x result (0 Holm survivors) is consistent with a weak long-leg alpha, but that is not a confirmation.

There is no net-1x survivor, so v2.1 §13 has no surviving rule to explain. For the five near-misses, SignalDoc
LongDescription / Authors / Year / Journal only (header metadata, not returns). No primary paper was re-read this turn,
so **no mechanism is cited**. Per v2.1 §13: "If no source supports a story, the line says 'no documented mechanism: treat as data mining'."
- realestate — Tuzel 2010 RFS; SignalDoc: "Real estate holdings"; VW (here EW_proxy_for_VW). no documented mechanism: treat as data mining. Mechanism: **UNVERIFIED**.
- ShortInterest — Dechow et al. 2001 JFE; SignalDoc: "Short Interest". no documented mechanism: treat as data mining. Mechanism: **UNVERIFIED**.
- VolMkt — Haugen and Baker 1996 JFE; SignalDoc: "Volume to market equity"; Filter abs(prc)>5 not applied (crsp_filter_not_applied). no documented mechanism: treat as data mining. Mechanism: **UNVERIFIED**.
- VolumeTrend — Haugen and Baker 1996 JFE; SignalDoc: "Volume Trend". no documented mechanism: treat as data mining. Mechanism: **UNVERIFIED**.
- OperProfRD — Ball et al. 2016 JFE; SignalDoc: "Operating profitability R&D adjusted"; VW + NYSE breakpoints not applied. T=48. no documented mechanism: treat as data mining. Mechanism: **UNVERIFIED**.

## (b) Tier 1
Source: tier1_v23_results.json. Placebo gate first (SPEC §22): n 200, p_switch 1/6, window 1993-01..2020-12, NET 1x,
same dsr_test. **n_p_lt_005 = 0**, limit 15, **verdict PASS**. Rules were therefore evaluated.

Holm (T1–T3 only; coin flip is a control, not in the family): **selected []** at net1x / net2x / net4x / gross.

dsr_test vs buy-and-hold, NET 1x (B=10000, seed 20261201). Verdict applied at report time with m01.verdict.verdict
(locked t114u): rule_type timing, usable_months=T, point_estimate=dsr, ci_low/ci_high from the JSON, fdr_q = Holm p
(for the control: raw p_one_sided, not in the family), mde from the JSON, SESOI 0.10/yr. No factor_check was required
because no rule reached a raw pass.

| Rule | Window | T | dSR / yr | 95% CI | Holm p | p_one_sided | meets_sesoi_point | mde | verdict (t114u) |
|---|---|---|---|---|---|---|---|---|---|
| T1 Faber SMA10m (rule_11) | 2008-01..2020-12 | 156 | 0.17175 | [−0.31549, 1.00686] | 0.6953 | 0.2318 | True | 0.6608 | **underpowered** (step 5; ci_low < 0) |
| T2 BLL SMA200d (rule_02) | 1993-01..2020-12 | 336 | −0.06848 | [−0.36027, 0.37667] | 1.0 | 0.6204 | False | 0.4081 | **underpowered** (step 5) |
| T3 TSMOM 12m long/flat (rule_03) | 2013-01..2020-12 | 96 | −0.39358 | [−0.90586, −0.10548] | 1.0 | 0.9953 | False | 0.3966 | **fail** (step 2: ci_high −0.10548 < SESOI 0.10) |
| C0 coin flip (rule_04, control) | 1993-01..2020-12 | 336 | −0.07852 | [−0.37329, 0.24963] | (not in family) | 0.6811 | False | 0.3745 | **underpowered** (step 5) |

T1's point dSR is above the SESOI, but the CI includes 0 and the MDE (0.66) is larger than the SESOI; Holm p is 0.695.
T3's CI lies entirely below 0. Switches/year (JSON): T1 1.538, T2 6.571, T3 1.250, C0 6.179.
stderr: RuntimeWarning "divide by zero encountered in divide" at m01/sr_boot.py:79, printed four times (some bootstrap
replicates had se = 0). Not repaired (analysis code was not edited after the flag commit). Exit code was 0 and the JSON was written.

## (c) Index-fund baseline (fee 0.03%/yr = 0.0003, pre-registered)
Source: tier1_v23_results.json index_baseline (market total return minus fee/12 per month, through 2020-12):

| Start | T | mean_net / mo | Sharpe annual | max drawdown | cum_net |
|---|---|---|---|---|---|
| 1993-01 | 336 | 0.009249 | 0.5775 | −0.5033 | 14.9427 |
| 2008-01 | 156 | 0.009399 | 0.6471 | −0.4770 | 2.6043 |
| 2013-01 | 96 | 0.013129 | 1.0478 | −0.2022 | 2.2270 |

No Tier 1 rule was selected, so none is compared with this baseline for a pass/fail. Taxes: final report only (v2.1 §14 / SPEC §23).

## Long-short re-run (SPEC §21; not in the owner's (a)(b)(c) list)
Source: ls_v23_results.json. Ports stamp same as long-only (max_date 2020-12-31). cost_log.spread_stamp:
OSAP_Predictors.parquet, partition train, cutoff_yyyymm **202012**, max_yyyymm **202012**, rows 4,860,640,
sha256 8ed1aae8…171edd. no_cost_data: Price, Size, STreversal (net variants not computed).

| Option | Variant | NW-Holm | boot-Holm |
|---|---|---|---|
| B | **NET 1x** | **0 / 212** | 1: IO_ShortInterest (boot-Holm p 0.0212) |
| B | NET 2x / NET 4x | 0 / 212 | 0 |
| B | GROSS | 11: AnalystRevision, AnnouncementReturn, C1, DivYieldST, EarningsSurprise, ExchSwitch, IO_ShortInterest, STreversal, ShortInterest, SmileSlope, VolumeTrend | 11 (list in JSON; overlaps only in part) |
| A | NET 1x | 0 / 210 | 1: IO_ShortInterest (boot-Holm p 0.0) |
| A | NET 2x / NET 4x | 0 | 0 |
| A | GROSS | 1: SmileSlope | 2: IO_ShortInterest, dVolCall |

Compared with t129u / v2.2: the v2.2 net-1x NW-Holm survivor STreversal is gone, as specified (no_cost_data, net p = 1).
Its gross mean is still 0.018203/month (t 4.776, Holm p 0.000187); break-even budget 0.017203/month, one-way cost lower
bound at max turnover 0.004301. IO_ShortInterest is again a boot-Holm-only net-1x name (B: mean 0.030953, NW t 2.737,
NW-Holm p 0.6473, boot p 0.0001, boot-Holm p 0.0212) — not a primary NW-Holm survivor, same disagreement as t129u.

## Confirmation that 2021+ was never loaded
- kf_slice constants MAX_MONTH=202012, MAX_DAY=20201231; both CSVs have last date equal to the cut and 0 later rows.
- load_slice (used by longonly and tier1) refuses a last date after the cut and checks the pin sha256.
- partition_guard.load_parquet / load_firm_parquet were called with partition='train' only. Ports max_date 2020-12-31;
  Predictors (recorded in ls_v23 cost_log) max_yyyymm 202012, cutoff_yyyymm 202012.
- decisions\UNSEAL_validation.flag and decisions\UNSEAL_final_confirm.flag: both absent (Test-Path False).
- No code path in kf_slice reads 2021+.

## UNVERIFIED
- Per-rule losing-side mechanisms for the five long-only near-misses (no primary paper re-read this turn).
- "Most anomaly profit comes from the short leg" (not in the SYY 2012 abstract).
- MOP 2012 abstract wording (already flagged in SPEC §22).
- Sullivan, Timmermann & White 1999 out-of-sample finding (already flagged in SPEC §22).
- Holm 1979 citation details; Chen-Zimmermann quote / SE formula (carried from v2.1 / v2.2).
- StepM on the CAPM-hedged series ignores beta estimation error (SPEC §20, approximation).
- BY-FDR is computed at report time from the saved p-values; it was not inside the run code (SPEC §25).
- t114u verdicts above are applied at report time; tier1_v23_results.json stores dsr/CI/p, not the verdict label.
- K1 remaining limits, as in SPEC §21: EW_proxy_for_VW (28 VW rules), crsp_filter_not_applied (68), nyse_breakpoints_not_applied (5).
- Combination switching costs still not charged (SPEC §21e).
- The four sr_boot divide-by-zero warnings: how many of the 10,000 replicates were affected is not in the JSON.
- Whether the planned icacls lock works: it was not in effect on this machine at run time.

## Tests, repairs, stop
`run_tests.bat` after the run: 212 tests collected; **1 failure**, 211 passed. The failure is
m01.test_m01.TestPreFreezeGuard.test_repo_flag_absent (`self.assertFalse(KL.unfrozen())` at test_m01.py:245),
which still requires the repo flag to be absent. That is expected now that the owner created the flag; it is not a
failure of the v2.3 run. The test was **not** patched (0 repairs; analysis code untouched). All other suites OK,
including test_governance (SPEC_v2.3 token) and m01.test_v23 (31, synthetic).

STOP before validation.
