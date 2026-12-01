# FROZEN_SPEC_v2.1 — amendment to FROZEN_SPEC_v2.md (owner GO t127u, pt127u "davai kamaz"), 2026-12-01
Base: FROZEN_SPEC_v2.md sha256 14d8f6b159aa3f9bc35dde71142c736f0f69c7c211039e6b2df98106fb873c1c (unchanged, still binding
except where this file says otherwise). This file is frozen; any change = new version. Execution approved: v2.1 placebo
gate re-run (record) + Predictors.parquet download/pin. Step 4 (real train run) is NOT approved.

## 12. Family test amendment (replaces the GATE / family-test lines of v2 s11)
PRIMARY family test (every step from now on, placebo gate included): Holm step-down at FWER 0.05 over the whole family, on
each rule's OWN-WINDOW Ledoit-Wolf p-value computed with Michael Wolf's code as ported in m01/lw_sharpe.py
(bootstrap_sharpe, BSD-2; verified vs R, DR-M0.1 s12): one-sided p for H1: Sharpe(long leg) > Sharpe(short leg), where
long leg = highest-numbered portfolio and short leg = lowest-numbered portfolio of the rule (for OSAP the LS column equals
long minus short: max deviation 1.0e-13 over the 114 placebos, m01/placebo_v2_out/placebo_gate_v2.json);
b = max(2, ceil(T^(1/3))) (m01/config.py BLOCK_RULE), M = 10,000, seed 20261201; window = Option B (Option A = sensitivity).
Holm: statsmodels.stats.multitest.multipletests(method='holm'); valid FWER control under arbitrary dependence (Holm 1979,
Scand. J. Statist. 6(2) 65-70; citation details UNVERIFIED this turn).
NOTE ON THE HYPOTHESIS: Wolf's test compares two Sharpe ratios; a self-financing LS portfolio has a zero-return benchmark
with zero variance, so the two series are the rule's legs. This is a leg Sharpe-difference test, not a test of mean LS > 0.
The in-window LS-mean test (arch SPA, one model, studentized stationary bootstrap) + Holm is reported as SECONDARY.
CROSS-CHECKS (reported, not gated): the zero-filled arch StepM of v2 s11 (conservative) and arch SPA (lower/consistent/upper).
Evidence for the change (m01/placebo_v2_out/REPORT_t123u.md, commit e475338): zero-filling is conservative for short windows
with non-zero mean (ChangeRoE single-model p 0.125 zero-filled vs 0.024 in-window; AssetTurnover 0.0225 vs 0.0); Option B
raw p < 0.05: 15 zero-filled vs 17 in-window; Holm on in-window SPA p selected 2/114 (B) and 0/114 (A)
(m01/placebo_v2_out/diag_zero_fill_power_t123u.json).
GATE (unchanged threshold): PASS iff Holm-selected (primary test, Option B, gross) <= 10 of 114 (0.95-quantile of
Binomial(114, 0.05)). Costs are not applied at the gate (v2 s11 reasoning unchanged). Code: m01/placebo_v21.py.

## 13. Report requirement: "who is on the losing side and why"
For every rule that survives the family test, the final report carries one plain-words line: who takes the other side of the
trade and why they keep doing it, classified as (i) risk premium (the seller is paid to carry a risk), (ii) mispricing
(the seller is systematically wrong or constrained, e.g. limits to arbitrage), or (iii) data mining (no economic story;
expect decay). Each line cites the original paper (SignalDoc Authors/Year/Journal) and, where available, published evidence
on the mechanism (e.g. post-publication decay as a mispricing signal, McLean & Pontiff 2016 JF 71(1); exact passages to be
quoted at report time, UNVERIFIED now). If no source supports a story, the line says "no documented mechanism: treat as
data mining". The SignalDoc LongDescription supplies what the rule buys and sells.

## 14. Fact-check outcomes folded into the plan (source: /workspace/reports/gemini_trading_factcheck_t124u.md, t124u)
- No technical-indicator voting systems (SMA/RSI/Z-score votes): not added. Evidence cited there: Sullivan, Timmermann &
  White 1999; Bajgrowicz & Scaillet 2012 (fact-check lines 21 and 86).
- No intraday / millisecond trading (fact-check lines 37 and 73).
- Romania 2026 tax, to be applied in the final report's net-of-tax view: gains via a Romanian intermediary 3% (held >= 365
  days) / 6% (< 365 days); gains not via a Romanian intermediary 16%; CASS 10% may apply above 6 minimum gross salaries.
  Sources: PwC Worldwide Tax Summaries https://taxsummaries.pwc.com/romania/individual/income-determination and
  https://taxsummaries.pwc.com/romania/individual/significant-developments (fact-check lines 121-125). Not tax advice;
  a Romanian accountant signs off before any live account.
- Index-fund baseline: the final report shows a low-cost diversified index fund as the baseline every surviving rule must
  beat after costs and tax (fact-check line 118).
- Time-series momentum (Moskowitz, Ooi & Pedersen 2012): noted as a POSSIBLE FUTURE candidate only (fact-check line 53).
  It is NOT added to the frozen family; adding it later needs a new version and its own placebo gate.

## 15. Data addition
OSAP 2026.10 'Firm Level Characteristics/Predictors.parquet' (CC-BY-4.0, no signup) is downloaded and pinned for K1
(BidAskSpread + signal ranks) in later steps. Only its schema and row count are read before step 4 is approved.
