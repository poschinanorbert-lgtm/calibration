"""Python port of Michael Wolf's R routines "Robust inference for differences of Sharpe ratios"
(Ledoit & Wolf 2008, J. Empirical Finance 15:850-859), SharpeR.zip from
https://www.econ.uzh.ch/en/people/faculty/wolf/publications.html (README dated September 2026; original R sources and
LICENSE kept verbatim in m01/third_party/wolf_sharpe_R/).

Original work: Copyright (c) 2026 Michael Wolf. All rights reserved. Redistribution and use in source and binary forms,
with or without modification, are permitted provided that the conditions of the BSD 2-clause licence reproduced in
m01/third_party/wolf_sharpe_R/LICENSE.txt are met. THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES ... ARE DISCLAIMED (full text in that file).

Port rules (t116u FIND/PORT): every function mirrors the R function of the same name line by line; the only additions
(marked GLUE) are vectorisation of the bootstrap loop, an explicit numpy Generator for the block starts, the optional
one-sided p-value used by our verdict layer, and annualisation for reporting. Sharpe ratios are per period, as in R."""
import math
import numpy as np


def sharpe_ratio_diff(ret):                       # sharpe.ratio.diff.R  (R sd() = ddof 1)
    r1, r2 = ret[:, 0], ret[:, 1]
    return r1.mean() / r1.std(ddof=1) - r2.mean() / r2.std(ddof=1)


def _moments_grad_V(ret):                         # shared lines of compute.se.sharpe.R / compute.se.pw.sharpe.R
    r1, r2 = ret[:, 0], ret[:, 1]
    m1, m2, g1, g2 = r1.mean(), r2.mean(), (r1 ** 2).mean(), (r2 ** 2).mean()
    grad = np.array([g1 / (g1 - m1 ** 2) ** 1.5, -g2 / (g2 - m2 ** 2) ** 1.5,
                     -0.5 * m1 / (g1 - m1 ** 2) ** 1.5, 0.5 * m2 / (g2 - m2 ** 2) ** 1.5])
    V = np.column_stack([r1 - m1, r2 - m2, r1 ** 2 - g1, r2 ** 2 - g2])
    return grad, V


def ar1_ols(x):
    """R: ar(x, aic=FALSE, order.max=1, method="ols") -> (ar coefficient, var.pred). R's ar.ols demeans and fits an
    intercept; var.pred = RSS / (n.used - order) (see R stats:::ar.ols). Checked against R in m01/wolf_ref_diff."""
    x = np.asarray(x, float) - np.mean(x)
    y, X = x[1:], np.column_stack([np.ones(x.size - 1), x[:-1]])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ coef
    return coef[1], float(e @ e) / (x.size - 1)


def compute_alpha_hat(V):                         # compute.alpha.hat.R
    num = den = 0.0
    for i in range(V.shape[1]):
        rho, s2 = ar1_ols(V[:, i])
        sig = math.sqrt(s2)
        num += 4 * rho ** 2 * sig ** 4 / (1 - rho) ** 8
        den += sig ** 4 / (1 - rho) ** 4
    return num / den


def compute_Gamma_hat(V, j):                      # compute.Gamma.hat.R
    T = V.shape[0]
    if j >= T:
        raise ValueError("j must be smaller than the row dimension!")
    return V[j:].T @ V[:T - j] / T


def kernel_parzen(x):                             # kernel.parzen.R
    a = abs(x)
    return 1 - 6 * x ** 2 + 6 * a ** 3 if a <= 0.5 else (2 * (1 - a) ** 3 if a <= 1 else 0.0)


def compute_Psi_hat(V, return_bandwidth=False):   # compute.Psi.hat.R
    T = V.shape[0]
    S = min(2.6614 * (compute_alpha_hat(V) * T) ** 0.2, T - 1)
    Psi = compute_Gamma_hat(V, 0)
    j = 1
    while j < S:
        G = compute_Gamma_hat(V, j)
        Psi = Psi + kernel_parzen(j / S) * (G + G.T)
        j += 1
    Psi = (T / (T - 4)) * Psi
    return (Psi, S) if return_bandwidth else Psi


def compute_se_sharpe(ret):                       # compute.se.sharpe.R  (HAC, Parzen, Andrews bandwidth)
    grad, V = _moments_grad_V(ret)
    return float(math.sqrt(grad @ compute_Psi_hat(V) @ grad / ret.shape[0]))


