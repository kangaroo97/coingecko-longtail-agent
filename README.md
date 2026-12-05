# CoinGecko Long Tail Agent

Hackathon project for the CoinGecko x Superteam Solana hackathon (AI Agents
track). An agent that scores long-tail Solana tokens with a probability
model and abstains when the evidence is insufficient. Predictions are
recorded on Solana devnet before outcomes are known, so anyone can check
them later against the pre-registered rules.

The token universe is frozen as of 4 December 2026; the agent does not
monitor new tokens.

**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)** — model
skill is not proven. The Brier skill score against the base rate is +0.002
with a 95% interval crossing zero, so abstention is the honest default and
every ACT is labeled "candidate for review, no proven edge", never a buy
signal.

## Pre-registration evidence

- `RESOLUTION-RULES.md` — outcome definition (7-day token return vs SOL,
  gross), resolution price source (CoinGecko `market_chart/range`, daily
  point stamped 00:00:00 UTC), resolution schedule, ACT threshold 0.55,
  abstain reasons. The file carries a changelog section listing every
  change since the original text.
- `model-v1-freeze.json` — frozen model v1: features, coefficients,
  standardization, and hashes. A new model means a new version; old
  cohorts are never changed.
- Pre-registration status: the 2026-12-05 to 2026-12-07 cohorts are
  fully pre-registered (the rules hash was recorded on-chain before
  those predictions). The 2026-12-04 cohort was recorded 13 minutes
  before the first rules hash, under rules identical in content except
  (i) a wording correction (the "daily close" phrasing replaced by the
  verified 00:00 UTC convention) and (ii) clauses added in later
  versions (entry-point vs recording-time gap; the 00:00 UTC price is
  a measurement point, not tradeable after the decision; all results
  are gross). The original pre-hash rules text has no independent
  timestamp. The 0.55 threshold was written in the stage-2 report
  before the first cohort, and the first cohort's result was 0 ACT.
  Full change list: the changelog in `RESOLUTION-RULES.md`.
- SHA-256 of both files, recorded in Solana devnet memo transactions
  on 2026-12-04. Current rules version (changelog appended):
  https://explorer.solana.com/tx/2AGU3PoF6t8VtFFau22BAXoYFMo1w3sYYa9sU3urXsHtihCBBAfw932BDWfgEWmyjam35FXjDitznoHFsbTRv1Lx?cluster=devnet
  - `RESOLUTION-RULES.md` sha256 (current):
    `6b7f40f8e5d1ca94c3db6dcc0a3aa60a5b7130f34b57d78249211584f349462d`
  - `model-v1-freeze.json` sha256 (unchanged):
    `8f6c9d0b4eb1d3097b984a696ab8eb1cefb3273d44f92de27803bbf9e01bd4c2`
  - Earlier rules hashes: `afaab7f8...` (first, 05:07:36Z) and
    `6d79b52a...` (honest wording + gap section, 05:51:33Z); see the
    changelog in `RESOLUTION-RULES.md`.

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

## Verify the cohort file yourself (no trust needed)

`verify_predictions.py` (standard library only) recomputes the cohort
root hash and every per-token evidence hash from the predictions file
alone:

```
python3 verify_predictions.py predictions-2026-12-04.json \
  6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608
```

Expected: root match PASS, 190 evidence hashes checked, 0 failed,
exit code 0. The canonical JSON rules (key order, separators, number
rounding, trailing-newline rule, evidence-hash definition) are written
out in `CANONICAL-JSON.md`. Compare the root hash against
`cohort-2026-12-04-receipt.json` and the devnet memo transaction
linked there.

## Try it without an API key (derived-data sample)

`sample/sample_keyless.py` runs the full pipeline end to end (features ->
logistic fit -> Brier-skill evaluation) on `sample/sample_features.csv`:
computed per-window features and outcomes for 10 tokens. No API key, no
network. It does not read `model-v1-fullprecision.json` or
`model-v1-freeze.json`; it fits its own logistic regression on
`sample/sample_features.csv`:

```
python3 sample/sample_keyless.py
```

