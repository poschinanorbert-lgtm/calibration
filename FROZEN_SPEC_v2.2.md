# FROZEN_SPEC_v2.2 — amendment to FROZEN_SPEC_v2.md + v2.1 (owner GO t128u, pt128u), 2026-12-01
Base: FROZEN_SPEC_v2.md sha256 14d8f6b159aa3f9bc35dde71142c736f0f69c7c211039e6b2df98106fb873c1c and FROZEN_SPEC_v2.1.md sha256
4670720bfb607d551a0a30265ed87d16f237b50b4b02750676e9fa9b99825a9f. Both stay binding except where this file says otherwise
(v2.1 s12 primary test is REPLACED by s16 below; v2.1 s13-s15 unchanged). Frozen; any change = new version.
Execution approved: v2.2 placebo gate re-check ONLY. Step 4 (real train run) is NOT approved.

## 16. PRIMARY family test (replaces v2.1 s12)
Statistic: mean monthly return of the rule's long-short portfolio (OSAP 'LS' column = long minus short leg).
H0: mean <= 0; H1: mean > 0 (one-sided).
Standard error: Newey-West HAC (Newey & West 1987, Econometrica 55(3) 703-708, doi 10.2307/1913610), Bartlett kernel,
  lag L = floor(4 (T/100)^(2/9)) (Newey & West 1994, Rev. Econ. Stud. 61(4) 631-653, doi 10.2307/2297912; the rule-of-thumb
  form of their automatic lag selection), statsmodels OLS(x, const).fit(cov_type='HAC', cov_kwds={'maxlags': L});
  p = 1 - Phi(t) (normal, large-sample). T = months in the rule's own window (Option B primary, Option A sensitivity).
Family control: Holm step-down at FWER 0.05 across the family (statsmodels multipletests 'holm').
Robustness check: arch 9.0.0 SPA with one model (studentized stationary bootstrap, block int(sqrt(T)), reps 10,000,
  seed 20261201), consistent p-value, Holm at 0.05, reported next to the primary. Property (documented): arch truncates the
  statistic at 0, so a negative-mean rule gets p = P(T* >= 0) rather than ~1; this cannot create selections.
Cost variants of the same test: NET 1x = PRIMARY (gross - 1 x K1 - 10 bps/month short-sale cost); NET 2x = sensitivity
  (gross - 2 x K1 - 20 bps/month); GROSS = reported. (10-20 bps/month: Chen & Velikov 2023 JFQA fn. 3.)
Literature for testing LS means:
- Chen & Zimmermann (Critical Finance Review 11(2) 207-264, 2022, doi 10.1561/104.00000112): working-paper version
  (CFR-WP 20-04) states "Our predictability tests examine the null hypothesis that the mean monthly raw long-short portfolio
  return is zero. This standardized test is both common (Green, Hand, and Zhang 2013; McLean and Pontiff 2016) and
  transparent." (text seen via search index; the PDF could not be fetched this turn: wording UNVERIFIED). Their exact SE
  formula (iid vs HAC) is UNVERIFIED; FEDS 2021-037 reports "t-stats above 1.96" for LS portfolios.
- Harvey, Liu & Zhu (2016, RFS 29(1) 5-68, doi 10.1093/rfs/hhv059), verbatim: "A new factor needs to clear a much higher
  hurdle, with a t-statistic greater than 3.0." They control FWER with "Bonferroni and Holm's adjustment" and take published
  t-statistics as "econometrically sound with respect to the usual suspects (... heteroscedasticity, autocorrelation ...)".
  We use HAC SEs because placebo LS returns are autocorrelated (EPq lag 1-6 ACF 0.11-0.21; iid t 9.09 vs NW(12) 5.41;
  m01/placebo_v2_out/REPORT_t123u.md).
GATE: PASS iff Holm-selected (primary, NET 1x, Option B) <= 10 of 114 (0.95-quantile of Binomial(114, 0.05)).

## 17. SECONDARY diagnostics (reported, never used for selection; gross)
Wolf leg-vs-leg Sharpe test + Holm (v2.1 s12 procedure); zero-filled arch StepM (v2 s11); arch SPA (lower/consistent/upper).

## 18. LOGGED, not used for selection: long-only excess return
Long-only = long leg (highest portfolio) minus the market, net of long-leg K1 (k1_cost legs=(1,), no short cost).
Benchmark = total US market return = Ken French 'Mkt-RF' + 'RF' (F-F_Research_Data_Factors, pinned in m01/kf_pinning.json).
OSAP files contain no market series (release file list, m01/cost_data_check_t120u.json). KF return values are locked by the
m01/kf_loader.py pre-freeze guard, so at the placebo gate the long-only log is NOT computed; it is computed from step 4 on,
after an owner-approved unfreeze.

## 19. Costs at the gate (changes v2 s11 'no costs at the gate')
The gate is now evaluated NET of costs (NET 1x), because the primary statistic is net. K1 needs placebo-level signals, so
OSAP 'Firm Level Characteristics/Placebos.parquet' (CC-BY-4.0, no signup; 1,011,301,142 bytes; sha256
319f5ced3b67c054163794fbc0d45d92cd1f83fb2aad5cdebfad8794f876d717 = HF LFS oid) is downloaded and pinned.
K1 implementation (m01/k1_cost.py, vectorised t128u): per signal month, long = top q, short = bottom q of the placebo's
signal (q = SignalDoc 'LS Quantile', else 0.2 because PlaceboPortsFull holds quintiles), equal weights, traded weight
|w_t - w_{t-1}| x 0.5 x BidAskSpread (Predictors.parquet, pinned m01/data_pin_t127u.json; missing spread -> month median);
the cost of a trade at the end of signal month s is charged to return month s+1 (OSAP timing: signal at month end, trade in
the closing auction, CZ FEDS 2021-037 s2.3). Gaps inside a window: the rule's own window median K1. A rule without
firm-level signals (BidAskTAQ: not in Placebos.parquet; Release Notes line 73: TAQ spreads not included) gets the family
median K1 of each month. Known approximations (UNVERIFIED accuracy): equal weights for VW rules, monthly rank drift for
annually rebalanced rules (overstates turnover), no CRSP price/exchange screens.
All firm-level files are read through m01.partition_guard.load_firm_parquet (yyyymm <= 202012 for train).
Code: m01/placebo_v22.py; tests m01/test_placebo_v22.py.
