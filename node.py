"""Satu node blockchain. Jalankan tiga: python node.py node1 (node2, node3)."""

import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from flask import Flask, jsonify, request

import rantai

AKAR = Path(__file__).parent


class Node:
    def __init__(self, nama, kunci, publik, alamat, folder):
        self.nama, self.kunci, self.publik = nama, kunci, publik
        self.tetangga = {n: u for n, u in alamat.items() if n != nama}
        folder.mkdir(parents=True, exist_ok=True)
        self.berkas = folder / "rantai.jsonl"   # satu baris = satu blok
        self.berkas_suara = folder / "suara.json"
        self.gembok = threading.RLock()         # melindungi rantai dan suara
        self.gembok_usul = threading.Lock()     # satu usulan pada satu waktu
        self.awal = rantai.blok_awal(publik)
        self.baris, self.blok, self.ids = [], [self.awal], [set()]
        self.semua_id = set()
        self.rusak, self.cap = None, None
        self.suara = json.loads(self.berkas_suara.read_text()) if self.berkas_suara.exists() else None
        self.berkas.touch()
        self.baca()

    # --- penyimpanan -----------------------------------------------------
    def baca(self):
        """Membaca ulang berkas; hanya baris yang berubah yang diperiksa lagi."""
        with self.gembok:
            st = self.berkas.stat()
            cap = (st.st_mtime_ns, st.st_size)
            if cap == self.cap:
                return
            baris = self.berkas.read_bytes().splitlines()
            sama = 0
            batas = min(len(baris), len(self.baris))
            while sama < batas and baris[sama] == self.baris[sama]:
                sama += 1
            self._potong(sama)
            self.rusak = None
            for teks in baris[sama:]:
                try:
                    blok = json.loads(teks)
                    alasan = self._periksa(blok)
                except (ValueError, RecursionError):
                    alasan = "berkas tidak terbaca"
                if alasan:
                    self.rusak = {"no": len(self.blok), "alasan": alasan}
                    break
                self._pasang(blok, teks)
            self.cap = cap

    def _potong(self, n):
        for ids in self.ids[n + 1:]:
            self.semua_id -= ids
        del self.baris[n:], self.blok[n + 1:], self.ids[n + 1:]

    def _pasang(self, blok, teks):
        ids = {c["id"] for c in blok["catatan"]}
        self.baris.append(teks)
        self.blok.append(blok)
        self.ids.append(ids)
        self.semua_id |= ids

    def _periksa(self, blok, min_ttd=rantai.MIN_TTD):
        alasan = rantai.periksa(blok, self.blok[-1], self.publik, min_ttd)
        if not alasan and any(c["id"] in self.semua_id for c in blok["catatan"]):
            alasan = "catatan sudah pernah dicatat"
        return alasan

    def tambah(self, blok):
        """Menyimpan blok yang sudah disetujui minimal dua node."""
        with self.gembok:
            self.baca()
            if self.rusak or blok.get("no") != len(self.blok):
                return False
            if self._periksa(blok):
                return False
            teks = rantai.teks_baku(blok)
            with open(self.berkas, "ab") as f:
                f.write(teks + b"\n")
                f.flush()
                os.fsync(f.fileno())
            self._pasang(blok, teks)
            st = self.berkas.stat()
            self.cap = (st.st_mtime_ns, st.st_size)
            return True

    def _pilih(self, blok):
        """Menandatangani blok. Pilihan disimpan dulu, agar tak pernah memilih dua."""
        self.suara = blok
        sementara = self.berkas_suara.with_suffix(".tmp")
        with open(sementara, "wb") as f:
            f.write(rantai.teks_baku(blok))
            f.flush()
            os.fsync(f.fileno())
        os.replace(sementara, self.berkas_suara)
        return rantai.tanda_tangan(self.kunci, rantai.pesan_blok(blok["hash"]))

    def suara_aktif(self):
        return self.suara if self.suara and self.suara["no"] == len(self.blok) else None

    # --- kesepakatan -----------------------------------------------------
    def status(self):
        with self.gembok:
            self.baca()
            return {"nama": self.nama, "tinggi": len(self.blok) - 1, "ujung": self.blok[-1]["hash"],
                    "sah": self.rusak is None, "rusak": self.rusak, "suara": self.suara_aktif()}

    def _tanya(self, jalur, isi=None, metode="POST"):
        """Bertanya ke semua tetangga bersamaan; yang mati dilewati."""
        def satu(url):
            try:
                r = requests.request(metode, url + jalur, json=isi, timeout=3)
                return r.json() if r.ok else None
            except (requests.RequestException, ValueError):
                return None
        with ThreadPoolExecutor(max(1, len(self.tetangga))) as kolam:
            jawab = kolam.map(satu, self.tetangga.values())
            return {n: j for n, j in zip(self.tetangga, jawab) if j is not None}

    def sinkron(self, status=None, perbaiki=False):
        """Mengejar ketertinggalan. `perbaiki` membuang blok rusak lebih dulu."""
        if perbaiki:
            with self.gembok:
                self.baca()
                if self.rusak:
                    self.berkas.write_bytes(b"".join(b + b"\n" for b in self.baris))
                    self.cap = None
                    self.baca()
        status = status or self._tanya("/status", metode="GET")
        for nama, s in sorted(status.items(), key=lambda x: -x[1]["tinggi"]):
            while not self.rusak and len(self.blok) - 1 < s["tinggi"]:
                try:
                    baru = requests.get(f"{self.tetangga[nama]}/blok",
                                        params={"dari": len(self.blok)}, timeout=5).json()
                except (requests.RequestException, ValueError):
                    break
                if not baru or not all(self.tambah(b) for b in baru):
                    break
        return status

    def pilih(self, blok):
        """Permintaan suara dari node lain."""
        if isinstance(blok.get("no"), int) and blok["no"] > len(self.blok):
            self.sinkron()
        with self.gembok:
            self.baca()
            if self.rusak:
                return {"tolak": "rantai node ini rusak"}
            alasan = self._periksa(blok, min_ttd=1)
            if not alasan and blok["waktu"] > time.time() + 60:
                alasan = "waktu blok di masa depan"
            if alasan:
                return {"tolak": alasan}
            aktif = self.suara_aktif()
            if aktif and aktif["hash"] != blok["hash"]:
                return {"tolak": "sudah memilih blok lain"}
            return {"ttd": self._pilih(blok)}

    def usul(self, catatan):
        """Membuat blok dari catatan baru dan meminta persetujuan. None jika berhasil."""
        if not all(rantai.catatan_sah(c, self.publik) for c in catatan):
            return "catatan bukan dari gateway"
        with self.gembok_usul:
            for _ in range(3):
                self.baca()
                if self.rusak:
                    return f"rantai {self.nama} rusak di blok {self.rusak['no']}"
                status = self.sinkron()
                with self.gembok:
                    # Usulan yang sempat terputus diselesaikan dulu, bukan ditimpa.
                    blok = self.suara_aktif() or next(
                        (s["suara"] for s in status.values()
                         if s.get("suara") and not self._periksa(s["suara"], 1)), None)
                    if not blok:
                        baru = [c for c in catatan if c["id"] not in self.semua_id]
                        if not baru:
                            return None
                        ujung = self.blok[-1]
                        blok = {"no": ujung["no"] + 1, "waktu": max(int(time.time()), ujung["waktu"]),
                                "sebelumnya": ujung["hash"], "catatan": baru, "pengusul": self.nama}
                        blok["hash"] = rantai.hash_blok(blok)
                        blok["ttd"] = {self.nama: rantai.tanda_tangan(
                            self.kunci, rantai.pesan_blok(blok["hash"]))}
                    blok = {**blok, "ttd": dict(blok["ttd"])}
                    blok["ttd"][self.nama] = self._pilih(blok)
                for nama, j in self._tanya("/pilih", blok).items():
                    if "ttd" in j:
                        blok["ttd"][nama] = j["ttd"]
                if not self.tambah(blok):
                    return "persetujuan node kurang dari 2"
                self._tanya("/simpan", blok)
                if all(c["id"] in self.semua_id for c in catatan):
                    return None
        return "belum semua catatan tersimpan"


