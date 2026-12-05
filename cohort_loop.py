#!/usr/bin/env python3
"""CoinGecko Long Tail: daily cohort loop (score, write predictions,
record root hash on Solana devnet).

PUBLIC REPO COPY of the cohort scoring + recording logic used for the
2026-12-04 cohort (stage 3). Generalized to any decision date. The
model is FROZEN v1 (model-v1-freeze.json).

Verification (changed 2026-12-05, operator decisions): the scoring
path loads the frozen coefficients and standardization from
model-v1-freeze.json and VERIFIES the recorded coefficients_sha256
(SHA-256 of the canonical JSON of coefficients_standardized) before
scoring; a mismatch aborts. The scoring path performs NO refit: the
frozen coefficients are applied to the scoring panels as stored.
Refit exists only in the separate --audit-refit mode, which refits
on the cached panels, reports the difference against the frozen
coefficients, writes NO predictions, and never overwrites the frozen
file. (The previous version verified the frozen coefficients by
refitting on the same cache used for scoring; on a fresh one-day-
shifted cache that refit legitimately differs -- the v1 coefficients
are window-sensitive -- so the check was replaced by hash
verification. See CODEPATH-COMPARISON-2026-12-05.md and
receipts/CODEPATH-FIX-TEST-2026-12-05.json.)

Per token the record carries: score, interval, decision
ACT/ABSTAIN/REFUSED + reason, model version, and an evidence hash
over the token's input snapshot. Decisions: ACT if p >= 0.55
(labeled "kandidat untuk ditinjau, tanpa bukti keunggulan", never a
buy signal); ABSTAIN with reason "tidak ada keunggulan terbukti";
REFUSED for hard gates (liquidity 7-day volume proxy, age < 30d,
incomplete features). Intervals: the no-refit scoring path does not
compute bootstrap parameter-uncertainty intervals (refits live only
in audit mode), so interval_80 is null with an explanatory
interval_kind. The local recording path used for the 2026-12-04/05
cohorts computed intervals from 200 weekly-block-bootstrap refits
on the original training cache; scores and decisions do not depend
on intervals.

The predictions file is canonical JSON (see CANONICAL-JSON.md); the
root hash is SHA-256 of the canonical text without the trailing
newline. With --record, one Solana DEVNET transaction carries the
root hash in a memo. The wallet keypair path comes from the
SOLANA_DEVNET_KEYPAIR environment variable (solana-keygen JSON
format); the key is never printed or committed. RPC endpoint from
SOLANA_DEVNET_RPC (default https://api.devnet.solana.com). Devnet
only.

Usage:
    python3 cohort_loop.py 2026-12-04            # score + write file
    python3 cohort_loop.py 2026-12-05 --record   # also send devnet memo
    python3 cohort_loop.py --audit-refit          # refit audit only,
                                                  # writes no predictions

Data: cached market_chart/range panels in ./cache-slice2 (rebuild
with fetch_history.py; for a new cohort date, refresh the panels
first so the decision-date point exists, e.g. CG_CACHE_DIR pointing
at the fresh panel cache). No CoinGecko calls are made here.

skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)
"""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

BUILD_DIR = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("stage2_model", BUILD_DIR / "model.py")
m2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m2)

RPC = os.environ.get("SOLANA_DEVNET_RPC", "https://api.devnet.solana.com")

INTERVAL_KIND_NO_REFIT = (
    "interval tidak dihitung pada jalur penilaian tanpa refit "
    "(keputusan operator 2026-12-05: refit hanya pada mode audit "
    "terpisah --audit-refit, yang tidak menulis prediksi); skor dan "
    "keputusan tidak bergantung pada interval"
)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_frozen_model():
    """Frozen v1 coefficients from model-v1-freeze.json, hash-verified.

    No refit is performed. Aborts if the recomputed coefficients hash
    differs from the recorded coefficients_sha256.
    """
    freeze = json.loads((BUILD_DIR / "model-v1-freeze.json").read_text())
    coef = freeze["coefficients_standardized"]
    recomputed = sha256_bytes(canonical_json(coef).encode())
    assert recomputed == freeze["coefficients_sha256"], (
        "coefficients_sha256 mismatch: recomputed "
        f"{recomputed} != recorded {freeze['coefficients_sha256']}; abort")
    assert freeze["features"] == m2.FEATURES, "feature order differs from model.py"
    assert freeze["act_threshold"] == m2.ACT_THRESHOLD == 0.55
    beta = np.array([coef["intercept"]] + [coef[k] for k in m2.FEATURES], dtype=float)
    mu = np.array([freeze["standardization_mu"][k] for k in m2.FEATURES], dtype=float)
    sd = np.array([freeze["standardization_sd"][k] for k in m2.FEATURES], dtype=float)
    # model.py hash is reported, not gated: the freeze file records the
    # hash of the original stage-2 script; this repo copy of model.py
    # differs only in the API client and cache path (see its docstring).
    model_py_sha = sha256_file(BUILD_DIR / "model.py")
    return {"freeze": freeze, "coef": coef, "beta": beta, "mu": mu, "sd": sd,
            "coefficients_sha256_verified": recomputed,
            "model_py_sha256": model_py_sha,
            "model_py_sha256_recorded_in_freeze": freeze["model_file_sha256"]}


