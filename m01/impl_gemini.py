import csv
import json
import math
import numpy as np


def compute_sr(x: np.ndarray) -> float:
    mu = float(np.mean(x))
    g = float(np.mean(x ** 2))
    v = g - mu ** 2
    return (mu / math.sqrt(v)) * math.sqrt(12.0)


def compute_se_block(a: np.ndarray, b_arr: np.ndarray, block_len: int) -> float:
    n = len(a)
    mu_a = float(np.mean(a))
    mu_b = float(np.mean(b_arr))
    g_a = float(np.mean(a ** 2))
    g_b = float(np.mean(b_arr ** 2))
    v_a = g_a - mu_a ** 2
    v_b = g_b - mu_b ** 2

    grad = np.array([
        g_a / (v_a ** 1.5),
        -g_b / (v_b ** 1.5),
        -mu_a / (2.0 * (v_a ** 1.5)),
        mu_b / (2.0 * (v_b ** 1.5)),
    ], dtype=np.float64)

    y = np.column_stack([
        a - mu_a,
        b_arr - mu_b,
        (a ** 2) - g_a,
        (b_arr ** 2) - g_b,
    ])

    k_blocks = n // block_len
    trimmed = y[: k_blocks * block_len].reshape(k_blocks, block_len, 4)
    z = np.sum(trimmed, axis=1) / math.sqrt(block_len)
    psi = (z.T @ z) / k_blocks

    var_term = float(grad @ psi @ grad) / n
    return math.sqrt(max(var_term, 1e-30)) * math.sqrt(12.0)


def main(csv_path: str = "diff_base.csv", out_path: str = "theirs.json", seed: int = 42, B: int = 10000) -> None:
    t_vals, ret_vals, rf_vals = [], [], []
    with open(csv_path, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            t_vals.append(int(row["t"]))
            ret_vals.append(float(row["ret"]))
            rf_vals.append(float(row["rf"]))

    ret = np.array(ret_vals, dtype=np.float64)
    rf = np.array(rf_vals, dtype=np.float64)
    t_in = len(ret)

    # 2. Signal decided at close t (info <= t)
    price = np.cumprod(1.0 + ret)
    signal = np.zeros(t_in, dtype=np.float64)
    for t in range(9, t_in):
        sma_10 = float(np.mean(price[t - 9 : t + 1]))
        signal[t] = 1.0 if price[t] > sma_10 else 0.0

    # 3. Returns & costs for evaluation period t+1 (t = 0 .. T_in - 2)
    T = t_in - 1
    sig_eval = signal[:T]
    prev_sig = np.concatenate(([0.0], sig_eval[:-1]))
    turnover = np.abs(sig_eval - prev_sig)
    cost = 0.001 * turnover

    excess_mkt = ret[1:] - rf[1:]
    x_strategy = sig_eval * excess_mkt - cost
    x_buyhold = excess_mkt.copy()

    # 4. Sharpe & difference
    sr_strategy = compute_sr(x_strategy)
    sr_buyhold = compute_sr(x_buyhold)
    dsr_hat = sr_strategy - sr_buyhold

    # 5. Studentized circular block bootstrap (one-sided H0: dSR <= 0)
    b = max(2, math.ceil(T ** (1.0 / 3.0)))
    n_blocks = math.ceil(T / b)
    L = n_blocks * b

    se_hat = compute_se_block(x_strategy, x_buyhold, b)
    t_stat = dsr_hat / se_hat

    rng = np.random.default_rng(seed)
    starts = rng.integers(0, T, size=(B, n_blocks))
    offsets = np.arange(b)[None, None, :]
    idx = ((starts[:, :, None] + offsets) % T).reshape(B, L)

    a_boot = x_strategy[idx]
    b_boot = x_buyhold[idx]

    mu_a_star = np.mean(a_boot, axis=1)
    g_a_star = np.mean(a_boot ** 2, axis=1)
    v_a_star = g_a_star - mu_a_star ** 2
    sr_a_star = (mu_a_star / np.sqrt(v_a_star)) * math.sqrt(12.0)

    mu_b_star = np.mean(b_boot, axis=1)
    g_b_star = np.mean(b_boot ** 2, axis=1)
    v_b_star = g_b_star - mu_b_star ** 2
    sr_b_star = (mu_b_star / np.sqrt(v_b_star)) * math.sqrt(12.0)

    dsr_star = sr_a_star - sr_b_star

    a_blocks = a_boot.reshape(B, n_blocks, b)
    b_blocks = b_boot.reshape(B, n_blocks, b)

    y0 = a_blocks - mu_a_star[:, None, None]
    y1 = b_blocks - mu_b_star[:, None, None]
    y2 = (a_blocks ** 2) - g_a_star[:, None, None]
    y3 = (b_blocks ** 2) - g_b_star[:, None, None]

    z_star = np.stack([
        np.sum(y0, axis=2),
        np.sum(y1, axis=2),
        np.sum(y2, axis=2),
        np.sum(y3, axis=2),
    ], axis=-1) / math.sqrt(b)

    psi_star = np.einsum("bjk,bjl->bkl", z_star, z_star) / n_blocks

    grad_star = np.stack([
        g_a_star / (v_a_star ** 1.5),
        -g_b_star / (v_b_star ** 1.5),
        -mu_a_star / (2.0 * (v_a_star ** 1.5)),
        mu_b_star / (2.0 * (v_b_star ** 1.5)),
    ], axis=-1)

    var_star = np.einsum("bi,bij,bj->b", grad_star, psi_star, grad_star) / L
    se_star = np.sqrt(np.maximum(var_star, 1e-30)) * math.sqrt(12.0)

    t_star = (dsr_star - dsr_hat) / se_star

    p_one_sided = float((1 + np.sum(t_star >= t_stat)) / (B + 1))
    q_025, q_95, q_975 = np.quantile(t_star, [0.025, 0.95, 0.975], method="linear")

    ci_low = float(dsr_hat - q_975 * se_hat)
    ci_high = float(dsr_hat - q_025 * se_hat)
    lower_bound_one_sided = float(dsr_hat - q_95 * se_hat)

    out = {
        "signal": signal.tolist(),
        "x_strategy": x_strategy.tolist(),
        "x_buyhold": x_buyhold.tolist(),
        "cost": cost.tolist(),
        "sr_strategy": float(sr_strategy),
        "sr_buyhold": float(sr_buyhold),
        "dsr": float(dsr_hat),
        "se": float(se_hat),
        "t": float(t_stat),
        "b": int(b),
        "n_blocks": int(n_blocks),
        "T": int(T),
        "boot": {
            "ci_low": ci_low,
            "ci_high": ci_high,
            "p_one_sided": p_one_sided,
            "lower_bound_one_sided": lower_bound_one_sided,
            "B": int(B),
            "seed": int(seed),
        },
    }

    with open(out_path, mode="w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
