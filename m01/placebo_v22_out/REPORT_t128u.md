# t128u placebo gate under FROZEN_SPEC_v2.2 (sha256 f4800b14b7871edbe7811ed60e7427cbfef9c34eca3edaf4f1f33a879fbeabcc)
114 OSAP placebos, train only (guard cut 2020-12; firm-level files cut at yyyymm 202012), Option B = gate, Option A = sensitivity.
Primary: one-sided NW-HAC mean test (lag floor(4(T/100)^(2/9)): 4 at median T in B, 3 in A) + Holm FWER 0.05.
| Option | Variant | NW-Holm selected | raw NW p<0.05 | Boot-Holm selected | raw boot p<0.05 | median mean (decimal/month) |
|---|---|---|---|---|---|---|
| B | NET 1x (GATE) | 0/114 | 2 | 0 | 4 | -0.00279 |
| B | NET 2x | 0/114 | 0 | 0 | 3 | -0.00570 |
| B | GROSS | 2/114 (BMq, EPq) | 17 | 1 (AssetTurnover) | 15 | 0.00047 |
| A | NET 1x | 0/114 | 3 | 0 | 3 | -0.00291 |
| A | NET 2x | 0/114 | 1 | 0 | 2 | -0.00558 |
| A | GROSS | 1/114 (AssetTurnover) | 7 | 0 | 7 | 0.00036 |
Secondary (gross): Wolf legs + Holm 3/114 (B: AssetTurnover, BetaSquared, EPq), 0/114 (A); zero-filled StepM 0/114 (B and A);
SPA lower/consistent/upper 0.014/0.255/0.2795 (B), 0.1515/0.206/0.2125 (A).
K1 per placebo (mean, decimal/month): B p10 0.0006, median 0.0018, p90 0.0056; 48 months imputed (BidAskTAQ, family median).
Long-only log: not computed (KF market return locked by kf_loader pre-freeze guard; spec s18).
GATE: 0/114 <= 10 -> PASS. Gross also passes (2/114). Note: costs push every placebo mean down (median -0.28%/month), so the
net gate is a weak false-positive check; the gross line is the stronger one and also passes.

## Repair (1 of max 2) after the first run
Run 1 (kept in m01/placebo_v22_out_run1_INVALID_units) was INVALID: (a) OSAP 'ret' is in PERCENT (Release Notes 2026.10
line 81) while K1 and short costs are decimals, so costs were 100x too small (net t differed from gross t by a median of
0.011); (b) 47 placebo signals contain +/-inf values; linear-interpolated quantile breakpoints became NaN and emptied legs in
those months (974 numpy RuntimeWarnings). Fix: LS converted to decimal before costs (placebo_v22.ls_decimal); breakpoints
from finite values, inf stocks kept at the extremes (k1_cost.membership). New tests cover both. Run 2 = the result above
(0 warnings). Run 1 gate figure (2/114) is void.
