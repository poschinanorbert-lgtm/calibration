# Claim card: financial_wisdom_2023_200d_sma
**DRAFT. NOT FROZEN. Status: draft.** Nothing on this card was tested now: 0 new trials, no backtest, no database write.

## Who said it, and when
Financial Wisdom (YouTube channel (video 'Best Trading Indicator To Build A Strategy Upon (100 Year Back Test!)')). YouTube upload date 2023-01-06 (yt-dlp upload_date 20230106; duration 626 s). Version we hold: English auto-generated captions, 266 caption lines, fetched 2026-12-02 with youtube-transcript-api 1.2.5 (MIT); the 9 quotes re-checked against the audio with Whisper the same day.

## What was said (exact words, checked against the stored text)
- [f1] "the rule is simple buy the S P 500 Index when price crosses above the 200-day moving average and sell the position when price crosses back down below the 200-day moving average" (rule, at 1:10-1:26) - verified verbatim
- [f2] "the red line represents the average price of the S P 500 Index from the previous 200 days" (rule, at 1:55-2:04) - verified verbatim
- [f3] "represent periods where we would have been in cash positions only" (rule, at 2:30-2:36) - verified verbatim
- [f4] "the results however are undeniable the equity curve from 1960 shows a rather linear increase throughout the decades" (claimed_result, at 1:33-1:43) - verified verbatim
- [f5] "this Equity curve runs from 1960 through to 2020 turning a 100 000 investment into over 5 million but perhaps more importantly with controlled drawdown" (claimed_result, at 0:07-0:22) - verified verbatim
- [f6] "the approach in today's video is based on the largest 500 companies in the US" (universe, at 0:52-0:59) - verified verbatim
- [f7] "the research study was completed by Meb Faber in 2013" (context, at 0:28-0:36) - verified verbatim
- [f8] "the frequency of Trades would have led to some small losses" (cost, at 2:13-2:20) - verified verbatim
- [f9] "when in a cash position it is assumed that we achieved an interest rate aligned to a 90-day treasury bill" (context, at 4:39-4:50) - verified verbatim

Source: https://www.youtube.com/watch?v=aenu7yUxTr8. Stored text sha256 e1742dabaeac5ed89107a26c040bf3396eda6caa50ff08bfee1c525e625219df; timing file sha256 0a40aee3dcfc9c7bbf4a6217cd559721f9ee6d7b676636651154073b95c5a488.

**Source quality: ASR AUDIO CHECKED.** YouTube auto-generated captions, checked against the audio with local Whisper (faster-whisper, CPU int8) on clips around all 9 quotes. 9 of 9 quotes match the audio word for word after normalization (case, hyphens, '&', thousands commas) in both models; the only difference is the spelling of one proper noun in f7. Run on the agent box, not on loop: yt-dlp on loop got HTTP 403 for the audio with every client tried. Audio length 626 s; only clips were transcribed.
Audio check models: faster-whisper 1.2.1 + ctranslate2 4.9.1, Systran/faster-whisper-medium.en rev a29b04bd15381511a9af671baec01072039215e3 (MIT), faster-whisper 1.2.1 + ctranslate2 4.9.1, Systran/faster-whisper-small.en rev d1d751a5f8271d482d14ca55d9e2deeebbae577f (MIT). Audio sha256 f1c4efa1c2ea30a12ab4baed2bb1027a889fbea49bb400c5932b5e0f779e916a (the audio is not committed). Check file: bsd/sources/fw_whisper_check_20261202.json (sha256 1fbe859db6608764143bf593103af2d708a02f0aa15a9703675f6eab290ff95a).
- Difference vs the captions: f7 ('Meb Faber'): both Whisper models write 'Farber', the captions write 'Faber'. Same speech-recognition uncertainty on a name; the author's name is Faber [VERIFIED SOURCE: the Faber 2013 paper on file]. Meaning unchanged.
- Difference vs the captions: First pass: medium.en left out the sentence of f2 and small.en the sentence of f4 in the 3-second clip; both were found word for word when the clip was widened to 8 seconds (not a disagreement).
- Difference vs the captions: Not checked: the audio outside the 9 clips, and what the speaker meant by 'previous 200 days' (f2): the words are confirmed, the meaning stays ambiguous (F5).

