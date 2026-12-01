"""Synthetic monthly data for differential tests (no real data). Writes m01/synth/<name>.csv with columns t,ret,rf
(floats written with repr -> exact round trip). Usage: python -m m01.synth"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def make(name="diff_base", T=240, seed=12345, mu=0.008, sd=0.045, rf=0.002):
    rg = np.random.default_rng(seed)
    ret = rg.normal(mu, sd, T)
    rfv = rf + rg.normal(0, 0.0002, T)
    os.makedirs(os.path.join(HERE, "synth"), exist_ok=True)
    p = os.path.join(HERE, "synth", name + ".csv")
    with open(p, "w", newline="\n") as f:
        f.write("t,ret,rf\n")
        for i in range(T):
            f.write("%d,%r,%r\n" % (i, float(ret[i]), float(rfv[i])))
    return p


if __name__ == "__main__":
    print(make())
