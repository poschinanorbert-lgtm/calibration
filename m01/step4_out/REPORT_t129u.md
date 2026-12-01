# REPORT t129u — Step 4: first train run of the REAL OSAP predictors (FROZEN_SPEC_v2.2)
Order t129u (owner GO pt129u "go step 4"), 2026-12-01. Spec: FROZEN_SPEC_v2.2.md sha256 f4800b14b7871edbe7811ed60e7427cbfef9c34eca3edaf4f1f33a879fbeabcc
(base commit c740135), plus v2 and v2.1 where v2.2 does not override them. Label: **exploratory_only** (v2 s8 step 4).
Code: m01/step4.py, m01/k1_cost.py (new k1_by_leg); tests m01/test_step4.py. Output: step4_results.json (full),
step4_summary.json, step4_longonly.json, step4_longleg_net_{B,A}.csv, run_stdout.txt, run_stderr.txt. Runtime 1551.8 s.

## Data (all through m01.partition_guard, partition='train', cut 2020-12)
- OSAP_PredictorPortsFull.parquet sha256 76599d94…7ba96 (pin m01/data_pin_t116u.json); 1,157,456 rows, max_date 2020-12-31.
- OSAP_Predictors.parquet sha256 8ed1aae8…71edd (pin m01/data_pin_t127u.json); 4,860,640 rows <= 202012.
- Nothing from validation (2021-01..2023-12) or final_confirm (2024-01..2025-11) was loaded. decisions/UNFREEZE_M1.flag: not present, not created.
- Units: OSAP ret is percent (Release Notes 2026.10 line 81) -> decimal before costs (ls_decimal, t128u fix). +/-inf signals: finite-value breakpoints (t128u fix).
- Signal sign: Predictors.parquet is unsigned (Release Notes lines 75-77); long leg = top q of Sign x signal (matters for long-leg K1 only).
- Check: max |LS - (highest - lowest port)| over 212 predictors = 6.1e-13.
- Family: 212 predictors + 3 combinations (C1 1/N, C2 trailing-120m-mean weights, C3 factor momentum; v2 s4) = 215.
  Untestable (< 24 months): B: Activism1, Activism2, PatentsRD; A: + Governance, ProbInformedTrading. Holm runs over the testable rules.
- Blocks B (factor rules) and C (macro rules) of v2 s1 are NOT run: v2 s1 says "fixed list in spec" but no list was ever frozen (v2, v2.1, v2.2 contain none).
- No FRED/ALFRED data were used (no macro block).

## Results — PRIMARY: one-sided NW-HAC mean test + Holm FWER 0.05 (v2.2 s16)
| Option | Variant | NW-Holm selected | raw p<.05 | Bootstrap-Holm selected | boot raw p<.05 | median mean/month |
|---|---|---|---|---|---|---|
| B (primary) | **NET 1x (gate)** | **1 / 212 testable (215 family): STreversal** | 5 | 1: IO_ShortInterest | 7 | -0.00232 |
| B | NET 2x | 0 | 2 | 0 | 5 | |
| B | GROSS | 12: AnalystRevision, AnnouncementReturn, C1, C3, DivYieldST, EarningsSurprise, ExchSwitch, IO_ShortInterest, STreversal, ShortInterest, SmileSlope, VolumeTrend | 57 | 11 | 51 | 0.00194 |
| A (sens.) | NET 1x | 0 / 210 | 1 | 1: IO_ShortInterest | 2 | -0.00261 |
| A | NET 2x | 0 | 1 | 0 | 1 | |
| A | GROSS | 1: SmileSlope | 39 | 2: IO_ShortInterest, dVolCall | 43 | 0.00106 |

Net-1x survivor (Option B):
| Rule | Window | T | gross mean | K1 mean | net1x mean | NW t | lag | Holm p | boot p / boot-Holm p | net2x mean, t, Holm p | Option A net1x |
|---|---|---|---|---|---|---|---|---|---|---|---|
| STreversal (Jegadeesh 1990 JF) | 1991-01..2020-12 | 360 | 0.0182 | 0.00346 (FAMILY MEDIAN, imputed) | **0.01374** | **3.70** | 5 | **0.0229** | 0.0013 / 0.273 (not selected) | 0.00928, 2.56, 1.0 | 0.00236, t 0.47, Holm 1.0 |

