# DR-M0.1 — Decision record, milestone M0.1 (owner order t113u, 2026-12-01)

Source: owner order t113u (relayed by the orchestrating agent; Norbert's text pt113u). Statuses: OWNER-APPROVED (locked by
the owner), PROPOSAL (implemented as code/config flagged 'proposal', pending sign-off, NOT frozen into any spec hash),
TENTATIVE (placeholder constant). FROZEN_SPEC.yaml v1.8 (sha256 28c72e21...) is NOT modified by M0.1.

## 1. Governance and caps [OWNER-APPROVED]
- Sequence: M0.1 -> Owner Sign-off #1 -> M0.2 -> M1 Spec Draft -> Owner Sign-off #2 -> M1 External Hash Freeze.
- M0.1 cap: 4 hours. M0.2 cap: 4 hours.
- M0.2 paid-data budget: $0 (free/open-source only). If the <80% delisted-completeness gate fails, Tier 2/3 single-stock
  rules are downgraded to descriptive-only under worst-case bounds; the budget decision reopens at Tier 1 completion.
- M0.2 and M1 are NOT started in M0.1.

## 2. Tier-1 parameters
- SESOI [PROPOSAL — LOCKED FOR M0.1]: dSR >= +0.10 annualised (post-1x costs) over buy-and-hold; fixed before M0.1,
  never tuned to MDE. Code: m01/config.py SESOI_DSR_ANNUAL.
- Power disclosure [PROPOSAL]: MDE(dSR) computed pre-freeze via bootstrap/placebo (helper m01/sr_boot.py mde_dsr);
  expected underpowered over post-publication windows; Tier 1 = estimation & regime stress-test, not confirmation.
  Not computed for any real rule in M0.1.

## 3. Verdict -> action mapping [PROPOSAL] (m01/config.py VERDICT_ACTION, m01/verdict.py action)
pass -> validated_candidate (eligible for live_forward); pass_underpowered / underpowered -> monitor_only;
factor_explained -> rejected_redundant; fail -> rejected_fail; untestable -> excluded_insufficient_data.

## 4. Strict verdict precedence [PROPOSAL] (m01/verdict.py verdict)
1 untestable: usable_months < 24 OR (where applicable) leg breadth < minimum; 2 fail: ci_high < SESOI;
3 pass: ci_low > 0 AND FDR q < 0.10 AND point_estimate >= SESOI (pass_underpowered if MDE > SESOI);
4 factor_explained: raw pass but timing-aware skill (Treynor-Mazuy / Henriksson-Merton, UNVERIFIED - from memory) or
factor+UMD alpha <= 0 (or its ci_low <= 0); 5 underpowered: everything else.
Implementation choices to sign off: (a) a raw pass without a factor check raises ValueError (no silent pass);
(b) single_stock rules use kind 'factor_umd_alpha' (not specified in t113u); (c) boundaries: ci_high == SESOI is not
fail, point == SESOI can pass, MDE == SESOI is not pass_underpowered, q == 0.10 is not pass.
Not applied to any real rule.

## 5. Leg breadth [TENTATIVE] (m01/config.py LEG_BREADTH)
timing: N/A; single_stock: median >= 20 names/leg and p10 >= 10; industry: median >= 10 of 48 industries.
Calibration on placebo runs only is a later step (not done in M0.1).

## 6. Statistical test [PROPOSAL] (m01/sr_boot.py, m01/SPEC_M01_DIFF.md section 5)
One-sided studentized circular block bootstrap for dSR (Ledoit & Wolf 2008 adaptation, UNVERIFIED against the paper);
block rule b = max(2, ceil(T^(1/3))); B = 10,000; seed 20261201. Tested on synthetic data only.

## 7. Differential testing [PROPOSAL] (m01/SPEC_M01_DIFF.md, m01/diff_harness.py)
Deterministic tolerance 1e-10 absolute; bootstrap tolerance pre-stated in m01/diff_tolerances.json (rule in spec 7).

