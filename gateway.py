"""Gateway: menerima paket MQTT, membuka Ascon, mencatat ke blockchain, menyajikan dashboard."""

import json
import logging
import sqlite3
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import paho.mqtt.client as mqtt
import requests
from flask import Flask, jsonify, request, send_file

import paket
import rantai

AKAR = Path(__file__).parent
JEDA_CATAT = 30  # detik antar blok untuk data rutin; ON/OFF dicatat segera


class Gateway:
    def __init__(self, cfg, alamat, data):
        self.kunci, self.alamat = cfg["kunci"], alamat
        self.alat = {n: bytes.fromhex(k) for n, k in cfg["alat"].items()}
        data.mkdir(parents=True, exist_ok=True)
        self.gembok = threading.RLock()
        self.db = sqlite3.connect(data / "gateway.db", check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS terakhir(alat TEXT PRIMARY KEY, boot INT, nomor INT);
            CREATE TABLE IF NOT EXISTS sesi(id INT PRIMARY KEY, boot INT);
            CREATE TABLE IF NOT EXISTS antre(urut INTEGER PRIMARY KEY, catatan TEXT);""")
        # Nomor sesi selalu naik, juga bila basis data terhapus (memakai jam sebagai dasar).
        lama = self.db.execute("SELECT boot FROM sesi").fetchone()
        self.sesi = max(int(time.time()), (lama[0] if lama else 0) + 1)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO sesi VALUES (0, ?)", (self.sesi,))
        self.pengirim = {n: paket.Pengirim(k, n, paket.TURUN, self.sesi) for n, k in self.alat.items()}
        self.kini, self.riwayat = {}, {n: deque(maxlen=60) for n in self.alat}
        self.tolakan, self.jumlah_tolak = deque(maxlen=20), 0
        self.contoh = None
        self.catat_segera = threading.Event()
        self.galat_catat = None
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.mqtt.on_connect = lambda c, *_: c.subscribe("ascon/+/naik")
        self.mqtt.on_message = lambda c, u, m: self.terima(m.topic, m.payload)

    # --- dari colokan ----------------------------------------------------
    def terima(self, topik, mentah):
        alat = topik.split("/")[1]
        try:
            if alat not in self.alat:
                raise ValueError("alat tidak dikenal")
            boot, nomor, isi = paket.buka(self.alat[alat], alat, paket.NAIK, mentah)
            with self.gembok:
                akhir = self.db.execute("SELECT boot, nomor FROM terakhir WHERE alat=?", (alat,)).fetchone()
                if akhir and (boot, nomor) <= akhir:
                    raise ValueError("paket lama diputar ulang")
                data = {k: isi[k] for k in ("v", "i", "p", "e", "r", "c")}
                sekarang = int(time.time())
                lama = self.kini.get(alat)
                berubah = not lama or lama["r"] != isi["r"]
                jenis = "relay" if berubah or isi["c"] != "berkala" else "data"
                with self.db:  # nomor terakhir dan antrean tersimpan bersama
                    self.db.execute("INSERT OR REPLACE INTO terakhir VALUES (?,?,?)", (alat, boot, nomor))
                    self._antre(f"{alat}:{boot}:{nomor}", jenis, {"alat": alat, **data}, sekarang)
                self.kini[alat] = {**isi, "boot": boot, "nomor": nomor, "waktu": sekarang}
                self.riwayat[alat].append([sekarang, isi["p"]])
                self.contoh = {"alat": alat, "terkirim": mentah.hex(), "asli": isi}
        except (ValueError, KeyError, TypeError) as e:
            alasan = str(e) if type(e) is ValueError else "isi paket tidak lengkap"
            with self.gembok:
                self.jumlah_tolak += 1
                self.tolakan.appendleft({"waktu": int(time.time()), "alat": alat[:40], "alasan": alasan})
            return
        if jenis == "relay":
            self.catat_segera.set()

    def _antre(self, id_, jenis, data, waktu):
        c = {"id": id_, "waktu": waktu, "jenis": jenis, "data": data}
        c["ttd"] = rantai.tanda_tangan(self.kunci, rantai.pesan_catatan(c))
        self.db.execute("INSERT INTO antre(catatan) VALUES (?)", (json.dumps(c),))

    # --- ke colokan ------------------------------------------------------
    def perintah(self, alat, nyala):
        """None jika perintah terkirim. Relay baru dianggap berubah setelah colokan menjawab."""
        with self.gembok:
            k = self.kini.get(alat)
            if not k or time.time() - k["waktu"] > 25:
                return "Colokan sedang tidak terhubung."
            if not self.mqtt.is_connected():
                return "Broker MQTT sedang tidak terhubung."
            isi, nomor = self.pengirim[alat].buat({"b": k["boot"], "u": k["up"], "r": int(nyala)})
            with self.db:
                self._antre(f"gateway:{self.sesi}:{nomor}:{alat}", "perintah",
                            {"alat": alat, "r": int(nyala)}, int(time.time()))
        self.mqtt.publish(paket.topik(alat, paket.TURUN), isi)
        return None

    # --- ke blockchain ---------------------------------------------------
    def catat(self):
        """Mengirim antrean ke node pertama yang berhasil. Yang gagal tetap di antrean."""
        while True:
            with self.gembok:
                baris = self.db.execute("SELECT urut, catatan FROM antre ORDER BY urut LIMIT ?",
                                        (rantai.MAKS_CATATAN,)).fetchall()
            if not baris:
                self.galat_catat = None
                return True
            for nama, url in self.alamat.items():
                try:
                    r = requests.post(url + "/catat", json=[json.loads(c) for _, c in baris], timeout=20)
                    if r.ok:
                        break
                    self.galat_catat = r.json().get("galat")
                except (requests.RequestException, ValueError):
                    self.galat_catat = f"{nama} tidak menjawab"
            else:
                return False
            with self.gembok, self.db:
                self.db.execute("DELETE FROM antre WHERE urut <= ?", (baris[-1][0],))

    def putaran_catat(self):
        while True:
            self.catat_segera.wait(JEDA_CATAT)
            self.catat_segera.clear()
            try:
                if not self.catat():
                    time.sleep(3)
                    self.catat_segera.set()
            except Exception:
                logging.exception("pencatatan gagal")
                time.sleep(3)

    def node(self):
        def satu(url):
            try:
                s = requests.get(url + "/status", timeout=1.5).json()
                s.pop("suara", None)
                s["blok"] = requests.get(url + "/blok", params={"dari": max(0, s["tinggi"] - 5)},
                                         timeout=1.5).json()
                return s
            except (requests.RequestException, ValueError):
                return None
        with ThreadPoolExecutor(len(self.alamat)) as kolam:
            return dict(zip(self.alamat, kolam.map(satu, self.alamat.values())))

    def keadaan(self):
        with self.gembok:
            hasil = {"sekarang": int(time.time()), "mqtt": self.mqtt.is_connected(),
                     "alat": {n: {**k, "riwayat": list(self.riwayat[n])} for n, k in self.kini.items()},
                     "tolakan": list(self.tolakan), "jumlah_tolak": self.jumlah_tolak,
                     "contoh": self.contoh, "galat_catat": self.galat_catat,
                     "antre": self.db.execute("SELECT COUNT(*) FROM antre").fetchone()[0]}
        return {**hasil, "node": self.node()}


def buat_aplikasi(gw):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10_000

    @app.before_request
    def hanya_dari_dashboard():
        # Situs lain di browser yang sama tidak boleh menekan tombol colokan.
        if request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            return jsonify(galat="Buka lewat http://127.0.0.1:8000"), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(galat="Permintaan harus JSON"), 415

    @app.get("/")
    def halaman():
        return send_file(AKAR / "dashboard.html")

    @app.get("/api/keadaan")
    def keadaan():
        return jsonify(gw.keadaan())

    @app.post("/api/relay")
    def relay():
        isi = request.get_json()
        if isi.get("alat") not in gw.alat or not isinstance(isi.get("nyala"), bool):
            return jsonify(galat="Permintaan salah"), 400
        galat = gw.perintah(isi["alat"], isi["nyala"])
        return (jsonify(galat=galat), 503) if galat else jsonify(ok=True)

    @app.post("/api/perbaiki")
    def perbaiki():
        nama = request.get_json().get("node")
        if nama not in gw.alamat:
            return jsonify(galat="Node tidak dikenal"), 400
        try:
            requests.post(f"{gw.alamat[nama]}/perbaiki", timeout=20)
        except requests.RequestException:
            return jsonify(galat=f"{nama} tidak menjawab"), 503
        return jsonify(ok=True)

    return app


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    cfg = json.loads((AKAR / "rahasia/gateway.json").read_text())
    alamat = json.loads((AKAR / "rahasia/publik.json").read_text())["alamat"]
    gw = Gateway(cfg, alamat, AKAR / "data")
    gw.mqtt.connect_async(cfg["broker"], cfg.get("port", 1883))
    gw.mqtt.loop_start()
    threading.Thread(target=gw.putaran_catat, daemon=True).start()
    print("[gateway] dashboard: http://127.0.0.1:8000", flush=True)
    buat_aplikasi(gw).run(host="127.0.0.1", port=8000, threaded=True)
