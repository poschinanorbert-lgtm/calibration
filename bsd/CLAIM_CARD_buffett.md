# Claim card: buffett_2013_ninety_ten_trust_advice
**DRAFT. NOT FROZEN. Status: draft.** Nothing on this card was tested now: 0 new trials, no backtest, no database write.

## Who said it, and when
Warren E. Buffett (Chairman of the Board of Berkshire Hathaway (signs the letter as such)). Berkshire Hathaway 2013 annual letter to shareholders, dated February 28, 2014. Version we hold: 2013ltr.pdf from berkshirehathaway.com (23 pages in the text extraction).

## What was said (exact words, checked against the stored text)
- [b1] "Put 10% of the cash in short-term government bonds and 90% in a very low-cost S&P 500 index fund." (rule, page 19) - verified verbatim
- [b2] "I believe the trust's long-term results from this policy will be superior to those attained by most investors - whether pension funds, institutions or individuals - who employ high-fee managers." (claimed_result, page 19) - verified verbatim
- [b3] "(I suggest Vanguard's.)" (universe, page 19) - verified verbatim
- [b4] "So ignore the chatter, keep your costs minimal, and invest in stocks as you would in a farm." (cost, page 19) - verified verbatim
- [b5] "One bequest provides that cash will be delivered to a trustee for my wife's benefit." (context, page 19) - verified verbatim
- [b6] "My advice to the trustee could not be more simple" (context, page 19) - verified verbatim
- [b7] "February 28, 2014" (context, page 23) - verified verbatim

Source: https://www.berkshirehathaway.com/letters/2013ltr.pdf. Stored copy sha256 ad24565997a09a1f7ef752da875161a24e025329510f3489afd912ff1e2673f5 (text 74ec2ad217fdb39b8be41fc8ff17e7098b51ee1295c08217bfca46b32c1e6a26).

## Our reading, in plain words
Hold 90% of the money in a US stock index fund and 10% in short-term government bonds (T-bills), rebalance back to 90/10 once a year, pay low costs, and compare nothing: the letter names no benchmark. Buffett's own yardstick is a belief that the result beats most investors who pay high fees.

Asset: two sleeves: CRSP all-US-stock value-weight total return (90%; a proxy, NOT the S&P 500) and one-month T-bills (10%). Costs: Fee 0.03% per year on the equity sleeve (a PROJECT ASSUMPTION pre-registered at REPORT_t142u.md:119, not from the letter; fee rows 0.00% and 0.10% as sensitivities), charged as fee/12 per month. Bond sleeve fee 0. Trading cost 10 bps one-way (COST_ONE_WAY) times the fraction of the portfolio traded, at the first purchase and at each rebalancing. Multiples 1x, 2x, 4x; NET at 1x is primary. Taxes ignored (the letter says nothing on them).

Unclear points where we had to choose (most readings the source allows are listed in the YAML):
- B1 What exactly is the '90% in a very low-cost S&P 500 index fund'? We chose: The S&P 500 total return index, with a small annual fund fee taken off. Does the source settle it? no.
- B2 What are 'short-term government bonds'? We chose: Treasury bills: the 1-month risk-free rate in our data. Does the source settle it? no.
- B3 How is the 90/10 mix kept over time? We chose: Rebalanced back to 90/10 once a year at the December month-end. Does the source settle it? no.
- B4 Is anything added to or taken out of the trust? We chose: One lump sum at the start, income reinvested, no withdrawals. Does the source settle it? unknown.
- B5 How long is 'long-term'? We chose: Not defined: no horizon is tested. Does the source settle it? no.
- B6 What does 'most investors ... who employ high-fee managers' mean as a measurable comparison? We chose: The policy beats the median of a defined group of high-fee managers. Does the source settle it? no.

