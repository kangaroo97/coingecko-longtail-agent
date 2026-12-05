# CODEPATH-FIX-TEST-2026-12-05 — uji perbaikan `cohort_loop.py`

Mesin-readable detail: `CODEPATH-FIX-TEST-2026-12-05.json` (direktori ini).
Uji dijalankan 2026-12-05, mode skor saja (tanpa `--record`, tanpa
transaksi). File kohort lokal `predictions-2026-12-05.json` tidak diubah.

Label wajib: **skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**

## Yang diperbaiki

`cohort_loop.py` sekarang membaca koefisien v1 beku dari
`model-v1-freeze.json`, memverifikasi `coefficients_sha256`
(`1a8b0901…`, cocok), dan menerapkannya ke panel penilaian **tanpa
refit**. Refit hanya ada di mode audit terpisah `--audit-refit`, yang
tidak menulis prediksi dan tidak menimpa file beku. Assert refit lama
diganti verifikasi hash, bukan dihapus. File beku tidak diubah
(SHA-256 tetap `8f6c9d0b…`).

## Hasil uji utama (2026-12-05, panel segar yang sama dengan jalur lokal)

Perintah: `CG_CACHE_DIR=<cache-cohort-2026-12-05> python3 cohort_loop.py 2026-12-05`
(191 file panel, manifest SHA-256 `75f51c70…` di JSON).

| Field | Berbeda dari file lokal |
| --- | --- |
| decision | 0 dari 190 |
| reason | 0 dari 190 |
| features, mean_vol7_usd, evidence_hash, panel_file(+sha) | 0 dari 190 |
| score_p (tertulis, 4 desimal) | 5 dari 190, masing-masing tepat 0,0001 |
| interval_80 | 106 dari 190 (null pada jalur tanpa refit; disengaja) |

Corong identik: 190 native, 106 dinilai, ACT 51, ABSTAIN 55, REFUSED
likuiditas 66, REFUSED tanpa fitur 18.

Lima token dengan skor tertulis berbeda 0,0001: book-of-meme, knots,
qustream, star-atlas, xiiid. Penyebab terukur: `model-v1-freeze.json`
menyimpan koefisien yang dibulatkan ke 4 desimal, sedangkan jalur lokal
menilai dengan beta refit presisi penuh. Selisih skor mentah maksimum
4,4e-05 (rata-rata 5,3e-06); lima token itu kebetulan berada dalam
jarak tersebut dari batas pembulatan 4 desimal. Tidak ada keputusan
yang berbalik (skor terdekat ke ambang 0,55 adalah 0,5495/0,5506).

## Mode audit (bukti refit terpisah)

- `--audit-refit` pada cache latih asli: refit cocok persis dengan beku
  (semua selisih 0, exit 0) — reproduksi verifikasi lama.
- `--audit-refit` pada cache segar 2026-12-05: tidak cocok
  (ret7_past +0,6245, rel7_past −0,6293 dari beku; exit 1) — sensitivitas
  jendela yang terdokumentasi di `METHODOLOGY-NOTES.md`. Kedua jalankan
  tidak menulis prediksi.

## Kontrol 2026-12-04

Keputusan identik 190/190, evidence hash 190/190; score_p berbeda
7/190 (penyebab pembulatan yang sama); reason berbeda 69 (label
likuiditas terkoreksi, sudah dikenal); interval berbeda 105 (null vs
bootstrap, disengaja).

Verifier atas keluaran uji repo: PASS (root cocok, 190 evidence hash,
0 gagal).

## Putusan terhadap kriteria 2a–2c

- 2a (baca koefisien beku dari file ber-hash + verifikasi hash): **LULUS**.
- 2b (terapkan tanpa refit): **LULUS**.
- 2c (skor dan keputusan identik 190/190): **SEBAGIAN** — keputusan
  190/190; skor tertulis 185/190. Pada toleransi ketat <1e-9 untuk
  skor, kriteria ini **belum terpenuhi**.

Konsekuensi (keputusan 2): `cohort_loop.py` tetap tidak boleh mencatat
kohort apa pun, termasuk `--record`. Kohort tetap di jalur lokal.
Kalimat status jujur di README tetap berlaku sampai operator meninjau
receipts ini dan memutuskan. Pilihan untuk operator ada di JSON
(`verdict.options_for_operator`).
