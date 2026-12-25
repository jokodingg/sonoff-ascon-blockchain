"""Pengukuran untuk laporan: python ukur.py"""

import json
import statistics
import time

import ascon
import paket

ISI = {"up": 86400, "v": 221.3, "i": 0.217, "p": 48.1, "e": 12.3456, "r": 1, "c": "berkala", "us": 250}


def waktu(f, n=300):
    hasil = []
    for _ in range(n):
        t = time.perf_counter()
        f()
        hasil.append((time.perf_counter() - t) * 1e6)
    return statistics.median(hasil)


if __name__ == "__main__":
    k = bytes(range(16))
    polos = json.dumps(ISI, separators=(",", ":")).encode()
    p, _ = paket.Pengirim(k, "s60tpf", paket.NAIK, 1).buat(ISI)
    kirim = paket.Pengirim(k, "s60tpf", paket.NAIK, 1)
    print(f"Ukuran data tanpa enkripsi : {len(polos)} byte")
    print(f"Ukuran paket Ascon         : {len(p)} byte (+{len(p) - len(polos)}: 2 kepala, 16 nonce, 16 tag)")
    print(f"Enkripsi (Python)          : {waktu(lambda: kirim.buat(ISI)):.0f} mikrodetik")
    print(f"Dekripsi (Python)          : {waktu(lambda: paket.buka(k, 's60tpf', paket.NAIK, p)):.0f} mikrodetik")
    print(f"Ascon-Hash256, 1 KB        : {waktu(lambda: ascon.hash256(bytes(1024)), 100):.0f} mikrodetik")
    print("Waktu enkripsi di colokan asli tampil di dashboard.")