def load_panels():
    """Scoring panels from CG_CACHE_DIR (via model.py CACHE_DIR)."""
    filters = json.loads((BUILD_DIR / "universe-filters.json").read_text())
    native_ids = [r["id"] for r in filters["records"]
                  if r.get("http_status") == 200
                  and not r.get("category_filtered")
                  and r.get("field_class") == "native"]
    id_to_file = {}
    for f in sorted(m2.CACHE_DIR.glob("*_range-*.json")):
        rec = json.loads(f.read_text())
        parts = rec.get("endpoint", "").split("/")
        if len(parts) >= 5 and parts[3] == "coins":
            id_to_file[parts[4]] = f
    sol_price, _, _ = m2.load_panel(id_to_file["solana"])
    panels = {cid: m2.load_panel(id_to_file[cid]) for cid in native_ids}
    return {"native_ids": native_ids, "id_to_file": id_to_file,
            "sol_price": sol_price, "panels": panels}


def load_context():
    """Frozen model (hash-verified, no refit) + scoring panels."""
    ctx = load_frozen_model()
    ctx.update(load_panels())
    return ctx


def score_cohort(ctx, cohort_date):
    panels, sol_price = ctx["panels"], ctx["sol_price"]
    mu, sd, beta = ctx["mu"], ctx["sd"], ctx["beta"]
    native_ids = ctx["native_ids"]

    records = []
    counts = {"native": len(native_ids), "scored": 0, "act": 0, "abstain": 0,
              "refused_liquidity": 0, "refused_age": 0, "refused_no_features": 0}
    for cid in sorted(native_ids):
        price, vol, mcap = panels[cid]
        dates = sorted(price.keys())
        panel_file = ctx["id_to_file"][cid]
        panel_sha = sha256_file(panel_file)
        rec = {"token_id": cid, "decision_date": cohort_date,
               "model_version": "v1", "panel_file": panel_file.name,
               "panel_file_sha256": panel_sha}
        age_days = (datetime.strptime(cohort_date, "%Y-%m-%d")
                    - datetime.strptime(dates[0], "%Y-%m-%d")).days if dates else None
        f = m2.features_at(price, vol, mcap, sol_price, cohort_date)
        if f is None:
            rec.update({"decision": "REFUSED", "reason": "fitur tidak lengkap pada tanggal keputusan",
                        "score_p": None, "interval_80": None})
            counts["refused_no_features"] += 1
        elif age_days is None or age_days < m2.LOOKBACK:
            rec.update({"decision": "REFUSED", "reason": "umur riwayat < 30 hari",
                        "score_p": None, "interval_80": None})
            counts["refused_age"] += 1
        elif f["mean_vol7"] < m2.VOL_PROXY_MIN:
            rec.update({"decision": "REFUSED",
                        "reason": "likuiditas (proksi volume 7 hari): rata-rata volume 7 hari < $50.000",
                        "score_p": None, "interval_80": None,
                        "mean_vol7_usd": round(f["mean_vol7"], 2)})
            counts["refused_liquidity"] += 1
        else:
            x = np.array([[f[k] for k in m2.FEATURES]], dtype=float)
            p = float(m2.predict(beta, (x - mu) / sd)[0])
            counts["scored"] += 1
            if p >= m2.ACT_THRESHOLD:
                decision, reason = "ACT", "kandidat untuk ditinjau, tanpa bukti keunggulan"
                counts["act"] += 1
            else:
                decision, reason = "ABSTAIN", "tidak ada keunggulan terbukti (p < 0,55)"
                counts["abstain"] += 1
            rec.update({
                "decision": decision, "reason": reason,
                "score_p": round(p, 4),
                "interval_80": None,
                "interval_kind": INTERVAL_KIND_NO_REFIT,
                "features": {k: round(float(f[k]), 6) for k in m2.FEATURES},
                "mean_vol7_usd": round(f["mean_vol7"], 2),
            })
        # evidence hash: canonical hash of the token's input snapshot
        ev = {"token_id": cid, "decision_date": cohort_date,
              "panel_file_sha256": panel_sha,
              "features": rec.get("features"),
              "mean_vol7_usd": rec.get("mean_vol7_usd")}
        rec["evidence_hash"] = sha256_bytes(canonical_json(ev).encode())
        records.append(rec)
    return records, counts


