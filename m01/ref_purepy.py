"""Pure-Python (no numpy) re-implementation of SPEC_M01_DIFF.md, written from the spec text. SAME AUTHOR as impl_ours.py
-> NOT an independent implementation; it exists only to verify the diff harness. Bootstrap uses Python's random.Random
(Mersenne Twister), i.e. a different RNG stream than numpy, so bootstrap outputs agree only up to Monte Carlo error.
Usage: python -m m01.ref_purepy <in.csv> <out.json> [seed]"""
import sys, json, csv, math, random


def read(p):
    rows = list(csv.DictReader(open(p, newline="")))
    return [float(r["ret"]) for r in rows], [float(r["rf"]) for r in rows]


def signal(ret, n=10):
    P, acc = [], 1.0
    for r in ret:
        acc *= (1.0 + r); P.append(acc)
    return [1.0 if (t >= n - 1 and P[t] > sum(P[t - n + 1:t + 1]) / n) else 0.0 for t in range(len(P))]


def excess(ret, rf, s, c=0.001):
    xs, xb, cost = [], [], []
    for t in range(len(ret) - 1):
        prev = s[t - 1] if t > 0 else 0.0
        k = c * abs(s[t] - prev)
        cost.append(k); xs.append(s[t] * (ret[t + 1] - rf[t + 1]) - k); xb.append(ret[t + 1] - rf[t + 1])
    return xs, xb, cost


def mom(a, b):
    n = len(a)
    return sum(a) / n, sum(b) / n, sum(x * x for x in a) / n, sum(x * x for x in b) / n


def dsr_m(m1, m2, g1, g2):
    return m1 / math.sqrt(g1 - m1 * m1) - m2 / math.sqrt(g2 - m2 * m2)


def se_block(a, b, blk):
    n = len(a); m1, m2, g1, g2 = mom(a, b)
    v1, v2 = g1 - m1 * m1, g2 - m2 * m2
    g = [g1 / v1 ** 1.5, -g2 / v2 ** 1.5, -m1 / (2 * v1 ** 1.5), m2 / (2 * v2 ** 1.5)]
    l = n // blk
    psi = [[0.0] * 4 for _ in range(4)]
    for j in range(l):
        z = [0.0] * 4
        for t in range(j * blk, (j + 1) * blk):
            y = (a[t] - m1, b[t] - m2, a[t] * a[t] - g1, b[t] * b[t] - g2)
            for k in range(4):
                z[k] += y[k]
        z = [x / math.sqrt(blk) for x in z]
        for i in range(4):
            for k in range(4):
                psi[i][k] += z[i] * z[k] / l
    q = sum(g[i] * psi[i][k] * g[k] for i in range(4) for k in range(4))
    return math.sqrt(q / n) * math.sqrt(12), dsr_m(m1, m2, g1, g2) * math.sqrt(12)


def quantile(xs, q):
    """numpy 'linear' (type 7) quantile."""
    s = sorted(xs); h = (len(s) - 1) * q; lo = math.floor(h)
    return s[lo] + (h - lo) * (s[min(lo + 1, len(s) - 1)] - s[lo])


def run(p, seed=20261201, B=10000):
    ret, rf = read(p)
    s = signal(ret)
    xs, xb, cost = excess(ret, rf, s)
    T = len(xs)
    blk = max(2, math.ceil(T ** (1 / 3) - 1e-12))
    se, d = se_block(xs, xb, blk)
    l = math.ceil(T / blk)
    rng = random.Random(seed)
    ts = []
    for _ in range(B):
        idx = [(st + k) % T for st in (rng.randrange(T) for _ in range(l)) for k in range(blk)]
        A = [xs[i] for i in idx]; Bb = [xb[i] for i in idx]
        se_b, d_b = se_block(A, Bb, blk)
        ts.append((d_b - d) / se_b)
    t_obs = d / se
    sr = lambda x: (sum(x) / len(x)) / math.sqrt(sum(v * v for v in x) / len(x) - (sum(x) / len(x)) ** 2) * math.sqrt(12)
    return dict(signal=s, x_strategy=xs, x_buyhold=xb, cost=cost, sr_strategy=sr(xs), sr_buyhold=sr(xb), dsr=d, se=se, t=t_obs,
                b=blk, n_blocks=l, T=T,
                boot=dict(ci_low=d - quantile(ts, 0.975) * se, ci_high=d - quantile(ts, 0.025) * se,
                          p_one_sided=(1 + sum(1 for x in ts if x >= t_obs)) / (B + 1),
                          lower_bound_one_sided=d - quantile(ts, 0.95) * se, B=B, seed=seed))


if __name__ == "__main__":
    json.dump(run(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 20261201), open(sys.argv[2], "w"), indent=1)
