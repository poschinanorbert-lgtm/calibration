"""t123u DIAGNOSTIC 3 (NOT the frozen gate): power loss from zero-filling. Per placebo, single-model arch SPA p-value
(stationary bootstrap, studentized, block int(sqrt(T_panel)) as in the gate, reps 20000, seed 20261201) on (a) the
zero-filled panel column and (b) the in-window series only; Holm at FWER 0.05 on (b) as a valid alternative family control."""
import sys, os, math, json
sys.path.insert(0, os.getcwd())
import numpy as np, pandas as pd
from arch.bootstrap import SPA
from statsmodels.stats.multitest import multipletests
from m01 import placebo_v2 as P
REPS = 20000
years, df, stamp = P.load_placebos()
ls = df[df.port == "LS"].pivot_table(index="m", columns="signalname", values="ret").sort_index()
res = {}
for opt in ("B", "A"):
    panel, info = P.build_panel(ls, years, opt)
    T = len(panel); bsz = int(math.sqrt(T))
    pz, pw = {}, {}
    for s in panel.columns:
        a = SPA(np.zeros(T), -panel[[s]], reps=REPS, block_size=bsz, bootstrap="stationary", studentize=True, seed=20261201); a.compute()
        xin = ls[s][(ls.index >= pd.Period(info[s]["start"], "M")) & (ls.index <= pd.Period(info[s]["end"], "M"))].dropna()
        b = SPA(np.zeros(len(xin)), -xin.to_frame(), reps=REPS, block_size=bsz, bootstrap="stationary", studentize=True, seed=20261201); b.compute()
        pz[s], pw[s] = float(a.pvalues["consistent"]), float(b.pvalues["consistent"])
    names = list(pw)
    holm = multipletests([pw[n] for n in names], alpha=0.05, method="holm")[0]
    res[opt] = dict(T_panel=T, block=bsz, reps=REPS,
                    n_p_lt_005_zero_filled=sum(v < 0.05 for v in pz.values()),
                    n_p_lt_005_in_window=sum(v < 0.05 for v in pw.values()),
                    holm_selected_in_window=[n for n, h in zip(names, holm) if h],
                    min_p_in_window=min(pw.values()),
                    largest_gaps=sorted(((n, round(pz[n], 4), round(pw[n], 4), info[n]["usable_months"]) for n in names),
                                        key=lambda r: -(r[1] - r[2]))[:8])
print(json.dumps(res, indent=1))
os.makedirs("m01/placebo_v2_out", exist_ok=True)
json.dump(res, open("m01/placebo_v2_out/diag_zero_fill_power_t123u.json", "w"), indent=1)
