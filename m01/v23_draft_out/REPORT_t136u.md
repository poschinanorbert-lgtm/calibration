# REPORT t136u — SPEC_v2.3 DRAFT (not frozen, nothing run on real data)
Order t136u (pt136u, with the pt132u override: the owner creates the flag). No Ken French or FRED value was read, no
market file was sliced, decisions/UNFREEZE_M1.flag was not created, nothing in validation/final_confirm was touched.

## Flag text for the owner (create ONLY after sign-off #2, freeze, push and the trial_log row)
File: D:\Stack\calibration\decisions\UNFREEZE_M1.flag (UTF-8), then commit it yourself as an owner decision record.
```
unfreeze_approved_by: <your order id>
date: <YYYY-MM-DD>
spec_file: SPEC_v2.3.md
spec_sha256: <64-hex value from SPEC_v2.3.sha256>
analysis_commit: <full hash of the pushed commit that contains the v2.3 code>
scope: Ken French F-F_Research_Data_Factors monthly + daily, columns Mkt-RF and RF, dates <= 2020-12 only (train)
reason: v2.3 long-only CAPM alpha + Tier 1 timing, exploratory_posthoc on train <= 2020-12; sign-off #2 done
```

## icacls (owner runs in an ELEVATED PowerShell; the agent does not run it)
```
icacls D:\Stack\calibration\decisions /setowner "BUILTIN\Administrators" /T /C
icacls D:\Stack\calibration\decisions /inheritance:r /grant:r "BUILTIN\Administrators:(OI)(CI)F" "NT AUTHORITY\SYSTEM:(OI)(CI)F" "LOOP\posch:(OI)(CI)RX" /T /C
icacls D:\Stack\calibration\decisions
```
Effect: the agent's non-elevated LOOP\posch token can only read decisions\; writing needs an elevated shell (UAC).
Undo: `icacls D:\Stack\calibration\decisions /reset /T /C` (elevated). Residual risk: the agent runs as the same
Windows user, so the lock holds only if the owner never approves an elevation prompt he did not start himself.

## Summary for sign-off #2 (details in SPEC_v2.3_DRAFT.md §20-§25)
All v2.3 runs are exploratory_posthoc on train <= 2020-12 only. Nothing has been run on real data yet.
- Long-only (§20): 215 OSAP long legs. Primary test: one-sided CAPM alpha > 0 (statsmodels OLS, Newey-West HAC,
  lag floor(4(T/100)^(2/9))), net 1x costs, Holm 5% across 215. Rules without cost data get p = 1. Romano-Wolf StepM
  is a diagnostic only. Descriptives: mean, Sharpe, beta, max drawdown, break-even cost, MDE. Prior expectation:
  little or no alpha in long legs (Stambaugh, Yu & Yuan 2012, verified abstract quote in the spec).
- Costs (§21): no_cost_data for Price, Size, STreversal (OSAP does not provide them; they are not imputed).
  OSAP rebalancing schedule and q_cut ported from 01_PortfolioFunction.R for the 102 non-monthly rules (EW only).
  Cost multiples 1x / 2x / 4x.
- Tier 1 (§22), Holm across 3, test = sr_boot.dsr_test against buy-and-hold, SESOI dSR >= 0.10/yr,
  plus a placebo gate (200 random Markov rules; the gate fails if more than 15 pass):
  T1 Faber 10-month SMA, monthly (Faber 2007, JWM 9(4) 69-79, verified rule text), new row rule_11.
  T2 Brock-Lakonishok-LeBaron 1-200 day SMA, daily (BLL 1992, JF 47(5) 1731-1764, verified quote) = rule_02.
  T3 12-month TSMOM long/flat (Moskowitz-Ooi-Pedersen 2012, JFE 104(2) 228-250; abstract wording UNVERIFIED) = rule_03.
  Control: coin flip (rule_04). Not tested: rule_07 FRED/Druckenmiller and rule_08 Turtle 55-day (no published source).
- Index fee (§23): 0.03%/yr = 0.25 bps/month (Vanguard VTI API expenseRatio 0.0300, as of 2026-04-28).
- Unlock (§24): flag verifier (m01/unlock_verify.py) checks the flag keys, the spec and trial_log hash, that files
  are git-tracked and clean, commit ancestry and timing, and allows one run per purpose (ledger m01/unlock_runs.jsonl).
  The 2020-12 cut is a code constant; no code path reads 2021+.
- trial_log (§25): pending file m01/trial_log_v23_pending.json (647 rows, 646 trials). NOT inserted.

## Cost-fix feasibility
- Rebalancing schedule (102 non-monthly rules): feasible, ported and tested on synthetic data.
- Value weights (28 VW rules): NOT feasible. OSAP has no market-cap column (Predictors.parquet has 211 columns
  and none is size or price). These rules stay EW-approximated and are flagged.
- CRSP filters (68 rules) and NYSE breakpoints (5 rules): NOT reproducible without CRSP; flagged.
- Discrete signals (33 rules): fixed (long = largest category, as in OSAP lines 205-212).

## What Gemini got wrong or left vague
1. It asked to freeze, slice and run in one order. That conflicts with pt132u: you create the flag yourself after sign-off #2.
2. "55-day close-channel" = trial_log rule_08 (Turtle 20/55). It has no verified peer-reviewed source.
3. "FRED timing rules" was never specified. It maps to rule_07 (WALCL/BAA10Y), which is unpublished.
4. "200-day SMA on Mkt-RF+RF": Ken French gives returns, not prices. It needs the daily file and a rebuilt total-return index.
5. "109 rules are overcharged": the direction is UNVERIFIED. VW cannot be fixed. The correct counts are 12 overlap
   (VW and non-monthly) and 118 union; 109 is VW ∪ annual.
6. "Placebo labels explain 2/114": 2/114 is within binomial noise; nothing needs explaining.
7. It left out the discrete-signal error (33 rules), the 68 CRSP filters, combos with no-cost legs,
   the placebo gate that v2.1 §14 requires for TSMOM, and the fact that the ACL lock means little while the agent runs as the same user.
8. It got right: 3 bps/yr = 0.25 bps/month, and Option A is nested in B (confirmed).

## UNVERIFIED
- MOP 2012 abstract wording. Sullivan-Timmermann-White 1999 content (cited for data-snooping context only).
- Direction of the EW-vs-VW cost bias for the 28 VW rules.
- BY-FDR over the whole trial_log is specified but not yet coded.
- The hedged-series StepM is an approximation of alpha StepM (no library routine for StepM on regression alphas).
- Whether the elevation lock works in practice: icacls was prepared, not run.
