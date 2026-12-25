// Penghubung kecil agar pytest bisa menjalankan kode firmware di komputer.
#include <cstdlib>

#include "paket.h"

static std::string dari_hex(const std::string &h) {
  std::string o;
  for (size_t i = 0; i + 1 < h.size(); i += 2)
    o += (char) strtoul(h.substr(i, 2).c_str(), nullptr, 16);
  return o;
}

int main(int argc, char **argv) {
  const std::string mode = argv[1], kunci = dari_hex(argv[2]), alat = argv[3];
  const auto *k = (const uint8_t *) kunci.data();
  if (mode == "buat") {
    const uint8_t acak[7] = {1, 2, 3, 4, 5, 6, 7};
    for (uint8_t b : ascon_paket::buat(k, alat, acak, atoi(argv[4]), atoi(argv[5]), argv[6]))
      printf("%02x", b);
  } else {
    ascon_paket::PenjagaPerintah jaga;
    for (int i = 6; i < argc; i++)
      printf("%d ", jaga.periksa(k, alat, dari_hex(argv[i]), atoi(argv[4]), atoi(argv[5])));
  }
}
