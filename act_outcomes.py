#!/usr/bin/env python3
"""CoinGecko Long Tail, fix 6 (Mr. Rush, 2026-12-04): report the REAL
outcomes of all 123 historical daily-cadence ACTs.

PUBLIC REPO COPY of stage5_act_outcomes.py. The model-recovery code is
inlined (from stage 3) so this script needs only model.py, the cached
panels, universe-filters.json, backtest-results.json, and
stage3-results.json. The pre-registered stage-3 diagnostic itself is
NOT re-run here (its procedure and results are in RESOLUTION-RULES.md
and stage3-results.json).

The 123 ACTs are one market episode (99 of 123 on 2026-11-15..17), so
the effective n is very small. Every ACT is reported with its real
7-day outcome, including losers; nothing is cherry-picked. Demo replay
must show these real outcomes per ACT.

Method: identical scoring loop to the stage-3 reconciliation (cached
panels only, NO new API calls, frozen model v1 recovered from cache
and asserted against stage-2 coefficients). For each ACT token-date the
outcome is ret7_fwd = price[t+7]/price[t]-1 vs sol_ret7_fwd, hit =
ret7_fwd > sol_ret7_fwd, rel = ret7_fwd - sol_ret7_fwd (gross; costs and
slippage not counted). Counts are asserted against stage3-results.json
(8,209 scored token-dates, 123 ACT) before any outcome is reported.

Outputs: act-history-123.json (full per-ACT records + summary),
act-history-123.csv (same records, flat).
"""
import csv
import importlib.util
import json
from datetime import datetime
from pathlib import Path

import numpy as np

BUILD_DIR = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("stage2_model", BUILD_DIR / "model.py")
m2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m2)


def recover_model():
    """Refit frozen v1 on cached panels; assert coefficients vs stage 2."""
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
    test = [w for w in windows if w["start"] >= m2.TEST_START]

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
    stage2 = json.loads((BUILD_DIR / "backtest-results.json").read_text())
    coef_stage2 = stage2["coefficients_standardized"]
    match = all(abs(coef[k] - coef_stage2[k]) < 5e-5 for k in coef)
    return {"panels": panels, "sol_price": sol_price, "test": test,
            "mu": mu, "sd": sd, "beta": beta, "coef_match": match}


