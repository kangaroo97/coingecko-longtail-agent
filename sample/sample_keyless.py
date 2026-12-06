#!/usr/bin/env python3
"""Keyless end-to-end sample for the CoinGecko Long Tail agent.

SYNTHETIC DATA — not CoinGecko data. This script generates its own
fixed-seed random-walk price series for fictional tokens, computes the
same feature definitions as the real pipeline, fits the same logistic
regression (Newton-Raphson, L2=1.0, standardized on train), and
evaluates Brier skill vs the base rate on a held-out split.

It runs WITHOUT any API key and without network access, from a clean
environment. It only demonstrates that the pipeline runs end to end.
It does NOT reproduce the frozen v1 model, and its numbers are not
evidence of skill: the data are invented, so any "skill" measured here
is an artifact of the generator.

Usage:
  python3 sample/sample_keyless.py

Requirements: Python 3.10+, numpy.
"""
import numpy as np

FEATURES = ["ret7_past", "ret30_past", "rel7_past", "vol_ratio",
            "volatility30", "log_mcap"]
SEED = 42
N_TOKENS = 12
N_DAYS = 220
TRAIN_END_DAY = 140   # windows starting on/before this day index train
TEST_START_DAY = 154  # windows starting on/after this day index test
LIQ_MIN_MEAN_VOL7 = 50_000.0


def fit_logistic(X, y, l2=1.0, iters=50):
    """Newton-Raphson logistic regression with L2 (intercept unpenalized).
    Same implementation as model.py fit_logistic."""
    n, d = X.shape
    Xb = np.column_stack([np.ones(n), X])
    beta = np.zeros(d + 1)
    pen = np.eye(d + 1) * l2
    pen[0, 0] = 0.0
    for _ in range(iters):
        z = Xb @ beta
        p = 1 / (1 + np.exp(-z))
        W = p * (1 - p) + 1e-9
        g = Xb.T @ (p - y) + pen @ beta
        H = (Xb.T * W) @ Xb + pen
        step = np.linalg.solve(H, g)
        beta = beta - step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def predict(beta, X):
    Xb = np.column_stack([np.ones(len(X)), X])
    return 1 / (1 + np.exp(-(Xb @ beta)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def synthetic_windows():
    """Fixed-seed random walks -> per-window feature rows.

    SYNTHETIC DATA — not CoinGecko data. Prices are geometric random
    walks with per-token drift/volatility drawn from the seeded RNG;
    volumes are lognormal noise around a per-token level; the benchmark
    ("SOL-like") is another random walk. Nothing here comes from any
    market or API.
    """
    rng = np.random.default_rng(SEED)
    bench_ret = rng.normal(0.0005, 0.03, N_DAYS)
    bench_price = 100.0 * np.exp(np.cumsum(bench_ret))

    rows = []
    for t in range(N_TOKENS):
        drift = rng.normal(0.0, 0.0015)
        vol = rng.uniform(0.02, 0.09)
        rets = rng.normal(drift, vol, N_DAYS)
        price = rng.uniform(0.05, 5.0) * np.exp(np.cumsum(rets))
        supply = rng.uniform(1e7, 5e9)
        vol_level = rng.uniform(2e4, 3e6)
        volume = vol_level * np.exp(rng.normal(0.0, 0.6, N_DAYS))

        for start in range(30, N_DAYS - 7):
            ret7_past = price[start] / price[start - 7] - 1.0
            ret30_past = price[start] / price[start - 30] - 1.0
            bench_ret7_past = bench_price[start] / bench_price[start - 7] - 1.0
            rel7_past = ret7_past - bench_ret7_past
            mean_vol7 = float(volume[start - 6:start + 1].mean())
            mean_vol30 = float(volume[start - 29:start + 1].mean())
            vol_ratio = mean_vol7 / mean_vol30 if mean_vol30 else 1.0
            volatility30 = float(np.std(rets[start - 29:start + 1]))
            log_mcap = float(np.log(price[start] * supply))
            fwd = price[start + 7] / price[start] - 1.0
            bench_fwd = bench_price[start + 7] / bench_price[start] - 1.0
            rows.append({
                "start": start,
                "ret7_past": ret7_past,
                "ret30_past": ret30_past,
                "rel7_past": rel7_past,
                "vol_ratio": vol_ratio,
                "volatility30": volatility30,
                "log_mcap": log_mcap,
                "y": 1.0 if fwd > bench_fwd else 0.0,
                "liq_pass": mean_vol7 >= LIQ_MIN_MEAN_VOL7,
            })
    return rows


def main():
    print("SYNTHETIC DATA — not CoinGecko data (fixed-seed random walk, "
          f"seed={SEED}). Pipeline demonstration only; does not reproduce "
          "the frozen v1 model.")
    rows = synthetic_windows()
    train = [r for r in rows if r["start"] <= TRAIN_END_DAY]
    test = [r for r in rows if r["start"] >= TEST_START_DAY and r["liq_pass"]]
    print(f"synthetic rows: {len(rows)}  train: {len(train)}  "
          f"test (liquidity-pass): {len(test)}")

    def XY(ws):
        X = np.array([[w[k] for k in FEATURES] for w in ws], dtype=float)
        y = np.array([w["y"] for w in ws], dtype=float)
        return X, y

    Xtr, ytr = XY(train)
    mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
    sd[sd == 0] = 1.0
    beta = fit_logistic((Xtr - mu) / sd, ytr, l2=1.0)
    coef = {"intercept": round(float(beta[0]), 4)}
    coef.update({k: round(float(b), 4) for k, b in zip(FEATURES, beta[1:])})
    print("coefficients (standardized):", coef)

    Xte, yte = XY(test)
    p = predict(beta, (Xte - mu) / sd)
    base = float(yte.mean())
    bs = brier(p, yte)
    bs_base = brier(np.full_like(p, base), yte)
    skill = 1 - bs / bs_base if bs_base else float("nan")
    print(f"test base rate: {base:.4f}  brier model: {bs:.4f}  "
          f"brier baseline: {bs_base:.4f}  brier skill: {skill:+.4f}")
    print("skill model: tidak terbukti (BSS +0.002, CI95 melewati nol) "
          "-- full-universe result on real data; this synthetic sample "
          "only demonstrates the pipeline end to end, it is not evidence "
          "of skill and does not reproduce the frozen v1 model.")


if __name__ == "__main__":
    main()
