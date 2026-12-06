# Data pull receipt — 2026-12-06

On 2026-12-06 CoinGecko replied to our license confirmation email: per-token,
per-window feature tables and other outputs that could expose or reconstruct
CoinGecko data are not automatically permitted as derived research.

Removed from the public tree in this commit (files remain in git history;
history was not rewritten so pinned SHAs stay valid):

- `predictions-test.csv` — per-token, per-window test predictions with
  forward returns and mean 7-day volume.
- `act-history-123.csv` — per-token historical ACT outcomes with forward
  returns.
- `act-history-123.json` — same content as JSON.

- `sample/sample_features.csv` — derived per-token feature sample (10 tokens).

`sample/sample_keyless.py` now runs on synthetic data (fixed-seed random
walk), labeled as such; it no longer reads any CoinGecko-derived file.

Aggregate results (calibration table, backtest summaries, methodology) stay
published with attribution per the CoinGecko Brand Attribution Guide.
