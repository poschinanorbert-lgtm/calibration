"""Pre-states the bootstrap Monte Carlo tolerance BEFORE any differential comparison: runs impl_ours on the synthetic
file with 20 different seeds (B = 10,000 each), measures the across-seed SD of each bootstrap output, and sets
tolerance = 5 * sqrt(2) * SD (difference of two independent MC estimates; 5-sigma), rounded UP to 2 significant digits,
with a floor of 1e-3. Writes m01/diff_tolerances.json. Usage: python -m m01.mc_pilot"""
import os, json, math
import numpy as np
from m01 import synth, impl_ours

HERE = os.path.dirname(os.path.abspath(__file__))


def up2(x):
    if x <= 0:
        return 0.0
    e = math.floor(math.log10(x)) - 1
    return round(math.ceil(x / 10 ** e) * 10 ** e, 12)


def main():
    p = synth.make()
    outs = [impl_ours.run(p, seed=1000 + s)["boot"] for s in range(20)]
    tol, sd = {}, {}
    for f in ("ci_low", "ci_high", "p_one_sided", "lower_bound_one_sided"):
        v = np.array([o[f] for o in outs])
        sd[f] = float(v.std(ddof=1))
        tol[f] = max(1e-3, up2(5 * math.sqrt(2) * sd[f]))
    rec = dict(rule="tolerance = max(1e-3, roundup2sig(5*sqrt(2)*SD across 20 seeds)), B=10000, synthetic file m01/synth/diff_base.csv",
               seeds=[1000 + s for s in range(20)], sd=sd, bootstrap_abs_tolerance=tol)
    json.dump(rec, open(os.path.join(HERE, "diff_tolerances.json"), "w"), indent=1)
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
