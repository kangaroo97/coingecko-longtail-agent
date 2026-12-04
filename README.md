# CoinGecko Long Tail Agent

Hackathon project for the CoinGecko x Superteam Solana hackathon (AI Agents
track). An agent that scores long-tail Solana tokens with a probability
model and abstains when the evidence is insufficient. Predictions are
recorded on Solana devnet before outcomes are known, so anyone can check
them later against the pre-registered rules.

**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)** — model
skill is not proven. The Brier skill score against the base rate is +0.002
with a 95% interval crossing zero, so abstention is the honest default and
every ACT is labeled "candidate for review, no proven edge", never a buy
signal.

## Pre-registration evidence

- `RESOLUTION-RULES.md` — outcome definition (7-day token return vs SOL,
  gross), resolution price source (CoinGecko `market_chart/range`, daily
  point stamped 00:00:00 UTC), resolution schedule, ACT threshold 0.55,
  abstain reasons. Written before the first cohort was recorded.
- `model-v1-freeze.json` — frozen model v1: features, coefficients,
  standardization, and hashes. A new model means a new version; old
  cohorts are never changed.
- SHA-256 of both files, recorded in one Solana devnet memo transaction
  on 2026-12-04:
  https://explorer.solana.com/tx/5h7b7rw5qWktuU1czwD5W3gtnzXLLzVyjhrrygq4YHEVg4x8FJtQzPCoG4Yk5QZ7NdFJ7Ba3Kh1uSBJuQcb3wAHF?cluster=devnet
  - `RESOLUTION-RULES.md` sha256:
    `afaab7f82b823b2211722888b9ca2d818c7f76900dcb6497e3c186f4679e0c83`
  - `model-v1-freeze.json` sha256:
    `8f6c9d0b4eb1d3097b984a696ab8eb1cefb3273d44f92de27803bbf9e01bd4c2`

## Cohort 2026-12-04

- `predictions-2026-12-04.json` — full predictions for 190 native tokens:
  105 scored (0 ACT, 105 ABSTAIN), 85 REFUSED (69 liquidity, 16 incomplete
  features). Per token: score, interval, decision and reason, model
  version, evidence hash.
- `cohort-2026-12-04-receipt.json` — devnet transaction receipt for the
  predictions root hash.
- Root hash (SHA-256 of the canonical predictions file content):
  `6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608`
- To verify: recompute SHA-256 of `predictions-2026-12-04.json` with the
  trailing newline removed. It must equal the root hash in the receipt
  and in the devnet memo transaction linked there.

Note: the 2026-12-04 cohort is one market observation (the market fell
10.59% that day). Its resolution on 2026-12-11 proves process, not skill,
and is not calibration evidence.

Data: CoinGecko API. Solana devnet only. No private keys or secrets in
this repo.
