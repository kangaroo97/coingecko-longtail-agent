# CoinGecko Long Tail Agent

Hackathon project for the CoinGecko x Superteam Solana hackathon (AI Agents
track). An agent that scores long-tail Solana tokens with a probability
model and abstains when the evidence is insufficient. Predictions are
recorded on Solana devnet before outcomes are known, so anyone can check
them later against the committed rules (the Dec 4 cohort predates the first on-chain rules hash by 13 minutes; see Pre-registration evidence below).

The token universe is frozen as of 4 December 2026; the agent does not
monitor new tokens.

**Model skill: not demonstrated (BSS +0.002; 95% CI includes zero)** — model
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
  pre-registered for the outcome definition. The outcome definition
  (7-day token return vs SOL, gross) and the ACT threshold 0.55 are
  identical in all versions of the rules, and a rules hash was recorded
  on-chain before those predictions. But the final frozen rules text
  (sha256 `656db1bfb6c9a92d41a42e0d6540c6436c900f51ea3b48753ca6df4b633b1987`,
  committed 07:40:31Z on 2026-12-04) was never hashed on-chain. The
  last rules hash recorded on-chain is `6b7f40f8...` (memo 2AGU3PoF,
  about 07:29:59Z on 2026-12-04), roughly 10 minutes before the final
  frozen text. Several rule updates were made after the first on-chain
  hash (`afaab7f8...`, 05:07:36Z on 2026-12-04); the outcome definition
  and the 0.55 threshold did not change in any of them. So "fully
  pre-registered" here means the outcome definition was committed
  on-chain before those cohorts and never changed, with the final
  frozen text as a repo-only refinement. The 2026-12-04 cohort was
  recorded 13 minutes before the first rules hash, under rules identical
  in content except (i) a wording correction (the "daily close" phrasing
  replaced by the verified 00:00 UTC convention) and (ii) clauses added
  in later versions (entry-point vs recording-time gap; the 00:00 UTC
  price is a measurement point, not tradeable after the decision; all
  results are gross). The original pre-hash rules text has no independent
  timestamp. The 0.55 threshold was written in the stage-2 report
  before the first cohort, and the first cohort's result was 0 ACT.
  Full change list: the changelog in `RESOLUTION-RULES.md`.
- SHA-256 of both files. The repo's current `RESOLUTION-RULES.md`
  (frozen 07:40:31Z on 2026-12-04) has sha256
  `656db1bfb6c9a92d41a42e0d6540c6436c900f51ea3b48753ca6df4b633b1987`.
  It was never recorded on-chain. The last rules hash recorded on-chain
  is `6b7f40f8...` (memo 2AGU3PoF, about 07:29:59Z on 2026-12-04):
  https://explorer.solana.com/tx/2AGU3PoF6t8VtFFau22BAXoYFMo1w3sYYa9sU3urXsHtihCBBAfw932BDWfgEWmyjam35FXjDitznoHFsbTRv1Lx?cluster=devnet
  - `RESOLUTION-RULES.md` sha256 (repo, frozen, never on-chain):
    `656db1bfb6c9a92d41a42e0d6540c6436c900f51ea3b48753ca6df4b633b1987`
  - `RESOLUTION-RULES.md` sha256 (last on-chain):
    `6b7f40f8e5d1ca94c3db6dcc0a3aa60a5b7130f34b57d78249211584f349462d`
  - `model-v1-freeze.json` sha256 (unchanged):
    `8f6c9d0b4eb1d3097b984a696ab8eb1cefb3273d44f92de27803bbf9e01bd4c2`
  - Earlier rules hashes: `afaab7f8...` (first, 05:07:36Z) and
    `6d79b52a...` (honest wording + gap section, 05:51:33Z); see the
    changelog in `RESOLUTION-RULES.md`.

## Cohort 2026-12-04

- `predictions-2026-12-04.json` — removed from the public tree on 2026-12-09 (no written CoinGecko permission by 9 Dec). While public it held 105 scored of 190 total (0 ACT, 105 ABSTAIN), 85 REFUSED (69 liquidity, 16 incomplete features). Per token: score, interval, decision and reason, model version, evidence hash. The complete file is retained locally only.
- `cohort-2026-12-04-receipt.json` — devnet transaction receipt for the predictions root hash (unchanged).
- Root hash (SHA-256 of the canonical predictions file content):
  `6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608` (unchanged; the hash is still committed on-chain, but the file it hashes is no longer public, so the root can no longer be recomputed from the public tree).