# ---------------------------------------------------------------- audit
def audit_refit():
    """Refit audit mode: refit on CG_CACHE_DIR panels and compare with
    the frozen coefficients. Writes NO predictions and never touches
    model-v1-freeze.json. Returns 0 if the refit matches the frozen
    coefficients within the historical 5e-5 tolerance, 1 otherwise.
    """
    frozen = load_frozen_model()
    pan = load_panels()
    windows, _ = m2.build_windows(pan["panels"], pan["sol_price"])
    train = [w for w in windows if w["start"] <= m2.TRAIN_END]

    def XY(ws):
        X = np.array([[w[k] for k in m2.FEATURES] for w in ws], dtype=float)
        y = np.array([w["y"] for w in ws], dtype=float)
        return X, y

    Xtr, ytr = XY(train)
    mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
    sd[sd == 0] = 1.0
    beta = m2.fit_logistic((Xtr - mu) / sd, ytr, l2=1.0)
    coef = {"intercept": round(float(beta[0]), 4)}
    coef.update({k: round(float(b), 4) for k, b in zip(m2.FEATURES, beta[1:])})
    frozen_coef = frozen["coef"]
    diffs = {k: round(coef[k] - frozen_coef[k], 4) for k in coef}
    match = all(abs(coef[k] - frozen_coef[k]) < 5e-5 for k in coef)
    report = {
        "mode": "audit-refit (no predictions written)",
        "cache_dir": str(m2.CACHE_DIR),
        "n_train_windows": len(train),
        "refit_coefficients": coef,
        "frozen_coefficients": frozen_coef,
        "diff_refit_minus_frozen": diffs,
        "mu_max_abs_diff_vs_freeze": max(
            abs(float(mu[i]) - frozen["freeze"]["standardization_mu"][k])
            for i, k in enumerate(m2.FEATURES)),
        "sd_max_abs_diff_vs_freeze": max(
            abs(float(sd[i]) - frozen["freeze"]["standardization_sd"][k])
            for i, k in enumerate(m2.FEATURES)),
        "match_within_5e-5": match,
        "note": "v1 coefficients are window-sensitive: a refit on a "
                "one-day-shifted window legitimately differs (see "
                "METHODOLOGY-NOTES.md). A mismatch here does not "
                "change the frozen model used for scoring.",
    }
    print(json.dumps(report, indent=2), flush=True)
    return 0 if match else 1


