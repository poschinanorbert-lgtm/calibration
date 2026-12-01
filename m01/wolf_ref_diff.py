"""t116u: differential test of the Python port m01/lw_sharpe.py against Michael Wolf's ORIGINAL R code (run via
Rscript), on SYNTHETIC data only, with identical bootstrap index sequences (generated here, passed to R).
Pass criteria: deterministic quantities and every bootstrap (Delta*, se*) <= 1e-10 abs (rel for se); p-values equal (same exceedance count; |diff| < 1e-12 because R write.csv prints 15 significant digits).
Also reports (informational, not pass/fail): arch.covariance Parzen vs the port's HAC; our sr_boot vs the port.
Usage: python -m m01.wolf_ref_diff <Rscript.exe> <outdir>"""
import json, os, subprocess, sys
import numpy as np
from m01 import lw_sharpe as W, sr_boot as SB
from m01.calib_t116u import pair

TOL = 1e-10
CASES = [("iid_r0", "iid", 0.0, 7), ("iid_r05", "iid", 0.5, 12), ("iid_r09", "iid", 0.9, 7),
         ("ar1_r05", "ar1", 0.5, 6), ("garch_r09", "garch", 0.9, 10), ("iid_T120_r05", "iid", 0.5, 4)]
M_DIFF = 200


def main(rscript, outdir):
    os.makedirs(outdir, exist_ok=True)
    det, idxs, rets = {}, {}, {}
    with open(os.path.join(outdir, "cases.csv"), "w") as fh:
        fh.write("id,b\n")
        for k, (cid, dgp, rho, b) in enumerate(CASES):
            T = 120 if "T120" in cid else 240
            rng = np.random.default_rng(np.random.SeedSequence([20261201, 116, k]))
            ret = pair(dgp, rho, rng, T)
            idx = np.stack([W.cbb_sequence(T, b, rng) for _ in range(M_DIFF)])
            np.savetxt(os.path.join(outdir, "ret_%s.csv" % cid), ret, delimiter=",", fmt="%.17g")
            np.savetxt(os.path.join(outdir, "idx_%s.csv" % cid), idx, delimiter=",", fmt="%d")
            fh.write("%s,%d\n" % (cid, b)); rets[cid] = (ret, b); idxs[cid] = idx
    r = subprocess.run([rscript, os.path.join("m01", "wolf_ref.R"), outdir], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip()[-500:])
    if r.returncode:
        raise SystemExit("Rscript failed")
    import csv
    rdet = {row["id"]: row for row in csv.DictReader(open(os.path.join(outdir, "r_det.csv")))}
    rboot = {}
    for row in csv.DictReader(open(os.path.join(outdir, "r_boot.csv"))):
        rboot.setdefault(row["id"], []).append((float(row["delta_star"]), float(row["se_star"])))
    report, ok = {}, True
    for cid, (ret, b) in rets.items():
        _, V = W._moments_grad_V(ret)
        rho, s2 = W.ar1_ols(V[:, 0])
        T = ret.shape[0]
        py = dict(delta=W.sharpe_ratio_diff(ret), se=W.compute_se_sharpe(ret), se_pw=W.compute_se_pw_sharpe(ret),
                  alpha_hat=W.compute_alpha_hat(V), S=min(2.6614 * (W.compute_alpha_hat(V) * T) ** 0.2, T - 1),
                  ar1_rho=rho, ar1_var=s2)
        rr = {k: float(rdet[cid][k]) for k in py}
        diffs = {k: abs(py[k] - rr[k]) / (1 if k in ("delta", "ar1_rho") else abs(rr[k])) for k in py}
        Ds, ses = W.boot_stats_sharpe(ret[idxs[cid]], b)
        Rb = np.array(rboot[cid])
        bd = float(np.max(np.abs(Ds - Rb[:, 0]))); bs = float(np.max(np.abs(ses - Rb[:, 1]) / Rb[:, 1]))
        p_py = W.bootstrap_sharpe(ret, b, M_DIFF, indices=idxs[cid])["p_two_sided"]
        p_r = float(rdet[cid]["p_two_sided"])
        c_ok = max(diffs.values()) <= TOL and bd <= TOL and bs <= TOL and abs(p_py - p_r) < 1e-12   # R write.csv keeps 15 significant digits; 1/(M+1) >> 1e-12 so this is count equality
        ok &= c_ok
        # informational: arch Parzen kernel (library) vs port's non-prewhitened HAC at the same bandwidth
        info = {}
        try:
            from arch.covariance.kernel import Parzen
            Psi_port, S = W.compute_Psi_hat(V, return_bandwidth=True)
            k = Parzen(V, bandwidth=S, center=False)
            info["arch_parzen_vs_port_maxrel"] = float(np.max(np.abs(np.asarray(k.cov.long_run) * T / (T - 4) - Psi_port))
                                                       / np.max(np.abs(Psi_port)))
        except Exception as e:                     # report, do not fail
            info["arch_parzen_error"] = repr(e)[:200]
        o = SB.dsr_test(ret[:, 0], ret[:, 1], B=10000, seed=1, blk=b)
        info.update(ours_dsr_annual=o["dsr"], port_dsr_annual=py["delta"] * 12 ** 0.5, ours_se_annual=o["se"],
                    port_se_pw_annual=py["se_pw"] * 12 ** 0.5)
        report[cid] = dict(ok=c_ok, det_absrel_diff=diffs, boot_delta_maxabs=bd, boot_se_maxrel=bs, p_py=p_py, p_r=p_r,
                           info=info)
    report["ALL_MATCH"] = bool(ok)
    with open(os.path.join(outdir, "wolf_ref_diff_report.json"), "w") as fh:
        json.dump(report, fh, indent=1, default=float)
    for cid, v in report.items():
        if cid != "ALL_MATCH":
            print(cid, "ok" if v["ok"] else "MISMATCH", "det_max %.2e" % max(v["det_absrel_diff"].values()),
                  "boot %.2e/%.2e" % (v["boot_delta_maxabs"], v["boot_se_maxrel"]), "p", v["p_py"], v["p_r"], v["info"])
    print("ALL_MATCH", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
