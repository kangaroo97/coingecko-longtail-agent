#!/usr/bin/env python3
"""CoinGecko Long Tail: daily cohort loop (score, write predictions,
record root hash on Solana devnet).

PUBLIC REPO COPY of the cohort scoring + recording logic used for the
2026-12-04 cohort (stage 3). Generalized to any decision date. The
model is FROZEN v1 (model-v1-freeze.json): coefficients and
standardization are read from the freeze file and verified against a
refit on the cached training panels before scoring; a mismatch aborts.

Per token the record carries: score, interval (parameter uncertainty,
10th-90th percentile of 200 weekly-block-bootstrap refits; NOT an
outcome interval), decision ACT/ABSTAIN/REFUSED + reason, model
version, and an evidence hash over the token's input snapshot.
Decisions: ACT if p >= 0.55 (labeled "kandidat untuk ditinjau, tanpa
bukti keunggulan", never a buy signal); ABSTAIN with reason "tidak ada
keunggulan terbukti"; REFUSED for hard gates (liquidity 7-day volume
proxy, age < 30d, incomplete features).

The predictions file is canonical JSON (see CANONICAL-JSON.md); the
root hash is SHA-256 of the canonical text without the trailing
newline. With --record, one Solana DEVNET transaction carries the
root hash in a memo. The wallet keypair path comes from the
SOLANA_DEVNET_KEYPAIR environment variable (solana-keygen JSON format);
the key is never printed or committed. RPC endpoint from
SOLANA_DEVNET_RPC (default https://api.devnet.solana.com). Devnet only.

Usage:
    python3 cohort_loop.py 2026-12-04            # score + write file
    python3 cohort_loop.py 2026-12-05 --record   # also send devnet memo

Data: cached market_chart/range panels in ./cache-slice2 (rebuild with
fetch_history.py; for a new cohort date, refresh the panels first so
the decision-date point exists). No CoinGecko calls are made here.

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

RNG_SEED = 20261204
N_REFIT = 200
RPC = os.environ.get("SOLANA_DEVNET_RPC", "https://api.devnet.solana.com")


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def week_of(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%G-W%V")


def load_context():
    """Panels + frozen model, verified against a refit on cached panels."""
    freeze = json.loads((BUILD_DIR / "model-v1-freeze.json").read_text())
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
    windows, _ = m2.build_windows(panels, sol_price)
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
    frozen_coef = freeze["coefficients_standardized"]
    match = all(abs(coef[k] - frozen_coef[k]) < 5e-5 for k in coef)
    assert match, "refit coefficients differ from frozen v1; abort"
    return {"freeze": freeze, "native_ids": native_ids, "id_to_file": id_to_file,
            "sol_price": sol_price, "panels": panels, "train": train,
            "mu": mu, "sd": sd, "beta": beta}


def score_cohort(ctx, cohort_date, rng):
    panels, sol_price = ctx["panels"], ctx["sol_price"]
    mu, sd, beta = ctx["mu"], ctx["sd"], ctx["beta"]
    native_ids = ctx["native_ids"]

    # bootstrap refits for per-token parameter-uncertainty intervals
    train = ctx["train"]
    def XY(ws):
        X = np.array([[w[k] for k in m2.FEATURES] for w in ws], dtype=float)
        y = np.array([w["y"] for w in ws], dtype=float)
        return X, y
    Xtr, ytr = XY(train)
    weeks = np.array([week_of(w["start"]) for w in train])
    uniq_weeks = np.unique(weeks)
    idx_by_week = {w: np.where(weeks == w)[0] for w in uniq_weeks}
    betas = []
    for _ in range(N_REFIT):
        pick = rng.choice(uniq_weeks, size=len(uniq_weeks), replace=True)
        idx = np.concatenate([idx_by_week[w] for w in pick])
        betas.append(m2.fit_logistic((Xtr[idx] - mu) / sd, ytr[idx], l2=1.0))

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
            ps = np.array([float(m2.predict(b, (x - mu) / sd)[0]) for b in betas])
            lo, hi = float(np.percentile(ps, 10)), float(np.percentile(ps, 90))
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
                "interval_80": [round(lo, 4), round(hi, 4)],
                "interval_kind": "ketidakpastian parameter (persentil 10-90 dari "
                                 "200 refit bootstrap blok mingguan pada data "
                                 "latih); bukan interval hasil",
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
    ap.add_argument("cohort_date", help="decision date, YYYY-MM-DD")
    ap.add_argument("--record", action="store_true",
                    help="also send the root-hash memo tx on Solana devnet")
    args = ap.parse_args()
    cohort_date = args.cohort_date
    rng = np.random.default_rng(RNG_SEED)

    ctx = load_context()
    print("frozen v1 coefficients verified against refit", flush=True)
    records, counts = score_cohort(ctx, cohort_date, rng)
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
