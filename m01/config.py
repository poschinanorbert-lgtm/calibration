"""M0.1 constants. status: 'proposal' = implemented pending owner sign-off (not frozen into any spec hash);
'locked_for_M0.1' = owner-fixed for M0.1 (t113u); 'tentative' = placeholder to be calibrated on placebo runs only (later step)."""
SESOI_DSR_ANNUAL = 0.10          # status: proposal, locked_for_M0.1 (t113u): dSR >= +0.10 annualised, post-1x costs, vs buy-and-hold; never tuned to MDE
MIN_USABLE_MONTHS = 24           # status: proposal (t113u verdict step 1)
FDR_Q_MAX = 0.10                 # status: proposal (t113u verdict step 3)
LEG_BREADTH = {                  # status: tentative (t113u); calibration on placebo runs ONLY is a later step
    "timing": None,                                      # N/A for single-series timing rules
    "single_stock": {"median_min": 20, "p10_min": 10},   # names per leg
    "industry": {"median_min": 10, "universe": 48},      # industries per leg out of 48
}
BOOT_B = 10_000                  # status: proposal: bootstrap draws (B >= 10,000)
BOOT_SEED = 20261201             # status: proposal: fixed seed
BOOT_ALPHA = 0.05                # status: proposal: one-sided level; two-sided CI uses alpha/2 tails (95%)
BLOCK_RULE = "b = max(2, ceil(T ** (1/3)))"   # status: proposal: pre-registered block-length rule (T = number of observations)
COST_ONE_WAY = 0.001             # status: proposal: '1x costs' = 10 bps per unit of turnover (|pos_t - pos_{t-1}|)
DETERMINISTIC_TOL = 1e-10        # t113u: deterministic quantities must match to <= 1e-10 (absolute)
VERDICT_ACTION = {               # status: proposal (t113u)
    "pass": "validated_candidate", "pass_underpowered": "monitor_only", "underpowered": "monitor_only",
    "factor_explained": "rejected_redundant", "fail": "rejected_fail", "untestable": "excluded_insufficient_data"}
STATUS = {"SESOI_DSR_ANNUAL": "proposal/locked_for_M0.1", "MIN_USABLE_MONTHS": "proposal", "FDR_Q_MAX": "proposal",
          "LEG_BREADTH": "tentative", "BOOT_B": "proposal", "BOOT_SEED": "proposal", "BOOT_ALPHA": "proposal",
          "BLOCK_RULE": "proposal", "COST_ONE_WAY": "proposal", "VERDICT_ACTION": "proposal"}
