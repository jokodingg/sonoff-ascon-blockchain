"""Menjalankan semuanya: python mulai.py --simulator   (berhenti: Ctrl+C)"""

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

AKAR = Path(__file__).parent


def terbuka(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def cari_mosquitto():
    kandidat = [shutil.which("mosquitto"), r"C:\Program Files\mosquitto\mosquitto.exe",
                "/opt/homebrew/sbin/mosquitto", "/usr/local/sbin/mosquitto", "/usr/sbin/mosquitto"]
    return next((k for k in kandidat if k and os.path.exists(k)), None)


def main():
    if not (AKAR / "rahasia").exists():
        import siapkan
        siapkan.siapkan()
        print("Kunci baru dibuat di rahasia/.")
    bentrok = [p for p in (5001, 5002, 5003, 8000) if terbuka(p)]
    if bentrok:
        sys.exit(f"Port {bentrok} sudah dipakai. Mungkin mulai.py masih berjalan di jendela lain.")
    proses = []

    def jalan(*perintah):
        proses.append(subprocess.Popen(perintah, cwd=AKAR))

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if terbuka(1883):
            print("Memakai broker MQTT yang sudah berjalan di port 1883. Agar colokan asli bisa "
                  "masuk, broker itu harus menerima koneksi dari jaringan (lihat docs/flashing.md).")
        else:
            mosquitto = cari_mosquitto()
            if not mosquitto:
                sys.exit("Mosquitto belum terpasang. Lihat README bagian Persiapan.")
            jalan(mosquitto, "-c", str(AKAR / "mosquitto.conf"))
        for i in (1, 2, 3):
            jalan(sys.executable, "node.py", f"node{i}")
        jalan(sys.executable, "gateway.py")
        if "--simulator" in sys.argv:
            time.sleep(2)
            jalan(sys.executable, "simulator.py")
        berhenti = set()
        while True:
            for p in proses:
                if p.poll() is not None and p.pid not in berhenti:
                    berhenti.add(p.pid)
                    print(f"PERINGATAN: {' '.join(map(str, p.args[1:]))} berhenti (kode {p.returncode}).")
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in proses:
            p.terminate()
        for p in proses:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
