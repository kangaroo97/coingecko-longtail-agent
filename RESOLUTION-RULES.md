# CoinGecko Long Tail — Aturan Resolusi Prediksi (Pra-registrasi)

Status pra-registrasi: kohort 5-7 Desember 2026 pra-registrasi penuh
(hash aturan tercatat on-chain sebelum prediksi kohort tersebut). Kohort
4 Desember 2026 dicatat 13 menit sebelum hash aturan pertama, dengan
aturan yang sama isinya kecuali (i) koreksi redaksi konvensi titik harga
(frasa "penutupan harian" diganti konvensi terverifikasi 00:00 UTC) dan
(ii) klausa yang ditambahkan pada versi sesudahnya: jarak sekitar 1,5 jam
antara titik masuk 00:00 UTC dan waktu pencatatan kohort; harga 00:00 UTC
adalah titik pengukuran yang tidak bisa diperdagangkan setelah keputusan
dibuat; semua hasil adalah ukuran bruto. Teks asli sebelum hash pertama
tidak punya timestamp independen (daftar lengkap perubahan ada di bagian
Changelog). Ambang 0,55 sudah tertulis di laporan tahap 2 sebelum kohort
pertama, dan hasil kohort pertama adalah 0 ACT. Model: **v1** (beku;
lihat `model-v1-freeze.json`). Model baru berarti versi baru; kohort lama
tidak diubah.

## Definisi hasil

Hasil (outcome) untuk setiap token yang dinilai: **return token 7 hari lebih
besar dari return SOL 7 hari**, dihitung **bruto** (biaya dan slippage belum
dihitung):

- `y = 1` jika `harga_token(t+7) / harga_token(t) - 1 > harga_SOL(t+7) / harga_SOL(t) - 1`
- `y = 0` selain itu.

Metrik sekunder: return token 7 hari > +5% (bruto).

## Sumber harga resolusi

CoinGecko API, endpoint `/api/v3/coins/{id}/market_chart/range` (panel
harian), untuk id token yang bersangkutan dan id `solana`.

**Konvensi titik harga (terverifikasi 2026-12-04, perbaikan 2):** pada
panel harian endpoint ini, setiap titik bertimestamp tepat **00:00:00 UTC**
pada tanggal berlabelnya, dan ada tepat satu titik per tanggal UTC.
Verifikasi atas seluruh cache pelatihan (191 panel, 57.741 titik): semua
titik berjam 00 UTC, nol tanggal dengan lebih dari satu titik. Jadi titik
berlabel tanggal `D` adalah harga pada `D 00:00:00 UTC` (awal hari UTC
tersebut), bukan cetakan penutupan akhir hari. Yang mengikat adalah
konsistensi: titik masuk dan titik resolusi memakai konvensi yang sama
persis, terpisah tepat 7×24 jam.

- **Titik masuk** kohort bertanggal keputusan `t`: harga pada `t 00:00:00 UTC`.
  Untuk kohort 2026-12-04: `2026-12-04T00:00:00Z` (titik ini sudah ada
  sebelum panel diambil ~04:23-04:31 UTC pada hari yang sama; jam
  pengambilan tidak mengubah nilai titik 00:00). Harga masuk yang dipakai
  saat resolusi adalah titik dari snapshot kohort yang ter-hash (panel
  cache yang sama dengan yang dilihat model), bukan hasil pengambilan ulang.
- **Titik resolusi**: harga pada `(t+7) 00:00:00 UTC`. Untuk kohort
  2026-12-04: `2026-12-11T00:00:00Z`.

Pelatihan model v1 memakai konvensi dan jalur kode yang sama persis
(`load_panel` di `model.py`: titik dikunci per tanggal UTC dari panel
`market_chart/range` yang sama), jadi tidak ada selisih konvensi antara
pelatihan, fitur kohort, dan resolusi.

## Waktu resolusi

- Tanggal keputusan kohort: `t` (kohort pertama: 2026-12-04).
- Tanggal resolusi: `t+7` (kohort pertama: 2026-12-11).
- Harga resolusi diambil **paling awal `(t+8) 00:00 UTC`** agar titik
  harian `t+7` sudah lengkap.
- Jadwal per kohort (titik resolusi = `(t+7) 00:00:00 UTC`; pengambilan
  paling awal `(t+8) 00:00 UTC`):

  | Kohort (t) | Titik resolusi | Pengambilan paling awal |
  |---|---|---|
  | 2026-12-04 | 2026-12-11T00:00:00Z | 2026-12-12 00:00 UTC |
  | 2026-12-05 | 2026-12-12T00:00:00Z | 2026-12-13 00:00 UTC |
  | 2026-12-06 | 2026-12-13T00:00:00Z | 2026-12-14 00:00 UTC |
  | 2026-12-07 | 2026-12-14T00:00:00Z | 2026-12-15 00:00 UTC |

- Setelah resolusi, hasil yang sudah selesai dan yang masih menunggu
  ditampilkan **terpisah**.

## Jarak titik masuk, eksekusi, dan sifat hasil

- Titik masuk kohort adalah harga pada `t 00:00:00 UTC`, sedangkan kohort
  dicatat sekitar 08:28 WIB (01:28 UTC) pada hari yang sama. Ada jarak
  sekitar 1,5 jam antara titik masuk dan waktu pencatatan keputusan.
