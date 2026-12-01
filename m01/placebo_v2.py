"""Step 3 of FROZEN_SPEC_v2 (s5 + s11): placebo gate on the 114 OSAP placebos, train partition only, gross returns.
Data are loaded ONLY through m01.partition_guard (cut at 2020-12-31). No real predictor, KF or FRED values are opened.
Usage (repo root): python -m m01.placebo_v2 OUT_DIR"""
import os, sys, csv, json, math, time, datetime as dt
import numpy as np
import pandas as pd
from arch.bootstrap import StepM, SPA
from m01 import partition_guard as G
from m01.lw_sharpe import bootstrap_sharpe
from m01.config import BOOT_SEED, MIN_USABLE_MONTHS

RAW = os.path.join(G.BASE, "raw", "ext", "20261201")
PLACEBO_FILE = os.path.join(RAW, "OSAP_PlaceboPortsFull.parquet")
PLACEBO_SHA = "8dc456ba220c4baf41d087a6997a1706fea8426bdfb1a10e035023828a2e1911"   # m01/data_pin_t116u.json ext/osap_placebo_ports_full
SIGNALDOC = os.path.join(RAW, "OSAP_SignalDoc.csv")
REPS, SIZE, WOLF_M = 2000, 0.05, 10_000
GATE_MAX_SELECTED, N_FAMILY = 10, 114          # 0.95-quantile of Binomial(114, 0.05) (FROZEN_SPEC_v2 s11)
TRAIN_END = pd.Period("2020-12", "M")
SENS_START = pd.Period("2013-01", "M")


def window(year, option):
    """Option B: Jan(Year+1)..2020-12. Option A: max(Jan(Year+1), 2013-01)..2020-12. Returns (start, end) Periods."""
    start = pd.Period("%d-01" % (int(year) + 1), "M")
    if option == "A":
        start = max(start, SENS_START)
    return start, TRAIN_END


def build_panel(ls, years, option):
    """ls: DataFrame index = monthly Period, columns = signal, values = LS return (NaN = missing).
    Returns (panel zero-filled outside each window, info per signal). Untestable (< MIN_USABLE_MONTHS) signals dropped."""
    info, cols = {}, {}
    for s in ls.columns:
        a, b = window(years[s], option)
        x = ls[s].where((ls.index >= a) & (ls.index <= b))
        n = int(x.notna().sum())
        xin = x.dropna()
        info[s] = dict(year=int(years[s]), start=str(a), end=str(b), usable_months=n, testable=n >= MIN_USABLE_MONTHS,
                       t_iid=float(xin.mean() / (xin.std(ddof=1) / math.sqrt(n))) if n > 2 and xin.std(ddof=1) > 0 else None)
        if n >= MIN_USABLE_MONTHS:
            cols[s] = x
    if not cols:
        return pd.DataFrame(), info
    panel = pd.DataFrame(cols)
    first = min(window(years[s], option)[0] for s in cols)
    panel = panel[(panel.index >= first) & (panel.index <= TRAIN_END)].fillna(0.0)
    return panel, info


def family_tests(panel, reps=REPS, seed=BOOT_SEED, size=SIZE):
    """StepM (gate) + SPA (cross-check) on benchmark loss 0 vs model loss = -return."""
    bench = np.zeros(len(panel))
    losses = -panel
    st = StepM(bench, losses, size=size, reps=reps, bootstrap="stationary", block_size=None, studentize=True, seed=seed)
    st.compute()
    spa = SPA(bench, losses, reps=reps, bootstrap="stationary", block_size=None, studentize=True, seed=seed)
    spa.compute()
    pv = spa.pvalues
    return dict(selected=[str(s) for s in st.superior_models], n_selected=len(st.superior_models), T=int(len(panel)),
                block_size=int(np.sqrt(len(panel))), spa_pvalues={k: float(v) for k, v in pv.items()})


