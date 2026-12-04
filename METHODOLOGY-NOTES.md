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
