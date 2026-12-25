# sonoff-ascon-blockchain

Pengamanan data smart plug Sonoff S60TPF dengan Ascon, MQTT, dan blockchain berbasis Ascon-Hash256.
Colokan tetap dipakai seperti biasa.

```
S60TPF ──Ascon──> Mosquitto (MQTT) ──> gateway.py ──> 3 node blockchain
   ^────────── perintah ON/OFF (Ascon) ─────┘ └──> dashboard
```

> Ascon mengamankan data **saat dikirim**. Blockchain menjaga riwayatnya **setelah disimpan**.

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

Buka <http://127.0.0.1:8000>. Berhenti dengan Ctrl+C. Untuk colokan asli, ikuti
[docs/flashing.md](docs/flashing.md), lalu jalankan `python mulai.py`.

## Demo presentasi

Jalankan di terminal kedua saat simulator aktif:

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
