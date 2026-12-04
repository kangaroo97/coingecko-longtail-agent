#!/usr/bin/env python3
"""CoinGecko Long Tail, slice 2 stage 2: minimal model + honest evaluation.

PUBLIC REPO COPY. Model logic is identical to the frozen stage-2 script
(whose SHA-256 is recorded in model-v1-freeze.json). The only changes in
this copy: (1) the CoinGecko API client reads the key from the
COINGECKO_API_KEY environment variable instead of a local credential
helper, and (2) the cache directory can be set with CG_CACHE_DIR
(default: ./cache-slice2 next to this script). No feature, split, or
evaluation logic changed. Re-running this script on the same cached
panels reproduces the frozen coefficients and the backtest numbers in
backtest-results.json.

Locked decisions (Mr. Rush, 2026-12-04):
- Outcome: 7-day token return RELATIVE to SOL (gross; costs/slippage NOT
  counted). Secondary metric: 7-day return > +5%.
- Native universe: 190 tokens after category + field filters.
  Ambiguous default rule (explicit): a token whose home chain cannot be
  proven Solana from fields (field_class == "ambiguous": asset_platform_id
  empty with platforms == {solana}, or asset_platform_id == solana without a
  solana contract) is EXCLUDED from the native universe by default.
  Applied consistently it affects exactly 1 of 446 tokens (jupusd), which
  is also removed by the category filter, so the 190 count is unchanged.
- History: 365 days (2025-12-04 .. 2026-12-04), from cache-slice2.
- Liquidity: live gate is $100k DEX reserve + volume requirement (a RULE,
  not a probability). Backtest proxy (backtestable): trailing-7d mean
  daily volume >= $50,000. Justification from the data: across 50,623
  token-days the trailing-7d mean volume distribution has p25 ~ $15k,
  median ~ $264k; $50k sits near the 34th percentile, excluding the dust
  third while keeping a workable population. Sensitivity at $25k/$100k is
  reported. The proxy is NOT the reserve gate; mismatch is a stated
  limitation.

Conditions implemented:
1. Calibration population = agent population: headline calibration is on
   the volume-proxy-pass subset. Full-190 numbers reported separately.
2. Skill, not just calibration: Brier skill score vs base-rate baseline +
   prediction sharpness. If skill is absent, the report says so.
3. Last-8-weeks calibration reported separately from the full test period.
4. Effective n: weekly block bootstrap intervals; time split train-early /
   test-late with a 7-day gap; no shuffling across time.
5. Universe funnel: 446 -> 190 -> liquidity-proxy pass -> age pass ->
   scored -> ACT, snapshot day + test-period daily averages.

Model: ONE simple model - logistic regression (Newton-Raphson, L2) on six
historically reconstructible features (price/volume/mcap only, all from
data <= decision date; no look-ahead):
  ret7_past, ret30_past, rel7_past (vs SOL), vol_ratio (7d/30d mean vol),
  volatility30 (std of daily log returns), log_mcap.

Data: cached /api/v3/coins/{id}/market_chart/range daily panels fetched
2026-12-04 (cache-slice2; rebuild with fetch_history.py). No new
market-data calls; only /api/v3/key before/after for credit logging
(skipped gracefully when COINGECKO_API_KEY is unset).
Survivorship caveat: universe = tokens alive 2026-12-04; two-layer bias
(today's survivors + today's filter fields), disclosed, not corrected.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np


class CoinGeckoClient:
    """Read-only GET client. Key from COINGECKO_API_KEY env var only."""

    HOST = "https://pro-api.coingecko.com"

    def __init__(self):
        self.api_key = os.environ.get("COINGECKO_API_KEY", "")

    def get(self, path, query=""):
        if not self.api_key:
            raise RuntimeError("COINGECKO_API_KEY is not set")
        url = self.HOST + path + (("?" + query) if query else "")
        req = urllib.request.Request(url, headers={
            "x-cg-pro-api-key": self.api_key,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status = resp.status
                headers = dict(resp.headers.items())
                body = json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            status = exc.code
            headers = dict(exc.headers.items()) if exc.headers else {}
            try:
                body = json.loads(exc.read().decode())
            except Exception:
                body = None
        return status, headers, body


cg = CoinGeckoClient()

BUILD_DIR = Path(__file__).resolve().parent
CACHE_DIR = Path(os.environ.get("CG_CACHE_DIR", BUILD_DIR / "cache-slice2"))

HORIZON = 7
LOOKBACK = 30
VOL_PROXY_MIN = 50_000.0
ACT_THRESHOLD = 0.55
TRAIN_END = "2026-08-31"          # last train window start
TEST_START = "2026-09-14"         # first test start (7d outcome + 7d gap)
LAST8W_START = "2026-10-09"       # start of final 8 weeks of outcomes
SNAPSHOT_DAY = "2026-12-04"
RNG_SEED = 20261204
N_BOOT = 1000


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def key_usage():
    try:
        status, headers, body = cg.get("/api/v3/key", "")
    except Exception as exc:
        return {"fetched_at_utc": now_iso(), "error": f"{type(exc).__name__}: {exc}"}
    if status == 200 and isinstance(body, dict):
        return {"fetched_at_utc": now_iso(),
                "current_total_monthly_calls": body.get("current_total_monthly_calls"),
                "current_remaining_monthly_calls": body.get("current_remaining_monthly_calls")}
    return {"fetched_at_utc": now_iso(), "error_status": status}


def load_panel(path):
    rec = json.loads(Path(path).read_text())
    body = rec["body"]
    def by_date(key):
        out = {}
        for ts_ms, val in body.get(key) or []:
            if val is None:
                continue
            d = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            out[d] = float(val)
        return out
    return by_date("prices"), by_date("total_volumes"), by_date("market_caps")


def d_add(date_str, days):
    return (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d")


def features_at(price, vol, mcap, sol_price, t):
    """Features at decision date t using only data <= t. None if incomplete."""
    need = [d_add(t, -30), d_add(t, -7), t]
    if any(d not in price for d in need):
        return None
    if price[t] <= 0 or price[d_add(t, -7)] <= 0 or price[d_add(t, -30)] <= 0:
        return None
    if t not in sol_price or d_add(t, -7) not in sol_price:
        return None
    vols7 = [vol.get(d_add(t, -k)) for k in range(0, 7)]
    vols30 = [vol.get(d_add(t, -k)) for k in range(0, 30)]
    if any(v is None for v in vols7) or any(v is None for v in vols30):
        return None
    mean_vol7 = float(np.mean(vols7))
    mean_vol30 = float(np.mean(vols30))
    if mean_vol30 <= 0 or mcap.get(t, 0) <= 0:
        return None
    # daily log returns over the 30 days ending at t (consecutive days only)
    rets = []
    for k in range(29, -1, -1):
        d1, d0 = d_add(t, -k), d_add(t, -k - 1)
        if d1 in price and d0 in price and price[d0] > 0 and price[d1] > 0:
            rets.append(np.log(price[d1] / price[d0]))
    if len(rets) < 20:
        return None
    ret7 = price[t] / price[d_add(t, -7)] - 1
    sol_ret7 = sol_price[t] / sol_price[d_add(t, -7)] - 1
    return {
        "ret7_past": ret7,
        "ret30_past": price[t] / price[d_add(t, -30)] - 1,
        "rel7_past": ret7 - sol_ret7,
        "vol_ratio": mean_vol7 / mean_vol30,
        "volatility30": float(np.std(rets)),
        "log_mcap": float(np.log(mcap[t])),
        "mean_vol7": mean_vol7,
    }


FEATURES = ["ret7_past", "ret30_past", "rel7_past", "vol_ratio", "volatility30", "log_mcap"]


def build_windows(panels, sol_price):
    """Non-overlapping 7d windows per token, calendar-based."""
    windows = []
    dropped = {"no_features": 0, "no_outcome": 0}
    for cid, (price, vol, mcap) in panels.items():
        dates = sorted(price.keys())
        if not dates:
            continue
        first = dates[0]
        t = d_add(first, LOOKBACK)
        last_start = d_add(dates[-1], -HORIZON)
        while t <= last_start:
            f = features_at(price, vol, mcap, sol_price, t)
            if f is None:
                dropped["no_features"] += 1
            else:
                t7 = d_add(t, HORIZON)
                if t7 in price and t7 in sol_price and price[t] > 0:
                    ret7_fwd = price[t7] / price[t] - 1
                    sol_ret7_fwd = sol_price[t7] / sol_price[t] - 1
                    windows.append({
                        "id": cid, "start": t, "end": t7,
                        "ret7_fwd": ret7_fwd, "sol_ret7_fwd": sol_ret7_fwd,
                        "y": int(ret7_fwd > sol_ret7_fwd),
                        "y_gt5": int(ret7_fwd > 0.05),
                        "liq_pass": bool(f["mean_vol7"] >= VOL_PROXY_MIN),
                        **{k: f[k] for k in FEATURES},
                        "mean_vol7": f["mean_vol7"],
                    })
                else:
                    dropped["no_outcome"] += 1
            t = d_add(t, HORIZON)
    return windows, dropped


def fit_logistic(X, y, l2=1.0, iters=50):
    """Newton-Raphson logistic regression with L2 (intercept unpenalized)."""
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


def calibration_table(p, y, starts, n_boot=N_BOOT, rng=None):
    """5 equal-width buckets + weekly block bootstrap CI on observed rate."""
    edges = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    weeks = np.array([datetime.strptime(s, "%Y-%m-%d").strftime("%G-W%V") for s in starts])
    uniq_weeks = np.unique(weeks)
    rows = []
    for i in range(5):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi if i < 4 else p <= hi)
        n = int(m.sum())
        row = {"bucket": f"[{lo:.1f},{hi:.1f}{']' if i == 4 else ')'}", "n": n}
        if n:
            row["mean_pred"] = round(float(p[m].mean()), 4)
            row["observed"] = round(float(y[m].mean()), 4)
            # weekly block bootstrap
            boot = []
            idx_by_week = {w: np.where(weeks == w)[0] for w in uniq_weeks}
            for _ in range(n_boot):
                pick = rng.choice(uniq_weeks, size=len(uniq_weeks), replace=True)
                idx = np.concatenate([idx_by_week[w] for w in pick])
                mm = (p[idx] >= lo) & (p[idx] < hi if i < 4 else p[idx] <= hi)
                if mm.sum() >= 5:
                    boot.append(float(y[idx][mm].mean()))
            if len(boot) >= 50:
                row["observed_ci95"] = [round(float(np.percentile(boot, 2.5)), 4),
                                        round(float(np.percentile(boot, 97.5)), 4)]
                row["boot_reps_used"] = len(boot)
        rows.append(row)
    return rows


def evaluate(p, y, starts, base_rate_global, rng):
    bs = brier(p, y)
    base_test = float(y.mean())
    bs_base_test = brier(np.full_like(p, base_test), y)
    bs_base_global = brier(np.full_like(p, base_rate_global), y)
    # bootstrap skill score (weekly blocks)
    weeks = np.array([datetime.strptime(s, "%Y-%m-%d").strftime("%G-W%V") for s in starts])
    uniq_weeks = np.unique(weeks)
    idx_by_week = {w: np.where(weeks == w)[0] for w in uniq_weeks}
    skills = []
    for _ in range(N_BOOT):
        pick = rng.choice(uniq_weeks, size=len(uniq_weeks), replace=True)
        idx = np.concatenate([idx_by_week[w] for w in pick])
        b = brier(np.full(len(idx), base_test), y[idx])
        if b > 0:
            skills.append(1 - brier(p[idx], y[idx]) / b)
    sharp = {
        "mean": round(float(p.mean()), 4), "std": round(float(p.std()), 4),
        "p10": round(float(np.percentile(p, 10)), 4),
        "p25": round(float(np.percentile(p, 25)), 4),
        "median": round(float(np.percentile(p, 50)), 4),
        "p75": round(float(np.percentile(p, 75)), 4),
        "p90": round(float(np.percentile(p, 90)), 4),
        "share_in_0.4_0.6": round(float(((p >= 0.4) & (p <= 0.6)).mean()), 4),
        "share_ge_0.55_act": round(float((p >= ACT_THRESHOLD).mean()), 4),
    }
    return {
        "n_windows": int(len(y)),
        "n_start_dates": int(len(np.unique(starts))),
        "n_weeks": int(len(uniq_weeks)),
        "observed_base_rate": round(base_test, 4),
        "brier_model": round(bs, 4),
        "brier_baseline_test_baserate": round(bs_base_test, 4),
        "brier_skill_vs_test_baserate": round(1 - bs / bs_base_test, 4) if bs_base_test else None,
        "brier_skill_ci95_weekly_bootstrap": [round(float(np.percentile(skills, 2.5)), 4),
                                              round(float(np.percentile(skills, 97.5)), 4)] if skills else None,
        "brier_baseline_global_0.444": round(bs_base_global, 4),
        "brier_skill_vs_global_0.444": round(1 - bs / bs_base_global, 4) if bs_base_global else None,
        "sharpness": sharp,
        "calibration": calibration_table(p, y, starts, rng=rng),
    }


def main():
    run_started = now_iso()
    key_before = key_usage()
    rng = np.random.default_rng(RNG_SEED)

    filters = json.loads((BUILD_DIR / "universe-filters.json").read_text())
    native_ids = [r["id"] for r in filters["records"]
                  if r.get("http_status") == 200
                  and not r.get("category_filtered")
                  and r.get("field_class") == "native"]
    ambiguous_ids = [r["id"] for r in filters["records"] if r.get("field_class") == "ambiguous"]

    id_to_file = {}
    for f in sorted(CACHE_DIR.glob("*_range-*.json")):
        rec = json.loads(f.read_text())
        parts = rec.get("endpoint", "").split("/")
        if len(parts) >= 5 and parts[3] == "coins":
            id_to_file[parts[4]] = f

    sol_price, sol_vol, sol_mcap = load_panel(id_to_file["solana"])
    panels = {cid: load_panel(id_to_file[cid]) for cid in native_ids}
    print(f"panels loaded: {len(panels)} tokens + SOL", flush=True)

    windows, dropped = build_windows(panels, sol_price)
    print(f"windows built: {len(windows)} (dropped {dropped})", flush=True)

    train = [w for w in windows if w["start"] <= TRAIN_END]
    test = [w for w in windows if w["start"] >= TEST_START]
    print(f"train {len(train)}  test {len(test)}", flush=True)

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
    print("coefficients:", coef, flush=True)

    base_rate_global = 0.444  # stage 1: 3211/7234 relative-to-SOL

    def run_eval(ws, label):
        X, y = XY(ws)
        p = predict(beta, (X - mu) / sd)
        starts = [w["start"] for w in ws]
        ev = evaluate(p, y, starts, base_rate_global, rng)
        ev["secondary_gt5pct_rate"] = round(float(np.mean([w["y_gt5"] for w in ws])), 4) if ws else None
        print(f"{label}: n={ev['n_windows']} base={ev['observed_base_rate']} "
              f"skill={ev['brier_skill_vs_test_baserate']} CI={ev['brier_skill_ci95_weekly_bootstrap']}", flush=True)
        return ev, p

    test_liq = [w for w in test if w["liq_pass"]]
    test_last8 = [w for w in test_liq if w["start"] >= LAST8W_START]
    train_liq = [w for w in train if w["liq_pass"]]

    ev_liq, p_liq = run_eval(test_liq, "TEST liquidity-pass (headline)")
    ev_full, p_full = run_eval(test, "TEST full-190 (contrast)")
    ev_last8, _ = run_eval(test_last8, "TEST liquidity-pass last-8-weeks")
    # in-sample train fit quality (labeled as such)
    Xtr2, ytr2 = XY(train_liq)
    p_tr = predict(beta, (Xtr2 - mu) / sd)
    ev_train = {"n_windows": len(train_liq),
                "observed_base_rate": round(float(ytr2.mean()), 4),
                "brier_model_in_sample": round(brier(p_tr, ytr2), 4),
                "brier_baseline_in_sample": round(brier(np.full_like(p_tr, ytr2.mean()), ytr2), 4)}
    ev_train["brier_skill_in_sample"] = round(
        1 - ev_train["brier_model_in_sample"] / ev_train["brier_baseline_in_sample"], 4)

    # ---- funnel ----
    # snapshot day: features at 2026-12-04 for all 190 (outcome unknown, fine)
    snap = {"date": SNAPSHOT_DAY, "universe_446": 446, "native_190": len(native_ids)}
    scored = 0
    act = 0
    liq_pass = 0
    age_pass = 0
    for cid, (price, vol, mcap) in panels.items():
        dates = sorted(price.keys())
        if not dates:
            continue
        age_days = (datetime.strptime(SNAPSHOT_DAY, "%Y-%m-%d")
                    - datetime.strptime(dates[0], "%Y-%m-%d")).days
        f = features_at(price, vol, mcap, sol_price, SNAPSHOT_DAY)
        if f is not None and f["mean_vol7"] >= VOL_PROXY_MIN:
            liq_pass += 1
        if age_days >= LOOKBACK:
            age_pass += 1
        if f is not None and f["mean_vol7"] >= VOL_PROXY_MIN and age_days >= LOOKBACK:
            scored += 1
            x = np.array([[f[k] for k in FEATURES]], dtype=float)
            p = float(predict(beta, (x - mu) / sd)[0])
            if p >= ACT_THRESHOLD:
                act += 1
    snap.update({"liquidity_proxy_pass": liq_pass, "age_pass": age_pass,
                 "scored": scored, "act_p_ge_0.55": act})

    # test-period daily averages: per decision date in test range, count tokens
    # passing each stage (daily cadence population view)
    test_dates = sorted({w["start"] for w in test})
    per_date = []
    for t in test_dates:
        c_liq = c_age = c_scored = c_act = 0
        for cid, (price, vol, mcap) in panels.items():
            dates = sorted(price.keys())
            if not dates or dates[0] > t:
                continue
            age_days = (datetime.strptime(t, "%Y-%m-%d")
                        - datetime.strptime(dates[0], "%Y-%m-%d")).days
            f = features_at(price, vol, mcap, sol_price, t)
            if f is None:
                continue
            if f["mean_vol7"] >= VOL_PROXY_MIN:
                c_liq += 1
                if age_days >= LOOKBACK:
                    c_scored += 1
                    x = np.array([[f[k] for k in FEATURES]], dtype=float)
                    if float(predict(beta, (x - mu) / sd)[0]) >= ACT_THRESHOLD:
                        c_act += 1
            if age_days >= LOOKBACK:
                c_age += 1
        per_date.append({"date": t, "liq": c_liq, "age": c_age,
                         "scored": c_scored, "act": c_act})
    def avg(k):
        return round(float(np.mean([r[k] for r in per_date])), 1) if per_date else None
    funnel_daily_avg = {"n_dates": len(per_date),
                        "liquidity_proxy_pass": avg("liq"), "age_pass": avg("age"),
                        "scored": avg("scored"), "act_p_ge_0.55": avg("act")}

    # proxy sensitivity: window pass share at other thresholds
    all_mean_vol7 = np.array([w["mean_vol7"] for w in windows])
    sensitivity = {f"ge_{int(t)}": round(float((all_mean_vol7 >= t).mean()), 4)
                   for t in [25_000, 50_000, 100_000, 250_000]}

    key_after = key_usage()
    credits_delta = None
    if isinstance(key_before.get("current_total_monthly_calls"), int) and \
       isinstance(key_after.get("current_total_monthly_calls"), int):
        credits_delta = key_after["current_total_monthly_calls"] - key_before["current_total_monthly_calls"]

    results = {
        "run_started_utc": run_started, "run_finished_utc": now_iso(),
        "data_source": "cache-slice2 market_chart/range daily panels, fetched 2026-12-04; "
                       "window 2025-12-04..2026-12-04 (365d locked)",
        "key_before": key_before, "key_after": key_after, "credits_delta": credits_delta,
        "outcome": "7d token return > 7d SOL return (gross, costs/slippage not counted)",
        "ambiguous_default_rule": "EXCLUDED from native universe when home chain is not "
                                  "provable from fields (field_class=ambiguous)",
        "ambiguous_tokens_affected": ambiguous_ids,
        "native_universe": len(native_ids),
        "windows_total": len(windows), "windows_dropped": dropped,
        "split": {"train_starts_to": TRAIN_END, "test_starts_from": TEST_START,
                  "gap": "last train outcome ends 2026-09-07; test starts 2026-09-14 (7d gap)",
                  "train_windows": len(train), "test_windows": len(test)},
        "features": FEATURES,
        "model": "logistic regression, Newton-Raphson, L2=1.0, standardized on train",
        "coefficients_standardized": coef,
        "liquidity_proxy": {"rule": f"trailing-7d mean daily volume >= ${VOL_PROXY_MIN:,.0f}",
                            "pass_share_all_windows": sensitivity},
        "train_liquidity_pass_in_sample": ev_train,
        "test_liquidity_pass_HEADLINE": ev_liq,
        "test_full_190_contrast": ev_full,
        "test_liquidity_pass_last_8_weeks": ev_last8,
        "funnel_snapshot_day": snap,
        "funnel_test_period_daily_average": funnel_daily_avg,
        "act_rule": f"ACT if predicted p >= {ACT_THRESHOLD} (illustrative; live agent also has reserve/age rules)",
    }
    (BUILD_DIR / "backtest-results.json").write_text(json.dumps(results, indent=2))

    # calibration CSV (headline)
    lines = ["bucket,n,mean_pred,observed,ci95_low,ci95_high"]
    for r in ev_liq["calibration"]:
        ci = r.get("observed_ci95", [None, None])
        lines.append(f"{r['bucket']},{r['n']},{r.get('mean_pred','')},{r.get('observed','')},{ci[0]},{ci[1]}")
    (BUILD_DIR / "calibration-table.csv").write_text("\n".join(lines) + "\n")

    # per-window test predictions for audit (liquidity-pass headline set)
    plines = ["id,start,end,pred_p,y,ret7_fwd,sol_ret7_fwd,mean_vol7"]
    for w, p in zip(test_liq, p_liq):
        plines.append(f"{w['id']},{w['start']},{w['end']},{p:.4f},{w['y']},"
                      f"{w['ret7_fwd']:.4f},{w['sol_ret7_fwd']:.4f},{w['mean_vol7']:.0f}")
    (BUILD_DIR / "predictions-test.csv").write_text("\n".join(plines) + "\n")

    print(json.dumps({"credits_delta": credits_delta,
                      "headline_skill": ev_liq["brier_skill_vs_test_baserate"],
                      "headline_skill_ci": ev_liq["brier_skill_ci95_weekly_bootstrap"],
                      "full190_skill": ev_full["brier_skill_vs_test_baserate"],
                      "last8_skill": ev_last8["brier_skill_vs_test_baserate"],
                      "funnel_snapshot": snap,
                      "funnel_daily_avg": funnel_daily_avg}, indent=2), flush=True)


if __name__ == "__main__":
    main()