Only derived data are published. CoinGecko's API Terms (Scope of Use 1.6)
and licensing guidance do not permit redistribution or dataset
distribution of API data on the standard license (cached/reformatted
responses are not automatically exempt), so the raw response cache is
not committed; rebuild it with your own key via `fetch_history.py`.
Raw CoinGecko inputs are not retained either: the local raw cache is
deleted when API access ends (2026-12-31) per the API terms, so the
per-token evidence hashes in the cohort files can only be matched
against the derived data published in this repo, not against raw API
responses. Powered by [CoinGecko API](https://www.coingecko.com/en/api/).

## Code in this repo

- `model.py` — the stage-2 minimal model + honest evaluation
  (logistic regression, walk-forward time split, Brier skill vs base
  rate, weekly block bootstrap). Model logic identical to the frozen
  script whose SHA-256 is in `model-v1-freeze.json`; this copy only
  swaps the API client (key from `COINGECKO_API_KEY`) and the cache
  path (`CG_CACHE_DIR`).
- `fetch_universe.py` — builds the 446-token universe (global rank
  389-2311) and applies both filters (category, field-based
  multichain rule), writing `universe-filters.json` (190 native).
  Live-tested 2026-12-04 on a subset (universe fetch + 5 coin details,
  all HTTP 200); that test found and fixed a bug in the first repo
  version (missing `category=solana-ecosystem` filter). Live universe
  count drifts with ranks (443 at test time vs 446 on 2026-12-04).
- `fetch_history.py` — fetches 365-day `market_chart/range` panels for
  the 190 native tokens + SOL into `./cache-slice2/` and writes
  `history-probes.json` (granularity probes, base rates).
  Live-tested 2026-12-04 on a subset (16 granularity probes + SOL + 5
  tokens, all HTTP 200, windows built).
- `cohort_loop.py` — scores one decision date with frozen v1, writes
  the canonical `predictions-YYYY-MM-DD.json` + root hash, and with
  `--record` sends one Solana devnet memo transaction carrying the
  root hash (keypair path from `SOLANA_DEVNET_KEYPAIR`, RPC from
  `SOLANA_DEVNET_RPC`). Devnet only. Status (2026-12-05):
  cohort_loop.py scores identical decisions 190/190 against the local
  path that recorded the cohorts, but 5 of 190 written scores differ
  by 0.0001 because the frozen file stores coefficients rounded to 4
  decimals. The repo scorer is therefore not used to record cohorts,
  and criterion 2c (identical scores) is not met. The keyless path
  (sample_keyless.py) only demonstrates the pipeline on a small sample.
  It does not reproduce the frozen v1 model.
  Test receipts: `receipts/CODEPATH-FIX-TEST-2026-12-05.json`.
  `model-v1-fullprecision.json` is coefficient documentation only (the
  full-precision values the local scoring path used, recovered by
  refit; see `receipts/FULLPRECISION-RECORD-2026-12-05.json`); the repo
  scorer `cohort_loop.py` still reads the rounded coefficients in
  `model-v1-freeze.json` and does not read the full-precision file. The
  repo path does not yet reproduce the local path's written scores
  identically (5 of the 106 written scores differ by exactly 0.0001 on
  2026-12-05; all 190 decisions are identical).
- `act_outcomes.py` — recomputes the real outcomes of all 123
  historical daily-cadence ACTs (`act-history-123.json` / `.csv`).
  See `HISTORICAL-ACT-OUTCOMES.md`: hit rate 46.3% (57 of 123) against
  a base rate of 44.4-46.5%, median relative return -1.51% — **ACT
  historis tidak lebih baik dari base rate; satu episode pasar** (99 of
  123 on 2026-11-15..17). No cherry-picking.
- `verify_predictions.py` — public verifier (see above).
- `METHODOLOGY-NOTES.md` — locked wording for the UI and write-up,
  including the diagnostic conclusion: token-selection ability is
  **tidak terbukti, dan data tidak cukup untuk membedakan dari efek
  kecil** (Brier skill -0.006, CI95 crossing zero; Spearman +0.136,
  CI95 [-0.013, +0.287], 25 dates). The pre-registered diagnostic was
  run once and is not re-run; its procedure and results are in
  `RESOLUTION-RULES.md` and `stage3-results.json`.
- Data/results committed for audit: `universe-filters.json`,
  `backtest-results.json`, `calibration-table.csv`,
  `predictions-test.csv`, `stage3-results.json`. The raw panel cache
  (`cache-slice2/`, ~16 MB) is not committed; rebuild it with
  `fetch_history.py`.

## How CoinGecko API is used

CoinGecko API is the only market-data source. Eleven endpoint families
were evaluated; the agent uses them in three roles:

**Used every day (1):**

1. `coins/{id}/market_chart/range` — daily price and volume panels
   (points stamped 00:00:00 UTC) for the 190 native tokens plus SOL.
   All six model features (7d/30d returns, 7d return relative to SOL,
   7/30 volume ratio, 30d volatility, log market cap) are computed
   from these panels, and the same panels drive the liquidity proxy
   gate (7-day mean volume) and the age gate (history length).
   Nothing else enters the model.

**Used once to build the universe and filters (2):**

1. `coins/markets` — builds the rank 389-2,311 universe band
   (446 tokens).
2. `coins/{id}` (coin detail) — supplies `categories` (asset-class
   filter) and `platforms` / `asset_platform_id` (native-Solana rule).

**Probed once in the coverage test, not used (8):**

1. `coins/{id}/ohlc`
2. `search/trending` — covers 1 of 446 universe tokens.
3. `coins/categories` — the `solana-ecosystem` aggregate returns nulls.
4. `exchanges` — market-wide context only.
5. `global`
6. Onchain token + pools (GeckoTerminal) — reserve shown as live
   information bands only; not a v1 gate.
7. Onchain trades (GeckoTerminal)
8. `coins/{id}/tickers`

Also from the coverage test: `genesis_date` in coin detail is empty
(0/28 probed).

Raw API responses are never committed. Only derived data (computed
features, decisions, hashes) are published; the local raw cache is
deleted when API access ends (2026-12-31) per the API terms.

Powered by [CoinGecko API](https://www.coingecko.com/en/api/).
On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).

## How to run

**Keyless first:** `python3 sample/sample_keyless.py` runs the full
pipeline (features -> logistic fit -> Brier-skill evaluation) on the
derived-data sample with no API key and no network (see "Try it
without an API key" above). The keyed pipeline below needs a CoinGecko
Pro API key; it has not been tested with the free Demo plan (the code
calls pro-api.coingecko.com with the Pro key header).

Requirements: Python 3.10+, `pip install -r requirements.txt`
(numpy; solders only for `--record`).

Environment variables (never commit real values):

```
export COINGECKO_API_KEY="<your CoinGecko Pro API key>"
export SOLANA_DEVNET_KEYPAIR="/path/to/devnet-keypair.json"   # only for --record
export SOLANA_DEVNET_RPC="https://api.devnet.solana.com"      # optional
export CG_CACHE_DIR="./cache-slice2"                          # optional
```

Pipeline (each step reads the previous step's outputs):

```
python3 fetch_universe.py     # -> universe-filters.json, cache-slice2/
python3 fetch_history.py      # -> cache-slice2/ panels, history-probes.json
python3 model.py              # -> backtest-results.json, calibration-table.csv, predictions-test.csv
python3 act_outcomes.py       # -> act-history-123.json / .csv (asserts vs stage3-results.json)
python3 cohort_loop.py 2026-12-04            # -> predictions-2026-12-04.json (score only)
python3 cohort_loop.py 2026-12-05 --record   # also sends the devnet memo tx
python3 verify_predictions.py predictions-2026-12-04.json <root_hash_from_receipt>
```

Notes:

- `model.py` and `act_outcomes.py` run fully from the cached panels;
  without `COINGECKO_API_KEY` they skip credit logging and still run.
  Re-running `model.py` on the same cache reproduces the frozen
  coefficients in `model-v1-freeze.json` and the numbers in
  `backtest-results.json` (headline Brier skill +0.0016, CI95
  [-0.0157, +0.0185] — not proven).
- `cohort_loop.py` loads the frozen coefficients from
  `model-v1-freeze.json` and verifies `coefficients_sha256` before
  scoring; the scoring path performs no refit (refit exists only in
  the separate `--audit-refit` mode, which writes no predictions).
  For a new cohort date, refresh the panels first (the decision-date
  00:00 UTC point must exist in the cache). Status (2026-12-05):
  cohort_loop.py scores identical decisions 190/190 against the local
  path that recorded the cohorts, but 5 of 190 written scores differ
  by 0.0001 because the frozen file stores coefficients rounded to 4
  decimals. The repo scorer is therefore not used to record cohorts,
  and criterion 2c (identical scores) is not met. The keyless path
  (sample_keyless.py) only demonstrates the pipeline on a small sample.
  It does not reproduce the frozen v1 model. The repo scorer still
  reads the rounded coefficients in `model-v1-freeze.json` and has not
  yet passed criterion 2c (identical written scores 190/190 against
  the local path; 185 of 190 identical, 5 differ by exactly 0.0001).
- The liquidity gate applied to cohorts is the 7-day volume proxy,
  labeled **likuiditas (proksi volume 7 hari)**. The $100k reserve
  gate is not applied in v1 (live information only).
- Every probability shown anywhere carries the label:
  **skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**.

## Built during the hackathon

Built during the hackathon. This project was built for the CoinGecko x Superteam hackathon (December 2026). The design was locked on 3 December 2026 and the first commit in this repository is dated 4 December 2026 (05:08 UTC). There is no pre-existing code behind it.

In some file comments, 'Mr. Rush' refers to the project operator.