## 8. Data [MANDATORY]
Ken French files pinned in m01/kf_pinning.json (filenames from the data-library page, URLs, SHA-256, download time,
vintage line, header-detected section start/end dates). Pre-freeze rule: only header text and date stamps are read;
m01/kf_loader.py load_values refuses return values unless decisions/UNFREEZE_M1.flag carries an
'unfreeze_approved_by:' line AND unfreeze=True is passed. The flag does not exist.

## 9. Owner approvals t114u (2026-12-01) [OWNER-APPROVED]
Recorded verbatim in substance from owner order t114u; supersedes the "to sign off" wording of section 4 (a)-(c).
- fail iff ci_high < SESOI; an exact tie ci_high == SESOI is NOT fail and falls through (to underpowered when no
  raw pass). Code: m01/verdict.py verdict(), step 2 (strict '<'). Test: m01/test_t114u.py.
- pass requires strict FDR q < 0.10; q == 0.10 is NOT pass. Code: verdict() raw_pass (strict '<'). Test: test_t114u.py.
- Hard error (ValueError) when the factor check is missing on a pass candidate. Code: verdict() raw-pass branch.
- Default factor check for stock-picking (single_stock) rules: Mkt-RF, SMB, HML, RMW + UMD alpha.
  Code carries only the label 'factor_umd_alpha' (m01/verdict.py FACTOR_KINDS); the factor set is fixed by this record
  and must be implemented as exactly these five factors when the check is built (M1). Not implemented in M0.1.
- Not covered by t114u (still PROPOSAL): point_estimate == SESOI can pass; MDE == SESOI is not pass_underpowered;
  the factor set for industry rules.

## 10. t114u bootstrap calibration result and owner gate
Script m01/calib_t114u.py (synthetic only), outputs m01/calib_t114u_out/{iid,ar1,garch}.json; R = 1,000, T = 240,
B = 10,000, null true (dSR = 0), one-sided nominal 0.05; Clopper-Pearson 95% CIs.
| DGP | b | size (rej/1000) | size 95% CI | coverage of 2-sided 95% CI |
| iid   | 7  | 0.048 (48) | 0.036-0.063 | 0.948 |
| iid   | 12 | 0.048 (48) | 0.036-0.063 | 0.955 |
| AR(1) phi=0.2 | 7  | 0.057 (57) | 0.044-0.073 | 0.940 |
| AR(1) phi=0.2 | 12 | 0.051 (51) | 0.038-0.067 | 0.942 |
| GARCH(1,1) a=0.10 b=0.85 | 7  | 0.048 (48) | 0.036-0.063 | 0.944 |
| GARCH(1,1) a=0.10 b=0.85 | 12 | 0.041 (41) | 0.030-0.055 | 0.942 |
Owner gate (t114u): size <= 0.07 in every cell -> current bootstrap (b = max(2, ceil(T^(1/3)))) LOCKED per the gate;
Politis-White not adopted. Limits: a and b are independent in these DGPs (Ledoit-Wolf 2008 sec. 4.2 uses within-pair
correlation 0.5; a Tier-1 strategy vs buy-and-hold pair is typically far more correlated) - correlated pairs UNTESTED.

## 11. Citation check t114u (m01/citation_check_t114u.md)
Ledoit & Wolf (2008 WP 320) sec. 3.2.2 uses the circular block bootstrap with block size chosen by calibration
(Algorithm 3.1); {1, 2, 4, 6, 8, 10} is their suggested grid for T = 120 and the grid of their simulations.
DEVIATION FOUND: for the ORIGINAL-sample standard error s(dSR-hat) the paper uses kernel estimation ("prewhitened QS
kernel of Andrews and Monahan (1992)"); m01/sr_boot.py se_dsr uses the block estimator with block b instead. The
bootstrap-world standard error (Psi*) matches the paper's formula. Not changed (read-only order); owner decision.
