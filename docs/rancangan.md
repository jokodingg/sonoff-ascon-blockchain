# Rancangan: colokan Sonoff S60TPF + Ascon + MQTT + blockchain

**Tujuan.** Proyek UAS Blockchain. Colokan tetap dipakai biasa; datanya dienkripsi
Ascon, dikirim lewat MQTT, lalu riwayatnya dicatat di blockchain buatan sendiri.

**Pendekatan.** Dipilih blockchain sendiri dengan Ascon-Hash256, bukan Ethereum lokal:
lebih mudah dijelaskan dan Ascon dipakai di dua tempat. Kekurangannya: skala belajar.

**Bukan tujuan.** Uang kripto, mining, dan jaringan publik.

## Paket MQTT

`versi(1) | arah(1) | nonce(16) | ciphertext | tag(16)`, topik `ascon/<alat>/naik` dan `/turun`.

- Nonce: `arah(1) | acak per boot(7) | nomor boot(4) | nomor pesan(4)`; tidak boleh berulang.
- Data terikat (AAD): `versi | arah | nama alat`.
- Gateway menolak pasangan (boot, nomor) yang tidak lebih baru dari yang terakhir.
- Perintah memuat nomor boot dan uptime alat; kedaluwarsa setelah 30 detik.

## Blockchain

- 3 node. Blok sah jika ditandatangani (Ed25519) minimal 2 node.
- Hash blok: Ascon-Hash256 atas isi blok, termasuk hash blok sebelumnya.
- Setiap catatan ditandatangani gateway, jadi node tidak bisa mengarang data.
- Node mengunci suaranya di disk: tidak pernah menandatangani dua blok berbeda di nomor sama.
- Batas: tahan satu node mati atau datanya diubah, bukan satu node yang sengaja curang
  dengan kuncinya sendiri bersama node lain (itu perlu minimal 4 node).

## Yang harus tetap benar di colokan

- Tombol, relay, meter, dan pemutus beban lebih tidak bergantung pada Wi-Fi atau MQTT.
- MQTT atau Wi-Fi putus tidak boleh me-restart alat.
- Tidak ada entitas ESPHome yang terkirim tanpa enkripsi lewat MQTT.

## Urutan kerja dan uji

1. Ascon Python: cocok dengan semua vektor uji resmi.
2. Paket: ubah satu bit, putar ulang, dan salah alat harus ditolak; cocok dengan versi C.
3. Blockchain: rusak, putus, ganda, dan node mati.
4. Gateway, simulator, dashboard, dan skrip serangan: uji ujung ke ujung.
5. Firmware: kompilasi untuk ESP32-C3 dan muat di slot 1984 KB.
