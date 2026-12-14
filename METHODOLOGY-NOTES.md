# CoinGecko Long Tail — Methodology Notes (wording locked 2026-12-04)

These notes carry the exact wording the UI, README, and demo must use.
They implement Mr. Rush's fix 5 (2026-12-04). Frozen files
(`RESOLUTION-RULES.md`, `model-v1-freeze.json`) are not edited by this note.

## Mandatory label beside every probability

**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)** (not demonstrated)

Every displayed probability, in the UI and in methodology text, appears
together with this label. ACT is labeled "kandidat untuk ditinjau, tanpa
bukti keunggulan", never a buy signal.

## Cross-token diagnostic conclusion (fix 5 wording)

Pre-registered one-run diagnostic (stage 3, `stage3-results.json`,
`diagnostic_task1`): Brier skill against the per-date demeaned outcome is
-0.006 with 95% interval [-0.0211, +0.0076] (weekly block bootstrap,
1,000 reps). Mean per-date Spearman rank correlation is +0.136 with 95%
interval [-0.013, +0.287], over only 25 dates with at least 5 tokens.

Required wording, verbatim in substance:

> Kemampuan memilih token **tidak terbukti, dan data tidak cukup untuk
> membedakan dari efek kecil**. Skill terhadap hasil ter-demean adalah
> -0,006 (CI95 melewati nol); korelasi peringkat per tanggal +0,136
> (CI95 [-0,013, +0,287], hanya 25 tanggal). Skor model didominasi
> gerakan SOL minggu lalu, yaitu skor per tanggal (rezim pasar), bukan
> bukti kemampuan memilih token.

Do NOT write "terbukti tidak ada kemampuan" (proven absence). The data
cannot distinguish zero from a small effect. The diagnostic is not re-run
to chase +0.136; its value is that it was run once, as pre-registered.

## Historical ACTs (fix 6 wording, updated stage 7 note 4)

The 123 daily-cadence ACTs in the test period are **satu episode pasar,
n efektif sangat kecil**: 99 of 123 fall on 2026-11-15 to 2026-11-17.
Real outcomes for every ACT are in `act-history-123.json` / `.csv`.

Required sentence, verbatim, in the write-up, UI, and demo replay:

> **ACT historis tidak lebih baik dari base rate; satu episode pasar.**

Headline numbers are the hit rate and the median, always shown beside
the base rate: hit rate **46,3%** (57 of 123) against a base rate of
**44,4-46,5%**; median relative return **-1,51%**. The mean (+5,16%)
may appear only as a secondary, explained figure: it is driven by an
extreme tail (best +142,9%) while 53,7% of ACTs underperformed SOL
over 7 days (gross, costs and slippage not counted). Never use the mean
as a headline. Demo replay must show the real outcome of every ACT
shown, including losers. Never pick good examples.

## Liquidity gate label

The gate actually applied to cohorts is the 7-day volume proxy. Its label
everywhere (prediction files, UI, methodology) is:

**likuiditas (proksi volume 7 hari)**

The $100k reserve gate is NOT applied to v1 cohorts. Reserve may appear
as live information only, unless Mr. Rush approves it as a v2 rule after
the 2026-12-04..07 cohort series.

## Universe frozen

The token universe is frozen as of 4 December 2026 (190 native tokens
after both filters); the agent does not monitor new tokens.

**Measured survivorship (7 December 2026):** between the 4 December and
7 December snapshots, 7 of the 190 native tokens changed (7 entered, 7
left) — about 3.7% over three days. The universe stays frozen at 4
December, so cohorts compare the same 190 tokens even as the live
market changes around them. This churn is a measured limitation of a
frozen universe, not a quality change in the tokens: no classification
changed, only ranks moved. One example: brett fell far outside the
rank band and below the liquidity floor (checked live via the
CoinGecko API) — still listed under the same id and still
Solana-native, it simply fell far below the rank band. The frozen
universe is not updated for this.

**Measured survivorship (11 December 2026):** between the 4 December and 11 December snapshots, 12 left and 10 entered — set 190 to 188, about 6.3% replaced over seven days (same method as the 7 December count); the frozen universe used for the cohorts is unchanged at 190.

**Data unavailable (from 8 December 2026):** a token that does not appear
in the API or has no usable data on a cohort date is recorded REFUSED with
reason "data unavailable", as its own category in the receipt counts. The
cohort job does not stop or fail because of it. The full rule is recorded
in the local addendum ADDENDUM-DATA-UNAVAILABLE-2026-12-07.md (kept with
the local build records, not published).

## Limitation: the frozen coefficients are rounded; scoring used full precision

