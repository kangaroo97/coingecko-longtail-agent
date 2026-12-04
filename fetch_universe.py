#!/usr/bin/env python3
"""CoinGecko Long Tail, slice 2 stage 1a: coin detail for all 446 universe
tokens + both universe filters (Mr. Rush decisions 2026-12-04, points 2 and 5).

PUBLIC REPO COPY. Filter logic identical to the original stage-1 script.
Changes: (1) CoinGecko key from the COINGECKO_API_KEY environment
variable; (2) the 446-token universe is fetched live from
/api/v3/coins/markets with category=solana-ecosystem (the slice-1
method), paged until the rank band is crossed, instead of read from a
previous local cache; (3) the 34-token sample test runs only if
review-closure-data.json is present next to this script.

Stage 7 live-test fix (2026-12-04): the first repo version of
load_universe_ids() omitted the category filter and paged only 2-5,
which yields 862 rank-band tokens (not the 446 Solana-ecosystem
universe) and fails its own assert. Fixed to the slice-1 method below;
the exact-count assert became a printed count because live ranks drift
(446 was the 2026-12-04 snapshot).

- Fetches GET /api/v3/coins/{id} for every token in the 446-token
  universe (global market-cap rank 389-2311).
- Caches every raw response dated under ./cache-slice2/.
- Applies filter (a) category (Stablecoins / Tokenized Assets) and
  filter (b) field-based multichain rule using asset_platform_id +
  platforms.
- Measures credits via /api/v3/key before/after.

Read-only. The API key is never written to disk or logs.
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
RANK_LO, RANK_HI = 389, 2311
DETAIL_QUERY = ("localization=false&tickers=false&market_data=false"
                "&community_data=false&developer_data=false&sparkline=false")

_seq = 0
_call_log = []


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
        "seq": _seq,
        "endpoint": path,
        "query": query,
        "label": label,
        "fetched_at_utc": ts,
        "http_status": status,
        "rate_limit_headers": headers,
        "error": error,
        "body": body,
    }
    fname = CACHE_DIR / f"{_seq:03d}_{slugify(label or path)}.json"
    fname.write_text(json.dumps(record, indent=2))
    _call_log.append({"seq": _seq, "endpoint": path, "label": label,
                      "http_status": status, "fetched_at_utc": ts,
                      "cache_file": fname.name})
    time.sleep(PACE_S)
    return status, body, ts


def key_usage():
    status, body, ts = call("/api/v3/key", label="key-usage")
    if status == 200 and isinstance(body, dict):
        return {
            "fetched_at_utc": ts,
            "plan": body.get("plan"),
            "rate_limit_request_per_minute": body.get("rate_limit_request_per_minute"),
            "monthly_call_credit": body.get("monthly_call_credit"),
            "current_total_monthly_calls": body.get("current_total_monthly_calls"),
            "current_remaining_monthly_calls": body.get("current_remaining_monthly_calls"),
        }
    return {"fetched_at_utc": ts, "error_status": status, "body": body}


def load_universe_ids():
    """Slice-1 method: Solana-ecosystem category, market-cap order, paged
    until the rank band is crossed; then keep global rank 389-2311."""
    rows = []
    for page in range(1, 13):
        status, body, ts = call(
            "/api/v3/coins/markets",
            "vs_currency=usd&category=solana-ecosystem&order=market_cap_desc"
            f"&per_page=250&page={page}&sparkline=false"
            "&price_change_percentage=24h,7d,30d",
            label=f"markets-universe-p{page}")
        assert status == 200 and isinstance(body, list), (page, status)
        if not body:
            break
        rows.extend(body)
        ranks = [r.get("market_cap_rank") for r in body if r.get("market_cap_rank")]
        if ranks and min(ranks) > RANK_HI:
            break
        if len(body) < 250:
            break
    in_band = [r for r in rows if r.get("market_cap_rank")
               and RANK_LO <= r["market_cap_rank"] <= RANK_HI]
    # 446 was the 2026-12-04 snapshot; live ranks drift, so report, don't assert.
    print(f"Universe in band {RANK_LO}-{RANK_HI}: {len(in_band)} tokens "
          f"(446 on 2026-12-04; live count drifts with ranks)")
    assert in_band, "empty universe"
    return in_band


EXCLUDE_CATS = {"Stablecoins", "Tokenized Assets"}


def category_filtered(cats):
    return bool(cats) and bool(EXCLUDE_CATS.intersection(cats))


def field_classify(body):
    """Field-based multichain rule. Returns (class, reason).

    native:     asset_platform_id == 'solana' and 'solana' in platforms.
                Bridged versions on other chains do NOT disqualify.
    non_native: asset_platform_id is a non-Solana chain (home chain elsewhere),
                or asset_platform_id missing and platforms include a non-Solana
                chain (own-chain L1 / unclear home, e.g. quantus).
    ambiguous:  asset_platform_id missing and platforms == {'solana'} only,
                or asset_platform_id == 'solana' but no solana platform entry
                (inconsistent fields).
    """
    if not isinstance(body, dict):
        return "fetch_failed", "no body"
    apid = body.get("asset_platform_id")
    platforms = body.get("platforms") or {}
    keys = {k for k in platforms.keys() if k}
    has_sol = "solana" in keys and bool(platforms.get("solana"))
    if apid == "solana":
        if has_sol:
            return "native", "asset_platform_id=solana, solana contract present"
        return "ambiguous", "asset_platform_id=solana but no solana contract in platforms"
    if apid in (None, ""):
        if keys == {"solana"} and has_sol:
            return "ambiguous", "asset_platform_id missing, only solana platform"
        if has_sol and keys - {"solana"}:
            return "non_native", "asset_platform_id missing, platforms include non-solana chain(s)"
        return "ambiguous", "asset_platform_id missing, no usable platform info"
    return "non_native", f"asset_platform_id={apid} (home chain is not solana)"


# Slice-1 manual judgments for the 34-token sample (SLICE1-REVIEW-CLOSURE.md
# point 3): 12 category-filtered non-native, 3 multichain non-native,
# 1 ambiguous, 18 native (capybobo and quantus counted native in slice 1
# because they were not flagged; the field rule is stricter on both).
MANUAL_NON_NATIVE = {
    "straitsx-xusd", "paxos-standard", "yu", "cad-digital", "macropod",
    "ondo-diversified-growrth-powered-by-blackrock",
    "ondo-big-5-core-allocation-portfolio", "broadcom-xstock",
    "ishares-china-large-cap-etf-ondo-tokenized",
    "ishares-gold-trust-ondo-tokenized-stock",
    "arm-holdings-plc-ondo-tokenized-stock",
    "microsoft-ondo-tokenized-stock",
    "edel", "woo-network", "arsenal-fan-token",
}
MANUAL_AMBIGUOUS = {"hara-token"}


def main():
    run_started = now_iso()
    key_before = key_usage()

    universe = load_universe_ids()
    print(f"Universe: {len(universe)} tokens. Fetching coin detail for all...")

    records = []
    for row in universe:
        cid = row["id"]
        status, body, ts = call(f"/api/v3/coins/{cid}", DETAIL_QUERY,
                                label=f"coin-detail-{cid}")
        rec = {
            "id": cid,
            "symbol": row.get("symbol"),
            "name": row.get("name"),
            "rank": row.get("market_cap_rank"),
            "http_status": status,
            "fetched_at_utc": ts,
        }
        if status == 200 and isinstance(body, dict):
            cats = body.get("categories") or []
            cls, reason = field_classify(body)
            rec.update({
                "categories": cats,
                "asset_platform_id": body.get("asset_platform_id"),
                "platforms": sorted(k for k in (body.get("platforms") or {}).keys() if k),
                "solana_contract": (body.get("platforms") or {}).get("solana"),
                "category_filtered": category_filtered(cats),
                "field_class": cls,
                "field_reason": reason,
            })
        records.append(rec)
        if len(records) % 50 == 0:
            print(f"  {len(records)}/{len(universe)} fetched")

    key_after = key_usage()

    ok = [r for r in records if r["http_status"] == 200]
    failed = [r for r in records if r["http_status"] != 200]
    cat_out = [r for r in ok if r["category_filtered"]]
    field_native = [r for r in ok if r["field_class"] == "native"]
    field_non = [r for r in ok if r["field_class"] == "non_native"]
    field_amb = [r for r in ok if r["field_class"] == "ambiguous"]
    # native after BOTH filters (ambiguous excluded from native, reported apart)
    both_native = [r for r in ok if not r["category_filtered"]
                   and r["field_class"] == "native"]
    both_native_plus_amb = [r for r in ok if not r["category_filtered"]
                            and r["field_class"] in ("native", "ambiguous")]

    # Overlap analysis
    cat_out_ids = {r["id"] for r in cat_out}
    field_non_ids = {r["id"] for r in field_non}
    overlap = {
        "category_only": sorted(cat_out_ids - field_non_ids),
        "field_only": sorted(field_non_ids - cat_out_ids),
        "both": sorted(cat_out_ids & field_non_ids),
    }

    # Sample test: 34 tokens from slice 1 (only if the sample file exists)
    sample_test = []
    sample_file = BUILD_DIR / "review-closure-data.json"
    if sample_file.exists():
        sample_ids = [s["id"] for s in json.loads(
            sample_file.read_text())["filter_sample"]]
        by_id = {r["id"]: r for r in records}
        for sid in sample_ids:
            r = by_id.get(sid)
            if r is None:
                sample_test.append({"id": sid, "error": "not in universe fetch"})
                continue
            manual = ("non_native" if sid in MANUAL_NON_NATIVE
                      else "ambiguous" if sid in MANUAL_AMBIGUOUS else "native")
            field_says_native = (r["field_class"] == "native")
            manual_native = (manual == "native")
            verdict = "agree"
            if manual_native and not field_says_native:
                verdict = "field_rule_stricter (removes manual-native)"
            elif not manual_native and manual == "non_native" and field_says_native:
                verdict = "field_rule_misses (keeps manual-non-native)"
            sample_test.append({
                "id": sid,
                "manual_slice1": manual,
                "category_filtered": r.get("category_filtered"),
                "field_class": r.get("field_class"),
                "field_reason": r.get("field_reason"),
                "asset_platform_id": r.get("asset_platform_id"),
                "platforms": r.get("platforms"),
                "verdict": verdict,
            })

    out = {
        "run_started_utc": run_started,
        "run_finished_utc": now_iso(),
        "endpoint": "GET /api/v3/coins/{id}",
        "query": DETAIL_QUERY,
        "universe_source": "live /api/v3/coins/markets category=solana-ecosystem, ranks 389-2311 (446 on 2026-12-04; live count drifts)",
        "key_before": key_before,
        "key_after": key_after,
        "credits_delta": (
            (key_after.get("current_total_monthly_calls") or 0)
            - (key_before.get("current_total_monthly_calls") or 0)
            if isinstance(key_before.get("current_total_monthly_calls"), int)
            and isinstance(key_after.get("current_total_monthly_calls"), int) else None
        ),
        "counts": {
            "universe": len(records),
            "fetch_ok": len(ok),
            "fetch_failed": len(failed),
            "category_filtered_out": len(cat_out),
            "field_native": len(field_native),
            "field_non_native": len(field_non),
            "field_ambiguous": len(field_amb),
            "native_after_both_filters": len(both_native),
            "native_after_both_plus_ambiguous": len(both_native_plus_amb),
        },
        "overlap": overlap,
        "ambiguous_tokens": [
            {"id": r["id"], "name": r["name"], "rank": r["rank"],
             "asset_platform_id": r.get("asset_platform_id"),
             "platforms": r.get("platforms"), "reason": r.get("field_reason"),
             "category_filtered": r.get("category_filtered")}
            for r in field_amb
        ],
        "failed_tokens": [
            {"id": r["id"], "http_status": r["http_status"]} for r in failed
        ],
        "sample_test_34": sample_test,
        "records": records,
        "call_log": _call_log,
    }
    (BUILD_DIR / "universe-filters.json").write_text(json.dumps(out, indent=2))

    print(json.dumps({"counts": out["counts"],
                      "credits_delta": out["credits_delta"],
                      "overlap_sizes": {k: len(v) for k, v in overlap.items()},
                      "ambiguous": [r["id"] for r in field_amb],
                      "failed": [r["id"] for r in failed]}, indent=2))
    print("\nSample test disagreements:")
    for s in sample_test:
        if s.get("verdict") != "agree":
            print(f"  {s['id']}: manual={s['manual_slice1']} field={s['field_class']} "
                  f"({s['field_reason']}) -> {s['verdict']}")


if __name__ == "__main__":
    main()
