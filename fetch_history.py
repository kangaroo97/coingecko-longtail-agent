#!/usr/bin/env python3
"""CoinGecko Long Tail, slice 2 stage 1b: condition A + B history probes.

PUBLIC REPO COPY. Logic identical to the original stage-1 script; the
CoinGecko key is read from the COINGECKO_API_KEY environment variable.

Condition A (before any model): verify which features are historically
reconstructible per date vs live-only snapshots, OHLC/market_chart
granularity and history length on the Analyst plan (from real responses),
walk-forward window counts for a 7-day horizon, expected n per bucket.

Condition B: base rate of the 7-day return sign over available history for
the native universe (after both filters), plus base rates for two outcome
options: (i) 7d return relative to SOL, (ii) 7d return above a minimum
threshold (+5% / +10%).

Data: GET /api/v3/coins/{id}/market_chart/range (daily points for ranges
> 90 days, verified in probes) over a 365-day window ending 2026-12-04,
for every native token + SOL. Raw responses cached dated under
./cache-slice2/. Non-overlapping 7-day windows per token.

Read-only. The API key is never written to disk or logs.
Survivorship caveat: universe = tokens alive on 2026-12-04 (today's 446,
filtered); base rates are biased upward vs the true historical universe.
"""
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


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
CACHE_DIR.mkdir(parents=True, exist_ok=True)

PACE_S = 0.5
_seq = 1000  # continue after stage-1a numbering space
_call_log = []

# 365-day window ending at the slice-1 snapshot date (2026-12-04).
TO_TS = int(datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc).timestamp())
FROM_TS = TO_TS - 365 * 86400
HORIZON_D = 7
LOOKBACK_D = 30  # assumed feature lookback for window counting (stated as assumption)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def call(path, query="", label=""):
    global _seq
    _seq += 1
    ts = now_iso()
    try:
        status, headers, body = cg.get(path, query)
        error = None
    except Exception as exc:
        status, headers, body, error = 0, {}, None, f"{type(exc).__name__}: {exc}"
    record = {
        "seq": _seq, "endpoint": path, "query": query, "label": label,
        "fetched_at_utc": ts, "http_status": status,
        "rate_limit_headers": headers, "error": error, "body": body,
    }
    fname = CACHE_DIR / f"{_seq:03d}_{slugify(label or path)}.json"
    fname.write_text(json.dumps(record, indent=2))
    _call_log.append({"seq": _seq, "endpoint": path, "label": label,
                      "http_status": status, "fetched_at_utc": ts,
                      "cache_file": fname.name})
    time.sleep(PACE_S)
    return status, body, ts


def key_usage():
    status, body, ts = call("/api/v3/key", label="key-usage-history")
    if status == 200 and isinstance(body, dict):
        return {"fetched_at_utc": ts,
                "current_total_monthly_calls": body.get("current_total_monthly_calls"),
                "current_remaining_monthly_calls": body.get("current_remaining_monthly_calls")}
    return {"fetched_at_utc": ts, "error_status": status}


