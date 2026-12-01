"""t114u (Checkpoint #1 diagnostic, READ-ONLY): size/coverage calibration of the CURRENT studentized circular block
bootstrap (m01/sr_boot.py dsr_test, unchanged) on SYNTHETIC data only. Zero Ken French values; no real rules.

Null true in every DGP: series a and b are generated independently with IDENTICAL parameters, so SR_a = SR_b and the
true dSR = 0 exactly (by symmetry).  T = 240 monthly observations, mu = 0.006, sigma = 0.04 (unconditional).
  iid   : x_t = mu + sigma * z_t, z_t ~ N(0,1)
  ar1   : x_t = mu + phi (x_{t-1} - mu) + e_t, phi = 0.2, e_t ~ N(0, sigma^2 (1 - phi^2)) (unconditional sd = sigma),
          x_{-1} drawn from the stationary law, burn-in 200
  garch : x_t = mu + e_t, e_t = sqrt(h_t) z_t, h_t = omega + alpha e_{t-1}^2 + beta h_{t-1}, alpha = 0.10, beta = 0.85,
          omega = sigma^2 (1 - alpha - beta) = 8e-5 (unconditional var sigma^2), h_0 = sigma^2, burn-in 500, z ~ N(0,1)
Seeds: data for (dgp d, replication r): numpy default_rng(SeedSequence([20261201, d, r])) with d = 0/1/2 for iid/ar1/
garch; a and b drawn from that generator in order (a first). The SAME data are used for both block rules.
Bootstrap seed = 7_000_000 + r. Block rules: b = max(2, ceil(T^(1/3))) = 7 (current) and b = 12.
Size = share of replications with p_one_sided < 0.05 (H0: dSR <= 0); coverage = share whose two-sided 95% CI contains 0.
Binomial 95% CIs: Clopper-Pearson (scipy.stats.binomtest(...).proportion_ci(method='exact')).
Usage: python -m m01.calib_t114u <dgp> <B> <R> <out.json>   (dgp in iid, ar1, garch)."""
import json, math, sys, time
import numpy as np
from m01 import sr_boot as SB

T, MU, SIG, PHI, GA, GB = 240, 0.006, 0.04, 0.2, 0.10, 0.85
DGPS = {"iid": 0, "ar1": 1, "garch": 2}
BLOCKS = (SB.block_length(T), 12)


def series(dgp, rng):
    if dgp == "iid":
        return MU + SIG * rng.standard_normal(T)
    if dgp == "ar1":
        burn = 200; e = rng.standard_normal(T + burn) * SIG * math.sqrt(1 - PHI ** 2)
        x = np.empty(T + burn); prev = SIG * rng.standard_normal()
        for t in range(T + burn):
            prev = PHI * prev + e[t]; x[t] = prev
        return MU + x[burn:]
    if dgp == "garch":
        burn = 500; om = SIG ** 2 * (1 - GA - GB); z = rng.standard_normal(T + burn)
        h, e_prev, out = SIG ** 2, 0.0, np.empty(T + burn)
        for t in range(T + burn):
            h = om + GA * e_prev ** 2 + GB * h if t else SIG ** 2
            e_prev = math.sqrt(h) * z[t]; out[t] = e_prev
        return MU + out[burn:]
    raise ValueError(dgp)


def main(dgp, B, R, out):
    t0 = time.time(); rows = []
    for r in range(R):
        rng = np.random.default_rng(np.random.SeedSequence([20261201, DGPS[dgp], r]))
        a, b = series(dgp, rng), series(dgp, rng)
        row = {"r": r}
        for blk in BLOCKS:
            res = SB.dsr_test(a, b, B=B, seed=7_000_000 + r, blk=blk)
            row["b%d" % blk] = dict(p=res["p_one_sided"], lo=res["ci_low"], hi=res["ci_high"], dsr=res["dsr"])
        rows.append(row)
    from scipy.stats import binomtest
    summ = {}
    for blk in BLOCKS:
        k = "b%d" % blk
        rej = sum(x[k]["p"] < 0.05 for x in rows); cov = sum(x[k]["lo"] <= 0 <= x[k]["hi"] for x in rows)
        ci_r = binomtest(rej, R).proportion_ci(0.95, "exact"); ci_c = binomtest(cov, R).proportion_ci(0.95, "exact")
        summ[k] = dict(rejections=rej, size=rej / R, size_ci95=[ci_r.low, ci_r.high], covered=cov, coverage=cov / R,
                       coverage_ci95=[ci_c.low, ci_c.high], gate_size_le_0_07=rej / R <= 0.07)
    res = dict(dgp=dgp, T=T, R=R, B=B, mu=MU, sigma=SIG, phi=PHI, garch_alpha=GA, garch_beta=GB,
               garch_omega=SIG ** 2 * (1 - GA - GB), blocks=list(BLOCKS), summary=summ, seconds=round(time.time() - t0, 1),
               reps=rows)
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(dgp, json.dumps(summ), "seconds", res["seconds"])


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
