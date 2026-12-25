#include "ascon_plug.h"

#include <cmath>

#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

namespace esphome::ascon_plug {

static const char *const TAG = "ascon_plug";

static uint32_t uptime() { return millis_64() / 1000; }

// Sensor yang belum punya nilai dikirim sebagai null, bukan angka karangan.
static std::string angka(sensor::Sensor *s, int desimal) {
  if (!s->has_state() || !std::isfinite(s->state))
    return "null";
  char b[24];
  snprintf(b, sizeof(b), "%.*f", desimal, s->state);
  return b;
}

void AsconPlug::setup() {
  // Nomor boot naik dan ditulis ke flash sebelum paket pertama, agar nonce tidak berulang.
  auto simpan = global_preferences->make_preference<uint32_t>(fnv1_hash("ascon_plug.boot"), true);
  simpan.load(&this->boot_);
  this->boot_++;
  if (!simpan.save(&this->boot_) || !global_preferences->sync()) {
    ESP_LOGE(TAG, "Nomor boot gagal disimpan; pengiriman dimatikan");
    this->mark_failed();
    return;
  }
  random_bytes(this->acak_.data(), this->acak_.size());

  this->relay_->add_on_state_callback([this](bool) {
    if (!this->dari_perintah_)
      this->lapor_("lokal");  // tombol, hitung mundur, atau pemutus beban lebih
  });
  mqtt::global_mqtt_client->subscribe("ascon/" + this->alat_ + "/turun",
                                      [this](const std::string &, const std::string &p) { this->perintah_(p); });
}

void AsconPlug::loop() {
  const bool kini = mqtt::global_mqtt_client->is_connected();
  if (kini && !this->tersambung_)
    this->lapor_("boot");
  this->tersambung_ = kini;
}

void AsconPlug::lapor_(const char *sebab) {
  if (!mqtt::global_mqtt_client->is_connected())
    return;
  std::string isi = "{\"up\":" + std::to_string(uptime()) + ",\"v\":" + angka(this->tegangan_, 1) +
                    ",\"i\":" + angka(this->arus_, 3) + ",\"p\":" + angka(this->daya_, 1) +
                    ",\"e\":" + angka(this->energi_, 4) + ",\"r\":" + (this->relay_->state ? "1" : "0") +
                    ",\"c\":\"" + sebab + "\",\"us\":" + std::to_string(this->lama_us_) + "}";
  const uint32_t mulai = micros();
  const auto p = ascon_paket::buat(this->kunci_.data(), this->alat_, this->acak_.data(), this->boot_, ++this->nomor_, isi);
  this->lama_us_ = micros() - mulai;
  mqtt::global_mqtt_client->publish("ascon/" + this->alat_ + "/naik", (const char *) p.data(), p.size());
}

void AsconPlug::perintah_(const std::string &paket) {
  const int r = this->penjaga_.periksa(this->kunci_.data(), this->alat_, paket, this->boot_, uptime());
  if (r < 0) {
    ESP_LOGW(TAG, "Perintah ditolak: palsu, diputar ulang, atau kedaluwarsa");
    return;
  }
  this->dari_perintah_ = true;
  if (r) {
    this->relay_->turn_on();
  } else {
    this->relay_->turn_off();
  }
  this->dari_perintah_ = false;
  this->lapor_("perintah");
}

void AsconPlug::dump_config() {
  ESP_LOGCONFIG(TAG, "Ascon plug '%s', boot ke-%u, enkripsi terakhir %u us", this->alat_.c_str(),
                (unsigned) this->boot_, (unsigned) this->lama_us_);
}

}  // namespace esphome::ascon_plug