def median_spacing_s(ts_ms):
    if len(ts_ms) < 3:
        return None
    diffs = sorted((ts_ms[i + 1] - ts_ms[i]) / 1000 for i in range(len(ts_ms) - 1))
    return diffs[len(diffs) // 2]


def granularity_probes():
    """Verify OHLC + market_chart + market_chart/range granularity (moo-deng)."""
    cid = "moo-deng"
    probes = []
    for days in [1, 7, 30, 90, 180, 365, "max"]:
        status, body, ts = call(f"/api/v3/coins/{cid}/ohlc",
                                f"vs_currency=usd&days={days}",
                                label=f"probe-ohlc-{cid}-d{days}")
        rec = {"endpoint": "ohlc", "days": days, "http_status": status,
               "fetched_at_utc": ts}
        if status == 200 and isinstance(body, list) and body:
            tsx = [c[0] for c in body]
            rec.update({"candles": len(body),
                        "median_spacing_s": median_spacing_s(tsx),
                        "span_days": round((tsx[-1] - tsx[0]) / 86400000, 1)})
        probes.append(rec)
    for days in [7, 30, 90, 365, "max"]:
        status, body, ts = call(f"/api/v3/coins/{cid}/market_chart",
                                f"vs_currency=usd&days={days}",
                                label=f"probe-mchart-{cid}-d{days}")
        rec = {"endpoint": "market_chart", "days": days, "http_status": status,
               "fetched_at_utc": ts}
        if status == 200 and isinstance(body, dict) and body.get("prices"):
            tsx = [p[0] for p in body["prices"]]
            rec.update({"price_points": len(tsx),
                        "median_spacing_s": median_spacing_s(tsx),
                        "span_days": round((tsx[-1] - tsx[0]) / 86400000, 1),
                        "volume_points": len(body.get("total_volumes") or []),
                        "mcap_points": len(body.get("market_caps") or [])})
        probes.append(rec)
    for label, fr, to in [
        ("30d-60d-ago", int(datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp()),
         int(datetime(2026, 11, 4, tzinfo=timezone.utc).timestamp())),
        ("180d", TO_TS - 180 * 86400, TO_TS),
        ("365d", FROM_TS, TO_TS),
        ("730d", TO_TS - 730 * 86400, TO_TS),
    ]:
        status, body, ts = call(f"/api/v3/coins/{cid}/market_chart/range",
                                f"vs_currency=usd&from={fr}&to={to}",
                                label=f"probe-range-{cid}-{label}")
        rec = {"endpoint": "market_chart/range", "window": label,
               "http_status": status, "fetched_at_utc": ts}
        if status == 200 and isinstance(body, dict) and body.get("prices"):
            tsx = [p[0] for p in body["prices"]]
            rec.update({"price_points": len(tsx),
                        "median_spacing_s": median_spacing_s(tsx),
                        "span_days": round((tsx[-1] - tsx[0]) / 86400000, 1),
                        "volume_points": len(body.get("total_volumes") or []),
                        "mcap_points": len(body.get("market_caps") or [])})
        probes.append(rec)
    return probes


def daily_series(body):
    """Return sorted [(date_str, price)] daily points from market_chart/range."""
    if not isinstance(body, dict):
        return []
    pts = []
    for ts_ms, price in body.get("prices") or []:
        if price is None:
            continue
        d = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        pts.append((d, float(price)))
    # dedupe by date, keep last
    by_date = {}
    for d, p in pts:
        by_date[d] = p
    return sorted(by_date.items())


def token_windows(series, sol_by_date):
    """Non-overlapping 7d windows after LOOKBACK_D of history.

    Returns list of dicts with start date, token 7d return, SOL 7d return.
    """
    out = []
    if len(series) < LOOKBACK_D + HORIZON_D + 1:
        return out
    dates = [d for d, _ in series]
    price = dict(series)
    i = LOOKBACK_D
    while i + HORIZON_D < len(dates):
        d0, d1 = dates[i], dates[i + HORIZON_D]
        p0, p1 = price[d0], price[d1]
        if p0 > 0:
            rec = {"start": d0, "end": d1, "ret7": p1 / p0 - 1}
            s0, s1 = sol_by_date.get(d0), sol_by_date.get(d1)
            if s0 and s1 and s0 > 0:
                rec["sol_ret7"] = s1 / s0 - 1
            out.append(rec)
        i += HORIZON_D
    return out


def main():
    run_started = now_iso()
    key_before = key_usage()

    filters = json.loads((BUILD_DIR / "universe-filters.json").read_text())
    native_ids = [r["id"] for r in filters["records"]
                  if r.get("http_status") == 200
                  and not r.get("category_filtered")
                  and r.get("field_class") == "native"]
    print(f"Native universe (both filters): {len(native_ids)} tokens", flush=True)

    probes = granularity_probes()
    print("Granularity probes done", flush=True)

    # SOL reference series (id=solana), same window
    status, body, ts = call(
        "/api/v3/coins/solana/market_chart/range",
        f"vs_currency=usd&from={FROM_TS}&to={TO_TS}",
        label="range-solana-365d")
    sol_series = daily_series(body) if status == 200 else []
    sol_by_date = dict(sol_series)
    print(f"SOL daily points: {len(sol_series)}", flush=True)

    per_token = []
    all_windows = []
    for cid in native_ids:
        status, body, ts = call(
            f"/api/v3/coins/{cid}/market_chart/range",
            f"vs_currency=usd&from={FROM_TS}&to={TO_TS}",
            label=f"range-{cid}-365d")
        series = daily_series(body) if status == 200 else []
        wins = token_windows(series, sol_by_date)
        for w in wins:
            w["id"] = cid
        all_windows.extend(wins)
        per_token.append({
            "id": cid, "http_status": status,
            "daily_points": len(series),
            "first_date": series[0][0] if series else None,
            "last_date": series[-1][0] if series else None,
            "span_days": (len(series) - 1) if series else 0,
            "windows": len(wins),
        })
        if len(per_token) % 50 == 0:
            print(f"  {len(per_token)}/{len(native_ids)} histories fetched", flush=True)

    key_after = key_usage()

    def rate(pred, items):
        n = len(items)
        k = sum(1 for x in items if pred(x))
        return {"k": k, "n": n, "rate": round(k / n, 4) if n else None}

    with_sol = [w for w in all_windows if "sol_ret7" in w]
    base_rates = {
        "sign_positive": rate(lambda w: w["ret7"] > 0, all_windows),
        "vs_sol_positive": rate(lambda w: w["ret7"] > w["sol_ret7"], with_sol),
        "gt_5pct": rate(lambda w: w["ret7"] > 0.05, all_windows),
        "gt_10pct": rate(lambda w: w["ret7"] > 0.10, all_windows),
        "lt_minus_10pct": rate(lambda w: w["ret7"] < -0.10, all_windows),
    }
    rets = sorted(w["ret7"] for w in all_windows)
    def pct(p):
        if not rets:
            return None
        k = (len(rets) - 1) * p
        lo = int(k)
        hi = min(lo + 1, len(rets) - 1)
        return round(rets[lo] + (rets[hi] - rets[lo]) * (k - lo), 4)
    ret_dist = {"p10": pct(0.10), "p25": pct(0.25), "median": pct(0.50),
                "p75": pct(0.75), "p90": pct(0.90),
                "min": round(rets[0], 4) if rets else None,
                "max": round(rets[-1], 4) if rets else None}

    spans = sorted(t["daily_points"] for t in per_token)
    hist = {
        "tokens": len(per_token),
        "with_any_data": sum(1 for t in per_token if t["daily_points"] > 0),
        "ge_37d_points": sum(1 for t in per_token if t["daily_points"] >= LOOKBACK_D + HORIZON_D + 1),
        "ge_90d_points": sum(1 for t in per_token if t["daily_points"] >= 90),
        "ge_180d_points": sum(1 for t in per_token if t["daily_points"] >= 180),
        "ge_365d_points": sum(1 for t in per_token if t["daily_points"] >= 365),
        "median_daily_points": spans[len(spans) // 2] if spans else None,
        "total_windows": len(all_windows),
        "tokens_with_windows": sum(1 for t in per_token if t["windows"] > 0),
        "windows_per_token_median": sorted(t["windows"] for t in per_token)[len(per_token) // 2] if per_token else None,
    }

    out = {
        "run_started_utc": run_started,
        "run_finished_utc": now_iso(),
        "window": {"from_ts": FROM_TS, "to_ts": TO_TS,
                   "from_date": datetime.fromtimestamp(FROM_TS, tz=timezone.utc).strftime("%Y-%m-%d"),
                   "to_date": datetime.fromtimestamp(TO_TS, tz=timezone.utc).strftime("%Y-%m-%d")},
        "horizon_days": HORIZON_D,
        "assumed_lookback_days": LOOKBACK_D,
        "key_before": key_before,
        "key_after": key_after,
        "credits_delta": (
            (key_after.get("current_total_monthly_calls") or 0)
            - (key_before.get("current_total_monthly_calls") or 0)
            if isinstance(key_before.get("current_total_monthly_calls"), int)
            and isinstance(key_after.get("current_total_monthly_calls"), int) else None
        ),
        "granularity_probes": probes,
        "sol_daily_points": len(sol_series),
        "history_distribution": hist,
        "base_rates": base_rates,
        "return_distribution": ret_dist,
        "per_token": per_token,
        "call_log": _call_log,
    }
    (BUILD_DIR / "history-probes.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({"history": hist, "base_rates": base_rates,
                      "return_distribution": ret_dist,
                      "credits_delta": out["credits_delta"]}, indent=2), flush=True)


if __name__ == "__main__":
    main()
