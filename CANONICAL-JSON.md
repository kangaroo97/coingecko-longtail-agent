# Canonical JSON for cohort prediction files (fix 7, 2026-12-04)

Anyone can verify a cohort file against its Solana devnet memo with
`verify_predictions.py` (standard library only):

```
python3 verify_predictions.py predictions-2026-12-04.json \
  6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608
```

## Canonical form

- Serialization: `json.dumps(obj, sort_keys=True, separators=(",", ":"),
  ensure_ascii=False)` in Python 3.
- Key order: sorted lexicographically at every level.
- Separators: `,` between items, `:` between key and value; no spaces.
- Encoding: UTF-8; non-ASCII characters are emitted directly, not escaped.
- The file on disk is the canonical text plus exactly one trailing `\n`.
- Root hash: SHA-256 of the canonical text WITHOUT the trailing newline.
  The devnet memo for the cohort carries this root hash.

## Number formatting (as written by the cohort writer)

Values are rounded before serialization, then emitted with Python's
shortest round-trip float representation:

- `score_p`, `interval_80` bounds: 4 decimal places.
- `features` values: 6 decimal places.
- `mean_vol7_usd`: 2 decimal places.
- Counts and thresholds: integers / plain decimals as in the writer.

Because the verifier re-serializes the parsed JSON with the same rules,
any change to a value, key, or rounding changes the root hash.

## Per-token evidence hash

For each record, `evidence_hash` is the SHA-256 of the canonical JSON of:

```json
{"token_id": ..., "decision_date": ..., "panel_file_sha256": ...,
 "features": ... or null, "mean_vol7_usd": ... or null}
```

`features` / `mean_vol7_usd` are null when absent from the record
(REFUSED records without features). `panel_file_sha256` is the SHA-256 of
the raw cached CoinGecko `market_chart/range` panel file the features were
computed from.

## Verified 2026-12-04

`verify_predictions.py predictions-2026-12-04.json <root>` recomputes
root `6d5a6df079bb78f70186906ae6b594f002032b8c6c7c2a82b781aa60b5406608`
(matching `cohort-2026-12-04-receipt.json` and the devnet memo) and all
190 evidence hashes pass. Exit code 0.
