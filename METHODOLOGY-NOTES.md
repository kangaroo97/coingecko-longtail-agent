# CoinGecko Long Tail — Methodology Notes (wording locked 2026-12-04)

These notes carry the exact wording the UI, README, and demo must use.
They implement Mr. Rush's fix 5 (2026-12-04). Frozen files
(`RESOLUTION-RULES.md`, `model-v1-freeze.json`) are not edited by this note.

## Mandatory label beside every probability

**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**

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

## Limitation: v1 coefficients are window-sensitive (added 2026-12-05)

The frozen v1 coefficients are sensitive to the training window. A
refit on a one-day-shifted window (fresh panels 2025-12-05..2026-12-05
instead of the original 2025-12-04..2026-12-04, same 4,811 train
windows) produces very different coefficients, measured 2026-12-05
(`CODEPATH-COMPARISON-2026-12-05.md`, reproduced by
`cohort_loop.py --audit-refit`):

| Coefficient | Refit (shifted window) | Frozen v1 | Difference |
| --- | --- | --- | --- |
| intercept | -0,2636 | -0,2624 | -0,0012 |
| ret7_past | -0,4126 | -1,0371 | +0,6245 |
| ret30_past | -0,1400 | -0,0422 | -0,0978 |
| rel7_past | +0,3177 | +0,9470 | -0,6293 |
| vol_ratio | +0,0183 | +0,0074 | +0,0109 |
| volatility30 | +0,0488 | +0,0456 | +0,0032 |
| log_mcap | -0,0869 | -0,1201 | +0,0332 |

Standardization also shifts (mu max difference 0,00625; sd max
difference 0,05276). The largest movement is the split between
ret7_past and rel7_past, which are collinear by construction
(rel7_past = ret7_past minus SOL's 7-day return): each moves by more
than 0,6 in opposite directions, while their sum is comparatively
stable (frozen -0,0901; shifted refit -0,0949). Individual coefficient
values therefore must not be interpreted as stable effects, and no
claim may rest on a single coefficient's size or sign. This
instability is one more reason the skill label stays "tidak
terbukti": the model is a weak, window-dependent scoring rule, used
only with its frozen coefficients, verified by hash, never refitted
on shifted data for scoring.

Related reproduction limit: `model-v1-freeze.json` stores the
coefficients rounded to 4 decimals. Scoring from the file therefore
differs from the full-precision refit beta by a measured maximum raw
score difference of 4,4e-05 (2026-12-05 test,
`receipts/CODEPATH-FIX-TEST-2026-12-05.json`), which changes the 4th
decimal of written scores for 5 of 106 scored tokens on 2026-12-05
while leaving every decision unchanged (190/190).
