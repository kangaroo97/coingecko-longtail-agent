#!/usr/bin/env python3
"""Keyless end-to-end sample for the CoinGecko Long Tail agent.

Runs WITHOUT any API key and without network access. It loads
sample_features.csv (computed per-window features + outcomes for 10
tokens, derived data only; no raw API responses are published, see the
README for the CoinGecko terms reason), applies the same time split as
model.py (train starts <= 2026-08-31, test starts >= 2026-09-14),
fits the same logistic regression (Newton-Raphson, L2=1.0, standardized
on train), and evaluates Brier skill vs the base rate on the test
liquidity-pass subset.

Usage:
  python3 sample/sample_keyless.py

Requirements: Python 3.10+, numpy.

Data powered by CoinGecko (https://www.coingecko.com). The sample data
are derived computations (features and outcomes), not raw API output.
"""
import csv
from pathlib import Path

import numpy as np

FEATURES = ["ret7_past", "ret30_past", "rel7_past", "vol_ratio",
            "volatility30", "log_mcap"]
TRAIN_END = "2026-08-31"
TEST_START = "2026-09-14"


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


def main():
    path = Path(__file__).resolve().parent / "sample_features.csv"
    rows = list(csv.DictReader(path.open()))
    train = [r for r in rows if r["start"] <= TRAIN_END]
    test = [r for r in rows if r["start"] >= TEST_START and r["liq_pass"] == "1"]
    print(f"sample rows: {len(rows)}  train: {len(train)}  "
          f"test (liquidity-pass): {len(test)}")

    def XY(ws):
        X = np.array([[float(w[k]) for k in FEATURES] for w in ws], dtype=float)
        y = np.array([float(w["y"]) for w in ws], dtype=float)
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
          "-- full-universe result; this 10-token sample only demonstrates "
          "the pipeline end to end, it is not evidence of skill.")


if __name__ == "__main__":
    main()
