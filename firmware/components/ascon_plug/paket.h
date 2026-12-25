#pragma once
// Format paket Ascon. Tidak bergantung pada ESPHome, jadi bisa diuji di komputer.
// Pasangannya di gateway: paket.py
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

extern "C" {
int crypto_aead_encrypt(unsigned char *c, unsigned long long *clen, const unsigned char *m, unsigned long long mlen,
                        const unsigned char *ad, unsigned long long adlen, const unsigned char *nsec,
                        const unsigned char *npub, const unsigned char *k);
int crypto_aead_decrypt(unsigned char *m, unsigned long long *mlen, unsigned char *nsec, const unsigned char *c,
                        unsigned long long clen, const unsigned char *ad, unsigned long long adlen,
                        const unsigned char *npub, const unsigned char *k);
}

namespace ascon_paket {

constexpr uint8_t VERSI = 1, NAIK = 1, TURUN = 2;
constexpr size_t KEPALA = 18, TAG = 16, MAKS = 512;
constexpr uint32_t UMUR_PERINTAH = 30;  // detik

inline std::string ad(uint8_t arah, const std::string &alat) {
  return std::string{(char) VERSI, (char) arah} + alat;
}

inline void tulis32(uint8_t *p, uint32_t x) {
  for (int i = 0; i < 4; i++)
    p[i] = x >> (24 - 8 * i);
}

inline uint64_t baca64(const uint8_t *p) {
  uint64_t x = 0;
  for (int i = 0; i < 8; i++)
    x = x << 8 | p[i];
  return x;
}

// nonce = arah(1) | acak(7) | boot(4) | nomor(4)
inline std::vector<uint8_t> buat(const uint8_t *kunci, const std::string &alat, const uint8_t *acak, uint32_t boot,
                                 uint32_t nomor, const std::string &isi) {
  std::vector<uint8_t> p(KEPALA + isi.size() + TAG);
  p[0] = VERSI;
  p[1] = p[2] = NAIK;
  memcpy(&p[3], acak, 7);
  tulis32(&p[10], boot);
  tulis32(&p[14], nomor);
  const std::string a = ad(NAIK, alat);
  unsigned long long n;
  crypto_aead_encrypt(&p[KEPALA], &n, (const uint8_t *) isi.data(), isi.size(), (const uint8_t *) a.data(), a.size(),
                      nullptr, &p[2], kunci);
  return p;
}

// Memeriksa perintah: asli, belum pernah dipakai, untuk boot ini, dan masih segar.
class PenjagaPerintah {
 public:
  // 0 atau 1 = keadaan relay yang diminta; -1 = tolak
  int periksa(const uint8_t *kunci, const std::string &alat, const std::string &paket, uint32_t boot, uint32_t uptime) {
    const auto *p = (const uint8_t *) paket.data();
    if (paket.size() < KEPALA + TAG || paket.size() > MAKS || p[0] != VERSI || p[1] != TURUN || p[2] != TURUN)
      return -1;
    const std::string a = ad(TURUN, alat);
    std::vector<uint8_t> isi(paket.size() - KEPALA + 1);
    unsigned long long n = 0;
    if (crypto_aead_decrypt(isi.data(), &n, nullptr, p + KEPALA, paket.size() - KEPALA, (const uint8_t *) a.data(),
                            a.size(), p + 2, kunci) != 0)
      return -1;
    const uint64_t urutan = baca64(p + 10);
    if (urutan <= this->terakhir_)
      return -1;
    this->terakhir_ = urutan;
    isi[n] = 0;
    unsigned b, u, r;
    int habis = 0;
    if (sscanf((const char *) isi.data(), "{\"b\":%u,\"u\":%u,\"r\":%u}%n", &b, &u, &r, &habis) != 3 ||
        habis != (int) n)
      return -1;
    if (b != boot || u > uptime || uptime - u > UMUR_PERINTAH || r > 1)
      return -1;
    return r;
  }

 protected:
  uint64_t terakhir_{0};
};

}  // namespace ascon_paket
