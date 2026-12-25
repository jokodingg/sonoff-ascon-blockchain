"""Ascon-AEAD128 dan Ascon-Hash256 (NIST SP 800-232) dalam Python murni.

Ditulis agar mudah dibaca dan dicocokkan dengan vektor uji resmi ascon-c.
Untuk belajar: tidak kebal serangan timing.
"""

import hmac

MASK = (1 << 64) - 1
IV_AEAD = 0x00001000808C0001
IV_HASH = 0x0000080100CC0002
KONSTANTA = (0xF0, 0xE1, 0xD2, 0xC3, 0xB4, 0xA5, 0x96, 0x87, 0x78, 0x69, 0x5A, 0x4B)


def _permutasi(s, ronde):
    """Mengaduk state 320 bit (5 kata x 64 bit) sebanyak `ronde` kali."""
    x0, x1, x2, x3, x4 = s
    for c in KONSTANTA[12 - ronde:]:
        # 1. Tambah konstanta, 2. S-box (pengacakan nonlinear)
        x2 ^= c
        x0 ^= x4
        x4 ^= x3
        x2 ^= x1
        t0 = x0 ^ (~x1 & x2)
        t1 = x1 ^ (~x2 & x3)
        t2 = x2 ^ (~x3 & x4)
        t3 = x3 ^ (~x4 & x0)
        t4 = x4 ^ (~x0 & x1)
        t1 ^= t0
        t0 ^= t4
        t3 ^= t2
        t2 = ~t2 & MASK
        # 3. Difusi linear: sebar setiap bit lewat rotasi
        x0 = t0 ^ (t0 >> 19 | t0 << 45) & MASK ^ (t0 >> 28 | t0 << 36) & MASK
        x1 = t1 ^ (t1 >> 61 | t1 << 3) & MASK ^ (t1 >> 39 | t1 << 25) & MASK
        x2 = t2 ^ (t2 >> 1 | t2 << 63) & MASK ^ (t2 >> 6 | t2 << 58) & MASK
        x3 = t3 ^ (t3 >> 10 | t3 << 54) & MASK ^ (t3 >> 17 | t3 << 47) & MASK
        x4 = t4 ^ (t4 >> 7 | t4 << 57) & MASK ^ (t4 >> 41 | t4 << 23) & MASK
    s[:] = (x0, x1, x2, x3, x4)


def _kata(b):
    return int.from_bytes(b, "little")


def _pad(b, laju):
    return b + b"\x01" + bytes(laju - 1 - len(b) % laju)


def _mulai(kunci, nonce, ad):
    if len(kunci) != 16 or len(nonce) != 16:
        raise ValueError("kunci dan nonce harus 16 byte")
    k0, k1 = _kata(kunci[:8]), _kata(kunci[8:])
    s = [IV_AEAD, k0, k1, _kata(nonce[:8]), _kata(nonce[8:])]
    _permutasi(s, 12)
    s[3] ^= k0
    s[4] ^= k1
    if ad:
        ad = _pad(ad, 16)
        for i in range(0, len(ad), 16):
            s[0] ^= _kata(ad[i:i + 8])
            s[1] ^= _kata(ad[i + 8:i + 16])
            _permutasi(s, 8)
    s[4] ^= 1 << 63
    return s, k0, k1


def _tag(s, k0, k1):
    s[2] ^= k0
    s[3] ^= k1
    _permutasi(s, 12)
    return (s[3] ^ k0).to_bytes(8, "little") + (s[4] ^ k1).to_bytes(8, "little")


def enkripsi(kunci, nonce, data, ad=b""):
    """Mengembalikan ciphertext + tag 16 byte."""
    s, k0, k1 = _mulai(kunci, nonce, ad)
    p = _pad(data, 16)
    keluar = b""
    for i in range(0, len(p), 16):
        if i:
            _permutasi(s, 8)
        s[0] ^= _kata(p[i:i + 8])
        s[1] ^= _kata(p[i + 8:i + 16])
        keluar += s[0].to_bytes(8, "little") + s[1].to_bytes(8, "little")
    return keluar[:len(data)] + _tag(s, k0, k1)


def dekripsi(kunci, nonce, data, ad=b""):
    """Mengembalikan data asli, atau None jika tag tidak cocok (data diubah)."""
    if len(data) < 16:
        return None
    c, tag = data[:-16], data[-16:]
    s, k0, k1 = _mulai(kunci, nonce, ad)
    keluar = b""
    for i in range(0, len(c) - len(c) % 16 + 1, 16):
        if i:
            _permutasi(s, 8)
        blok = c[i:i + 16]
        alir = s[0].to_bytes(8, "little") + s[1].to_bytes(8, "little")
        asli = bytes(a ^ b for a, b in zip(blok, alir))
        keluar += asli
        isi = asli if len(asli) == 16 else _pad(asli, 16)
        s[0] ^= _kata(isi[:8])
        s[1] ^= _kata(isi[8:])
    return keluar if hmac.compare_digest(_tag(s, k0, k1), tag) else None


def hash256(data):
    """Sidik jari 32 byte dari data."""
    s = [IV_HASH, 0, 0, 0, 0]
    _permutasi(s, 12)
    data = _pad(data, 8)
    for i in range(0, len(data), 8):
        s[0] ^= _kata(data[i:i + 8])
        _permutasi(s, 12)
    keluar = s[0].to_bytes(8, "little")
    for _ in range(3):
        _permutasi(s, 12)
        keluar += s[0].to_bytes(8, "little")
    return keluar
