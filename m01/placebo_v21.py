"""FROZEN_SPEC_v2.1 s12: placebo gate re-run under the v2.1 primary family test.
PRIMARY: Holm (FWER 0.05) on each placebo's own-window Ledoit-Wolf one-sided p-value (Wolf's code, m01/lw_sharpe;
H1: Sharpe(long leg = top portfolio) > Sharpe(short leg = bottom portfolio); b = max(2, ceil(T^(1/3))); M = 10,000;
seed 20261201). CROSS-CHECKS: zero-filled arch StepM + SPA (v2 s11 procedure, unchanged).
Placebos only, train only, loaded via m01.partition_guard. Usage: python -m m01.placebo_v21 OUT_DIR"""
import os, sys, json, time
from statsmodels.stats.multitest import multipletests
from m01 import placebo_v2 as P
from m01.config import BOOT_SEED

FWER = 0.05
SPEC_V21 = "FROZEN_SPEC_v2.1.md"


def holm_select(pvals, alpha=FWER):
    """pvals: dict name -> p. Returns sorted list of names rejected by Holm at FWER alpha."""
    names = sorted(pvals)
    if not names:
        return []
    rej = multipletests([pvals[n] for n in names], alpha=alpha, method="holm")[0]
    return sorted(n for n, r in zip(names, rej) if r)


def main(out_dir, spec_sha):
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    years, df, stamp = P.load_placebos()
    assert len(years) == P.N_FAMILY and set(df.signalname.unique()) == set(years)
    ls = df[df.port == "LS"].pivot_table(index="m", columns="signalname", values="ret").sort_index()
    res = dict(spec="%s sha256 %s" % (SPEC_V21, spec_sha), data_stamp=stamp, n_family=P.N_FAMILY,
               gate_max_selected=P.GATE_MAX_SELECTED, fwer=FWER, seed=BOOT_SEED, wolf_M=P.WOLF_M,
               costs="not applied at the gate (v2 s11, unchanged in v2.1)", variants={})
    for opt in ("B", "A"):
        wl = P.wolf_legs(df, years, opt)
        p1 = {s: r["p_one_sided"] for s, r in wl.items() if "p_one_sided" in r}
        sel = holm_select(p1)
        panel, info = P.build_panel(ls, years, opt)
        ft = P.family_tests(panel)
        res["variants"][opt] = dict(
            role="GATE" if opt == "B" else "sensitivity (not gated)",
            primary_holm_wolf=dict(n_tested=len(p1), n_selected=len(sel), share=len(sel) / P.N_FAMILY, selected=sel,
                                   n_raw_p_lt_005=sum(v < 0.05 for v in p1.values()), min_p=min(p1.values())),
            crosscheck_stepm_zero_filled=dict(n_selected=ft["n_selected"], selected=ft["selected"], panel_T=ft["T"],
                                              block_size=ft["block_size"]),
            crosscheck_spa=ft["spa_pvalues"], per_placebo_wolf=wl)
    nb = res["variants"]["B"]["primary_holm_wolf"]["n_selected"]
    res["gate"] = dict(rule="PASS iff Holm-selected (Wolf one-sided p, Option B, gross) <= 10 of 114",
                       n_selected=nb, verdict="PASS" if nb <= P.GATE_MAX_SELECTED else "FAIL")
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "placebo_gate_v21.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    s = {k: v for k, v in res.items() if k != "variants"}
    s["variants"] = {k: {kk: vv for kk, vv in v.items() if kk != "per_placebo_wolf"} for k, v in res["variants"].items()}
    with open(os.path.join(out_dir, "placebo_gate_v21_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=1, default=str)
    print(json.dumps(s, indent=1, default=str))


if __name__ == "__main__":
    base = P.G.BASE
    sha = open(os.path.join(base, "FROZEN_SPEC_v2.1.sha256")).read().split()[0]
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(base, "m01", "placebo_v21_out"), sha)