- Harga pada 00:00 UTC adalah titik pengukuran, bukan harga eksekusi:
  harga itu tidak bisa diperdagangkan setelah keputusan dibuat. Hasil
  resolusi mengukur return dari titik pengukuran ke titik pengukuran,
  bukan return yang bisa direalisasikan dengan berdagang pada harga
  tersebut.
- Semua hasil adalah ukuran bruto: biaya transaksi, slippage, dan biaya
  lain tidak dihitung.

## Keputusan dan label

- **ACT**: skor model `p >= 0,55` dan lolos semua gerbang. Setiap ACT
  dilabeli **"kandidat untuk ditinjau, tanpa bukti keunggulan"**, bukan
  sinyal beli. Ambang 0,55 tidak diturunkan demi memunculkan aksi.
- **ABSTAIN**: token dinilai tetapi `p < 0,55`, dengan alasan
  **"tidak ada keunggulan terbukti"**.
- **REFUSED**: token tidak dinilai karena gerbang keras, dengan alasan salah
  satu dari: kelas aset (stablecoin/tokenized asset), non-native (chain
  asal bukan Solana menurut aturan field), likuiditas (rata-rata volume
  7 hari < $50.000 pada proksi backtest; gerbang reserve live terpisah),
  umur (riwayat < 30 hari), atau fitur tidak lengkap pada tanggal keputusan.

## Label skill (wajib tampil bersama setiap probabilitas)

**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**

Diagnostik lintas-token tahap 3 (pra-registrasi, satu kali jalan): skill
terhadap hasil yang dikurangi median lintas-token per tanggal = -0,006
(CI95 [-0,0211, +0,0076]); korelasi peringkat per tanggal rata-rata 0,136
(CI95 [-0,0132, +0,2874]). Keduanya melewati nol: tidak ada kemampuan
membedakan antar-token yang terbukti.

## Catatan kohort 2026-12-04

Kohort 2026-12-04 pada dasarnya **satu pengamatan pasar** (pasar turun
-10,59% pada hari itu). Hasil resolusinya pada 2026-12-11 membuktikan
**proses, bukan kemampuan**, dan tidak boleh disebut bukti kalibrasi.

## Bukti

- File prediksi lengkap: `predictions-2026-12-04.json` (JSON kanonis;
  masuk repo publik agar bisa diverifikasi; tidak mengandung kunci apa pun).
- Root hash: SHA-256 atas file prediksi kanonis tersebut, dicatat dalam
  satu transaksi Solana **devnet** (program memo). Tanda tangan transaksi
  dan tautan explorer ada di `cohort-2026-12-04-receipt.json`.
- Per token dicatat: skor, interval (ketidakpastian parameter, persentil
  10-90 dari 200 refit bootstrap blok mingguan; bukan interval hasil),
  keputusan beserta alasan, versi model, dan hash bukti (SHA-256 atas
  snapshot data masukan token).

## Changelog

Bagian ini mendaftar semua perubahan pada file ini sejak teks aslinya.
Pernyataan status pra-registrasi di kepala file ("sama isinya kecuali
koreksi redaksi") tidak lengkap tanpa daftar ini: versi sesudah hash
pertama juga **menambah klausa baru**, bukan hanya mengoreksi redaksi.

- **Teks asli (sebelum hash on-chain pertama): tidak punya timestamp
  independen.** Teks asli ditulis 2026-12-04 dan hash SHA-256 pertamanya
  baru tercatat on-chain pukul 05:07:36 UTC (memo pra-registrasi,
  slot 529273643), 13 menit **sesudah** memo prediksi kohort 2026-12-04
  (04:54:36 UTC, slot 529270397), dan file ini diedit di antara kedua
  waktu itu. Jadi urutan "aturan lebih dulu daripada kohort pertama"
  tidak terbukti on-chain untuk kohort 4 Desember; yang terbukti adalah
  hash pada 05:07:36 UTC dan sesudahnya.
- **Perubahan 1 (perbaikan 2, sebelum hash pertama):** koreksi redaksi
  konvensi titik harga, dari frasa "penutupan harian" menjadi konvensi
  terverifikasi 00:00 UTC (bagian "Sumber harga resolusi"), dan tabel
  jadwal resolusi per kohort (bagian "Waktu resolusi"). Hash sesudah
  perubahan ini:
  `afaab7f82b823b2211722888b9ca2d818c7f76900dcb6497e3c186f4679e0c83`.
- **Perubahan 2 (perbaikan 1 dan 3, tahap 5):** (i) paragraf status
  pra-registrasi di kepala file diganti redaksi jujur di atas; (ii)
  bagian baru "Jarak titik masuk, eksekusi, dan sifat hasil"
  ditambahkan, berisi tiga klausa baru: jarak sekitar 1,5 jam antara
  titik masuk 00:00 UTC dan waktu pencatatan kohort (~08:28 WIB =
  01:28 UTC); harga 00:00 UTC adalah titik pengukuran yang tidak bisa
  diperdagangkan setelah keputusan dibuat; semua hasil adalah ukuran
  bruto (biaya dan slippage tidak dihitung). Isi aturan lain tidak
  berubah. Hash sesudah perubahan ini:
  `6d79b52a6b1578ab595d83b4ae3e724a54222c72c9f12fc2737f7bd79bcb5f1e`.
- **Perubahan 3 (tahap 8):** bagian Changelog ini ditambahkan. Tidak
  ada isi aturan yang berubah. Hash versi ini tercatat pada memo
  pra-registrasi tahap 8 dan di `PREREGISTRATION.md`.
