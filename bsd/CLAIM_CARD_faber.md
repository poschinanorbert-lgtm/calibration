# Claim card: faber_2007_10m_sma_timing
**DRAFT. NOT FROZEN. Status: draft_linked.** Nothing on this card was tested now: 0 new trials, no backtest, no database write.

## Who said it, and when
Mebane T. Faber (author (practitioner paper; Cambria Investment Management)). May 2006 working paper; Spring 2007 The Journal of Wealth Management; February 2009 and February 2013 updates. Version we hold: SSRN 962461, 2013 update as hosted on the author's site (70 pages, creator Microsoft Word 2010).

## What was said (exact words, checked against the stored text)
- [q1] "Buy when monthly price > 10-month SMA." (rule, page 21) - verified verbatim
- [q2] "Sell and move to cash when monthly price < 10-month SMA." (rule, page 21) - verified verbatim
- [q3] "All entry and exit prices are on the day of the signal at the close." (execution, page 22) - verified verbatim
- [q4] "The model is only updated once a month on the last day of the month." (execution, page 22) - verified verbatim
- [q5] "All data series are total return series including dividends, updated monthly." (data, page 22) - verified verbatim
- [q6] "Cash returns are estimated with 90-day Treasury bills" (cost, page 22) - verified verbatim
- [q7] "Taxes, commissions, and slippage are excluded" (cost, page 22) - verified verbatim
- [q8] "the timing solution improved compounded returns while reducing risk" (claimed_result, page 22) - verified verbatim
- [q9] "approximately 70% of the time and making less than one round-trip trade per year" (claimed_result, page 23) - verified verbatim
- [q10] "empirical results are equity-like returns with bond-like volatility and drawdown." (claimed_result, page 18) - verified verbatim
- [q11] "To demonstrate the logic and characteristics of the timing system, we test the S&P 500 back to 1901." (universe, page 22) - verified verbatim
- [q12] "US Large Cap, S&P 500" (universe, page 15) - verified verbatim
- [q13] "Foreign Developed, MSCI EAFE" (universe, page 15) - verified verbatim
- [q14] "US 10-Year Government Bonds" (universe, page 15) - verified verbatim
- [q15] "Commodities, Goldman Sachs Commodity Index" (universe, page 15) - verified verbatim
- [q16] "Real Estate Investment Trusts, NAREIT Index" (universe, page 15) - verified verbatim

Source: https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf. Stored copy sha256 f2dabb6d31b18901cb64a0f57cea86f32f514570dcb5840fbeaa4877f24bdd3f (text 392a59619bd3580d1d1cdf22298769b4411dcaf7cfbfad62c430888cc2cac722).

## Our reading, in plain words
At each month-end, hold the asset if its total-return index closes above its 10-month simple average; otherwise hold cash. Trade at that month-end close. Compare with buying and holding the same asset. Faber's yardstick: similar return, lower volatility and shallower drawdowns.

Asset: one asset at a time; the paper's demonstration asset is the S&P 500 total return (p22); in our test: US market total return. Costs: 10 bps one-way x multiple x |position change| (m01/tier1.py:4,20, m01/config.py COST_ONE_WAY); NET 1x primary; 2x, 4x and gross also reported.
Benchmark: buy-and-hold of the same asset. Source: claimant_quote (fixed order: claimant_quote, tester_default_asset_bh, tester_default_rf, none; no ad-hoc picks). Faber compares timing with buying and holding the same index (p22). Ours: US market total return buy-and-hold, same months.

