# Kriteria Tes Nilai Titik — Pra-registrasi

Ditulis dan dicommit sebelum tes dijalankan (5 Desember 2026, sebelum
07:10 WIB). Kriteria ini tidak diubah setelah hasil terlihat.

## Tes

Ambil ulang titik harga 2026-12-04 dari CoinGecko `market_chart/range`
untuk minimal 20 token (campur likuid dan tipis) plus SOL, lalu
bandingkan dengan nilai titik yang sama di cache pelatihan/kohort
(`cache-slice2`). Selisih relatif per token =
`|nilai_ambil_ulang - nilai_cache| / nilai_cache`.

## Kriteria lulus

Tes **LULUS** jika kedua syarat terpenuhi:

1. Minimal 95% token yang diuji punya selisih relatif **di bawah 0,1%**.
2. Tidak ada token dengan selisih relatif **di atas 1%**.

Selain itu tes **GAGAL**.

## Konsekuensi

- **Jika GAGAL:** kohort 5 Desember 2026 **ditunda** dan dilaporkan ke
  Mr. Rush. README repo publik mengungkapkan bahwa kohort 2026-12-04
  memakai titik intraday untuk token yang terdampak. File kohort
  2026-12-04 **tidak diubah**. Cara menangani kohort berikutnya
  diputuskan Mr. Rush.
- **Jika LULUS:** hasil per token disimpan sebagai bukti
  (`POINT-VALUE-CHECK-2026-12-05.md`), dan kohort 5 Desember dicatat
  sesuai jadwal di bawah konvensi titik yang sama.

Label wajib yang menyertai setiap probabilitas tetap:
**skill model: tidak terbukti (BSS +0.002, CI95 melewati nol)**
