"""Demo serangan untuk presentasi. Jalankan saat mulai.py --simulator aktif.

python serangan.py sadap | ubah | ulang | palsu | blok
"""

import json
import secrets
import sys
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

import ascon
import paket

AKAR = Path(__file__).parent
NAIK = paket.topik("simulator", paket.NAIK)
TURUN = paket.topik("simulator", paket.TURUN)


def sambung(topik=None):
    """Penyerang hanya punya akses broker, tidak punya kunci Ascon."""
    dapat, siap, isi = threading.Event(), threading.Event(), []
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def tersambung(c, *_):
        if topik:
            c.subscribe(topik)
        siap.set()

    def pesan(c, u, m):
        isi.append(m.payload)
        dapat.set()

    c.on_connect, c.on_message = tersambung, pesan
    c.connect("127.0.0.1", 1883)
    c.loop_start()
    siap.wait(5)
    return c, dapat, isi


def tangkap():
    c, dapat, isi = sambung(NAIK)
    print("Menunggu satu paket dari colokan (maksimal 15 detik)...")
    if not dapat.wait(15):
        sys.exit("Tidak ada paket. Pastikan 'python mulai.py --simulator' berjalan.")
    return c, isi[0]


def kirim(c, topik, data):
    c.publish(topik, data, qos=1).wait_for_publish(5)
    c.loop_stop()


def sadap():
    _, p = tangkap()
    print("Yang terlihat penyadap:\n ", p.hex())
    tebakan = ascon.dekripsi(secrets.token_bytes(16), p[2:18], p[18:], bytes(p[:2]) + b"simulator")
    print("Dibuka dengan kunci tebakan:", tebakan or "GAGAL, isi tidak terbaca")


def ubah():
    c, p = tangkap()
    rusak = bytearray(p)
    rusak[25] ^= 1
    kirim(c, NAIK, bytes(rusak))
    print("Satu bit diubah lalu dikirim. Lihat 'Paket ditolak' di dashboard.")


def ulang():
    c, p = tangkap()
    kirim(c, NAIK, p)
    print("Paket asli dikirim ulang. Lihat 'Paket ditolak' di dashboard.")


def palsu():
    c, _, _ = sambung()
    p, _ = paket.Pengirim(secrets.token_bytes(16), "simulator", paket.TURUN, 2**32 - 1).buat(
        {"b": 1, "u": 1, "r": 0})
    kirim(c, TURUN, p)
    print("Perintah OFF palsu dikirim. Terminal mulai.py menampilkan 'perintah DITOLAK'.")


def blok():
    berkas = AKAR / "data/node2/rantai.jsonl"
    baris = berkas.read_text(encoding="utf-8").splitlines() if berkas.exists() else []
    for i in range(len(baris) - 1, -1, -1):
        b = json.loads(baris[i])
        for c in b["catatan"]:
            if "p" in c["data"]:
                lama, c["data"]["p"] = c["data"]["p"], 9999
                baris[i] = json.dumps(b)
                berkas.write_text("\n".join(baris) + "\n", encoding="utf-8")
                print(f"Blok {b['no']} di node2 diubah: daya {lama} W menjadi 9999 W. Lihat dashboard.")
                return
    sys.exit("Belum ada blok berisi data daya.")


if __name__ == "__main__":
    pilihan = {f.__name__: f for f in (sadap, ubah, ulang, palsu, blok)}
    if len(sys.argv) != 2 or sys.argv[1] not in pilihan:
        sys.exit(__doc__)
    pilihan[sys.argv[1]]()
