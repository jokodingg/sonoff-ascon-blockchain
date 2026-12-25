"""Membuat semua kunci. Jalankan sekali: python siapkan.py"""

import base64
import json
import os
import secrets
import socket
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

AKAR = Path(__file__).parent
ALAT = ("s60tpf", "simulator")


def kunci_baru():
    k = Ed25519PrivateKey.generate()
    return k.private_bytes_raw().hex(), k.public_key().public_bytes_raw().hex()


def ip_lokal():
    """Alamat komputer ini di Wi-Fi. Tidak mengirim data apa pun."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "192.168.1.10"


def tulis(berkas, teks):
    berkas.write_text(teks, encoding="utf-8")
    os.chmod(berkas, 0o600)


def siapkan(akar=AKAR):
    r = akar / "rahasia"
    if r.exists():
        raise SystemExit("Folder rahasia/ sudah ada, tidak diubah. Hapus rahasia/ dan data/ "
                         "bersama-sama hanya jika ingin mulai dari nol.")
    r.mkdir()
    node = {}
    for i in (1, 2, 3):
        privat, node[f"node{i}"] = kunci_baru()
        tulis(r / f"node{i}.key", privat)
    privat, gateway = kunci_baru()
    alat = {a: secrets.token_hex(16) for a in ALAT}
    alamat = {f"node{i}": f"http://127.0.0.1:500{i}" for i in (1, 2, 3)}
    tulis(r / "gateway.json", json.dumps({"kunci": privat, "alat": alat, "broker": "127.0.0.1"}, indent=2))
    tulis(r / "publik.json", json.dumps({"kunci": {"gateway": gateway, "node": node},
                                         "alamat": alamat}, indent=2))
    fw = akar / "firmware"
    fw.mkdir(exist_ok=True)
    b64 = base64.b64encode(secrets.token_bytes(32)).decode()
    tulis(fw / "secrets.yaml", f'''# RAHASIA: jangan diunggah atau dibagikan.
wifi_ssid: "GANTI_NAMA_WIFI"
wifi_password: "GANTI_SANDI_WIFI"
# Alamat IP komputer yang menjalankan mulai.py
broker: "{ip_lokal()}"
ascon_key: "{alat['s60tpf']}"
api_key: "{b64}"
ota_password: "{secrets.token_hex(16)}"
''')


if __name__ == "__main__":
    siapkan()
    print("Selesai. Kunci ada di rahasia/ dan firmware/secrets.yaml. Jangan dibagikan.")
