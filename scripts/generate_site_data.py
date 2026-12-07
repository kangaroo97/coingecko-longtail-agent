#!/usr/bin/env python3
"""Generate ProofOfNo site data from public receipts (Fix 4 replacement).

This REPLACES build/generate_site_data.py for site-data generation.
The old script must not be run again: it writes a `counts` object INTO
the public receipt files, which changes published evidence. This script
never writes to any evidence file (receipts, frozen files, manifest,
counts file, or the published cohort file).

Gate: runs repo/scripts/check-evidence-manifest.py first and aborts
without writing anything if the evidence check fails. Runs the same
check again after writing, to prove no evidence file changed.

Reads (never modifies):
  - repo/cohort-YYYY-MM-DD-receipt.json (public receipts; counts field)
  - repo/cohort-2026-12-04-counts.json (Dec 4 counts; its receipt has none)
  - repo/docs/data/cohorts.json (existing site manifest, used as a
    template: its act-history, calibration, market-context and other
    sections are preserved untouched; only the cohorts list, the pending
    list, and the generator stamp are replaced)
  - build/predictions-YYYY-MM-DD.json (LOCAL files, score-band histogram
    ONLY: aggregate counts of scored tokens per score_p band. No
    per-token values, no scores, no feature values leave this script.)

Writes (site data only):
  - repo/docs/data/cohorts.json (per-cohort aggregates the site reads)
  - repo/docs/data/score-histogram.json (per-cohort score-band histogram)
  - repo/docs/data/manifest.json (fallback copy of the chart and tracker
    numbers, used by app.js only when a fetch from the public repo
    fails; same numbers as the primary sources, by construction)

Counts shape written to cohorts.json keeps the keys the site reads
(app.js): universe_band, native, scored, act, abstain, refused_total,
refused_liquidity, refused_no_features, refused_age,
refused_data_unavailable. The frozen universe band (446) and the native
count come from the published Dec 4 counts file; later receipts carry
total_tokens (= native). Resolution point is cohort date + 7 days at
00:00 UTC and earliest fetch is + 8 days, per the frozen rules.

Deterministic: same inputs produce byte-identical outputs (fixed
generator stamp, sorted dates, fixed bands). Run after each new cohort
receipt is published, in the SAME commit as the receipt push.

Usage:
    python3 repo/scripts/generate_site_data.py [--repo DIR] [--build DIR]
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import date, timedelta

SCORE_BANDS = [
    (0.00, 0.10), (0.10, 0.20), (0.20, 0.30), (0.30, 0.40),
    (0.40, 0.50), (0.50, 0.55), (0.55, 0.60), (0.60, 0.70),
    (0.70, 1.01),
]
PENDING_WINDOW = ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11",
                  "2026-12-12", "2026-12-13", "2026-12-14", "2026-12-15"]


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def dump_json(path, obj):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(obj, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def run_evidence_check(repo):
    script = os.path.join(repo, "scripts", "check-evidence-manifest.py")
    result = subprocess.run(
        [sys.executable, script, "--repo", repo],
        capture_output=True, text=True)
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=None,
                        help="repo root (default: parent of scripts/)")
    parser.add_argument("--build", default=None,
                        help="local build dir (default: sibling build/)")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo = args.repo or os.path.dirname(script_dir)
    build = args.build or os.path.join(os.path.dirname(repo), "build")
    docs_data = os.path.join(repo, "docs", "data")

    # Gate 1: evidence must be intact BEFORE anything is written.
    print("Running evidence-manifest check before generating site data...")
    if run_evidence_check(repo) != 0:
        print("GENERATOR ABORTED: evidence check failed; nothing written.")
        return 1

    # --- Dec 4 counts (its receipt has no counts field) ------------------
    counts_path = os.path.join(repo, "cohort-2026-12-04-counts.json")
    if not os.path.isfile(counts_path):
        print("GENERATOR ABORTED: missing repo/cohort-2026-12-04-counts.json "
              "(Dec 4 receipt has no counts field).")
        return 1
    dec4_counts = load_json(counts_path)["counts"]
    universe_band = dec4_counts["universe_band"]  # frozen universe band

    # --- Discover public receipts ----------------------------------------
    receipt_dates = sorted(
        fname[len("cohort-"):-len("-receipt.json")]
        for fname in os.listdir(repo)
        if fname.startswith("cohort-") and fname.endswith("-receipt.json"))
    if not receipt_dates:
        print("GENERATOR ABORTED: no cohort-*-receipt.json found in repo.")
        return 1

    cohorts = []
    for cohort_date in receipt_dates:
        receipt = load_json(
            os.path.join(repo, f"cohort-{cohort_date}-receipt.json"))
        if cohort_date == "2026-12-04":
            raw = dec4_counts
        else:
            raw = receipt.get("counts")
            if raw is None:
                print(f"GENERATOR ABORTED: receipt {cohort_date} has no "
                      "counts field and no counts file exists for it.")
                return 1
        counts = {
            "universe_band": universe_band,
            "native": raw["total_tokens"],
            "scored": raw["scored"],
            "act": raw["act"],
            "abstain": raw["abstain"],
            "refused_total": raw["refused_total"],
            "refused_liquidity": raw["refused_liquidity"],
            "refused_no_features": raw["refused_no_features"],
            "refused_age": raw["refused_age"],
            "refused_data_unavailable": raw.get("refused_data_unavailable", 0),
        }
        assert counts["scored"] + counts["refused_total"] == counts["native"], cohort_date
        assert counts["act"] + counts["abstain"] == counts["scored"], cohort_date
        day = date.fromisoformat(cohort_date)
        entry = {
            "cohort_date": cohort_date,
            "file_ever_published": cohort_date == "2026-12-04",
            "model_version": receipt.get("model_version", "v1"),
            "counts": counts,
            "status": "waiting",
            "resolution_point_utc": (day + timedelta(days=7)).isoformat() + "T00:00:00Z",
            "resolution_earliest_fetch_utc": (day + timedelta(days=8)).isoformat() + "T00:00:00Z",
            "root_hash_sha256": receipt["root_hash_sha256"],
            "cluster": receipt.get("cluster", "devnet"),
            "block_time_utc": receipt.get("block_time_utc"),
            "slot": receipt.get("slot"),
            "tx_signature": receipt.get("tx_signature"),
            "explorer_url": receipt.get("explorer_url"),
            "recorded_at_utc": receipt.get("recorded_at_utc"),
        }
        if "canonical_tx" in receipt:
            entry["canonical_tx"] = receipt["canonical_tx"]
        if "duplicate_memo_tx" in receipt:
            # The receipt's duplicate_memo_tx describes the first send
            # attempt (which turned out to be the canonical, earliest
            # transaction). The DUPLICATE shown to readers is the retry
            # recorded as the receipt's top-level tx: same root hash,
            # 5 seconds later.
            entry["duplicate_tx"] = {
                "signature": receipt["tx_signature"],
                "explorer_url": receipt["explorer_url"],
                "slot": receipt["slot"],
                "block_time_utc": receipt["block_time_utc"],
                "label": "duplicate (same root hash)",
                "what_happened": receipt["duplicate_memo_tx"].get("what_happened", ""),
            }
            entry["canonical_rule"] = receipt.get(
                "canonical_rule",
                "canonical transaction = the earliest finalized transaction carrying this root hash",
            )
        cohorts.append(entry)

    # --- Score-band histogram (LOCAL predictions files, aggregates only) --
    histogram_cohorts = []
    for cohort_date in receipt_dates:
        pred_path = os.path.join(build, f"predictions-{cohort_date}.json")
        if not os.path.isfile(pred_path):
            print(f"histogram: no local predictions file for {cohort_date}; "
                  "cohort skipped (histogram covers published receipts "
                  "with a local file only).")
            continue
        pred = load_json(pred_path)
        scored = [row for row in pred["predictions"]
                  if row["decision"] in ("ACT", "ABSTAIN")]
        bands = []
        for low, high in SCORE_BANDS:
            n = sum(1 for row in scored if low <= row["score_p"] < high)
            bands.append({"band_low": low, "band_high": high, "n": n})
        total = sum(band["n"] for band in bands)
        assert total == len(scored), cohort_date
        receipt_counts = next(
            c["counts"] for c in cohorts if c["cohort_date"] == cohort_date)
        assert len(scored) == receipt_counts["scored"], cohort_date
        histogram_cohorts.append({
            "cohort_date": cohort_date,
            "n_scored": len(scored),
            "bands": bands,
        })

    # --- cohorts.json: preserve the existing template's other sections ----
    template_path = os.path.join(docs_data, "cohorts.json")
    if not os.path.isfile(template_path):
        print("GENERATOR ABORTED: existing repo/docs/data/cohorts.json not "
              "found. This generator preserves its act-history, calibration "
              "and market-context sections and refuses to fabricate them.")
        return 1
    manifest = load_json(template_path)
    manifest["generated_by"] = (
        "repo/scripts/generate_site_data.py "
        "(reads public receipts + Dec 4 counts file; "
        "score bands from local predictions files only)")
    manifest["generated_from"] = [
        "repo/cohort-YYYY-MM-DD-receipt.json (public receipts)",
        "repo/cohort-2026-12-04-counts.json (Dec 4 counts; its receipt has no counts field)",
        "local build/predictions-YYYY-MM-DD.json, score_p BANDS ONLY for score-histogram.json",
        "RESOLUTION-RULES.md (frozen: resolution point t+7, earliest fetch t+8)",
    ]
    manifest["cohorts"] = cohorts
    manifest["cohort_dates_pending"] = [
        d for d in PENDING_WINDOW if d not in receipt_dates]

    histogram = {
        "generated_by": "repo/scripts/generate_site_data.py",
        "generated_from": (
            "local build/predictions-YYYY-MM-DD.json, score_p of scored "
            "tokens only, aggregated into fixed bands. BANDS ONLY: no "
            "per-token values, no scores, no feature values."),
        "bands_note": "Bands are half-open [low, high); the last band "
                      "covers 0.70 to 1.00 inclusive.",
        "cohorts": histogram_cohorts,
    }

    # --- manifest.json: fallback copy (same numbers, by construction) -----
    # app.js uses this only when a fetch from the public repo fails.
    primary_sources = {
        "2026-12-04": "cohort-2026-12-04-counts.json at the repo root "
                      "(counts derived from the 2026-12-04 cohort file, "
                      "published 2026-12-07); the 4 Dec receipt has no "
                      "counts field",
        "funnel_counts": "data/cohorts.json (generated from the public "
                         "cohort receipts)",
    }
    for cohort_date in receipt_dates:
        if cohort_date == "2026-12-04":
            continue
        primary_sources[cohort_date] = (
            f"cohort-{cohort_date}-receipt.json, field counts")
    # Keep date keys first, funnel_counts last (matches the existing file).
    ordered_sources = {k: primary_sources[k]
                       for k in sorted(primary_sources)
                       if k != "funnel_counts"}
    ordered_sources["funnel_counts"] = primary_sources["funnel_counts"]
    fallback = {
        "label": "fallback copy",
        "purpose": "Fallback copy of the chart and tracker numbers. "
                   "Used by app.js only when a fetch from "
                   "raw.githubusercontent.com fails. Every number here is "
                   "identical to its primary source by construction.",
        "primary_sources": ordered_sources,
        "act_counts": {c["cohort_date"]: c["counts"]["act"]
                       for c in cohorts},
        "cohorts": [
            {
                "cohort_date": c["cohort_date"],
                "counts": c["counts"],
                "status": c["status"],
                "resolution_point_utc": c["resolution_point_utc"],
                "resolution_earliest_fetch_utc": c["resolution_earliest_fetch_utc"],
            }
            for c in cohorts
        ],
        "cohort_dates_pending": [
            d for d in PENDING_WINDOW if d not in receipt_dates],
    }

    os.makedirs(docs_data, exist_ok=True)
    dump_json(template_path, manifest)
    dump_json(os.path.join(docs_data, "score-histogram.json"), histogram)
    dump_json(os.path.join(docs_data, "manifest.json"), fallback)

    # Gate 2: prove no evidence file changed as a result of this run.
    print("Running evidence-manifest check after generating site data...")
    if run_evidence_check(repo) != 0:
        print("GENERATOR WARNING: evidence check failed AFTER writing. "
              "Site data was written; investigate before pushing.")
        return 1

    print(f"cohorts.json: {len(cohorts)} cohorts, ACT counts: "
          f"{ {c['cohort_date']: c['counts']['act'] for c in cohorts} }")
    print(f"score-histogram.json: {len(histogram_cohorts)} cohorts, "
          f"bands sum to scored counts: "
          f"{ {c['cohort_date']: c['n_scored'] for c in histogram_cohorts} }")
    print(f"manifest.json: fallback copy regenerated for "
          f"{len(cohorts)} cohorts, pending: "
          f"{manifest['cohort_dates_pending']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
