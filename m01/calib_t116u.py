"""t116u: 1,000-replication size calibration of the Wolf-port test (m01/lw_sharpe.py, BSD-2 port of Ledoit-Wolf 2008
R code), SYNTHETIC data only, null true (identical marginals -> equal Sharpe ratios), T = 240, nominal 0.05.
DGPs (pair(dgp, rho)): mu = 0.006, sigma = 0.04 (unconditional) for both series.
  iid   : bivariate normal, corr rho
  ar1   : each series x_t = mu + 0.2 (x_{t-1} - mu) + e_t, (e1, e2) bivariate normal corr rho, var sigma^2 (1 - 0.04);
          stationary start, burn-in 200 (LW2008 'Normal-VAR' style)
  garch : e_t = sqrt(h_t) z_t per series, h_t = omega + 0.10 e_{t-1}^2 + 0.85 h_{t-1}, omega = sigma^2 * 0.05,
          (z1, z2) bivariate normal corr rho, h_0 = sigma^2, burn-in 500 (simplified; NOT LW's diagonal-vech)
Grid: (iid,0) (iid,0.5) (iid,0.9) (ar1,0) (ar1,0.9) (garch,0) (garch,0.9); blocks b = 7, 12 and 'pw' = Politis-White
circular-bootstrap block from arch.bootstrap.optimal_block_length, max over the 4 moment series of the sample, ceil,
clipped to [1, T/4] (GLUE choice, flagged). Seeds: data SeedSequence([20261201, 1160, grid_index, r]);
bootstrap seed 8_000_000 + r (same for every block rule). M = 10,000 bootstrap draws.
Reported per cell: one-sided size (H1: dSR > 0, p_one_sided < 0.05) and two-sided size (Wolf's symmetric p < 0.05),
Clopper-Pearson 95% CIs. Usage: python -m m01.calib_t116u <grid_index> <M> <R> <out.json>"""
import json, math, sys, time
import numpy as np
from m01 import lw_sharpe as W

MU, SIG, PHI, GA, GB = 0.006, 0.04, 0.2, 0.10, 0.85
GRID = [("iid", 0.0), ("iid", 0.5), ("iid", 0.9), ("ar1", 0.0), ("ar1", 0.9), ("garch", 0.0), ("garch", 0.9)]


def _z(rng, n, rho):
    z = rng.standard_normal((n, 2))
    z[:, 1] = rho * z[:, 0] + math.sqrt(1 - rho ** 2) * z[:, 1]
    return z


def pair(dgp, rho, rng, T=240):
    if dgp == "iid":
        return MU + SIG * _z(rng, T, rho)
    if dgp == "ar1":
        burn = 200; e = _z(rng, T + burn, rho) * SIG * math.sqrt(1 - PHI ** 2)
        x = np.empty((T + burn, 2)); prev = SIG * _z(rng, 1, rho)[0]
        for t in range(T + burn):
            prev = PHI * prev + e[t]; x[t] = prev
        return MU + x[burn:]
    if dgp == "garch":
        burn = 500; om = SIG ** 2 * (1 - GA - GB); z = _z(rng, T + burn, rho)
        h = np.full(2, SIG ** 2); e = np.zeros(2); out = np.empty((T + burn, 2))
        for t in range(T + burn):
            if t:
                h = om + GA * e ** 2 + GB * h
            e = np.sqrt(h) * z[t]; out[t] = e
        return MU + out[burn:]
    raise ValueError(dgp)


def pw_block(ret):
    from arch.bootstrap import optimal_block_length
    _, V = W._moments_grad_V(ret)
    b = float(np.max(optimal_block_length(V)["circular"].to_numpy()))
    return int(min(max(1, math.ceil(b)), ret.shape[0] // 4))


def main(gi, M, R, out):
    dgp, rho = GRID[gi]; t0 = time.time(); rows = []
    for r in range(R):
        ret = pair(dgp, rho, np.random.default_rng(np.random.SeedSequence([20261201, 1160, gi, r])))
        row = {"r": r, "b_pw": pw_block(ret)}
        for name, b in (("b7", 7), ("b12", 12), ("pw", row["b_pw"])):
            res = W.bootstrap_sharpe(ret, b, M, seed=8_000_000 + r)
            row[name] = dict(p1=res["p_one_sided"], p2=res["p_two_sided"])
        rows.append(row)
    from scipy.stats import binomtest
    summ = {}
    for name in ("b7", "b12", "pw"):
        s = {}
        for side in ("p1", "p2"):
            k = sum(x[name][side] < 0.05 for x in rows); ci = binomtest(k, R).proportion_ci(0.95, "exact")
            s[side] = dict(rejections=k, size=k / R, ci95=[ci.low, ci.high], gate_le_0_07=k / R <= 0.07)
        summ[name] = s
    bpw = [x["b_pw"] for x in rows]
    res = dict(dgp=dgp, rho=rho, T=240, R=R, M=M, summary=summ, b_pw_median=float(np.median(bpw)),
               b_pw_min=int(min(bpw)), b_pw_max=int(max(bpw)), seconds=round(time.time() - t0, 1), reps=rows)
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(gi, dgp, rho, json.dumps(summ), "b_pw med", res["b_pw_median"], "sec", res["seconds"])


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
