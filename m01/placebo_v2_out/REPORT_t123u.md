# t123u step 3 report: placebo gate (FROZEN_SPEC_v2 s5 + s11). HALTED before step 4.
Spec: FROZEN_SPEC_v2.md sha256 14d8f6b159aa3f9bc35dde71142c736f0f69c7c211039e6b2df98106fb873c1c (DigiCert RFC3161, 2026-12-01 10:03:03 UTC).
Data: OSAP_PlaceboPortsFull.parquet sha256 8dc456ba... (matches pin), loaded via m01/partition_guard (train, cutoff
2020-12-31, max date loaded 2020-12-31, 484,269 rows). Only placebo portfolios were opened.

## Gate result (frozen procedure; m01/placebo_v2_out/placebo_gate_v2.json)
| Variant | testable | StepM selected | share | SPA p (lower/consistent/upper) | panel T, block |
|---|---|---|---|---|---|
| B: Jan(Year+1)..2020-12 (GATE) | 114/114 | 0 | 0.000 | 0.014 / 0.255 / 0.2795 | 564, 23 |
| A: 2013-01..2020-12 post-pub (sensitivity) | 114/114 | 0 | 0.000 | 0.1515 / 0.206 / 0.2125 | 96, 9 |
Gate rule: PASS iff selected <= 10/114. VERDICT: PASS. Gross only; costs are not applied at the gate (s11).
Per-rule Wolf test on legs (top vs bottom portfolio, Option B, M = 10,000; reported, not gated): 114 tested; one-sided
p < 0.05: 18; two-sided p < 0.05: 23 (no multiplicity control; a different hypothesis from LS mean > 0).
Check: max |LS - (top - bottom)| = 1.0e-13 across placebos (the LS column is top minus bottom).
Runtime of the gate: 37.4 s.

## Deviation found after the run (diagnostics; NOT used to change the verdict)
The s11 GLUE NOTE says zero-filling leaves each model's t about equal to its in-window t. That holds for the iid t
(EPq 9.09 in-window vs 9.03 zero-filled), but arch's bootstrap studentization also picks up the random number of in-window
months a resample draws. For short-window series with a non-zero mean, the zero-filled test is therefore CONSERVATIVE.
Examples (single-model SPA p, reps 20,000): ChangeRoE 0.125 zero-filled vs 0.024 in-window (120 months); AssetTurnover 0.0225
vs 0.0 (144 months). Option B unadjusted p < 0.05: 15 zero-filled vs 17 in-window.
Size is not inflated: under a true null the mean term vanishes. Power is lost for recently published signals.
Robustness of the verdict: Holm at FWER 0.05 on in-window single-model p (arch SPA k=1, reps 20,000, block 23) selects
2/114 in Option B (AssetTurnover, AssetTurnover_q) and 0/114 in Option A. Both are <= 10, so the verdict is still PASS.
File: m01/placebo_v2_out/diag_zero_fill_power_t123u.json (script m01/diag_t123u_zero_fill.py). Runtime 13.6 min.
Why so few are selected: placebo LS returns are autocorrelated. EPq: lag 1-6 ACF 0.11-0.21; iid t 9.09 vs NW(12) 5.41 vs
stationary-bootstrap t 4.32. iid t-stats therefore overstate significance; the frozen pipeline uses the bootstrap.
PROPOSAL for v2.1 (needs owner sign-off BEFORE step 4, because it changes the frozen family test): replace the zero-filled
StepM by in-window studentized single-model p-values + Holm (valid FWER under any dependence; arch + statsmodels, library
only), and keep zero-filled StepM as a conservative cross-check. Romano-Wolf on an unbalanced panel would be more
powerful but is not available in arch (it requires a balanced panel).
