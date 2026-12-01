"""Primary implementation of SPEC_M01_DIFF.md (numpy). Usage: python -m m01.impl_ours <in.csv> <out.json> [seed]"""
import sys, json, csv
import numpy as np
from m01 import config as K, engine as E, sr_boot as SB

SMA_N = 10


def read(p):
    rows = list(csv.DictReader(open(p, newline="")))
    return np.array([float(r["ret"]) for r in rows]), np.array([float(r["rf"]) for r in rows])


def sma_signal(ret, n=SMA_N):
    P = np.cumprod(1.0 + ret)
    s = np.zeros_like(P)
    for t in range(n - 1, P.size):
        s[t] = 1.0 if P[t] > P[t - n + 1:t + 1].mean() else 0.0
    return s


def run(p, seed=K.BOOT_SEED, B=K.BOOT_B):
    ret, rf = read(p)
    sig = sma_signal(ret)
    xs, xb, c = E.lagged_excess(ret, rf, sig, K.COST_ONE_WAY)
    bt = SB.dsr_test(xs, xb, B=B, seed=seed)
    return dict(signal=sig.tolist(), x_strategy=xs.tolist(), x_buyhold=xb.tolist(), cost=c.tolist(),
                sr_strategy=SB.sharpe(xs), sr_buyhold=SB.sharpe(xb), dsr=bt["dsr"], se=bt["se"], t=bt["t"],
                b=bt["b"], n_blocks=bt["n_blocks"], T=bt["T"],
                boot=dict(ci_low=bt["ci_low"], ci_high=bt["ci_high"], p_one_sided=bt["p_one_sided"],
                          lower_bound_one_sided=bt["lower_bound_one_sided"], B=bt["B"], seed=bt["seed"]))


if __name__ == "__main__":
    out = run(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else K.BOOT_SEED)
    json.dump(out, open(sys.argv[2], "w"), indent=1)