def compute_se_pw_sharpe(ret):                    # compute.se.pw.sharpe.R  (prewhitened HAC, Andrews-Monahan style)
    grad, V = _moments_grad_V(ret)
    T = ret.shape[0]
    X = V[:T - 1]
    XtX = X.T @ X
    if 1.0 / np.linalg.cond(XtX, 1) < 1e-10:      # R: rcond(crossprod(X)) < 1e-10 (R uses a 1-norm estimate)
        return compute_se_sharpe(ret)
    A = np.linalg.lstsq(X, V[1:], rcond=None)[0].T          # row j = coefficients of lm(V[2:T, j] ~ -1 + X)
    u, d, vt = np.linalg.svd(A)
    A_hat = u @ np.diag(np.clip(d, -0.97, 0.97)) @ vt
    D = np.linalg.inv(np.eye(4) - A_hat)
    V_star = V[1:] - X @ A_hat.T
    Psi = D @ compute_Psi_hat(V_star) @ D.T
    return float(math.sqrt(grad @ Psi @ grad / T))


def cbb_sequence(T, b, rng):                      # cbb.sequence.R (0-based); GLUE: numpy Generator for the starts
    l = T // b
    starts = rng.integers(0, T, size=l)
    return ((starts[:, None] + np.arange(b)[None, :]) % T).reshape(-1)


def boot_stats_sharpe(ret_star, b):               # boot.stats.sharpe.R; ret_star may be (M, L, 2) (GLUE: vectorised)
    rs = np.asarray(ret_star, float)
    one = rs.ndim == 2
    if one:
        rs = rs[None]
    M, T, _ = rs.shape
    if T % b:
        raise ValueError("The number of observations in retStar must be a multiple of b.")
    l = T // b
    r1, r2 = rs[..., 0], rs[..., 1]
    d = r1.mean(1) / r1.std(1, ddof=1) - r2.mean(1) / r2.std(1, ddof=1)
    m1, m2, g1, g2 = r1.mean(1), r2.mean(1), (r1 ** 2).mean(1), (r2 ** 2).mean(1)
    grad = np.stack([g1 / (g1 - m1 ** 2) ** 1.5, -g2 / (g2 - m2 ** 2) ** 1.5,
                     -0.5 * m1 / (g1 - m1 ** 2) ** 1.5, 0.5 * m2 / (g2 - m2 ** 2) ** 1.5], 1)
    y = np.stack([r1 - m1[:, None], r2 - m2[:, None], r1 ** 2 - g1[:, None], r2 ** 2 - g2[:, None]], 2)
    yb = y.reshape(M, l, b, 4).sum(2) / math.sqrt(b)
    Psi = np.einsum("mjk,mjn->mkn", yb, yb) / l * (T / (T - 4))
    se = np.sqrt(np.einsum("mk,mkn,mn->m", grad, Psi, grad) / T)
    return (d[0], se[0]) if one else (d, se)


def bootstrap_sharpe(ret, b, M, delta_null=0.0, seed=None, chunk=1000, periods=12, indices=None):
    """bootstrap.sharpe.R: two-sided symmetric studentized CBB p-value (exactly Wolf's statistic).
    GLUE additions: p_one_sided for H1: Delta > delta_null (t = (D - D0)/se, t* = (D* - D)/se*), annualised values."""
    ret = np.asarray(ret, float)
    T = ret.shape[0]
    D = sharpe_ratio_diff(ret)
    se = compute_se_pw_sharpe(ret)
    d = abs(D - delta_null) / se
    t = (D - delta_null) / se
    rng = np.random.default_rng(seed)
    n2 = n1 = 0
    tstar_all = []
    done = 0
    while done < M:
        n = min(chunk, M - done)
        idx = indices[done:done + n] if indices is not None else np.stack([cbb_sequence(T, b, rng) for _ in range(n)])
        Ds, ses = boot_stats_sharpe(ret[idx], b)
        ts = (Ds - D) / ses
        n2 += int(np.sum(np.abs(ts) >= d)); n1 += int(np.sum(ts >= t))
        tstar_all.append(ts)
        done += n
    a = math.sqrt(periods)
    return dict(Delta_hat=D, se_pw=se, p_two_sided=(1 + n2) / (M + 1), p_one_sided=(1 + n1) / (M + 1),
                Delta_hat_annual=D * a, se_pw_annual=se * a, b=b, M=M, seed=seed, T=T, n_blocks=T // b)
