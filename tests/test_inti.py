import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

AKAR = Path(__file__).parent.parent
sys.path.insert(0, str(AKAR))
import ascon, node as mod_node, paket, rantai  # noqa: E402
from siapkan import kunci_baru  # noqa: E402

KUNCI = bytes(range(16))


def vektor(nama):
    for bagian in (AKAR / "tests/kat" / nama).read_text().strip().split("\n\n"):
        yield {k.strip(): v.strip() for k, v in (b.split("=") for b in bagian.splitlines())}


def test_aead_vektor_resmi():
    n = 0
    for v in vektor("LWC_AEAD_KAT_128_128.txt"):
        k, no, pt, ad, ct = (bytes.fromhex(v[x]) for x in ("Key", "Nonce", "PT", "AD", "CT"))
        assert ascon.enkripsi(k, no, pt, ad) == ct
        assert ascon.dekripsi(k, no, ct, ad) == pt
        n += 1
    assert n == 1089


def test_hash_vektor_resmi():
    n = 0
    for v in vektor("LWC_HASH_KAT_128_256.txt"):
        assert ascon.hash256(bytes.fromhex(v["Msg"])) == bytes.fromhex(v["MD"])
        n += 1
    assert n > 1000


def test_paket_menolak_setiap_bit_yang_diubah():
    p, nomor = paket.Pengirim(KUNCI, "a", paket.NAIK, 7).buat({"r": 1})
    assert paket.buka(KUNCI, "a", paket.NAIK, p) == (7, nomor, {"r": 1})
    for i in range(len(p) * 8):
        rusak = bytearray(p)
        rusak[i // 8] ^= 1 << i % 8
        with pytest.raises(ValueError):
            paket.buka(KUNCI, "a", paket.NAIK, bytes(rusak))
    for alat, arah, k in (("b", 1, KUNCI), ("a", 2, KUNCI), ("a", 1, bytes(16))):
        with pytest.raises(ValueError):
            paket.buka(k, alat, arah, p)


def test_nonce_tidak_berulang():
    s = paket.Pengirim(KUNCI, "a", paket.NAIK, 1)
    assert len({s.buat({})[0][2:18] for _ in range(300)}) == 300


@pytest.mark.skipif(not shutil.which("g++"), reason="perlu g++")
def test_cocok_dengan_kode_firmware(tmp_path):
    """Kode C++ yang sama dengan yang di colokan, dikompilasi untuk komputer."""
    src = AKAR / "firmware/components/ascon_plug"
    subprocess.run(["gcc", "-c", src / "ascon_aead128.c", "-o", tmp_path / "aead.o"], check=True)
    exe = tmp_path / "uji"
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Werror", f"-I{src}", AKAR / "tests/uji_paket.cpp",
                    tmp_path / "aead.o", "-o", exe], check=True)

    def jalan(*a):
        return subprocess.run([exe, *map(str, a)], capture_output=True, text=True, check=True).stdout.strip()

    dari_c = bytes.fromhex(jalan("buat", KUNCI.hex(), "plug", 9, 4, '{"r":1}'))
    assert paket.buka(KUNCI, "plug", paket.NAIK, dari_c) == (9, 4, {"r": 1})

    gw = paket.Pengirim(KUNCI, "plug", paket.TURUN, 100)
    p1 = gw.buat({"b": 9, "u": 1000, "r": 1})[0].hex()
    p2 = gw.buat({"b": 9, "u": 1000, "r": 0})[0].hex()
    lama = gw.buat({"b": 9, "u": 900, "r": 0})[0].hex()
    salah_boot = gw.buat({"b": 8, "u": 1000, "r": 0})[0].hex()
    depan = gw.buat({"b": 9, "u": 2000, "r": 0})[0].hex()
    aneh = gw.buat({"b": 9, "u": 1000, "r": 5})[0].hex()
    ubah = p2[:-1] + ("0" if p2[-1] != "0" else "1")
    # uptime 1010, boot 9
    hasil = jalan("perintah", KUNCI.hex(), "plug", 9, 1010,
                  p1, p1, ubah, p2, p1, lama, salah_boot, depan, aneh, "00").split()
    assert hasil == ["1", "-1", "-1", "0"] + ["-1"] * 6


# --- blockchain -----------------------------------------------------------
@pytest.fixture
def jaringan(tmp_path):
    kunci = {n: kunci_baru() for n in ("node1", "node2", "node3", "gateway")}
    publik = {"gateway": kunci["gateway"][1], "node": {f"node{i}": kunci[f"node{i}"][1] for i in (1, 2, 3)}}
    alamat, server, nodes = {}, {}, {}
    for n in publik["node"]:
        server[n] = make_server("127.0.0.1", 0, lambda e, s: None, threaded=True)
        alamat[n] = f"http://127.0.0.1:{server[n].port}"
    for n in publik["node"]:
        nodes[n] = mod_node.Node(n, kunci[n][0], publik, alamat, tmp_path / n)
        server[n].app = mod_node.buat_aplikasi(nodes[n])
        threading.Thread(target=server[n].serve_forever, daemon=True).start()

    def catatan(i, **ubah):
        c = {"id": f"c{i}", "waktu": 1, "jenis": "data", "data": {"p": i}}
        c["ttd"] = rantai.tanda_tangan(kunci["gateway"][0], rantai.pesan_catatan(c))
        return {**c, **ubah}

    def matikan(n):
        server[n].shutdown()
        server[n].server_close()

    yield nodes, catatan, matikan, kunci
    for s in server.values():
        s.shutdown()
        s.server_close()


