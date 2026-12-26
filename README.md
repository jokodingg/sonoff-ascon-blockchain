# sonoff-ascon-blockchain

Pengamanan data smart plug Sonoff S60TPF dengan Ascon, MQTT, dan blockchain berbasis Ascon-Hash256.
Colokan tetap dipakai seperti biasa.

```
S60TPF ──Ascon──> Mosquitto (MQTT) ──> gateway.py ──> 3 node blockchain
   ^────────── perintah ON/OFF (Ascon) ─────┘ └──> dashboard
```

> Ascon mengamankan data **saat dikirim**. Blockchain menjaga riwayatnya **setelah disimpan**.

## Tampilan dashboard

Foto diambil dengan simulator, bukan colokan asli.

**Keadaan normal:** ketiga node menyimpan blok yang sama.

![Dashboard saat colokan menyala dan ketiga node sepakat](docs/gambar/dashboard.png)

**Setelah `serangan.py ubah` dan `serangan.py blok`:** paket yang diubah ditolak, dan perubahan riwayat di node2 terdeteksi.

![Dashboard saat blok 5 di node2 tidak sah dan satu paket ditolak](docs/gambar/dashboard-diubah.png)

## Persiapan

1. Pasang Python 3.12, 3.13, atau 3.14 (dibutuhkan ESPHome).
2. Pasang Mosquitto: Windows dari <https://mosquitto.org/download/>, macOS `brew install mosquitto`,
   Linux `sudo apt install mosquitto`.
3. Di folder ini:

```bash
python -m venv .venv
```

Aktifkan: Windows `.venv\Scripts\activate`, macOS/Linux `source .venv/bin/activate`. Lalu:

```bash
pip install -r requirements.txt
```

## Jalankan tanpa colokan asli

```bash
python mulai.py --simulator
```

Buka <http://127.0.0.1:8000>. Berhenti dengan Ctrl+C. Untuk colokan asli,
lihat bagian berikut.

## Flashing ke colokan asli

Lewat Wi-Fi, tanpa membongkar colokan. Panduan lengkap dan solusi masalah: [docs/flashing.md](docs/flashing.md).

> **Peringatan:** firmware ini sudah lolos kompilasi, tetapi belum dicoba di S60TPF asli. Kegagalan bisa
> merusak colokan permanen dan menghanguskan garansi. Jangan membuka casing saat tersambung listrik (220 V).
> Cabut semua beban dan jangan putuskan listrik selama flashing.

**Tahap 1: ESPHome lewat Firmware Liberator**

1. Tambahkan colokan ke aplikasi eWeLink dan pastikan bisa ON/OFF.
2. Sambungkan komputer ke Wi-Fi yang sama, lalu jalankan perintah dari
   [README Firmware Liberator](https://github.com/adamsthws/firmware-liberator#lets-go).
3. Pilih **Sonoff S60**, lalu **ESPHome**. Simpan backup firmware asli.
4. Coba tombol dan relay, lalu catat alamat IP colokan. Jangan lanjut jika ada yang bermasalah.

**Tahap 2: firmware Ascon**

1. Pasang ESPHome (perlu Git) di venv **terpisah**, karena versi paho-mqtt-nya bentrok dengan `.venv`:

```bash
python3 -m venv .venv-esphome
.venv-esphome/bin/pip install esphome==2026.10.0
```

   Di Windows, ganti `.venv-esphome/bin/` dengan `.venv-esphome\Scripts\` di semua perintah.

2. Jika `firmware/secrets.yaml` belum ada, jalankan `python siapkan.py`.
3. Di `firmware/secrets.yaml`, isi `wifi_ssid` dan `wifi_password` (Wi-Fi 2,4 GHz). Pastikan `broker`
   adalah IP komputer yang menjalankan `mulai.py`.
4. Kompilasi, lalu pasang. Ganti IP contoh dengan IP colokan:

```bash
.venv-esphome/bin/esphome compile firmware/sonoff-s60.yaml
.venv-esphome/bin/esphome upload firmware/sonoff-s60.yaml --device 192.168.1.50
```

5. Dengan `.venv` aktif, jalankan `python mulai.py` dan izinkan Mosquitto di firewall. Colokan muncul di dashboard sebagai `s60tpf`.
   Coba dulu dengan beban kecil seperti lampu.

Setelah flashing, jangan hapus `rahasia/` atau `firmware/secrets.yaml`: kuncinya harus cocok dengan colokan.

## Demo presentasi

Jalankan di terminal kedua (dengan `.venv` aktif) saat `mulai.py` berjalan, dengan colokan asli atau simulator.
Sasarannya colokan pertama yang mengirim data; untuk memilih, tambahkan namanya, misalnya
`python serangan.py ubah s60tpf`.

| Perintah | Yang ditunjukkan |
|---|---|
| `python serangan.py sadap` | Penyadap hanya melihat data acak |
| `python serangan.py ubah` | Satu bit diubah, paket ditolak |
| `python serangan.py ulang` | Paket lama dikirim ulang, ditolak |
| `python serangan.py palsu` | Perintah OFF palsu ditolak colokan |
| `python serangan.py blok` | Riwayat di node2 diubah, langsung ketahuan |
| `python ukur.py` | Angka ukuran dan kecepatan untuk laporan |

## Isi folder

| Berkas | Fungsi |
|---|---|
| `ascon.py` | Ascon-AEAD128 dan Ascon-Hash256 |
| `paket.py` | Format paket MQTT terenkripsi |
| `rantai.py` | Aturan blok, hash, dan tanda tangan |
| `node.py` | Satu node dan cara tiga node bersepakat |
| `gateway.py`, `dashboard.html` | Penghubung MQTT ke blockchain, dan tampilannya |
| `simulator.py` | Colokan tiruan |
| `firmware/` | Firmware colokan (ESPHome + ascon-c resmi) |

Penjelasan konsep dan contoh pertanyaan dosen: [docs/penjelasan.md](docs/penjelasan.md).

## Uji

```bash
pip install pytest
```

```bash
pytest
```

`rahasia/` dan `firmware/secrets.yaml` berisi kunci. Keduanya sudah diabaikan Git; jangan dibagikan.
