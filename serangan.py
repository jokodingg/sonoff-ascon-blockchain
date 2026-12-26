import json
import secrets
import sys
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

import ascon
import paket

AKAR = Path(__file__).parent
ALAT = sys.argv[2] if len(sys.argv) > 2 else None  # kosong: colokan pertama yang mengirim data


def sambung(topik=None):
    dapat, siap, isi = threading.Event(), threading.Event(), []
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def tersambung(c, *_):
        if topik:
            c.subscribe(topik)
        siap.set()

    def pesan(c, u, m):
        isi.append((m.topic.split("/")[1], m.payload))
        dapat.set()

    c.on_connect, c.on_message = tersambung, pesan
    c.connect("127.0.0.1", 1883)
    c.loop_start()
    siap.wait(5)
    return c, dapat, isi


def tangkap():
    c, dapat, isi = sambung(paket.topik(ALAT or "+", paket.NAIK))
    print("Menunggu satu paket dari colokan (maksimal 15 detik)...")
    if not dapat.wait(15):
        sys.exit("Tidak ada paket. Pastikan mulai.py berjalan dan colokan terhubung di dashboard.")
    alat, p = isi[0]
    print(f"Sasaran: {alat}")
    return c, alat, p


def kirim(c, topik, data):
    c.publish(topik, data, qos=1).wait_for_publish(5)
    c.loop_stop()


def sadap():
    _, alat, p = tangkap()
    print("Yang terlihat penyadap:\n ", p.hex())
    tebakan = ascon.dekripsi(secrets.token_bytes(16), p[2:18], p[18:], bytes(p[:2]) + alat.encode())
    print("Dibuka dengan kunci tebakan:", tebakan or "GAGAL, isi tidak terbaca")


def ubah():
    c, alat, p = tangkap()
    rusak = bytearray(p)
    rusak[25] ^= 1
    kirim(c, paket.topik(alat, paket.NAIK), bytes(rusak))
    print("Satu bit diubah lalu dikirim. Lihat 'Paket ditolak' di dashboard.")


def ulang():
    c, alat, p = tangkap()
    kirim(c, paket.topik(alat, paket.NAIK), p)
    print("Paket asli dikirim ulang. Lihat 'Paket ditolak' di dashboard.")


def palsu():
    c, alat, _ = tangkap()
    p, _ = paket.Pengirim(secrets.token_bytes(16), alat, paket.TURUN, 2**32 - 1).buat(
        {"b": 1, "u": 1, "r": 0})
    kirim(c, paket.topik(alat, paket.TURUN), p)
    print("Perintah OFF palsu dikirim. Colokan menolaknya: status relay di dashboard tidak berubah.")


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
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in pilihan:
        sys.exit("Pemakaian: python serangan.py sadap | ubah | ulang | palsu | blok [nama colokan]")
    pilihan[sys.argv[1]]()