def ubah_blok(n, no, fungsi):
    baris = n.berkas.read_text().splitlines()
    blok = json.loads(baris[no - 1])
    fungsi(blok)
    baris[no - 1] = json.dumps(blok)
    n.berkas.write_text("\n".join(baris) + "\n")


def test_tiga_node_sepakat_dan_tidak_mencatat_ganda(jaringan):
    nodes, c, _, _ = jaringan
    assert nodes["node1"].usul([c(1), c(2)]) is None
    assert nodes["node2"].usul([c(2), c(3)]) is None
    st = [n.status() for n in nodes.values()]
    assert {s["tinggi"] for s in st} == {2} and len({s["ujung"] for s in st}) == 1
    assert [x["id"] for x in nodes["node3"].blok[2]["catatan"]] == ["c3"]


def test_catatan_palsu_ditolak(jaringan):
    nodes, c, _, _ = jaringan
    assert nodes["node1"].usul([c(1, data={"p": 999})])
    assert nodes["node1"].status()["tinggi"] == 0


def test_satu_node_mati_jalan_dua_mati_berhenti(jaringan):
    nodes, c, matikan, _ = jaringan
    matikan("node3")
    assert nodes["node1"].usul([c(1)]) is None
    matikan("node2")
    assert nodes["node1"].usul([c(2)]) == "persetujuan node kurang dari 2"
    assert nodes["node1"].status()["tinggi"] == 1


def test_perubahan_terdeteksi_lalu_dipulihkan(jaringan):
    nodes, c, _, kunci = jaringan
    for i in range(1, 5):
        assert nodes["node1"].usul([c(i)]) is None
    n2 = nodes["node2"]
    ubah_blok(n2, 2, lambda b: b["catatan"][0]["data"].update(p=0))
    assert n2.status()["rusak"] == {"no": 2, "alasan": "isi blok diubah (hash tidak cocok)"}
    assert nodes["node2"].usul([c(9)])                 # node rusak tidak boleh mengusulkan
    assert nodes["node1"].usul([c(5)]) is None         # dua node lain tetap jalan
    n2.sinkron(perbaiki=True)
    assert n2.status()["sah"] and n2.status()["ujung"] == nodes["node1"].status()["ujung"]

    # Penyerang lebih pintar: hash dihitung ulang, ditandatangani dengan kunci node2 sendiri.
    def pintar(b):
        b["catatan"][0]["data"]["p"] = 0
        b["hash"] = rantai.hash_blok(b)
        b["ttd"]["node2"] = rantai.tanda_tangan(kunci["node2"][0], rantai.pesan_blok(b["hash"]))
    ubah_blok(n2, 2, pintar)
    assert n2.status()["rusak"]["no"] == 2


def test_suara_tidak_ganda_dan_usulan_terputus_dilanjutkan(jaringan, tmp_path):
    nodes, c, _, kunci = jaringan
    n1, n2, n3 = nodes.values()

    def calon(n, i):
        b = {"no": 1, "waktu": 1, "sebelumnya": n.awal["hash"], "catatan": [c(i)], "pengusul": n.nama}
        b["hash"] = rantai.hash_blok(b)
        b["ttd"] = {n.nama: rantai.tanda_tangan(n.kunci, rantai.pesan_blok(b["hash"]))}
        return b
    a = calon(n1, 1)
    assert "ttd" in n2.pilih(a)                        # node1 lalu "mati" sebelum menyimpan
    assert n2.pilih(calon(n3, 2)) == {"tolak": "sudah memilih blok lain"}
    ulang = mod_node.Node("node2", n2.kunci, n2.publik, {}, n2.berkas.parent)
    assert ulang.pilih(calon(n3, 2)) == {"tolak": "sudah memilih blok lain"}
    assert n3.usul([c(2)]) is None                     # blok node1 diselesaikan, lalu blok baru
    assert [b["catatan"][0]["id"] for b in n3.blok[1:]] == ["c1", "c2"]


def test_node_tertinggal_mengejar(jaringan):
    nodes, c, _, _ = jaringan
    for i in range(3):
        nodes["node1"].usul([c(i)])
    n3 = nodes["node3"]
    n3.berkas.write_text("")
    assert n3.status()["tinggi"] == 0
    n3.sinkron()
    assert n3.status()["ujung"] == nodes["node1"].status()["ujung"]


@pytest.mark.parametrize("isi", ["{", "[]", "null", '{"no":1}', "[" * 100000])
def test_berkas_rusak_tidak_membuat_node_mati(jaringan, isi):
    n = jaringan[0]["node1"]
    n.berkas.write_text(isi + "\n")
    assert n.status()["rusak"]["no"] == 1
