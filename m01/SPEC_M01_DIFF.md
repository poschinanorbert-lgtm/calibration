# SPEC_M01_DIFF — standalone specification for differential testing (M0.1, status: PROPOSAL)

Purpose: a second, independent implementation written ONLY from this document must reproduce the deterministic outputs
of `m01/impl_ours.py` to <= 1e-10 (absolute) and the bootstrap outputs within the Monte Carlo tolerances of section 7.
Synthetic data only. No real-rule returns are used anywhere in M0.1.

## 1. Input
CSV with header `t,ret,rf`; one row per month, t = 0..T_in-1 (T_in = 240 for `m01/synth/diff_base.csv`).
`ret[t]` = simple return of the risky asset from close of period t-1 to close of period t; `rf[t]` = risk-free return of
period t. Floats are written with Python `repr` (exact round trip). Generator: `python -m m01.synth` (numpy
`default_rng(12345)`, ret ~ N(0.008, 0.045), rf = 0.002 + N(0, 0.0002)).

## 2. Signal (decided at close t, information <= t only)
Price index `P[t] = prod_{s=0..t} (1 + ret[s])` (sequential product).
`signal[t] = 1.0` if `t >= 9` and `P[t] > mean(P[t-9], ..., P[t])` (10 values, arithmetic mean), else `0.0`.

## 3. Returns and costs (signal lag)
For t = 0..T_in-2 (evaluation period t+1):
- position over (t, t+1] = `signal[t]`; weight 1 - signal[t] earns rf.
- turnover decided at t: `|signal[t] - signal[t-1]|` with `signal[-1] = 0`.
- cost charged in period t+1: `cost[t] = c * turnover`, c = 0.001 (10 bps, "1x costs").
- strategy excess: `x_strategy[t] = signal[t] * (ret[t+1] - rf[t+1]) - cost[t]`.
- buy-and-hold excess: `x_buyhold[t] = ret[t+1] - rf[t+1]` (no cost).
Output vectors have length T = T_in - 1. Using `ret[t]` (same period as the signal) is a look-ahead bug and must fail
the known-answer test (`m01/engine.py: check_lag`).

## 4. Sharpe ratios
For a series x of length T: `mu = sum(x)/T`, `g = sum(x^2)/T`, `SR = mu / sqrt(g - mu^2) * sqrt(12)` (population
moments, ddof = 0). `sr_strategy = SR(x_strategy)`, `sr_buyhold = SR(x_buyhold)`, `dsr = sr_strategy - sr_buyhold`.

## 5. Studentized circular block bootstrap (one-sided H0: dSR <= 0)
- Block length (pre-registered): `b = max(2, ceil(T^(1/3)))` (T = 239 -> b = 7). Number of blocks `l = ceil(T/b)`;
  bootstrap sample length `L = l*b` (not truncated).
- Moments vector per observation: `y_t = (a_t - mu_a, b_t - mu_b, a_t^2 - g_a, b_t^2 - g_b)` with a = x_strategy,
  b = x_buyhold and moments of the sample being studentized.
- Gradient of dSR (per-period units) w.r.t. (mu_a, mu_b, g_a, g_b), with v = g - mu^2:
  `( g_a / v_a^1.5, -g_b / v_b^1.5, -mu_a / (2 v_a^1.5), mu_b / (2 v_b^1.5) )`.
- Long-run covariance (block estimator): split the series into `floor(n/b)` consecutive non-overlapping blocks of
  length b starting at index 0 (a remainder at the end is dropped); `z_j = b^(-1/2) * sum_{t in block j} y_t`;
  `Psi = (1/#blocks) * sum_j z_j z_j'`.
- Standard error: `se = sqrt(grad' Psi grad / n) * sqrt(12)` (n = series length used).
- Original sample: `dsr_hat`, `se_hat` from the T observations.
- Each draw: l block start indices drawn uniformly from {0..T-1}; block = indices `(start + k) mod T`, k = 0..b-1
  (circular); concatenated in draw order -> length L. Compute `dsr*`, `se*` on the drawn sample (moments of the
  drawn sample; blocks of the drawn sample = the drawn blocks), `t* = (dsr* - dsr_hat) / se*`.
- B = 10,000 draws; seed 20261201 (numpy `default_rng`; another implementation may use any RNG — results then agree
  only within section 7).
- `t = dsr_hat / se_hat`; `p_one_sided = (1 + #{t* >= t}) / (B + 1)`.
- Quantiles: linear interpolation (numpy default / Hyndman-Fan type 7).
- Two-sided 95% CI: `[dsr_hat - q_0.975(t*) se_hat, dsr_hat - q_0.025(t*) se_hat]`;
  one-sided 95% lower bound: `dsr_hat - q_0.95(t*) se_hat`.
- Status: adaptation of Ledoit & Wolf (2008); the exact correspondence to the paper (their HAC kernel for the original
  sample, block-length calibration) is UNVERIFIED.

## 6. Output JSON (field names exact)
`signal, x_strategy, x_buyhold, cost` (lists), `sr_strategy, sr_buyhold, dsr, se, t` (floats), `b, n_blocks, T` (ints),
`boot: {ci_low, ci_high, p_one_sided, lower_bound_one_sided, B, seed}`.

## 7. Tolerances (pre-stated)
- Deterministic (`signal, x_strategy, x_buyhold, cost, sr_strategy, sr_buyhold, dsr, se, t`): absolute difference
  <= 1e-10 element-wise; `b, n_blocks, T` exact.
- Bootstrap (`boot.*`): absolute difference <= the values in `m01/diff_tolerances.json`, fixed by `python -m m01.mc_pilot`
  BEFORE any comparison: tolerance = max(1e-3, round-up-to-2-significant-digits(5 * sqrt(2) * SD)), SD = across-seed
  standard deviation of the output over 20 seeds (1000..1019) of this implementation, B = 10,000.

## 8. Running a diff
`python -m m01.impl_ours m01/synth/diff_base.csv ours.json` ; second implementation -> `theirs.json` ;
`python -m m01.diff_harness ours.json theirs.json report.json` (exit 0 = MATCH).
`m01/ref_purepy.py` is a pure-Python re-implementation by the SAME author used only to verify the harness; it is not
the independent second implementation.