## Our reading, in plain words
Hold the S&P 500 while its price is above its 200-day simple moving average; sell and hold cash when it falls below. The video says this avoided most big crashes since 1960 (equity curve 1960-2020).

Asset: S&P 500 Index (price index, as said in f1/f2). Costs: None: nothing is run. A future test would use the project's COST_ONE_WAY 10 bps x 1/2/4.
Benchmark: buy-and-hold of the same index (our reading). Source: tester_default_asset_bh (fixed order: claimant_quote, tester_default_asset_bh, tester_default_rf, none; no ad-hoc picks). The video compares the 200-day rule with the index's own equity curve and crashes (f4); it names no other benchmark for this rule. No quote names a benchmark, so the fixed fallback for a single-asset timing rule is used (tester_default_asset_bh).

Unclear points where we had to choose (most readings the source allows are listed in the YAML):
- F1 Is there a band around the average (e.g. BLL's 1%)? We chose: No band: any cross counts (0%). Does the source settle it? no.
- F2 How often is the cross checked? We chose: At each daily close. Does the source settle it? no.
- F3 When is the trade filled after a cross? We chose: At the close of the signal day. Does the source settle it? no.
- F4 What is held when price is below the average? We chose: Cash (long or flat). Does the source settle it? yes.
- F5 Which 200 days make up the average? We chose: The 200 closes before today ('previous 200 days'). Does the source settle it? yes.
- F6 Which series gives the signal and the returns? We chose: S&P 500 price index (signal and returns). Does the source settle it? yes.

## Link to an existing frozen result
Linked rule: rule_02. Match level: **mapping_not_equivalent**. Reuse of its result allowed: **no**. Approved by the owner: NOT YET.
Why: Equivalence gate failed on F5 and F6 (and the window). Per the gate: no inherited verdict, zero re-runs. Card reading: UNTESTED.
Differences from the claim as made:
- Average window (F5): the video's 'previous 200 days' leaves today's close out; rule_02 includes it (m01/tier1.py:30).
- Series (F6): the video uses the S&P 500 price index; rule_02 uses the CRSP all-US-stock value-weight TOTAL-return index (m01/tier1.py:23-24, :65; SPEC_v2.3.md:65).
- Window: the video shows 1960-2020; rule_02 was run on 1993-01..2020-12 (SPEC_v2.3.md:65).
- Cash: the video's cash rate (90-day T-bill, said for the 10-month section, f9) vs rule_02's 1-month RF (m01/tier1.py:50).
- Band (F1), check frequency (F2) and fill time (F3) match rule_02 ONLY under our chosen readings; the video does not state them.

Convention check against the linked rule (each one is backed by a test that runs the rule's own code on made-up numbers):
- F1: SAME (source silent reading chosen) | claim: no band (0%) | rule: raw = (index > sma): strict, band 0 (m01/tier1.py:31; SPEC_v2.3.md:65 'band 0') | m01/tier1.py:31
- F2: SAME (source silent reading chosen) | claim: checked at each daily close | rule: T2_BLL_SMA200d is 'daily'; pos_sma(daily index, 200) (m01/tier1.py:16, :64-65) | m01/tier1.py:16,64-65
- F3: SAME (source silent reading chosen) | claim: fill at the close of the signal day | rule: position = raw.shift(1): decided at close t, earns close t -> close t+1; no next-open fill (m01/tier1.py:32, :47-54) | m01/tier1.py:32,47-54
- F4: SAME (source states) | claim: long or cash | rule: position is 0 or 1, cash earns RF (m01/tier1.py:31, :50) | m01/tier1.py:31,50
- F5: DIFFERENT (source conflicts) | claim: the 200 closes BEFORE today | rule: rolling(200, min_periods=200).mean() includes today's close (m01/tier1.py:30) | m01/tier1.py:30
- F6: DIFFERENT (source conflicts) | claim: S&P 500 price index | rule: total_index(day mkt_rf, day rf): CRSP all-US total return (m01/tier1.py:23-24, :65) | m01/tier1.py:23-24,65

Decision record: Grok Bot, applying the gate the owner approved (pt169u, Gemini's constraint 3); the link itself is not owner-approved; not one-way, 2026-12-02. Origin: gemini_recommendation. One-way step: no.

## Verdict status
**UNTESTED.** No result is inherited: the link is 'mapping_not_equivalent'.

## Data fit
Claimant data: S&P 500 Index, daily, 1960-2020
Our data: rule_02 uses Ken French DAILY Mkt-RF + RF (CRSP all-US-stock value-weight total return), pinned, 1993-01..2020-12 (SPEC_v2.3.md:65)
Fit: **substitute**. Different index (CRSP all US stocks vs S&P 500), total return vs price index, shorter window (1993 vs 1960). Nothing after the video's date is unsealed.
Proxy status: **unverified_in_repo**.
- Ken French all-US-stock market series used instead of the S&P 500 index named in the video; tracking difference not measured in this repo.
Highest verdict this data can support: substitute_data_cap (Not tested and nothing inherited: the rule_02 link failed the equivalence gate. Even a future test could only say 'holds / does not hold on the CRSP-market substitute', never 'the video's S&P 500 result verified'. All data after the video (2023-01 onward) is in the sealed years.)

## Not tested
- Everything: no inherited result (gate failed), no new run
- The 10-month part of the video (same family as the Faber claim; de-duplicated there)
- The opening '100,000 -> over 5 million' headline (f5): which rule it belongs to is not said
- Anything after the video (2023-01 onward is sealed)

## Tricks checklist (T1-T13)
Every applicable trick is listed. Silence never reads as clearance. A tag only becomes DETECTED or NOT DETECTED after a frozen threshold and a pre-registered test.
- T1 cherry_picked_window: NOT CHECKED: no pre-registered test and no frozen threshold
- T2 survivorship: NOT CHECKED: no pre-registered test and no frozen threshold
- T3 look_ahead: NOT CHECKED: no pre-registered test and no frozen threshold
- T4 hidden_costs: NOT CHECKED: No costs stated for the 200-day rule. No pre-registered test and no frozen threshold.
- T5 overfit_parameters: NOT CHECKED: no pre-registered test and no frozen threshold
- T6 vague_wording: NOT CHECKED: no pre-registered test and no frozen threshold
- T7 trivially_true: NOT CHECKED: no pre-registered test and no frozen threshold
- T8 missing_denominator: NOT CHECKED: no pre-registered test and no frozen threshold
- T9 wrong_benchmark: NOT CHECKED: a structural mismatch (total return vs price-only, F6) is reserved for T9 but has no frozen threshold or pre-registered test, so it is not assessed; the Ken French vs S&P 500 breadth difference is a data note (proxy_status: unverified_in_repo), not a T9 trigger
- T10 leverage_as_skill: NOT CHECKED: no pre-registered test and no frozen threshold
- T11 small_sample: NOT CHECKED: no pre-registered test and no frozen threshold
- T12 regime_dependence: NOT CHECKED: threshold not frozen; the with-benchmark dSR sign-flip rule has not been run
- T13 unverifiable_proof: NOT CHECKED: The equity curve is shown, not published as data. No pre-registered test and no frozen threshold.

## If the owner freezes this claim
Locked (one-way): the exact quotes above, the reading chosen for each unclear point (F1-F6), the benchmark, the cost model, the data scope (through 2020-12), the link decision and the list of caveats. Any later change counts as a change to a frozen rule and needs the owner's go.

