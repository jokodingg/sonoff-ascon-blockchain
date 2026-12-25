import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import gateway, paket, rantai, simulator  # noqa: E402
from siapkan import kunci_baru  # noqa: E402

K = bytes(range(16))
ISI = {"up": 5, "v": 220.0, "i": 0.1, "p": 20.0, "e": 0.1, "r": 1, "c": "berkala", "us": 9}


class MqttTiruan:
    def __init__(self):
        self.kiriman = []

    def is_connected(self):
        return True

    def publish(self, topik, isi):
        self.kiriman.append((topik, isi))


@pytest.fixture
def gw(tmp_path):
    privat, publik = kunci_baru()

    def buat():
        g = gateway.Gateway({"kunci": privat, "alat": {"plug": K.hex()}}, {"node1": "http://127.0.0.1:9"}, tmp_path)
        g.mqtt = MqttTiruan()
        return g
    return SimpleNamespace(buat=buat, publik=publik, tmp=tmp_path)


def antre(g):
    return g.db.execute("SELECT COUNT(*) FROM antre").fetchone()[0]


def test_putar_ulang_ditolak_juga_setelah_gateway_restart(gw):
    g = gw.buat()
    p, _ = paket.Pengirim(K, "plug", paket.NAIK, 1).buat(ISI)
    g.terima("ascon/plug/naik", p)
    g.terima("ascon/plug/naik", p)
    assert (antre(g), g.jumlah_tolak) == (1, 1)
    g2 = gw.buat()
    g2.terima("ascon/plug/naik", p)
    assert (antre(g2), g2.jumlah_tolak) == (1, 1)
    assert g2.sesi > g.sesi  # nonce perintah tidak berulang


def test_paket_aneh_tidak_menjatuhkan_gateway(gw):
    g = gw.buat()
    kirim = paket.Pengirim(K, "plug", paket.NAIK, 1)
    for t, p in (("ascon/plug/naik", b""), ("ascon/lain/naik", b"x" * 60), ("ascon/plug/naik", b"\xff" * 5000),
                 ("ascon/plug/naik", kirim.buat({})[0]), ("ascon/plug/naik", kirim.buat([1])[0])):
        g.terima(t, p)
    assert g.jumlah_tolak == 5 and antre(g) == 0
    g.terima("ascon/plug/naik", kirim.buat({**ISI, "v": None, "p": None})[0])  # sensor belum siap
    assert antre(g) == 1


def test_catatan_tetap_di_antrean_saat_semua_node_mati(gw):
    g = gw.buat()
    g.terima("ascon/plug/naik", paket.Pengirim(K, "plug", paket.NAIK, 1).buat(ISI)[0])
    assert g.catat() is False
    assert antre(g) == 1


def test_perintah_sampai_ke_colokan_sekali_saja(gw):
    g = gw.buat()
    assert g.perintah("plug", False) == "Colokan sedang tidak terhubung."
    s = simulator.Simulator(K, "127.0.0.1", gw.tmp, alat="plug")
    s.mqtt = MqttTiruan()
    s.lapor("boot")
    g.terima("ascon/plug/naik", s.mqtt.kiriman[-1][1])
    assert g.perintah("plug", False) is None
    isi = g.mqtt.kiriman[-1][1]
    assert s.perintah(isi) and not s.nyala
    assert not s.perintah(isi)
    g.terima("ascon/plug/naik", s.mqtt.kiriman[-1][1])
    assert g.kini["plug"]["r"] == 0


def test_dashboard_menolak_situs_lain(gw):
    c = gateway.buat_aplikasi(gw.buat()).test_client()
    asal = {"base_url": "http://127.0.0.1:8000"}
    assert c.post("/api/relay", data="alat=plug", **asal).status_code == 415
    assert c.get("/", base_url="http://jahat.example").status_code == 403
    assert c.post("/api/relay", json={"alat": "x", "nyala": True}, **asal).status_code == 400
