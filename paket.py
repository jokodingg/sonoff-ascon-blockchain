"""Format paket MQTT terenkripsi. Versi C++-nya: firmware/components/ascon_plug/paket.h"""

import json
import secrets
import threading

import ascon

VERSI = 1
NAIK = 1   # colokan -> gateway
TURUN = 2  # gateway -> colokan
MAKS = 512


def topik(alat, arah):
    return f"ascon/{alat}/{'naik' if arah == NAIK else 'turun'}"


def _ad(arah, alat):
    return bytes([VERSI, arah]) + alat.encode()


class Pengirim:
    """Membuat paket dengan nonce yang tidak pernah berulang."""

    def __init__(self, kunci, alat, arah, boot):
        self.kunci, self.alat, self.arah, self.boot = kunci, alat, arah, boot
        self.acak = secrets.token_bytes(7)
        self.nomor = 0
        self._kunci_utas = threading.Lock()

    def buat(self, isi):
        with self._kunci_utas:
            self.nomor += 1
            nomor = self.nomor
        nonce = (bytes([self.arah]) + self.acak + self.boot.to_bytes(4, "big")
                 + nomor.to_bytes(4, "big"))
        teks = json.dumps(isi, separators=(",", ":")).encode()
        paket = (bytes([VERSI, self.arah]) + nonce
                 + ascon.enkripsi(self.kunci, nonce, teks, _ad(self.arah, self.alat)))
        return paket, nomor


def buka(kunci, alat, arah, paket):
    """Mengembalikan (boot, nomor, isi). ValueError jika paket palsu atau rusak."""
    if not 34 <= len(paket) <= MAKS or paket[0] != VERSI or paket[1] != arah:
        raise ValueError("format paket salah")
    nonce = paket[2:18]
    if nonce[0] != arah:
        raise ValueError("format paket salah")
    teks = ascon.dekripsi(kunci, nonce, paket[18:], _ad(arah, alat))
    if teks is None:
        raise ValueError("tag Ascon tidak cocok (paket palsu atau diubah)")
    return int.from_bytes(nonce[8:12], "big"), int.from_bytes(nonce[12:], "big"), json.loads(teks)