Unclear points where we had to choose (most readings the source allows are listed in the YAML):
- A1 Which asset does the rule run on? We chose: One asset alone, demonstrated on the S&P 500 total return (p22). Does the source settle it? yes.
- A2 Does the 10-month average include the current month-end close? We chose: Yes: average of the last 10 month-end closes including this month's. Does the source settle it? no.
- A3 What happens when the close equals the average exactly? We chose: Cash (strictly greater is required to hold). Does the source settle it? no.
- A4 Total-return index or price-only index? We chose: Total return including dividends (q5). Does the source settle it? yes.
- A5 Which cash rate is earned while out of the market? We chose: 1-month risk-free rate from the Ken French file. Does the source settle it? yes.
- A6 When is the trade made? We chose: At the same month-end close that produced the signal (q3). Does the source settle it? yes.
- A7 What counts as 'it works'? We chose: Similar return with lower volatility and drawdown (Faber's wording, q8-q10). Does the source settle it? yes.

## Link to an existing frozen result
Linked rule: rule_11. Match level: **adapted**. Reuse of its result allowed: **yes**. Approved by the owner: NOT YET.
Why: Same rule text (q1, q2), same monthly close-versus-10-month-average cash switch, same signal and holding timing as Faber's note 1 (q3). The result may be quoted ONLY for the single-asset US-market sub-claim, labelled 'adapted', with the caveats listed. It says nothing about the five-asset system.
Differences from the claim as made:
- Asset: ours is the US market total return (Ken French Mkt-RF + RF); Faber's single-asset demonstration is the S&P 500 total return (Global Financial Data).
- Universe: Faber's main system times five asset classes; rule_11 covers one US equity series only.
- Cash: 1-month risk-free (ours) vs 90-day T-bills (Faber, q6).
- Window: 2008-01..2020-12 post-publication, 156 months (ours) vs 1901-2012 and 1973-2012 samples (Faber).
- Metric: the frozen test is a one-sided studentized bootstrap Sharpe-difference vs buy-and-hold; Faber's yardstick is compounded return, volatility and drawdown, reported without a test.
- Costs: ours charge 10 bps one-way (x1, x2, x4); Faber excludes costs.
- SMA convention: current month included in the average and equality means cash; the source is silent on both.

Convention check against the linked rule (each one is backed by a test that runs the rule's own code on made-up numbers):
- A2: SAME (source states) | claim: 10-month average includes the current month-end close | rule: index.rolling(10, min_periods=10).mean() includes the current close (m01/tier1.py:30) | m01/tier1.py:30
- A3: SAME (source states) | claim: close equal to the average means cash | rule: raw = (index > sma): equality gives 0 = cash (m01/tier1.py:31) | m01/tier1.py:31
- A4: SAME (source states) | claim: total-return index | rule: index = (1 + Mkt-RF + RF).cumprod() (m01/tier1.py:23-24) | m01/tier1.py:23-24
- A6: SAME (source states) | claim: signal and trade at the same month-end close, position earns the next month | rule: position = raw.shift(1), earns month t+1 return (m01/tier1.py:32 and :50) | m01/tier1.py:32,50

Decision record: Grok Bot draft, following Claude's recommendation (relayed t165u/t167u); owner has not approved; not one-way, 2026-12-02. Origin: claude_recommendation. One-way step: no.

## Inherited result (read from m01/v23_out/REPORT_t142u.md line 109, not recomputed)
Window 2008-01..2020-12 (156 months). Label in our report: underpowered (step 5; ci_low < 0). Sample label: exploratory_posthoc.
**Neutral label: insufficient data (underpowered).**
Caveats:
- Sharpe difference vs buy-and-hold, per year: 0.17175, 95% CI [-0.31549, 1.00686], Holm p 0.6953 (family = 3 Tier-1 rules), one-sided p 0.2318, MDE 0.6608 (REPORT_t142u.md:109). The point value is above the 0.10 effect-size floor, but the interval includes zero.
- Label exploratory_posthoc (tier1_v23_results.json): seen after the fact, not a confirmation.
- Verdict is on our Sharpe-difference reading (A7 r2), not on Faber's own yardstick. Descriptive only, no interval: max drawdown -18.14% for the rule vs -47.68% for buy-and-hold, net 1x, 2008-01..2020-12 (tier1_v23_results.json, rules.T1_Faber_SMA10m.net1x).
- Bootstrap p-value uses B=10000 (REPORT_t142u.md:102). Block-length sensitivity and a t/bootstrap re-check of the normal approximation are open items (bsd/TODO_next.md).
- Run printed RuntimeWarning 'divide by zero' at m01/sr_boot.py:79 (REPORT_t142u.md:116); not repaired.
- Window 2008-2012 overlaps the sample of Faber's own 2013 update.

## Data fit
Claimant data: S&P 500 total return 1901-2012 (single-asset demo); and five asset classes 1973-2012: S&P 500, MSCI EAFE, 10-year US government bonds, Goldman Sachs Commodity Index, NAREIT (q12-q16), from Global Financial Data.
Our data: Ken French F-F monthly market return and risk-free rate: asset = Mkt-RF + RF, cash = RF, via m01/kf_slice, through 2020-12 only (SPEC_v2.3.md s22; UNFREEZE_M1 scope).
Fit: **substitute**. A broad US market series is a substitute for the S&P 500 total return (close, not identical). The four other asset classes are not in our data. Faber's index series come from Global Financial Data (p15, p22), which we do not hold.
Proxy status: **unverified_in_repo**.
- Ken French all-US-stock market series used instead of the S&P 500 total return named in the paper; tracking difference not measured in this repo.
Highest verdict this data can support: substitute_data_cap (Single-asset US-equity version only, on US-market substitute data, 2008-01..2020-12. A result may be reported as 'holds / does not hold on the US-market substitute', never as 'Faber's multi-asset claim verified'.)

## Not tested
- Faber's five-asset equal-weight system (the paper's main claim).
- Faber's own yardstick (compounded return, volatility, drawdown) with intervals.
- S&P 500 total return series itself (not in our data).
- Other moving-average lengths (Faber Figure 15 shows other lengths).
- Anything from 2021-01 onward (sealed).

## Tricks checklist (T1-T13)
Every applicable trick is listed. Silence never reads as clearance. A tag only becomes DETECTED or NOT DETECTED after a frozen threshold and a pre-registered test.
- T1 cherry_picked_window: NOT CHECKED: no pre-registered test and no frozen threshold
- T2 survivorship: NOT CHECKED: no pre-registered test and no frozen threshold
- T3 look_ahead: NOT CHECKED: no pre-registered test and no frozen threshold
- T4 hidden_costs: NOT CHECKED: Claimant excludes costs (q7); our test charges them. No pre-registered test yet for this tag.
- T5 overfit_parameters: NOT CHECKED: no pre-registered test and no frozen threshold
- T6 vague_wording: NOT CHECKED: no pre-registered test and no frozen threshold
- T7 trivially_true: NOT CHECKED: no pre-registered test and no frozen threshold
- T8 missing_denominator: NOT CHECKED: no pre-registered test and no frozen threshold
- T9 wrong_benchmark: NOT CHECKED: no structural mismatch has been assessed; the Ken French series is a same-class total-return proxy recorded in data_notes (proxy_status: unverified_in_repo), not a T9 trigger
- T10 leverage_as_skill: NOT CHECKED: no pre-registered test and no frozen threshold
- T11 small_sample: NOT CHECKED: Inherited test has 156 months and MDE 0.6608 > SESOI 0.10; recorded as a caveat, not a tag decision. No frozen threshold.
- T12 regime_dependence: NOT CHECKED: threshold not frozen; the with-benchmark dSR sign-flip rule has not been run
- T13 unverifiable_proof: NOT CHECKED: no pre-registered test and no frozen threshold

## If the owner freezes this claim
Locked (one-way): the exact quotes above, the reading chosen for each unclear point (A1-A7), the benchmark, the cost model, the data scope (through 2020-12), the link decision and the list of caveats. Any later change counts as a change to a frozen rule and needs the owner's go.