## Link to an existing frozen result
Linked rule: None. Match level: **none**. Reuse of its result allowed: **no**. Approved by the owner: NOT YET.
Why: No existing frozen result applies, so nothing is inherited. Verdict for the claim as a whole: untestable (P2, P3); P1 is descriptive only.
Differences from the claim as made:
- No frozen rule tests a fixed 90/10 allocation. The Tier-1 rules are T1 Faber SMA10m (rule_11), T2 BLL SMA200d (rule_02) and T3 TSMOM 12m (rule_03); all are timing rules. rule_11/02/03 are not equivalent to a static allocation.
- The project's index-fund baseline (buy-and-hold with fee 0.03%) is a comparator in the Tier-1 report, not a rule for this claim.

Decision record: Grok Bot draft, following Claude's recommendation (relayed t167u); owner has not approved; not one-way, 2026-12-02. Origin: claude_recommendation. One-way step: no.

## Verdict status
**UNTESTED.** No result is inherited: the link is 'none'.

## Testable and untestable parts (decided before any data was looked at)
- [P1] **TESTABLE**: A 90% S&P 500 index fund / 10% short-term government bonds policy, and its cost drag (the 'very low-cost' and 'keep your costs minimal' wording) (quotes b1, b4). Why: Fully mechanical once the proxies, the rebalancing rule and the costs are fixed (see the test design). Result = numbers describing the policy (return, volatility, worst drawdown, cost drag). It describes the policy; it does not test anything Buffett claimed to be better than.
- [P2] **UNTESTABLE**: The trust's long-term results will be superior to those attained by most investors who employ high-fee managers (quotes b2). Why: No defined benchmark. 'most', 'high-fee' and 'long-term' have no definition in the letter. We hold no return data for a population of high-fee managers. Comparing with a benchmark we pick ourselves (for example a 100% index fund or a 60/40 mix) would test a different claim and would be the wrong_benchmark trick (T9). Needs: An owner-defined benchmark: (1) a named population of high-fee managers or funds with a stated fee threshold, (2) a survivorship-free return source for it, (3) a stated meaning of 'most' (for example: policy beats the median of the group) and (4) a stated horizon for 'long-term'.
- [P3] **UNTESTABLE**: The statement is a belief about the future results of one specific trust ('I believe ... will be') (quotes b2, b5). Why: It is a forecast about the future. The trust's real results are not observable now and a backtest of the policy does not measure them. Needs: Forward observation of the trust, or of a pre-registered paper portfolio, over a horizon fixed in advance. Nothing like that exists today.