def wolf_legs(ports, years, option="B", M=WOLF_M, seed=BOOT_SEED):
    """Ledoit-Wolf Sharpe-difference test, long leg (highest port) vs short leg (lowest port), in the Option window."""
    out = {}
    for s, g in ports.groupby("signalname"):
        num = sorted(p for p in g["port"].unique() if p != "LS")
        hi, lo = num[-1], num[0]
        w = g.pivot_table(index="m", columns="port", values="ret")
        a, b = window(years[s], option)
        w = w[(w.index >= a) & (w.index <= b)][[hi, lo]].dropna()
        T = len(w)
        r = dict(long_port=hi, short_port=lo, T=T)
        if T >= MIN_USABLE_MONTHS:
            ls = g[g.port == "LS"].set_index("m")["ret"].reindex(w.index)
            r["max_abs_LS_minus_hi_lo"] = float((ls - (w[hi] - w[lo])).abs().max())
            bsz = max(2, math.ceil(T ** (1 / 3)))
            res = bootstrap_sharpe(w.values, bsz, M, seed=seed)
            r.update(dict(b=bsz, Delta_hat_annual=float(res["Delta_hat_annual"]), p_two_sided=float(res["p_two_sided"]),
                          p_one_sided=float(res["p_one_sided"])))
        out[s] = r
    return out


def load_placebos():
    years = {}
    with open(SIGNALDOC, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["Cat.Signal"] == "Placebo":
                years[r["Acronym"]] = int(r["Year"])
    df, stamp = G.load_parquet(PLACEBO_FILE, "train", columns=["signalname", "port", "date", "ret"],
                               expected_sha256=PLACEBO_SHA)
    df["m"] = pd.to_datetime(df["date"]).dt.to_period("M")
    return years, df, stamp


def main(out_dir):
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    years, df, stamp = load_placebos()
    assert len(years) == N_FAMILY and set(df.signalname.unique()) == set(years), "placebo set mismatch"
    ls = df[df.port == "LS"].pivot_table(index="m", columns="signalname", values="ret").sort_index()
    res = dict(spec="FROZEN_SPEC_v2.md sha256 14d8f6b159aa3f9bc35dde71142c736f0f69c7c211039e6b2df98106fb873c1c",
               data_stamp=stamp, n_family=N_FAMILY, gate_max_selected=GATE_MAX_SELECTED, reps=REPS, size=SIZE,
               seed=BOOT_SEED, costs="not applied at the gate (FROZEN_SPEC_v2 s11)", variants={})
    for opt in ("B", "A"):
        panel, info = build_panel(ls, years, opt)
        ft = family_tests(panel)
        n_test = sum(v["testable"] for v in info.values())
        res["variants"][opt] = dict(window="Option B Jan(Year+1)..2020-12 (GATE)" if opt == "B" else
                                    "Option A post-pub within 2013-01..2020-12 (sensitivity, not gated)",
                                    n_testable=n_test, n_untestable=N_FAMILY - n_test,
                                    n_selected=ft["n_selected"], share_selected=ft["n_selected"] / N_FAMILY,
                                    selected=ft["selected"], panel_T=ft["T"], block_size=ft["block_size"],
                                    spa_pvalues=ft["spa_pvalues"], per_placebo=info)
    v = res["variants"]["B"]
    res["gate"] = dict(rule="PASS iff StepM-selected (Option B, gross) <= 10 of 114", n_selected=v["n_selected"],
                       verdict="PASS" if v["n_selected"] <= GATE_MAX_SELECTED else "FAIL")
    wl = wolf_legs(df, years, "B")
    ps = [r["p_one_sided"] for r in wl.values() if "p_one_sided" in r]
    res["wolf_legs_B"] = dict(n_tested=len(ps), n_p_one_sided_lt_005=int(sum(p < 0.05 for p in ps)),
                              n_p_two_sided_lt_005=int(sum(r["p_two_sided"] < 0.05 for r in wl.values() if "p_two_sided" in r)),
                              max_abs_LS_minus_hi_lo=max(r.get("max_abs_LS_minus_hi_lo", 0.0) for r in wl.values()),
                              per_placebo=wl)
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "placebo_gate_v2.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    s = {k: v for k, v in res.items() if k not in ("variants", "wolf_legs_B")}
    s["variants"] = {k: {kk: vv for kk, vv in v.items() if kk not in ("per_placebo", "spa_pvalues")} for k, v in res["variants"].items()}
    s["wolf_legs_B"] = {k: v for k, v in res["wolf_legs_B"].items() if k != "per_placebo"}
    with open(os.path.join(out_dir, "placebo_gate_v2_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=1, default=str)
    print(json.dumps(s, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(G.BASE, "m01", "placebo_v2_out"))
