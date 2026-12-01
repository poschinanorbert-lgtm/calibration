# SPEC_v2.3 — FROZEN. Owner order t136u (pt136u, with the pt132u override), 2026-12-01.
Status: FROZEN, sign-off #2 by Norbert (t138u), 2026-12-01. Label of every result produced under it: **exploratory_posthoc** on data <= 2020-12
(the 215-rule long-short results of step 4, t129u commit f984414, were seen before this text was written; the Ken French
market series has NOT been read). Confirmation can only come from validation 2021-01..2023-12 and final_confirm
2024-01..2025-11, which stay sealed. Freezing = owner sign-off #2 -> this file copied to SPEC_v2.3.md -> sha256 +
DigiCert RFC 3161 timestamp -> commit + push -> trial_log row 'spec_v2.3' (m01/trial_log_v23.py apply). Only after that
may the OWNER create decisions/UNFREEZE_M1.flag (s24). The agent never creates the flag.
Base: FROZEN_SPEC_v2.md (14d8f6b1...873c1c), v2.1 (4670720b...825a9f), v2.2 (f4800b14...beabcc) stay binding except
where this file says otherwise. Code: m01/k1_cost.py (k1_osap), m01/ls_v23.py, m01/longonly_v23.py, m01/tier1.py,
m01/kf_slice.py, m01/kf_loader.py (stream_first_section), m01/unlock_verify.py, m01/trial_log_v23.py; tests
m01/test_v23.py (synthetic only). No part of this code has been run on real data.

## 20. Long-only family (new; replaces the "LOGGED" status of v2.2 s18)
Family: all 215 rules = 212 OSAP predictors + C1-C3 (no selection on the step-4 outcome).
Long leg: OSAP PredictorPortsFull highest-numbered portfolio (OSAP 'max' long port, 01_PortfolioFunction.R line 88);
OSAP native weighting and signal-updating schedule are already inside these returns (decimal = ret / 100).
C1-C3 long-only: the step-4 combination weights (trailing gross LS information, months <= t-1) applied to the component
long legs; no_cost_data components (s21) are excluded from every combination variant.
Windows: Option B Jan(Year+1)..2020-12 primary; Option A sensitivity. NOTE: A is nested in B (A = B restricted to
2013-01..2020-12), so A is not independent evidence and has low power (<= 96 months).
PRIMARY test: one-sided CAPM alpha. OLS of (R_long,net1x - RF) on (Mkt-RF) with a constant, Newey-West HAC SE (Bartlett,
lag floor(4 (T/100)^(2/9)), statsmodels OLS cov_type 'HAC'); H1: alpha > 0, p = 1 - Phi(t); Holm FWER 0.05 across the
whole family (no_cost_data rules enter the net variants with p = 1, so the family stays 215). Variants: NET 1x primary
(long-leg K1 x 1, no short cost), NET 2x / NET 4x sensitivity, GROSS reported.
DIAGNOSTIC (never selects): arch StepM (v2 s11 settings, zero-filled) on the CAPM-hedged NET 1x series
(R - RF - beta_hat (Mkt-RF)); beta estimation error is ignored there (approximation).
DESCRIPTIVE: raw long-minus-market excess (R_long,net1x - (Mkt-RF + RF): mean, NW t), beta, MDE = 2.8 sigma_annual /
sqrt(T_years) (FROZEN_SPEC.yaml line 104) for the raw excess and for alpha (residual sigma), max drawdown of the net
long leg, break-even one-way cost = gross alpha / mean long-leg turnover.
Pre-registered expectation: long-only alphas are weaker than the long-short means. Source: Stambaugh, Yu & Yuan (2012),
"The short of it: Investor sentiment and anomalies", JFE 104(2) 288-302, doi 10.1016/j.jfineco.2011.12.001 (Crossref
verified), abstract verbatim: "Second, the short leg of each strategy is more profitable following high sentiment.
Finally, sentiment exhibits no relation to returns on the long legs of the strategies." The stronger claim "most anomaly
profit comes from the short leg" is NOT in that abstract: UNVERIFIED.
Benchmark data: Ken French F-F_Research_Data_Factors (monthly) Mkt-RF, RF, read ONLY from the slice of s24.

## 21. Cost model fixes (replace v2.2 s19 imputation; apply to long-short re-run and long-only)
(a) Price, Size, STreversal (no firm-level signal: OSAP Release Notes 2026.10 line 73): label **no_cost_data**; no
    family-median K1. Net variants are not computed (p = 1 in Holm); GROSS is tested; reported: break-even cost budget per
    month (= gross mean - short cost for LS; = gross alpha for long-only) and a LOWER bound for the break-even one-way cost
    at the maximum possible turnover (4 per month for LS = both legs fully replaced; 2 for one leg).