The pre-registration hash binds the coefficients as stored in
`model-v1-freeze.json`, rounded to 4 decimals (intercept -0.2624,
ret7_past -1.0371, ret30_past -0.0422, rel7_past 0.947, vol_ratio
0.0074, volatility30 0.0456, log_mcap -0.1201; `coefficients_sha256`
1a8b0901b86238f7f7534d53680918ab5d4fff20ead3be25dec7b9981863e274,
recomputed and matched in
`receipts/CODEPATH-FIX-TEST-2026-12-05.json`). The local path that
recorded the 2026-12-04 and 2026-12-05 cohorts scored with the
full-precision fit (intercept -0.2624057854, ret7_past -1.0370728264,
ret30_past -0.0422438244, rel7_past 0.9469863602, vol_ratio
0.0073685167, volatility30 0.0455986864, log_mcap -0.1200986669).
Those full-precision values are recorded in
`model-v1-fullprecision.json` (SHA-256
d156768f10381f78897a635e5b31df2df1e95f2e1efb421f2f7474ff9622b387;
see `receipts/FULLPRECISION-RECORD-2026-12-05.json`). That file is a
documentation record of the coefficients used in scoring; it is not a
new model version and does not change the scoring method. The values
in that file are reconstructed: they come from a deterministic refit
on the original training cache (cache-slice2), not from values stored
at scoring time, when the full-precision coefficients existed only in
memory. After the original cache is deleted on 2026-12-31, these
values can no longer be reproduced from raw data. The full-precision
file is not used by the repo path: `cohort_loop.py` reads the rounded
coefficients from `model-v1-freeze.json`.

The coefficient rounding happened when the coefficients were stored
in the freeze file, and scoring used full precision; this was not a
deliberate two-precision procedure. The frozen model and the scoring
model are therefore not bit-identical. Measured effect
(`receipts/CODEPATH-FIX-TEST-2026-12-05.json`): raw score
differences at most 4.4e-05 (mean 5.3e-06); on 2026-12-05, decisions
identical 190/190 and written scores identical 101/106 (scored
tokens only); 5 written scores differ by exactly 0.0001
(2026-12-04 control: decisions identical 190/190, written scores
identical 98/105 (scored tokens only); 7 differ by exactly 0.0001).
Denominators: written-score agreement is
counted over scored tokens only (105 on 2026-12-04, 106 on
2026-12-05, 106 on 2026-12-06) out of 190 total tokens processed
each day; decisions are counted over all 190. No decision changed: the nearest score to the 0.55
threshold on 2026-12-05 is 0.5495/0.5506, far outside the 4.4e-05
effect. We do not describe v1 as fully frozen or fully verifiable
while this gap stands. Wording note: the word "berbalik" appears in
the older receipts file `receipts/CODEPATH-FIX-TEST-2026-12-05.md`
(line 41) in the sense "tidak ada keputusan yang berbalik" (no
decision flipped); it does not refer to any coefficient sign change.

## Limitation: v1 coefficients are window-sensitive (added 2026-12-05)

The frozen v1 coefficients are sensitive to the training window. A
refit on a one-day-shifted window (fresh panels 2025-12-05..2026-12-05
instead of the original 2025-12-04..2026-12-04, same 4,811 train
windows) produces very different coefficients, measured 2026-12-05
(`CODEPATH-COMPARISON-2026-12-05.md`, reproduced by
`cohort_loop.py --audit-refit`):

| Coefficient | Refit (shifted window) | Frozen v1 | Difference |
| --- | --- | --- | --- |
| intercept | -0.2636 | -0.2624 | -0.0012 |
| ret7_past | -0.4126 | -1.0371 | +0.6245 |
| ret30_past | -0.1400 | -0.0422 | -0.0978 |
| rel7_past | +0.3177 | +0.9470 | -0.6293 |
| vol_ratio | +0.0183 | +0.0074 | +0.0109 |
| volatility30 | +0.0488 | +0.0456 | +0.0032 |
| log_mcap | -0.0869 | -0.1201 | +0.0332 |

Standardization also shifts (mu max difference 0.00625; sd max
difference 0.05276). ret7_past stays negative and rel7_past stays
positive in both fits; what changes drastically is their magnitude.
The largest movement is the split between ret7_past and rel7_past,
which are collinear by construction (rel7_past = ret7_past minus
SOL's 7-day return): each moves by more than 0.6, in opposite
directions, while their sum is comparatively stable. As derived
calculations from the coefficients above: the ret7_past + rel7_past
sum is about -0.09 in both fits (frozen -0.0901; shifted refit
-0.0949), while rel7_past alone is about 0.95 in the frozen fit.
Algebraically, from the coefficients, and per the stage-3
diagnostic, this pattern means the score is driven mainly by the
SOL regime component rather than token-level momentum; that reading
is an inference from the coefficient structure and the diagnostic,
not a measured proof. Individual coefficient values therefore must
not be interpreted as stable effects, and no claim may rest on a
single coefficient's size. This instability is one more reason the
skill label stays "tidak terbukti": the model is a weak,
window-dependent scoring rule, used only with its frozen
coefficients, verified by hash, never refitted on shifted data for
scoring.
