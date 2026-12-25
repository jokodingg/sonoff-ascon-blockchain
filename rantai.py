"""Aturan blockchain: isi blok, hash Ascon, tanda tangan, dan pemeriksaannya."""

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

import ascon

MIN_TTD = 2  # dari 3 node
MAKS_CATATAN = 50


def teks_baku(isi):
    """JSON dengan urutan tetap, agar isi yang sama selalu memberi hash yang sama."""
    return json.dumps(isi, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def hash_blok(blok):
    isi = {k: blok[k] for k in ("no", "waktu", "sebelumnya", "catatan", "pengusul")}
    return ascon.hash256(teks_baku(isi)).hex()


def tanda_tangan(kunci_hex, pesan):
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(kunci_hex)).sign(pesan).hex()


def ttd_sah(publik_hex, ttd_hex, pesan):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(publik_hex)).verify(
            bytes.fromhex(ttd_hex), pesan)
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def pesan_blok(hash_hex):
    return b"ascon-plug/blok/" + hash_hex.encode()


def pesan_catatan(catatan):
    return b"ascon-plug/catatan/" + teks_baku({k: v for k, v in catatan.items() if k != "ttd"})


def blok_awal(publik):
    """Blok 0 (genesis): memuat kunci publik semua peserta."""
    blok = {"no": 0, "waktu": 0, "sebelumnya": "0" * 64, "catatan": [publik],
            "pengusul": "genesis", "ttd": {}}
    blok["hash"] = hash_blok(blok)
    return blok


def catatan_sah(c, publik):
    return (isinstance(c, dict) and set(c) == {"id", "waktu", "jenis", "data", "ttd"}
            and isinstance(c["id"], str) and ttd_sah(publik["gateway"], c["ttd"], pesan_catatan(c)))


def periksa(blok, sebelum, publik, min_ttd=MIN_TTD):
    """None jika blok sah, atau alasan mengapa tidak."""
    try:
        if blok["no"] != sebelum["no"] + 1:
            return "nomor blok tidak berurutan"
        if hash_blok(blok) != blok["hash"]:
            return "isi blok diubah (hash tidak cocok)"
        if blok["sebelumnya"] != sebelum["hash"]:
            return "sambungan ke blok sebelumnya putus"
        if blok["waktu"] < sebelum["waktu"]:
            return "waktu blok mundur"
        node, ttd = publik["node"], blok["ttd"]
        pesan = pesan_blok(blok["hash"])
        sah = {n for n, t in ttd.items() if n in node and ttd_sah(node[n], t, pesan)}
        if blok["pengusul"] not in sah:
            return "tanda tangan pengusul tidak sah"
        if len(sah) < min_ttd:
            return f"tanda tangan node kurang ({len(sah)} dari {min_ttd})"
        catatan = blok["catatan"]
        if not 1 <= len(catatan) <= MAKS_CATATAN:
            return "jumlah catatan tidak wajar"
        if not all(catatan_sah(c, publik) for c in catatan):
            return "ada catatan yang bukan dari gateway"
        if len({c["id"] for c in catatan}) != len(catatan):
            return "ada catatan ganda"
    except (KeyError, TypeError, ValueError, AttributeError):
        return "format blok salah"
    return None