def main():
    ctx = recover_model()
    assert ctx["coef_match"], "recovered coefficients differ from stage 2"
    panels, sol_price = ctx["panels"], ctx["sol_price"]
    mu, sd, beta = ctx["mu"], ctx["sd"], ctx["beta"]
    test_dates = sorted({w["start"] for w in ctx["test"]})

    acts = []
    total_scored = 0
    per_date = {}
    for t in test_dates:
        t7 = m2.d_add(t, m2.HORIZON)
        for cid, (price, vol, mcap) in panels.items():
            dates = sorted(price.keys())
            if not dates or dates[0] > t:
                continue
            age_days = (datetime.strptime(t, "%Y-%m-%d")
                        - datetime.strptime(dates[0], "%Y-%m-%d")).days
            f = m2.features_at(price, vol, mcap, sol_price, t)
            if f is None:
                continue
            if f["mean_vol7"] >= m2.VOL_PROXY_MIN and age_days >= m2.LOOKBACK:
                total_scored += 1
                x = np.array([[f[k] for k in m2.FEATURES]], dtype=float)
                p = float(m2.predict(beta, (x - mu) / sd)[0])
                if p >= m2.ACT_THRESHOLD:
                    rec = {"token_id": cid, "decision_date": t,
                           "outcome_date": t7, "score_p": round(p, 4)}
                    if t7 in price and t7 in sol_price and price[t] > 0:
                        ret7 = price[t7] / price[t] - 1
                        sol7 = sol_price[t7] / sol_price[t] - 1
                        rec.update({
                            "ret7_fwd": round(float(ret7), 6),
                            "sol_ret7_fwd": round(float(sol7), 6),
                            "rel_ret": round(float(ret7 - sol7), 6),
                            "hit_rel_positive": bool(ret7 > sol7),
                        })
                    else:
                        rec.update({"ret7_fwd": None, "sol_ret7_fwd": None,
                                    "rel_ret": None, "hit_rel_positive": None})
                    acts.append(rec)
                    per_date[t] = per_date.get(t, 0) + 1

    acts.sort(key=lambda r: (r["decision_date"], r["token_id"]))

    # ---- verification against stage 3 (full-output check, no partial reads)
    s3 = json.loads((BUILD_DIR / "stage3-results.json").read_text())
    dc = s3["reconciliation_task2"]["daily_cadence"]
    checks = {
        "total_scored_matches_stage3": total_scored == dc["total_scored_token_dates"],
        "total_act_matches_stage3": len(acts) == dc["total_act_token_dates"],
        "top_dates_match_stage3": all(
            per_date.get(r["date"], 0) == r["act"] for r in dc["top_act_dates"]),
    }
    print("verification vs stage3:", json.dumps(checks))
    print(f"scored={total_scored} (stage3 {dc['total_scored_token_dates']}) "
          f"act={len(acts)} (stage3 {dc['total_act_token_dates']})")
    assert all(checks.values()), "stage-3 reconciliation mismatch; do not report"

    resolved = [a for a in acts if a["rel_ret"] is not None]
    missing = len(acts) - len(resolved)
    rels = np.array([a["rel_ret"] for a in resolved], dtype=float)
    rets = np.array([a["ret7_fwd"] for a in resolved], dtype=float)
    sols = np.array([a["sol_ret7_fwd"] for a in resolved], dtype=float)
    hits = int(sum(1 for a in resolved if a["hit_rel_positive"]))
    episode = [a for a in resolved
               if a["decision_date"] in ("2026-11-15", "2026-11-16", "2026-11-17")]
    ep_rels = np.array([a["rel_ret"] for a in episode], dtype=float)

    summary = {
        "label": "satu episode pasar, n efektif sangat kecil",
        "population": "daily-cadence ACTs (score_p >= 0.55) over the 75 test "
                      "start dates, liquidity-proxy + age pass, frozen model v1",
        "n_act_total": len(acts),
        "n_act_resolved": len(resolved),
        "n_act_outcome_missing": missing,
        "hit_rate_rel_positive": round(hits / len(resolved), 4) if resolved else None,
        "n_hits": hits,
        "mean_rel_ret": round(float(rels.mean()), 6) if resolved else None,
        "median_rel_ret": round(float(np.median(rels)), 6) if resolved else None,
        "mean_ret7_fwd": round(float(rets.mean()), 6) if resolved else None,
        "mean_sol_ret7_fwd": round(float(sols.mean()), 6) if resolved else None,
        "share_rel_negative": round(float((rels < 0).mean()), 4) if resolved else None,
        "episode_2026_11_15_to_17": {
            "n_act": len(episode),
            "hit_rate_rel_positive": round(
                float(np.mean([a["hit_rel_positive"] for a in episode])), 4) if episode else None,
            "mean_rel_ret": round(float(ep_rels.mean()), 6) if episode else None,
            "median_rel_ret": round(float(np.median(ep_rels)), 6) if episode else None,
        },
        "per_date_act_counts": dict(sorted(per_date.items())),
        "outcome_definition": "ret7_fwd = price[t+7]/price[t]-1 at 00:00 UTC "
                              "points; hit = ret7_fwd > sol_ret7_fwd; gross, "
                              "costs and slippage not counted",
        "skill_label": "skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)",
        "note": "ACT = kandidat untuk ditinjau, tanpa bukti keunggulan. "
                "Replay demo wajib menampilkan hasil nyata setiap ACT, "
                "termasuk yang rugi; jangan memilih contoh yang bagus.",
    }
    out = {"summary": summary, "acts": acts}
    (BUILD_DIR / "act-history-123.json").write_text(json.dumps(out, indent=2))
    with open(BUILD_DIR / "act-history-123.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["token_id", "decision_date",
                                           "outcome_date", "score_p",
                                           "ret7_fwd", "sol_ret7_fwd",
                                           "rel_ret", "hit_rel_positive"])
        w.writeheader()
        w.writerows(acts)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