# ---------------------------------------------------------------- devnet
def rpc(method, params):
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                          "params": params}).encode()
    req = urllib.request.Request(RPC, data=payload,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        out = json.loads(resp.read().decode())
    if "error" in out:
        raise RuntimeError(f"RPC {method} error: {out['error']}")
    return out["result"]


def record_on_devnet(cohort_date, root_hash, predictions_file):
    from solders.hash import Hash
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.message import Message
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction

    key_path = os.environ.get("SOLANA_DEVNET_KEYPAIR", "")
    if not key_path:
        raise RuntimeError("SOLANA_DEVNET_KEYPAIR is not set (path to a "
                           "solana-keygen JSON keypair file, devnet only)")
    memo_program = Pubkey.from_string("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr")
    key_bytes = bytes(json.loads(Path(key_path).read_text()))
    kp = Keypair.from_bytes(key_bytes)
    pub = str(kp.pubkey())
    print(f"wallet: {pub}", flush=True)

    bal = rpc("getBalance", [pub])["value"]
    print(f"balance lamports: {bal} ({bal/1e9} SOL)", flush=True)
    assert bal > 10_000, "insufficient devnet balance for tx fee"

    memo_text = f"coingecko-longtail cohort {cohort_date} model v1 root sha256:{root_hash}"
    ix = Instruction(
        program_id=memo_program,
        accounts=[AccountMeta(pubkey=kp.pubkey(), is_signer=True, is_writable=False)],
        data=memo_text.encode(),
    )

    sig = None
    last_err = None
    for attempt in (1, 2):
        try:
            bh = rpc("getLatestBlockhash", [{"commitment": "finalized"}])["value"]["blockhash"]
            msg = Message.new_with_blockhash([ix], kp.pubkey(), Hash.from_string(bh))
            tx = Transaction([kp], msg, Hash.from_string(bh))
            raw = base64.b64encode(bytes(tx)).decode()
            sig = rpc("sendTransaction", [raw, {"encoding": "base64",
                                                "preflightCommitment": "confirmed"}])
            print(f"attempt {attempt}: sent, signature {sig}", flush=True)
            break
        except Exception as exc:  # noqa: BLE001
            last_err = f"{type(exc).__name__}: {exc}"
            print(f"attempt {attempt} failed: {last_err}", flush=True)
            time.sleep(3)

    receipt = {
        "cohort_date": cohort_date,
        "model_version": "v1",
        "predictions_file": predictions_file,
        "root_hash_sha256": root_hash,
        "memo_text": memo_text,
        "wallet_pubkey": pub,
        "cluster": "devnet",
        "recorded_at_utc": now_iso(),
    }
    if sig is None:
        receipt.update({"status": "FAILED_TO_SEND", "error": last_err})
        return receipt

    status = None
    for _ in range(30):
        res = rpc("getSignatureStatuses", [[sig],
                                          {"searchTransactionHistory": True}])
        val = res["value"][0]
        if val is not None:
            status = val
            if val.get("confirmationStatus") in ("confirmed", "finalized"):
                break
            if val.get("err") is not None:
                break
        time.sleep(2)
    print(f"signature status: {status}", flush=True)

    tx_info = None
    if status and status.get("confirmationStatus") in ("confirmed", "finalized"):
        tx_info = rpc("getTransaction", [sig, {"encoding": "json",
                                               "maxSupportedTransactionVersion": 0}])
    receipt.update({
        "status": "CONFIRMED" if tx_info else "SENT_UNCONFIRMED",
        "tx_signature": sig,
        "explorer_url": f"https://explorer.solana.com/tx/{sig}?cluster=devnet",
        "confirmation_status": status.get("confirmationStatus") if status else None,
        "slot": status.get("slot") if status else None,
        "tx_err": status.get("err") if status else None,
        "block_time_utc": (datetime.fromtimestamp(tx_info["blockTime"], tz=timezone.utc).isoformat()
                           if tx_info and tx_info.get("blockTime") else None),
        "memo_verified_in_tx": bool(tx_info) and memo_text in json.dumps(tx_info),
    })
    return receipt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cohort_date", nargs="?", help="decision date, YYYY-MM-DD")
    ap.add_argument("--record", action="store_true",
                    help="also send the root-hash memo tx on Solana devnet")
    ap.add_argument("--audit-refit", action="store_true",
                    help="refit audit only: compare a refit on CG_CACHE_DIR "
                         "panels against the frozen coefficients; writes "
                         "no predictions")
    args = ap.parse_args()

    if args.audit_refit:
        return audit_refit()
    if not args.cohort_date:
        ap.error("cohort_date is required unless --audit-refit is given")
    cohort_date = args.cohort_date

    ctx = load_context()
    print("frozen v1 coefficients loaded from model-v1-freeze.json; "
          f"coefficients_sha256 verified ({ctx['coefficients_sha256_verified']}); "
          "no refit", flush=True)
    print(f"model.py sha256={ctx['model_py_sha256']} "
          f"(freeze file records {ctx['model_py_sha256_recorded_in_freeze']} "
          "for the original stage-2 script; repo copy differs only in "
          "API client and cache path, see model.py docstring)", flush=True)
    records, counts = score_cohort(ctx, cohort_date)
    print("cohort counts:", counts, flush=True)

    predictions_doc = {
        "cohort_date": cohort_date,
        "generated_at_utc": now_iso(),
        "model_version": "v1",
        "outcome_definition": "return token 7 hari > return SOL 7 hari (bruto; "
                              "biaya dan slippage belum dihitung)",
        "act_threshold": m2.ACT_THRESHOLD,
        "skill_label": "skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)",
        "funnel": {"universe_band": 446, "native_after_filters": 190, **counts},
        "predictions": records,
    }
    pred_text = canonical_json(predictions_doc)
    pred_file = f"predictions-{cohort_date}.json"
    (BUILD_DIR / pred_file).write_text(pred_text + "\n")
    root_hash = sha256_bytes(pred_text.encode())
    print(f"wrote {pred_file} root_hash={root_hash}", flush=True)

    if args.record:
        receipt = record_on_devnet(cohort_date, root_hash, pred_file)
        receipt_file = f"cohort-{cohort_date}-receipt.json"
        (BUILD_DIR / receipt_file).write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt, indent=2), flush=True)
        return 0 if receipt.get("status") == "CONFIRMED" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