Note: the 2026-12-04 cohort is one market observation (the market fell
10.59% that day). Its resolution on 2026-12-11 proves process, not skill,
and is not calibration evidence.

Data: CoinGecko API. Solana devnet only. No private keys or secrets in
this repo.

## Verify the cohort file yourself (no trust needed)

The Dec 4 predictions file was removed from the public tree on 2026-12-09, so its root hash can no longer be recomputed from public files. `verify_predictions.py` (standard library only) documents the procedure that was used while the file was public, and still verifies the locally retained copy. What remains publicly checkable is option (c): the devnet memo exists, carries the root hash above, and its block time precedes the resolution point — see the verification panel on the live site.

## Try it without an API key (synthetic-data sample)

`sample/sample_keyless.py` runs the full pipeline end to end (features ->
logistic fit -> Brier-skill evaluation) on **synthetic data**: a
fixed-seed random walk for fictional tokens, generated by the script
itself. **Synthetic data, not CoinGecko data.** No API key, no network.
It does not read `model-v1-fullprecision.json` or `model-v1-freeze.json`;
it fits its own logistic regression on the synthetic windows. This path
only demonstrates the pipeline; it does not reproduce the frozen v1
model, and its numbers are not evidence of skill:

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
  multichain rule), writing `universe-filters.json` (190 native) — retained locally in `build/`; removed from the public tree 2026-12-07 (see `universe-filters-aggregate.json`).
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
  cohort_loop.py reproduces the local path with decisions identical
  190/190 and written scores identical 101/106 (scored tokens only);
  5 written scores differ by exactly 0.0001 because the frozen file
  stores coefficients rounded to 4 decimals. The repo scorer is
  therefore not used to record cohorts, and criterion 2c (identical
  scores) is not met. The keyless path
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
- Data/results committed for audit: `universe-filters-aggregate.json` (counts and bands only — per-token data removed 2026-12-07),
  `backtest-results.json`, `calibration-table.csv`,
  `stage3-results.json`. (`predictions-test.csv` was removed from the public tree in `b520f9b`.) The raw panel cache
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

## How Solana is used

Solana devnet only. No mainnet transactions, no trading, no swaps, no token
transfers, and no interaction with any user's wallet or funds.