(b) Assignment and schedule replicated from OSAP's own code (OpenSourceAP/CrossSection Portfolios/Code/
    01_PortfolioFunction.R, GPL-2.0, read only, not copied): defaults lines 86-93 (q_cut 0.2, startmonth 6, portperiod 1);
    continuous breakpoints q / 1-q, months with degenerate breakpoints dropped, lowest assigned first (lines 121-190);
    discrete signals: long = largest category, short = smallest (lines 205-212; v2.2 used q = 0.2 on the 33 discrete
    rules: wrong); assignments only in 'rebalancing months' (startmonth + k x portperiod mod 12) and filled forward per
    permno (lines 221-243). This fixes the 102 non-monthly rules (92 annual, 10 at 3/6/36 months).
(c) NOT fixable with free OSAP data (checked 2026-12-01, header only): value weights need CRSP lagged market cap 'melag'
    (line 266/278); OSAP_Predictors.parquet (211 columns) has no market-cap, size or price column. The 28 VW rules keep
    EQUAL weights (flag EW_proxy_for_VW). Also not reproducible: CRSP 'Filter' strings of 68 rules (prc, exchcd, shrcd,
    me; flag crsp_filter_not_applied) and NYSE breakpoints of 5 rules (flag nyse_breakpoints_not_applied). CRSP = WRDS
    subscription: out of scope ($0 rule).
(d) Multiples: K1 x 1 / 2 / 4 (LS short cost 10 / 20 / 40 bps per month). Half spread = 0.5 x BidAskSpread (unchanged).
(e) Combinations exclude no_cost_data components; switching costs between components still not charged.
Re-run rule: the long-short family is re-run ONCE under these costs (m01/ls_v23.py), logged as new trial_log rows; never
re-run to rescue a rule.

