# CoinGecko Long Tail — Hasil Nyata 123 ACT Historis

Label wajib: **satu episode pasar, n efektif sangat kecil**.
**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**

Dokumen ini melaporkan hasil nyata **seluruh** 123 ACT kadans harian pada
periode uji (skor p ≥ 0,55, lolos proksi likuiditas volume 7 hari dan
umur ≥ 30 hari, model v1 beku), termasuk yang rugi. Tidak ada pemilihan
contoh. Data per ACT lengkap (`act-history-123.json` dan
`act-history-123.csv`) sudah dihapus dari pohon publik (2026-12-06,
commit `b520f9b`); tabel agregat di dokumen ini tetap ada. Skrip
reproduksinya `act_outcomes.py` (repo publik) /
`stage5_act_outcomes.py` (build lokal).

Definisi hasil: `ret7_fwd = harga[t+7]/harga[t] - 1` pada titik 00:00 UTC;
hit = `ret7_fwd > sol_ret7_fwd`; relatif = `ret7_fwd - sol_ret7_fwd`.
Semua angka **bruto** (biaya dan slippage belum dihitung).

## Verifikasi sebelum dilaporkan

- Loop penilaian harian yang sama dengan rekonsiliasi tahap 3 dijalankan
  ulang dari cache: total dinilai **8.209** token-tanggal dan total ACT
  **123**, cocok persis dengan `stage3-results.json`; hitungan ACT per
  tanggal teratas juga cocok (15 Nov: 61, 17 Nov: 25, 16 Nov: 13,
  12 Nov: 5, 14 Nov: 4).
- Semua 123 ACT punya hasil (0 hilang).
- Satu ACT dicek ulang independen dari file panel mentah: nilai-nilainya cocok dengan hasil yang tercatat.

## Ringkasan hasil (n = 123, semuanya selesai)

| Metrik | Nilai |
|---|---|
| Hit rate (relatif terhadap SOL positif) | **46,3% (57 dari 123)** |
| Bagian ACT di bawah SOL (relatif negatif) | 53,7% (66 dari 123) |
| Relatif rata-rata | +5,16% |
| Relatif median | **-1,51%** |
| Return token 7 hari rata-rata | +3,77% |
| Return SOL 7 hari rata-rata (jendela yang sama) | -1,39% |
| Relatif p10 / p25 / p75 / p90 | -19,54% / -9,25% / +12,67% / +31,22% |
| Relatif terburuk | -48,04% (satu ACT, 2026-11-27) |
| Relatif terbaik | +142,89% (satu ACT, 2026-11-16) |

Rata-rata positif digerakkan segelintir pemenang besar; median negatif.
ACT lebih sering kalah dari SOL daripada menang. Ini konsisten dengan
hasil tahap 2-3: tidak ada skill yang terbukti, dan kemampuan memilih
token **tidak terbukti, dan data tidak cukup untuk membedakan dari efek
kecil**.

## Episode 15-17 November 2026 (99 dari 123 ACT)

| Metrik | Nilai |
|---|---|
| Jumlah ACT | 99 (15 Nov: 61, 16 Nov: 13, 17 Nov: 25) |
| Hit rate | 46,5% |
| Relatif rata-rata | +6,27% |
| Relatif median | -1,51% |

Sama saja dengan keseluruhan. 99 ACT dalam tiga hari berturut-turut
bukan 99 keputusan independen; itu satu gerakan rezim pasar (skor model
didominasi gerakan SOL minggu lalu).

## Hitungan ACT per tanggal (18 dari 75 tanggal punya ACT)

| Tanggal | ACT |
|---|---|
| 2026-09-14 | 1 |
| 2026-10-14 | 1 |
| 2026-11-03 | 1 |
| 2026-11-09 | 1 |
| 2026-11-11 | 1 |
| 2026-11-12 | 5 |
| 2026-11-13 | 1 |
| 2026-11-14 | 4 |
| 2026-11-15 | 61 |
| 2026-11-16 | 13 |
| 2026-11-17 | 25 |
| 2026-11-18 | 1 |
| 2026-11-19 | 2 |
| 2026-11-20 | 1 |
| 2026-11-21 | 2 |
| 2026-11-25 | 1 |
| 2026-11-26 | 1 |
| 2026-11-27 | 1 |

Pada 57 dari 75 tanggal, ACT = 0. "1,6 ACT per hari" adalah rata-rata
yang didominasi episode di atas, bukan laju harian yang stabil.

## Aturan tampilan

Setiap ACT dilabeli **"kandidat untuk ditinjau, tanpa bukti keunggulan"**,
bukan sinyal beli. Replay ACT dari backtest di demo wajib menampilkan
hasil nyata setiap ACT yang ditampilkan, termasuk yang rugi, dengan
label **"satu episode pasar, n efektif sangat kecil"**. Jangan memilih
contoh yang bagus.

## Asumsi dan batas

- Hasil memakai titik harga 00:00 UTC yang sama dengan pelatihan dan
  kohort (terverifikasi pada perbaikan 2, tahap 4).
- Hit memakai definisi hasil yang sama dengan target kalibrasi v1.
- Angka historis ini tidak membuktikan kemampuan apa pun: satu episode,
  123 ACT yang sangat berkorelasi, hit rate di bawah 50%.
- Survivorship bias dua lapis dan sifat bruto tetap berlaku (tahap 2).
