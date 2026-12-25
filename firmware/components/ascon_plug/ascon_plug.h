#pragma once
#include <array>

#include "esphome/components/mqtt/mqtt_client.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/switch/switch.h"
#include "esphome/core/component.h"
#include "esphome/core/preferences.h"
#include "paket.h"

namespace esphome::ascon_plug {

// Mengirim data colokan dan menerima perintah ON/OFF, semuanya terenkripsi Ascon.
class AsconPlug : public PollingComponent {
 public:
  void setup() override;
  void loop() override;
  void update() override { this->lapor_("berkala"); }
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_CONNECTION; }

  void set_device(const std::string &d) { this->alat_ = d; }
  void set_key(const std::array<uint8_t, 16> &k) { this->kunci_ = k; }
  void set_relay(switch_::Switch *s) { this->relay_ = s; }
  void set_voltage(sensor::Sensor *s) { this->tegangan_ = s; }
  void set_current(sensor::Sensor *s) { this->arus_ = s; }
  void set_power(sensor::Sensor *s) { this->daya_ = s; }
  void set_energy(sensor::Sensor *s) { this->energi_ = s; }

 protected:
  void lapor_(const char *sebab);
  void perintah_(const std::string &paket);

  std::string alat_;
  std::array<uint8_t, 16> kunci_{};
  std::array<uint8_t, 7> acak_{};
  switch_::Switch *relay_{nullptr};
  sensor::Sensor *tegangan_{nullptr}, *arus_{nullptr}, *daya_{nullptr}, *energi_{nullptr};
  ascon_paket::PenjagaPerintah penjaga_;
  uint32_t boot_{0}, nomor_{0}, lama_us_{0};
  bool dari_perintah_{false}, tersambung_{false};
};

}  // namespace esphome::ascon_plug
