Summary: this errata corrects two statements in the frozen RESOLUTION-RULES.md — the 0.55 threshold timing and the pre-registration scope.
The frozen file is not changed; this document is the correction record.

# Errata — Aturan Resolusi Prediksi (Pra-registrasi)

**File yang dikoreksi:** `RESOLUTION-RULES.md` (beku, sha256 `656db1bfb6c9a92d41a42e0d6540c6436c900f51ea3b48753ca6df4b633b1987`)
**Tanggal koreksi:** 2026-12-10

`RESOLUTION-RULES.md` tidak diubah. Koreksi ini dicatat terpisah supaya hash beku tetap sama.

## Koreksi 1 — kalimat ambang 0,55

Kalimat lama di bagian "Status pra-registrasi":

> "Ambang 0,55 sudah tertulis di laporan tahap 2 sebelum kohort pertama, dan hasil kohort pertama adalah 0 ACT."

Dikoreksi menjadi:

> "Ambang 0,55 pertama kali muncul sebagai nilai ilustratif di laporan tahap 2 (SLICE2-STAGE2-MODEL-REPORT.md, 04:43:59 UTC pada 2026-12-04), sebelum memo kohort 4 Desember (04:54:36 UTC), dan dikunci di commit 7721df1 (05:08:07 UTC), sesudah memo itu. Untuk kohort mulai 2026-12-05 ambang sudah ditetapkan di muka; untuk 2026-12-04 tidak."

## Koreksi 2 — cakupan header (Des 5–7)

Header file menyebut "kohort 5-7 Desember 2026 pra-registrasi penuh". Cakupan yang benar: pra-registrasi untuk rumus outcome dan ambang 0,55 berlaku untuk semua kohort mulai 2026-12-05 dan seterusnya (termasuk 8, 9, dan 10 Desember), bukan hanya 5–7 Desember. Kualifikasi soal teks beku terakhir yang tidak pernah di-hash on-chain ada di README bagian "Pre-registration evidence". Kohort 2026-12-04 dicatat 13 menit sebelum hash aturan pertama, sehingga tidak termasuk pra-registrasi ini.