## 22. Tier 1 market-timing rules (M1 Tier 1; fixed list)
Asset = US market total return (Mkt-RF + RF), cash = RF (1-month T-bill; Faber used 90-day bills: adaptation).
Signal at the close of period t, position held over t+1. Cost = 10 bps (m01/config.py COST_ONE_WAY) x multiple x
|position change|; multiples 1 / 2 / 4, NET 1x primary. Benchmark = buy-and-hold market.
| id | rule | source (verified 2026-12-01) | data | post-publication window |
|---|---|---|---|---|
| T1 (rule_11, new) | Faber 10-month SMA: in market iff month-end total-return index > average of the last 10 month-end closes (current included) | Faber (2007) J. Wealth Management 9(4) 69-79, doi 10.3905/jwm.2007.674809 (Crossref); rule text from the author's SSRN 962461 update: "Buy when monthly price > 10-month SMA." "Sell and move to cash when monthly price < 10-month SMA." "All data series are total return series" | KF monthly | 2008-01..2020-12 (156 m) |
| T2 (rule_02) | 1-200 day moving average, band 0: in market iff daily total-return index > its 200-day average | Brock, Lakonishok & LeBaron (1992) JF 47(5) 1731-1764, doi 10.1111/j.1540-6261.1992.tb04681.x (Crossref); text: "The most popular moving average rule is 1-200" | KF DAILY (pinned: ff3_daily sha256 96c23b88...c9c89, m01/kf_pinning.json) | 1993-01..2020-12 (336 m) |
| T3 (rule_03) | 12-month time-series momentum, long/flat: in market iff the last 12 months' cumulative excess return > 0 | Moskowitz, Ooi & Pedersen (2012) JFE 104(2) 228-250, doi 10.1016/j.jfineco.2011.11.003 (Crossref; abstract wording not re-read: UNVERIFIED) | KF monthly | 2013-01..2020-12 (96 m) |
Adaptations (flagged): BLL tested DJIA price-index buy/sell-day returns, not a market/T-bill switch on a total-return
index; MOP go short when the signal is negative, T3 goes to cash; T3 replaces the trial_log seed 'Dual_Momentum_12m'
(rule_03) because the relative-momentum part needs non-US assets that are not pinned. Control: rule_04 coin flip
(reported, not in the family). Benchmark row: rule_01 buy-and-hold.
Left out, with reasons: rule_08 Turtle_Donchian_20_55 (= Gemini's "55-day close-channel adaptation"): no peer-reviewed
source verified (the Turtle rules come from trade books; BLL's trading-range break-out uses 50/150/200 days, not 55).
rule_07 Druckenmiller_WALCL_BAA10Y (= Gemini's "FRED timing rules"): no published source; WALCL starts 2002-12; Welch &
Goyal (2008) RFS 21(4) 1455-1508, doi 10.1093/rfs/hhm014, abstract: these models "would not have helped an investor with
access only to available information to profitably time the market". FRED therefore stays out of v2.3.
Test (DR-M0.1 s2/s6, locked t114u): one-sided studentized circular-block-bootstrap test of dSR = SR(rule) - SR(buy-and-
hold) on monthly excess returns (m01/sr_boot.dsr_test, B = 10,000, seed 20261201, b = max(2, ceil(T^(1/3)))); Holm FWER
0.05 across T1-T3; SESOI dSR >= 0.10/yr (m01/config.py); MDE = (z_0.95 + z_0.80) x se (sr_boot.mde_dsr). Descriptive:
NW mean return difference vs buy-and-hold, max drawdown (rule and buy-and-hold), switches per year, time in market.
Tier 1 placebo gate (v2.1 s14 requires one for TSMOM): 200 random Markov in/out rules (switch probability 1/6 per month,
seeds 20261201+i), NET 1x, window 1993-01..2020-12; PASS iff #(p < 0.05) <= binom.ppf(0.95, 200, 0.05) = 15; FAIL ->
Tier 1 rules are not evaluated. Pre-registered expectation: no Tier 1 rule beats buy-and-hold by the SESOI after
costs (Sullivan, Timmermann & White 1999, JF 54(5) 1647-1691, doi 10.1111/0022-1082.00163, Crossref: BLL-type rules and
data snooping; their out-of-sample finding is not re-read here: UNVERIFIED). Expected power is low (T3: 96 months).

## 23. Index-fund baseline (replaces v2.1 s14 wording for the train window)
Baseline = total US market return (Mkt-RF + RF) minus a PRE-REGISTERED fee of 0.03 %/yr (= 0.25 bps/month).
Source: Vanguard's own fund API for VTI (https://investor.vanguard.com/vmf/api/VTI/profile, fetched 2026-12-01):
"expenseRatio":"0.0300", "expenseRatioAsOfDate":"2026-04-28", longName "Vanguard Morningstar Total Stock Market ETF";
cross-check iShares ITOT page (fetched 2026-12-01): "Expense Ratio:","value":"0.03". Reported per window start
(1993-01, 2008-01, 2013-01): mean net return, Sharpe, max drawdown, cumulative return. Taxes: final report only (v2.1 s14).

## 24. Unlock protocol (pt132u) — enforced by code
1. Order: sign-off #2 -> SPEC_v2.3.md frozen (sha256 + DigiCert) and pushed -> trial_log row 'spec_v2.3' with
   source 'sha256:<hash> commit <c>' -> analysis commit pushed -> THEN the owner creates and commits the flag.
2. Flag decisions/UNFREEZE_M1.flag, created and committed by the owner only, lines:
   unfreeze_approved_by, date, spec_file, spec_sha256, analysis_commit, scope, reason (template in REPORT_t136u.md).
3. m01/unlock_verify.verify(purpose) refuses unless: hash(flag spec_file) = spec_sha256 = .sha256 file = trial_log row;
   spec, .sha256 and flag are committed and unmodified; analysis_commit and the spec commit are ancestors of the flag
   commit, which is an ancestor of HEAD; every analysis file is identical between analysis_commit and HEAD; the flag's
   commit time predates the run; (flag sha256, purpose) is not yet in m01/unlock_runs.jsonl (one run each for 'slice',
   'longonly', 'tier1'; any rerun or code change needs a new flag + new trial_log row).
4. Scope: the code, not the flag, enforces the cut. m01/kf_slice.py has a constant cut 2020-12 (asserted equal to the
   partition_guard train cutoff), refuses any later cut, and streams the pinned zip with kf_loader.stream_first_section,
   which stops at the first row dated after the cut (later rows are not parsed; at most one decompression buffer beyond
   the cut is read by Python's zip/io layer). Output: raw/kf/sliced/mktrf_rf_through_2020{,_daily}.csv + sha256 in
   m01/kf_slice_pin.json. Analysis code reads only the slice (kf_slice.load_slice verifies sha and last date).
5. 2021+ lock: kf_slice has no path to dates after 2020-12 at all. Reading them needs a new code version, a new
   trial_log row, partition_guard UNSEAL_<partition>.flag files, and is not built until the final_confirm rules are frozen.
6. decisions\ read-only for the agent's Windows process: icacls command in REPORT_t136u.md, run by the owner (elevated).
   Residual risk (stated): the agent runs as the same Windows user (LOOP\posch, non-elevated); the lock holds only if
   decisions\ is owned by Administrators and the owner never approves an elevation prompt raised by the agent.

## 25. trial_log accounting
Prepared, NOT inserted: m01/trial_log_v23_pending.json (m01/trial_log_v23.py): 1 governance row + 215 step-4 LS rows
(v2.2, never logged so far) + 215 v2.3 LS rows + 215 long-only rows + rule_11; Tier 1 T2/T3 reuse rule_02/rule_03.
FDR: Benjamini-Yekutieli over the entire trial_log (FROZEN_SPEC.yaml line 102) is reported next to Holm (statsmodels
multipletests 'fdr_by' at report time; not yet coded).