def buat_aplikasi(node):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1_000_000

    @app.get("/status")
    def status():
        return jsonify(node.status())

    @app.get("/blok")
    def blok():
        dari = max(0, request.args.get("dari", 0, int))
        with node.gembok:
            node.baca()
            return jsonify(node.blok[dari:dari + 100])

    @app.post("/catat")
    def catat():
        catatan = request.get_json()
        if not isinstance(catatan, list) or not 1 <= len(catatan) <= rantai.MAKS_CATATAN:
            return jsonify(galat="harus 1 sampai 50 catatan"), 400
        galat = node.usul(catatan)
        return (jsonify(galat=galat), 503) if galat else jsonify(node.status())

    @app.post("/pilih")
    def pilih():
        return jsonify(node.pilih(request.get_json()))

    @app.post("/simpan")
    def simpan():
        blok = request.get_json()
        if not node.tambah(blok) and blok.get("no", 0) > len(node.blok):
            node.sinkron()
        return jsonify(ok=True)

    @app.post("/perbaiki")
    def perbaiki():
        node.sinkron(perbaiki=True)
        return jsonify(node.status())

    return app


def muat(nama, rahasia=AKAR / "rahasia", data=AKAR / "data"):
    publik = json.loads((rahasia / "publik.json").read_text())
    kunci = (rahasia / f"{nama}.key").read_text().strip()
    return Node(nama, kunci, publik["kunci"], publik["alamat"], data / nama), publik["alamat"][nama]


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    node, alamat = muat(sys.argv[1])

    def berkala():
        while True:
            time.sleep(5)
            try:
                node.baca()
                if not node.rusak:
                    node.sinkron()
            except Exception:
                logging.exception("sinkronisasi gagal")

    threading.Thread(target=berkala, daemon=True).start()
    host, port = alamat.removeprefix("http://").rsplit(":", 1)
    print(f"[{node.nama}] {alamat}, tinggi {node.status()['tinggi']}", flush=True)
    buat_aplikasi(node).run(host=host, port=int(port), threaded=True)
