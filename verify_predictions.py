#!/usr/bin/env python3
"""Public verifier for CoinGecko Long Tail cohort prediction files.

Recomputes the cohort root hash (and every per-token evidence hash) from a
predictions-YYYY-MM-DD.json file alone, so an outside reader can match the
result against the Solana devnet memo without trusting the author.

Canonical JSON (exactly as written by stage3_diagnostic.py):
    json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
encoded as UTF-8. The predictions file on disk is that canonical text plus
one trailing newline. The root hash is SHA-256 of the canonical text
WITHOUT the trailing newline.

Per-token evidence hash: SHA-256 of the canonical JSON of
    {"token_id", "decision_date", "panel_file_sha256", "features",
     "mean_vol7_usd"}
where "features" / "mean_vol7_usd" are null when absent from the record.

Usage:
    python3 verify_predictions.py predictions-2026-12-04.json
    python3 verify_predictions.py predictions-2026-12-04.json <expected_root_sha256>

Standard library only. Exit code 0 = all checks pass, 1 = mismatch.
"""
import hashlib
import json
import sys
from pathlib import Path


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: verify_predictions.py <predictions.json> [expected_root_sha256]")
        return 2
    path = Path(sys.argv[1])
    expected_root = sys.argv[2] if len(sys.argv) > 2 else None

    doc = json.loads(path.read_text(encoding="utf-8"))
    root = sha256_hex(canonical_json(doc))
    print(f"file: {path.name}")
    print(f"cohort_date: {doc.get('cohort_date')}  model_version: {doc.get('model_version')}")
    print(f"recomputed root sha256: {root}")

    ok = True
    if expected_root:
        match = root == expected_root
        print(f"expected root sha256:   {expected_root}")
        print(f"root match: {'PASS' if match else 'FAIL'}")
        ok = ok and match

    n_ev = 0
    n_ev_fail = 0
    for rec in doc.get("predictions", []):
        ev = {
            "token_id": rec.get("token_id"),
            "decision_date": rec.get("decision_date"),
            "panel_file_sha256": rec.get("panel_file_sha256"),
            "features": rec.get("features"),
            "mean_vol7_usd": rec.get("mean_vol7_usd"),
        }
        n_ev += 1
        if sha256_hex(canonical_json(ev)) != rec.get("evidence_hash"):
            n_ev_fail += 1
            print(f"evidence hash FAIL: {rec.get('token_id')}")
    print(f"evidence hashes checked: {n_ev}, failed: {n_ev_fail}")
    ok = ok and n_ev_fail == 0

    print("RESULT: PASS" if ok else "RESULT: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