Each day, after the cohort is scored, the agent computes one SHA-256 root hash
over the canonical JSON text of the complete cohort predictions file (without
the trailing newline) and commits it to Solana devnet in a single memo
transaction, before the outcomes are known. The memo text is
`coingecko-longtail cohort {date} model v1 root sha256:{root_hash}`. The only
on-chain writes are memo transactions carrying the day's root hash. They are
sent from a dedicated devnet wallet funded with faucet SOL. Each of the 190
per-token records inside the file also carries its own evidence hash (SHA-256
of that token's evidence record).

Canonical transaction rule: the earliest finalized transaction carrying a
given root hash is the canonical one. If the same root hash is committed a
second time (a duplicate memo in a later slot), the panel lists both, labelled
canonical and duplicate, and uses the canonical block time for the
precedes-resolution check.

What this proves: that a hash of that day's decisions existed on-chain at a
specific block time, before the resolution point; and that the recorded root
matches the public receipt and cohorts.json (and, for 2026-12-04, the
published file recomputed to the same hash while it was public).

What it does not prove: that the unpublished inputs produced those scores;
that the model is skillful at picking tokens; or that any token will rise or
fall. The on-chain record proves when the decisions were committed, not that
they are right.

## What you can check without an API key

No CoinGecko API key is needed to verify the public record:

- Verification panel: open the live site and press Verify on any cohort row.
  The panel reads the Solana devnet memo for that cohort, compares the memo
  root with the public receipt and cohorts.json roots, and shows RECOMPUTED
  (2026-12-04 only, when the published file is fetched and its hash matches),
  RECORDED ON-CHAIN, or a mismatch with both hashes.
- Public receipts: the repo holds one receipt per cohort
  (cohort-YYYY-MM-DD-receipt.json) with counts, root hash, transaction
  signature, slot, and block time.
- Solana explorer (devnet): paste any receipt's transaction signature into
  the explorer and confirm the memo text equals the root hash and the block
  time is before the cohort's resolution point.
- Recompute the 2026-12-04 cohort: predictions-2026-12-04.json has been
  pulled from the public tree, so the recompute path is unavailable: the file
  is no longer fetchable, so the root cannot be recomputed from anything
  published here. The panel shows the recorded-on-chain state (memo, receipt,
  and cohorts.json roots) instead.
- Run the code path on synthetic data: sample/sample_keyless.py uses
  fixed-seed synthetic data, labelled synthetic, not CoinGecko data. It runs
  with no API key.

## What requires a CoinGecko API key

Running the live pipeline needs a CoinGecko API key (set COINGECKO_API_KEY
in .env; see .env.example; never commit .env):

- fetch_universe.py: fetches the token universe and market data from the
  CoinGecko API. universe-filters.json is not in the repo; it is created
  locally by fetch_universe.py.
- fetch_history.py: fetches historical price data for calibration and
  resolution.
- cohort_loop.py: scores a new daily cohort from live data and, with
  --record, sends the root hash to Solana devnet in one memo transaction
  (needs SOLANA_DEVNET_KEYPAIR as well; devnet only, faucet funds).

Without a key, the pipeline cannot fetch live data, so no new cohort can be
scored. Everything in "What you can check without an API key" above still
works, because it only reads the published record.

## How to run

**Keyless first:** `python3 sample/sample_keyless.py` runs the full
pipeline (features -> logistic fit -> Brier-skill evaluation) on
synthetic fixed-seed random-walk data (not CoinGecko data) with no API
key and no network (see "Try it without an API key" above). It
demonstrates the pipeline only and does not reproduce the frozen v1
model. The keyed pipeline below needs a CoinGecko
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
Run `fetch_universe.py` first (it needs a CoinGecko API key): it creates `universe-filters.json`, which is no longer in the public repo.

```
python3 fetch_universe.py     # -> universe-filters.json (local only, not committed), cache-slice2/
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
  cohort_loop.py reproduces the local path with decisions identical
  190/190 and written scores identical 101/106 (scored tokens only);
  5 written scores differ by exactly 0.0001 because the frozen file
  stores coefficients rounded to 4 decimals. The repo scorer is
  therefore not used to record cohorts, and criterion 2c (identical
  scores) is not met. The keyless path
  (sample_keyless.py) only demonstrates the pipeline on a small sample.
  It does not reproduce the frozen v1 model. The repo scorer still
  reads the rounded coefficients in `model-v1-freeze.json` and has not
  yet passed criterion 2c, which requires written scores identical
  106/106 (scored tokens only); measured written scores identical
  101/106, 5 differ by exactly 0.0001.
- The liquidity gate applied to cohorts is the 7-day volume proxy,
  labeled **likuiditas (proksi volume 7 hari)**. The $100k reserve
  gate is not applied in v1 (live information only).
- Every probability shown anywhere carries the label:
  **Model skill: not demonstrated (BSS +0.002; 95% CI includes zero)**.

## Data and license

Removed: the 2026-12-04 cohort file was removed from the public tree on 2026-12-09 after no written CoinGecko permission arrived by 9 Dec. No per-token feature values are published.

Market data: CoinGecko API. Only derived data are published here. Raw API responses are never committed; the local raw cache is deleted when API access ends (2026-12-31), per the CoinGecko API Terms.

What is published: aggregate findings (backtest summaries, calibration table, stage-3 diagnostics, cohort funnels), model decisions and scores with their evidence hashes, the frozen model coefficients, and the Solana devnet receipts that commit each cohort's root hash. No per-token decision rows are published. The 2026-12-04 per-token file was removed from the public tree on 2026-12-09. All cohorts are published only as root hashes, commitments, and aggregate counts.

What is not published: raw price and volume panels, per-token per-window feature tables, and any other output that could expose or reconstruct CoinGecko data.

No full reproduction is claimed. After the raw cache is deleted on 2026-12-31, the per-token evidence hashes can only be matched against the derived data published in this repo, not against raw API responses. The model skill label stays "Model skill: not demonstrated (BSS +0.002; 95% CI includes zero)".

Attribution: market data "Powered by [CoinGecko API](https://www.coingecko.com/en/api/)"; on-chain data provided by [GeckoTerminal](https://www.geckoterminal.com), following the CoinGecko Brand Attribution Guide. CoinGecko does not endorse this project.

Code license: MIT (see LICENSE). The MIT license covers the code only. It does not cover CoinGecko data or any data derived from it that CoinGecko's terms restrict.

Nothing here is financial advice.

## Built during the hackathon

Built during the hackathon. This project was built for the CoinGecko x Superteam hackathon (December 2026). The design was locked on 3 December 2026 and the first commit in this repository is dated 4 December 2026 (05:08 UTC). There is no pre-existing code behind it.

In some file comments, 'Mr. Rush' refers to the project operator.
