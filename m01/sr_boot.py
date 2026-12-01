"""PROPOSAL (t113u): one-sided studentized circular block bootstrap for the Sharpe-ratio difference
dSR = SR(a) - SR(b) of two return series observed on the same dates. Adaptation of Ledoit & Wolf (2008) - UNVERIFIED
against the paper (written from the spec in SPEC_M01_DIFF.md section 5; see there for every formula).
Pure numpy; deterministic given the seed."""
import math
import numpy as np
from m01 import config as K


def block_length(T):
    """Pre-registered rule (config.BLOCK_RULE): b = max(2, ceil(T ** (1/3)))."""
    return max(2, math.ceil(T ** (1.0 / 3.0) - 1e-12))


def sharpe(x, periods=12):
    """Annualised Sharpe ratio of an (excess) return series: mean / population std (ddof=0) * sqrt(periods)."""
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=0) * math.sqrt(periods))


def _moments(a, b, axis=-1):
    return a.mean(axis), b.mean(axis), (a * a).mean(axis), (b * b).mean(axis)


def _dsr(m1, m2, g1, g2):
    return m1 / np.sqrt(g1 - m1 ** 2) - m2 / np.sqrt(g2 - m2 ** 2)


def _grad(m1, m2, g1, g2):
    v1, v2 = g1 - m1 ** 2, g2 - m2 ** 2
    return np.stack([g1 / v1 ** 1.5, -g2 / v2 ** 1.5, -m1 / (2 * v1 ** 1.5), m2 / (2 * v2 ** 1.5)], axis=-1)


def _psi_blocks(y, b):
    """Block estimator of the long-run covariance of y (..., L, 4) centred: (1/l) sum_j z_j z_j', z_j = b^-1/2 * block sum,
    using the l = floor(L/b) consecutive non-overlapping blocks."""
    L = y.shape[-2]; l = L // b
    z = y[..., :l * b, :].reshape(y.shape[:-2] + (l, b, 4)).sum(-2) / math.sqrt(b)
    return np.einsum("...jk,...jm->...km", z, z) / l


def se_dsr(a, b_, blk, periods=12):
    """Studentization: delta-method standard error of dSR (annualised) with the block covariance estimator."""
    a = np.asarray(a, float); b_ = np.asarray(b_, float)
    m = _moments(a, b_)
    y = np.stack([a - m[0], b_ - m[1], a * a - m[2], b_ * b_ - m[3]], axis=-1)
    g = _grad(*m)
    psi = _psi_blocks(y, blk)
    return float(math.sqrt(g @ psi @ g / a.size) * math.sqrt(periods))


def dsr_test(a, b_, B=K.BOOT_B, seed=K.BOOT_SEED, alpha=K.BOOT_ALPHA, periods=12, blk=None, chunk=1000):
    """H0: dSR <= 0 vs H1: dSR > 0. Returns dict with dsr, se, t, p_one_sided, ci_low/ci_high (two-sided 1-2*alpha... see
    spec: two-sided 95% percentile-t), lower_bound_one_sided, b, B, seed, T, n_blocks."""
    if B < 10_000:
        raise ValueError("B must be >= 10,000 (t113u)")
    a = np.asarray(a, float); b_ = np.asarray(b_, float)
    if a.shape != b_.shape or a.ndim != 1:
        raise ValueError("a and b must be 1-d and aligned")
    T = a.size
    blk = blk or block_length(T)
    d_hat = _dsr(*_moments(a, b_)) * math.sqrt(periods)
    se_hat = se_dsr(a, b_, blk, periods)
    l = math.ceil(T / blk); L = l * blk
    rng = np.random.default_rng(seed)
    tstar = np.empty(B)
    done = 0
    while done < B:
        n = min(chunk, B - done)
        starts = rng.integers(0, T, size=(n, l))
        idx = ((starts[:, :, None] + np.arange(blk)[None, None, :]) % T).reshape(n, L)
        A, Bb = a[idx], b_[idx]
        m = _moments(A, Bb)
        d = _dsr(*m) * math.sqrt(periods)
        y = np.stack([A - m[0][:, None], Bb - m[1][:, None], A * A - m[2][:, None], Bb * Bb - m[3][:, None]], axis=-1)
        g = _grad(*m)
        psi = _psi_blocks(y, blk)
        se = np.sqrt(np.einsum("bk,bkm,bm->b", g, psi, g) / L) * math.sqrt(periods)
        tstar[done:done + n] = (d - d_hat) / se
        done += n
    t_obs = d_hat / se_hat
    q_lo, q_hi, q_one = np.quantile(tstar, [0.025, 0.975, 1 - alpha])
    return dict(dsr=d_hat, se=se_hat, t=t_obs, p_one_sided=float((1 + np.sum(tstar >= t_obs)) / (B + 1)),
                ci_low=float(d_hat - q_hi * se_hat), ci_high=float(d_hat - q_lo * se_hat),
                lower_bound_one_sided=float(d_hat - q_one * se_hat), b=blk, B=B, seed=seed, T=T, n_blocks=l)


def mde_dsr(se, alpha=K.BOOT_ALPHA, power=0.80):
    """Normal-approximation MDE for a one-sided test: (z_{1-alpha} + z_{power}) * se."""
    from scipy.stats import norm
    return float((norm.ppf(1 - alpha) + norm.ppf(power)) * se)
