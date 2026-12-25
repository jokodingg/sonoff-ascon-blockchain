import re

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import mqtt, sensor, switch
from esphome.const import CONF_CURRENT, CONF_ENERGY, CONF_ID, CONF_KEY, CONF_POWER, CONF_VOLTAGE

DEPENDENCIES = ["mqtt"]

ns = cg.esphome_ns.namespace("ascon_plug")
AsconPlug = ns.class_("AsconPlug", cg.PollingComponent)

CONF_DEVICE = "device"
CONF_RELAY = "relay"


def kunci(value):
    value = cv.string_strict(value)
    if not re.fullmatch(r"[0-9a-fA-F]{32}", value):
        raise cv.Invalid("kunci Ascon harus 32 digit heksadesimal (16 byte)")
    return value


CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(AsconPlug),
        cv.Required(CONF_DEVICE): cv.All(cv.string_strict, cv.Length(min=1, max=32)),
        cv.Required(CONF_KEY): cv.sensitive(kunci) if hasattr(cv, "sensitive") else kunci,
        cv.Required(CONF_RELAY): cv.use_id(switch.Switch),
        cv.Required(CONF_VOLTAGE): cv.use_id(sensor.Sensor),
        cv.Required(CONF_CURRENT): cv.use_id(sensor.Sensor),
        cv.Required(CONF_POWER): cv.use_id(sensor.Sensor),
        cv.Required(CONF_ENERGY): cv.use_id(sensor.Sensor),
    }
).extend(cv.polling_component_schema("10s"))


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_device(config[CONF_DEVICE]))
    cg.add(var.set_key(list(bytes.fromhex(config[CONF_KEY]))))
    for nama in (CONF_RELAY, CONF_VOLTAGE, CONF_CURRENT, CONF_POWER, CONF_ENERGY):
        cg.add(getattr(var, f"set_{nama}")(await cg.get_variable(config[nama])))
