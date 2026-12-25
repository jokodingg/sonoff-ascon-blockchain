"""Colokan tiruan: mengikuti aturan paket yang sama dengan firmware asli."""

import json
import random
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt

import paket

AKAR = Path(__file__).parent


class Simulator:
    def __init__(self, kunci, broker, data, port=1883, alat="simulator"):
        self.kunci, self.alat = kunci, alat
        data.mkdir(parents=True, exist_ok=True)
        berkas = data / f"{alat}.boot"
        self.boot = int(berkas.read_text()) + 1 if berkas.exists() else 1
        berkas.write_text(str(self.boot))
        self.mulai, self.nyala, self.energi = time.monotonic(), True, 0.0
        self.urutan, self.lama = (0, 0), 0
        self.gembok = threading.RLock()
        self.pengirim = paket.Pengirim(kunci, alat, paket.NAIK, self.boot)
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.mqtt.on_connect = self._tersambung
        self.mqtt.on_message = lambda c, u, m: self.perintah(m.payload)
        self.mqtt.connect_async(broker, port)

    def _tersambung(self, c, *_):
        c.subscribe(paket.topik(self.alat, paket.TURUN))
        self.lapor("boot")

    def lapor(self, sebab):
        with self.gembok:
            v = round(random.gauss(221, 0.8), 1)
            p = round(random.gauss(48, 1.2), 1) if self.nyala else 0.0
            self.energi += p * 10 / 3600
            isi = {"up": int(time.monotonic() - self.mulai), "v": v, "i": round(p / v, 3), "p": p,
                   "e": round(self.energi / 1000, 4), "r": int(self.nyala), "c": sebab, "us": self.lama}
            t = time.perf_counter()
            pesan, _ = self.pengirim.buat(isi)
            self.lama = int((time.perf_counter() - t) * 1e6)
            self.mqtt.publish(paket.topik(self.alat, paket.NAIK), pesan)

    def perintah(self, mentah):
        """Aturan yang sama dengan PenjagaPerintah di firmware."""
        try:
            sesi, nomor, isi = paket.buka(self.kunci, self.alat, paket.TURUN, mentah)
            if (sesi, nomor) <= self.urutan:
                raise ValueError("perintah lama diputar ulang")
            self.urutan = (sesi, nomor)
            umur = int(time.monotonic() - self.mulai) - isi["u"]
            if isi["b"] != self.boot or not 0 <= umur <= 30:
                raise ValueError("perintah kedaluwarsa")
        except (ValueError, KeyError) as e:
            print(f"[{self.alat}] perintah DITOLAK: {e}", flush=True)
            return False
        self.nyala = bool(isi["r"])
        print(f"[{self.alat}] relay {'ON' if self.nyala else 'OFF'}", flush=True)
        self.lapor("perintah")
        return True


if __name__ == "__main__":
    cfg = json.loads((AKAR / "rahasia/gateway.json").read_text())
    s = Simulator(bytes.fromhex(cfg["alat"]["simulator"]), cfg["broker"], AKAR / "data", cfg.get("port", 1883))
    s.mqtt.loop_start()
    print(f"[simulator] menyala, boot ke-{s.boot}", flush=True)
    while True:
        time.sleep(10)
        s.lapor("berkala")