CRITICAL CAVEAT on the only survivor: STreversal has no firm-level signal in Predictors.parquet (Release Notes line 73), so under
v2.2 s19 it gets the family-median K1 (0.00346/month). It is a 1-month reversal sort (SignalDoc: Portfolio Period 1, decile,
signal = last month's return), i.e. near-complete monthly turnover. Its break-even K1 is gross - 10 bps = 0.0172/month. Measured
own-K1 of other high-turnover rules: MomSeasonShort 0.0268, MomSeason 0.0257, MomSeason06YrPlus 0.0233, IndRetBig 0.0227,
dVolPut 0.0224 (family p90 0.0147, median 0.00249). If STreversal's true K1 is in that range, the net-1x mean is about zero or
negative. The survival is therefore most likely an artefact of the cost imputation, not evidence. It also fails the bootstrap
robustness check (boot-Holm p 0.273), fails NET 2x (Holm p 1.0) and fails Option A (2013-2020: net1x t 0.47).
Treat it as NOT a credible survivor until its own K1 is measured (needs its signal, which OSAP does not ship; computing it
needs CRSP = WRDS subscription, or our own build — not done).

Bootstrap-only selection: IO_ShortInterest (Asquith, Pathak & Ritter 2005 JFE; B window 2006-01..2020-12, T 180): net1x mean
0.03095/month, NW t 2.74, NW-Holm p 0.647 (not selected by the primary), boot p 0.0001, boot-Holm p 0.021; A: net1x 0.03748, t 2.43,
boot-Holm p 0.0. Primary and robustness DISAGREE (the 3%/month mean with very fat tails gives a modest HAC t but a tiny bootstrap
p). Not a primary survivor.

Combinations (B, 2006-01..2020-12, 102 eligible inputs Year <= 2005): gross C1 0.00206 (t 4.08, selected), C2 0.00563 (t 3.43),
C3 0.00378 (t 3.63, selected); NET 1x C1 -0.00273, C2 +0.00007 (t 0.04), C3 -0.00147: none survives costs.

## SECONDARY (gross, never used for selection; v2.2 s17)
- Wolf leg-vs-leg Sharpe + Holm: B 7 (AnalystRevision, AnnouncementReturn, DivYieldST, EarningsSurprise, ExchSwitch, MS, VolumeTrend); A 2 (CompEquIss, CredRatDG).
- Zero-filled StepM (reps 2000): B 0, A 0.  SPA (lower/consistent/upper): B 0.001 / 0.1425 / 0.1425; A 0.061 / 0.1195 / 0.12.

## Losing side (v2.1 s13) for the net-1x survivor
STreversal — buys last month's losers, sells last month's winners. Who loses: impatient traders who demand liquidity (their
urgent buying/selling pushes prices away from value for a month), paying the contrarian who supplies it. Class (i) compensation
for providing liquidity (risk premium for constrained liquidity suppliers). Sources: original paper Jegadeesh 1990, JF 45(3)
881-898, abstract (Wiley/RePEc, fetched 2026-12-01) documents only the negative first-order serial correlation and states no
mechanism; mechanism from Nagel 2012, RFS 25(7) 2005-2039, abstract verbatim: "The returns of short-term reversal strategies in
equity markets can be interpreted as a proxy for the returns from liquidity provision." Part of a measured monthly reversal can be
bid-ask bounce that a real trader cannot earn: UNVERIFIED here (not checked in a primary source).

## Long-only excess (v2.2 s18) and index-fund baseline (v2.1 s14): BLOCKED, not computed
Both need Ken French Mkt-RF + RF. The file is already pinned (raw/kf/2026-12-01/F-F_Research_Data_Factors_CSV.zip, sha256
b03d39e4…98618, m01/kf_pinning.json; re-verified at run time). KF values are only readable through m01/kf_loader.load_values,
which refuses unless decisions/UNFREEZE_M1.flag exists with 'unfreeze_approved_by: <id>' (two-key guard). Creating that flag is
forbidden to the agent, so the guard was NOT bypassed. Long-leg net series are saved (step4_longleg_net_{B,A}.csv), so once the
owner creates the flag, `python -m m01.step4 m01\step4_out --longonly-only` computes both in seconds.

## Deviations / UNVERIFIED
1. K1 is an UNVERIFIED proxy (EW legs for 28 VW rules, monthly rank drift for 92 annually rebalanced rules, no CRSP screens);
   82 predictors use q = 0.2 because SignalDoc 'LS Quantile' is blank. Price, Size, STreversal: family-median K1 (see caveat).
2. Combination costs = weighted component costs (component K1 + short cost); switching cost between components (C2, C3) not
   charged and netting across components ignored. C2 weights = positive part of trailing 120-month mean (min 24 months): our
   adaptation, flagged in v2 s4.
3. K2 implementability screen (v2 s6/D2: LiqScreen_ME_gt_NYSE20pct, HoldPer_12 portfolios) not run: files not downloaded.
4. Factor (B) and macro (C) rule blocks not run (no frozen list).
5. Long-only excess and index baseline BLOCKED (above).
6. Holm 1979 citation details remain UNVERIFIED (v2.1 s12); Chen-Zimmermann quote/SE formula UNVERIFIED (v2.2 s16).
Repairs used in step 4: 0.
