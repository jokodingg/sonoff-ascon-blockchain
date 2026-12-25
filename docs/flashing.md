# Memasang firmware tanpa membongkar colokan

**Baca dulu**

- Firmware ini sudah lolos kompilasi untuk ESP32-C3, tetapi **belum dicoba di S60TPF asli**.
  Firmware Liberator sendiri mencatat uji fisik pada S60TPG, versi UK dengan board yang sama.
- Kegagalan bisa membuat colokan harus dibuka atau rusak permanen. Garansi bisa hilang.
- **Jangan membuka casing saat tersambung listrik.** Bagian dalamnya bertegangan 220 V.
- Saat flashing, cabut semua beban dari colokan dan jangan putuskan listriknya.
- Setelah selesai, coba dulu dengan beban kecil seperti lampu.

## Tahap 1: ESPHome lewat Firmware Liberator

1. Tambahkan colokan ke aplikasi eWeLink dan pastikan bisa ON/OFF.
2. Sambungkan komputer ke Wi-Fi yang sama.
3. Jalankan perintah dari [README Firmware Liberator](https://github.com/adamsthws/firmware-liberator#lets-go).
   Pilih **Sonoff S60** dan **ESPHome**. Alat ini meminta akun eWeLink; akun khusus boleh dipakai.
   Ia juga mengirim laporan hasil; cara mematikannya ada di
   [dokumennya](https://github.com/adamsthws/firmware-liberator/blob/main/docs/what-the-tool-sends.md).
4. Simpan backup firmware asli yang dibuatnya.
5. Coba tombol fisik, lalu catat alamat IP colokan. **Jangan lanjut jika tombol atau relay bermasalah.**

## Tahap 2: firmware Ascon

1. Pasang ESPHome versi yang sudah diuji (perlu Git) di venv **terpisah**. Jangan digabung dengan
   `.venv`: ESPHome butuh paho-mqtt 1.6.1, sedangkan proyek ini memakai versi 2.

```bash
python3 -m venv .venv-esphome
```

```bash
.venv-esphome/bin/pip install esphome==2026.10.0
```

   Di Windows, ganti `.venv-esphome/bin/` dengan `.venv-esphome\Scripts\` di semua perintah.

2. Jika `firmware/secrets.yaml` belum ada, buat dengan:

```bash
python siapkan.py
```

3. Buka `firmware/secrets.yaml`. Isi nama dan sandi Wi-Fi (2,4 GHz), lalu pastikan `broker`
   adalah IP komputer Anda. Sandi Wi-Fi yang salah membuat colokan tidak bisa dijangkau lewat jaringan rumah.
4. Kompilasi dulu. Pertama kali cukup lama karena mengunduh alat kompilasi:

```bash
.venv-esphome/bin/esphome compile firmware/sonoff-s60.yaml
```

5. Pasang, ganti IP dengan milik colokan:

```bash
.venv-esphome/bin/esphome upload firmware/sonoff-s60.yaml --device 192.168.1.50
```

6. Jalankan `python mulai.py`. Izinkan Mosquitto di firewall. Colokan muncul di dashboard.

## Jika bermasalah

- **Tidak muncul di dashboard:** periksa IP `broker`, firewall port 1883, dan pastikan satu Wi-Fi.
  Di Linux, layanan Mosquitto bawaan hanya menerima koneksi lokal; matikan dengan
  `sudo systemctl stop mosquitto`, lalu ulangi `mulai.py`.
- **IP komputer berubah:** ubah `broker`, lalu ulangi langkah 4 dan 5. Lebih baik kunci IP di router.
- **Wi-Fi salah atau berganti:** colokan membuat Wi-Fi sendiri bernama `esphome-xxxxxx` setelah
  sekitar 90 detik. Sambungkan HP ke sana dan isi Wi-Fi yang benar.
- **Riwayat boot colokan terhapus** (misalnya kembali ke firmware Sonoff lalu flash ulang): gateway
  akan menolak paketnya sebagai paket lama. Hapus `rahasia/`, `data/`, dan `firmware/secrets.yaml`,
  jalankan `siapkan.py`, lalu flash ulang. Riwayat lama ikut hilang, jadi salin dulu bila perlu.
  Karena sandi OTA ikut berganti, simpan `ota_password` lama untuk flash ulang itu.
- **Kembali ke firmware Sonoff:** jalankan Firmware Liberator dengan `--replace-own-build`, siapkan
  `api_key` dari `secrets.yaml`, lalu ikuti pilihan kembali ke Sonoff. Jalur ini belum kami coba.

Saat Wi-Fi rumah mati, Wi-Fi darurat colokan terbuka tanpa sandi. Ini bawaan konfigurasi Firmware
Liberator, berguna untuk pemulihan, tetapi orang di dekatnya bisa mengubah pengaturan colokan saat itu.
