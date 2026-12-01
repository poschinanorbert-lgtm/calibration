"""Signal-lag engine (SPEC_M01_DIFF.md sections 2-4). Convention: ret[t] = simple return from close t-1 to close t;
signal[t] is decided with information known at close t; the position over (t, t+1] is signal[t], so it earns ret[t+1].
cost[t+1] = c * |signal[t] - signal[t-1]| (signal[-1] = 0). Timing rule: weight `signal` in the risky asset, 1 - signal in
the risk-free asset. Strategy excess return x_s[t+1] = signal[t] * (ret[t+1] - rf[t+1]) - cost[t+1]; buy-and-hold excess
x_b[t+1] = ret[t+1] - rf[t+1]. Evaluation dates t = 1..T-1 (index 0 has no prior signal)."""
import numpy as np
from m01 import config as K


def lagged_excess(ret, rf, signal, cost=K.COST_ONE_WAY):
    ret = np.asarray(ret, float); rf = np.asarray(rf, float); s = np.asarray(signal, float)
    if not (ret.shape == rf.shape == s.shape) or ret.ndim != 1:
        raise ValueError("ret, rf, signal must be aligned 1-d arrays")
    prev = np.r_[0.0, s[:-1]]
    turnover = np.abs(s - prev)                 # turnover decided at t
    c = cost * turnover[:-1]                    # charged in period t+1
    xs = s[:-1] * (ret[1:] - rf[1:]) - c
    xb = ret[1:] - rf[1:]
    return xs, xb, c


def same_day_excess_BUGGY(ret, rf, signal, cost=K.COST_ONE_WAY):
    """Deliberately wrong reference (look-ahead: signal[t] earns ret[t]); exists only so tests can prove they catch it."""
    ret = np.asarray(ret, float); rf = np.asarray(rf, float); s = np.asarray(signal, float)
    prev = np.r_[0.0, s[:-1]]
    c = cost * np.abs(s - prev)
    return (s * (ret - rf) - c)[1:], (ret - rf)[1:], c[1:]


def check_lag(engine):
    """Known-answer check: alternating +1% / -1% returns, rf 0, cost 0, signal[t] = 1 iff ret[t] > 0 (uses close t only).
    Correct lag: every held period is the day AFTER an up day -> earns -1% -> mean strategy excess -0.005 (held half the days).
    A same-day engine would earn +1% on held days. Raises AssertionError if the engine does not reproduce the lagged answer."""
    ret = np.array([0.01, -0.01] * 10)
    sig = (ret > 0).astype(float)
    xs, xb, c = engine(ret, np.zeros_like(ret), sig, cost=0.0)
    held = sig[:-1] == 1
    assert np.allclose(xs[held], -0.01, atol=1e-15, rtol=0), "signal at close[t] must trade ret[t+1] (same-day return used?)"
    assert np.allclose(xs[~held], 0.0, atol=1e-15, rtol=0)
    return True