## Test design, fixed before any data run (the drafter looked at NO returns)
**Purpose: Pipeline demonstration, NOT a debunking test. The result is close to predetermined: a 90% stock mix over 82 months (2014-03..2020-12), a mostly rising market, is very likely to beat T-bills [UNVERIFIED: general market history, not computed here], and nothing is compared with high-fee managers. The run would only show that the form, the costs and the card work end to end.**
- Equity sleeve: CRSP value-weight return of all US stocks on NYSE, AMEX and NASDAQ (CRSP share codes 10 and 11), taken as Ken French Mkt-RF + RF (French's US factor description, f-f_factors.html) [VERIFIED SOURCE]. This is NOT the S&P 500: it also holds mid and small caps.
- Bond sleeve: Ken French RF monthly (one-month Treasury bill rate; Ibbotson Associates through May 2024 per French's page) with no fee
- Weights: 90% equity sleeve / 10% bond sleeve; one lump sum invested at the close of 2014-02 (the letter's month); no withdrawals or additions
- Dividends: Mkt-RF + RF is a total return (dividends included): French's library says its returns 'include dividends and capital gains' [VERIFIED SOURCE on French's international factor pages, e.g. f-f_developed.html]; for the US file this rests on CRSP's RET including dividends [secondary sources; the US page itself does not use the word: UNVERIFIED on that page]. Dividends are therefore reinvested inside each month's return, immediately in the equity sleeve. No dividend cash sits in T-bills; only the December rebalance moves money between the sleeves.
- Rebalancing: Back to 90/10 once a year. Between rebalances the weights drift with returns.
- Rebalance execution: Fill at the close of the last trading day of December (the December month-end value of each sleeve in the monthly data); the new weights earn January's return onward. No January-open fill. Monthly data have no intra-month prices, so no other fill time is possible. Calendar count for 2014-03..2020-12: 7 December month-ends (2014..2020). The 2020-12 close is the window's LAST month-end, so it is NOT traded (its weights would first earn January 2021, which is sealed): 6 rebalances are traded, plus the first purchase at the close of 2014-02.
- Costs: Primary: 0.03%/yr fee on the equity sleeve (fee/12 per month) + 10 bps one-way x fraction of the portfolio traded, at the first purchase and at each traded December rebalance (6 of them; NET 1x). Taxes ignored.
- Fee source: Project assumption, pre-registered at m01/v23_out/REPORT_t142u.md:119 (index-fund baseline fee 0.03%/yr). NOT from the letter, which gives no number. Sensitivity rows 0.00% and 0.10%/yr [PROPOSAL].
- Primary window: 2014-03..2020-12 (82 months). How chosen, without data: Start = the first full calendar month after the letter's date (February 28, 2014, quote b7), so the whole window lies after the advice was published. End = the last month of unsealed data (2020-12; validation starts 2021-01). Both dates follow from the letter date and the data boundary alone, written before any data was opened.
- Descriptive-only window: All Ken French monthly history in the registered data up to 2020-12 (French's page: monthly returns start July 1926 [VERIFIED SOURCE for the library; not checked in the repo copy]) for the same fixed policy. Hindsight (the policy was designed knowing it), no verdict, a sensitivity row.

Trials (n_trials = 1). Rule: Gemini's rule (pt169u): cost multiples, fee levels and rebalancing variants are sensitivity rows under ONE primary descriptive run, because none of them produces its own headline verdict. They do not count as trials. (The earlier draft counted 3 trials: TR1 plus the two rebalancing variants S1/S2; it never counted cost tiers.)
- TR1 (descriptive): metric annualized return, annualized volatility, maximum drawdown and cost drag of the 90/10 policy, NET 1x; benchmark none (descriptive only; P2's benchmark is not defined); cost tier 1x: 10 bps one-way + 0.03%/yr fee; window 2014-03..2020-12; Holm family descriptive_only, excluded from Holm/DSR: yes
trial_log: only when run. Nothing is written to trial_log by this draft (it stays at 657). When the run actually happens, TR1 becomes one row (657 -> 658), marked descriptive_only and excluded from every hypothesis Holm/DSR denominator (owner t172u).
December rebalances in the window (calendar count): 7; traded: 6.

Sensitivity rows under the primary run (not trials, no headline verdicts):
- Cost multiple 2x and 4x (20 and 40 bps one-way), and gross (0x)
- Fee 0.00%/yr and 0.10%/yr instead of 0.03%/yr [PROPOSAL]
- Rebalancing monthly (S1) and never after the first purchase (S2)
- Descriptive-only long window (all history to 2020-12)

Holm family: none (size M = n/a). Not in any hypothesis Holm family: holm_family 'descriptive_only', exclude_from_holm true (owner t172u). The run tests no hypothesis and computes no p-value, so there is nothing to correct, and it must never enter a hypothesis Holm/DSR denominator. If the owner later defines a P2 benchmark, that hypothesis test gets its own family id and M fixed before any data [PROPOSAL: family 'claims_allocation_v1'].
Gate before any data run: A data run is a new purpose in the one-run unlock ledger: it needs a flag made by the owner and a new analysis commit. This draft creates no flag. Freezing this form is one-way and also needs the owner's explicit go.

## Candidate trick tags (NOT tags: thresholds are not frozen, nothing is assessed)
- T9 wrong_benchmark: trigger quote(s) b1, b2. Threshold frozen: NO. Draft rule [PROPOSAL, not frozen]: Trigger whenever a proxy series substitutes for the claimed benchmark/instrument, unless verified overlap data shows correlation >= 0.98 AND |dSR| <= 0.05 (tools: bsd/tricks.py T9). Would the draft fire now? YES (b1 names an S&P 500 index fund; our equity sleeve is the CRSP all-US-stock series (Ken French Mkt-RF + RF) and we hold no overlap series with the S&P 500 total return. Every Ken French substitution triggers T9 today. b2 (high-fee managers) names no benchmark at all, which is why P2 stays untestable.) Missing before a freeze: Owner's approval to freeze the 0.98 / 0.05 numbers; A verified overlap series (S&P 500 total return vs CRSP total return) if the trigger is ever to be cleared; not held. Note: [PROPOSAL] Freeze as drafted. P2's benchmark is a separate, still undefined question.
- T11 small_sample: trigger quote(s) b2. Threshold frozen: NO. Draft rule [PROPOSAL, not frozen]: Trigger if fewer than 30 independent trade/rebalance events; for active strategies also if fewer than 120 months. Periodic strategies with fewer than 30 rebalances trigger on the event count (tools: bsd/tricks.py T11). Would the draft fire now? YES (Calendar count for 2014-03..2020-12: 7 December month-ends, 6 traded (the 2020-12 close is not traded), plus 1 first purchase: far below 30. The window is also 82 months, below 120.) Missing before a freeze: Owner's approval to freeze 30 events / 120 months. Note: [PROPOSAL] Freeze as drafted. Note: the '< 120 months for periodic strategies with < 30 rebalances' clause adds nothing beyond '< 30 events'.
- T12 regime_dependence: trigger quote(s) b2. Threshold frozen: NO. Draft rule [PROPOSAL, not frozen]: 50/50 chronological split of the window, skipped if the window is under 60 months. With a benchmark: trigger if dSR > 0 in one half and < 0 in the other. For descriptive cards without a benchmark (this one): [PROPOSAL, NOT APPROVED] trigger if the sign of the excess return over T-bills flips between the halves, or the larger max drawdown is more than 2x the smaller. Would the draft fire now? cannot be decided without returns Missing before a freeze: Owner's decision on the descriptive divergence rule (sign flip of excess return vs T-bills, or max-drawdown ratio > 2x); Owner's approval to freeze the 50/50 split and the 60-month floor; Returns: the rule needs data from the run, so nothing can be decided now. Note: [PROPOSAL] Halves for this window: 2014-03..2017-07 and 2017-08..2020-12 (41 months each; the window is 82 >= 60 so the split applies).

## Data fit
Claimant data: A trust that would hold a low-cost S&P 500 index fund (Vanguard suggested) and short-term US government bonds.
Our data: Ken French monthly Mkt-RF + RF (CRSP value-weight return of all US stocks, dividends included; NOT the S&P 500) and RF (1-month T-bill rate), through 2020-12 only. No fund-manager data.
Fit: **substitute**. Market total return is close to but not the S&P 500; T-bills are the shortest part of short-term government bonds; the real fund's fees and tracking are not in our data [UNVERIFIED]. There is no data at all for the high-fee managers in P2.
Highest verdict this data can support: descriptive_only (Pipeline demonstration, not a debunking test. A data run could only DESCRIBE what the fixed 90/10 policy would have done on US-market substitute data. It could not support or refute 'superior to most investors who employ high-fee managers', because no benchmark for those managers is defined or held. The headline claim stays 'untestable' until the owner defines one.)

## Not tested
- P2: superiority over high-fee managers (no benchmark; untestable)
- P3: the trust's future results (a forecast)
- The actual Vanguard fund, its real fees and tracking
- Any horizon described as 'long-term'
- Taxes, withdrawals, additions
- Anything from 2021-01 onward (sealed)

## Tricks checklist (T1-T13)
All 13 are `not_assessable`: a tag only changes when a pre-registered test crosses its threshold. Nothing has been run for any tag.
T1 cherry_picked_window, T2 survivorship, T3 look_ahead, T4 hidden_costs, T5 overfit_parameters, T6 vague_wording, T7 trivially_true, T8 missing_denominator, T9 wrong_benchmark, T10 leverage_as_skill, T11 small_sample, T12 regime_dependence, T13 unverifiable_proof

## If the owner freezes this claim
Locked (one-way): the exact quotes above, the reading chosen for each unclear point (B1-B6), the benchmark, the cost model, the data scope (through 2020-12), the link decision and the list of caveats. Any later change counts as a change to a frozen rule and needs the owner's go.

