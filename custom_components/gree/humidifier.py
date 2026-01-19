"""
Gree Humidifier Entity for Home Assistant.

This module defines the humidifier/dehumidifier unit for the Gree integration.
"""

# Standard library imports
import base64
import logging
from datetime import timedelta

# Third-party imports
try:
    import simplejson
except ImportError:
    import json as simplejson
from Crypto.Cipher import AES

# Home Assistant imports
from homeassistant.components.humidifier import (
    HumidifierEntity,
    HumidifierEntityFeature,
    HumidifierDeviceClass,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_MAC,
    CONF_NAME,
    CONF_PORT,
)
from homeassistant.helpers.device_registry import DeviceInfo

# Local imports
from .const import (
    DOMAIN,
    DEFAULT_PORT,
    DEFAULT_DEHUMIDIFIER_FAN_MODES,
    MIN_HUMIDITY,
    MAX_HUMIDITY,
    MODES_MAPPING,
    TEMSEN_OFFSET,
    CONF_ENCRYPTION_KEY,
    CONF_UID,
    CONF_ENCRYPTION_VERSION,
    CONF_DISABLE_AVAILABLE_CHECK,
    CONF_TEMP_SENSOR_OFFSET,
)
from .gree_protocol import Pad, FetchResult, GetDeviceKey, GetGCMCipher, EncryptGCM, GetDeviceKeyGCM
from .helpers import TempOffsetResolver

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)

DEHUMIDIFIER_MODES = ["dry", "dehumidify", "purify"]

SUPPORT_FLAGS = HumidifierEntityFeature.MODES


async def create_gree_dehumidifier(hass, config):
    """Create a Gree dehumidifier instance from config."""
    name = config.get(CONF_NAME, "Gree Dehumidifier")
    ip_addr = config.get(CONF_HOST)
    port = config.get(CONF_PORT, DEFAULT_PORT)
    mac_addr = config.get(CONF_MAC).encode().replace(b":", b"")
    encryption_key = config.get(CONF_ENCRYPTION_KEY)
    uid = config.get(CONF_UID)
    encryption_version = config.get(CONF_ENCRYPTION_VERSION, 1)
    disable_available_check = config.get(CONF_DISABLE_AVAILABLE_CHECK, False)
    temp_sensor_offset = config.get(CONF_TEMP_SENSOR_OFFSET)

    return GreeDehumidifier(
        hass,
        name,
        ip_addr,
        port,
        mac_addr,
        encryption_version,
        disable_available_check,
        encryption_key,
        uid,
        temp_sensor_offset,
    )


async def async_setup_entry(hass, entry, async_add_devices):
    """Set up Gree dehumidifier from a config entry."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    device = entry_data["device"]

    async_add_devices([device])


class GreeDehumidifier(HumidifierEntity):
    """Representation of a Gree dehumidifier."""

    _attr_translation_key = "gree_dehumidifier"
    _attr_device_class = HumidifierDeviceClass.DEHUMIDIFIER

    def __init__(
        self,
        hass,
        name,
        ip_addr,
        port,
        mac_addr,
        encryption_version,
        disable_available_check,
        encryption_key=None,
        uid=None,
        temp_sensor_offset=None,
    ):
        _LOGGER.info(f"{name}: Initializing Gree dehumidifier device")

        self.hass = hass
        self._name = name
        self._ip_addr = ip_addr
        self._port = port
        mac_addr_str = mac_addr.decode("utf-8").lower()
        if "@" in mac_addr_str:
            self._sub_mac_addr, self._mac_addr = mac_addr_str.split("@", 1)
        else:
            self._sub_mac_addr = self._mac_addr = mac_addr_str
        self._unique_id = f"{DOMAIN}_dehumidifier_{self._sub_mac_addr}"
        self._device_online = None
        self._disable_available_check = disable_available_check

        self._target_humidity = None
        self._current_humidity = None
        self._current_temperature = None
        self._is_on = False
        self._mode = None
        self._available_modes = DEHUMIDIFIER_MODES
        self._fan_mode = None
        self._fan_modes = DEFAULT_DEHUMIDIFIER_FAN_MODES
        self._swing_on = False

        self._temp_sensor_offset = temp_sensor_offset

        self._has_temp_sensor = None
        self._has_humidity_sensor = None
        self._has_pm25_sensor = None
        self._has_air_quality_sensor = None

        self._water_tank_full = False
        self._filter_needs_cleaning = False
        self._pm25_level = None
        self._air_quality = None
        self._app_timer = None
        self._error_state = False

        self._firstTimeRun = True

        self.encryption_version = encryption_version
        self.CIPHER = None

        if encryption_key:
            _LOGGER.info(f"{self._name}: Using configured encryption key: {encryption_key}")
            self._encryption_key = encryption_key.encode("utf8")
            if encryption_version == 1:
                self.CIPHER = AES.new(self._encryption_key, AES.MODE_ECB)
            elif self.encryption_version != 2:
                _LOGGER.error(f"{self._name}: Encryption version {self.encryption_version} is not implemented")
        else:
            self._encryption_key = None

        if uid:
            self._uid = uid
        else:
            self._uid = 0

        # Device options dictionary for dehumidifier
        self._dhOptions = {
            "Pow": None,
            "Dmod": None,
            "Dwet": None,
            "DwatSen": None,
            "WdSpd": None,
            "SwUpDn": None,
            "ChildLock": None,
            "TemSen": None,
            "Lig": None,
            "Health": None,
            "Quiet": None,
            "DwatFul": None,
            "PM2P5": None,
            "airQlt": None,
            "AppTimer": None,
            "Dfltr": None,
            "AllErr": None,
        }
        self._optionsToFetch = ["Pow", "Dmod", "Dwet", "DwatSen", "WdSpd", "SwUpDn", "ChildLock", "TemSen", "Lig", "Health", "Quiet", "DwatFul", "PM2P5", "airQlt", "AppTimer", "Dfltr", "AllErr"]

        # Initialize beeper control
        self._beeper_enabled = True

        self._process_temp_sensor = TempOffsetResolver()

    async def GreeGetValues(self, propertyNames):
        plaintext = '{"cols":' + simplejson.dumps(propertyNames) + ',"mac":"' + str(self._sub_mac_addr) + '","t":"status"}'
        if self.encryption_version == 1:
            cipher = self.CIPHER
            jsonPayloadToSend = '{"cid":"app","i":0,"pack":"' + base64.b64encode(cipher.encrypt(Pad(plaintext).encode("utf8"))).decode("utf-8") + '","t":"pack","tcid":"' + str(self._mac_addr) + '","uid":{}'.format(self._uid) + "}"
        elif self.encryption_version == 2:
            pack, tag = EncryptGCM(self._encryption_key, plaintext)
            jsonPayloadToSend = '{"cid":"app","i":0,"pack":"' + pack + '","t":"pack","tcid":"' + str(self._mac_addr) + '","uid":{}'.format(self._uid) + ',"tag" : "' + tag + '"}'
            cipher = GetGCMCipher(self._encryption_key)
        result = await FetchResult(cipher, self._ip_addr, self._port, jsonPayloadToSend, encryption_version=self.encryption_version)
        return result["dat"][0] if len(result["dat"]) == 1 else result["dat"]

    def SetDhOptions(self, dhOptions, newOptionsToOverride, optionValuesToOverride=None):
        if optionValuesToOverride is not None:
            settings = []
            for key in newOptionsToOverride:
                value = optionValuesToOverride[newOptionsToOverride.index(key)]
                settings.append(f"{key}={value}")
                dhOptions[key] = value
            _LOGGER.debug(f"{self._name}: Setting device options with retrieved values: {', '.join(settings)}")
        else:
            settings = []
            for key, value in newOptionsToOverride.items():
                settings.append(f"{key}={value}")
                dhOptions[key] = value
            _LOGGER.debug(f"{self._name}: Overwriting device options with new settings: {', '.join(settings)}")
        return dhOptions

    async def SendStateToDh(self):
        opt_list = ["Pow", "Dmod", "Dwet", "WdSpd", "SwUpDn", "ChildLock", "Lig", "Health", "Quiet"]

        filtered_opt = []
        filtered_p = []
        for name in opt_list:
            val = self._dhOptions.get(name)
            if val not in ("", None):
                filtered_opt.append(f'"{name}"')
                filtered_p.append(str(val))

        # Handle beeper (Quiet property: 0 = beep on, 2 = beep off)
        buzzer_value = 0 if self._beeper_enabled else 2
        filtered_opt.append('"Quiet"')
        filtered_p.append(str(buzzer_value))
        _LOGGER.debug(f"{self._name}: Sending command with beeper {'enabled' if self._beeper_enabled else 'disabled'} (Quiet={buzzer_value})")

        statePackJson = '{"opt":[' + ",".join(filtered_opt) + '],"p":[' + ",".join(filtered_p) + '],"t":"cmd","sub":"' + self._sub_mac_addr + '"}'

        if self.encryption_version == 1:
            cipher = self.CIPHER
            sentJsonPayload = '{"cid":"app","i":0,"pack":"' + base64.b64encode(cipher.encrypt(Pad(statePackJson).encode("utf8"))).decode("utf-8") + '","t":"pack","tcid":"' + str(self._mac_addr) + '","uid":{}'.format(self._uid) + "}"
        elif self.encryption_version == 2:
            pack, tag = EncryptGCM(self._encryption_key, statePackJson)
            sentJsonPayload = '{"cid":"app","i":0,"pack":"' + pack + '","t":"pack","tcid":"' + str(self._mac_addr) + '","uid":{}'.format(self._uid) + ',"tag":"' + tag + '"}'
            cipher = GetGCMCipher(self._encryption_key)
        result = await FetchResult(cipher, self._ip_addr, self._port, sentJsonPayload, encryption_version=self.encryption_version)
        _LOGGER.debug(f"{self._name}: Command sent successfully: {str(result)}")

    def UpdateHAState(self):
        """Update Home Assistant state from device state."""
        # Update power state
        self._is_on = self._dhOptions["Pow"] == 1

        # Update target humidity (Dwet: 3=30%, 13=80%, increments of 5%)
        if self._dhOptions["Dwet"] is not None:
            self._target_humidity = self._dhOptions["Dwet"] * 5 + 15
            _LOGGER.debug(f"{self._name}: Target humidity: {self._target_humidity}%")

        # Update current humidity
        if self._dhOptions["DwatSen"] is not None:
            self._current_humidity = self._dhOptions["DwatSen"]
            _LOGGER.debug(f"{self._name}: Current humidity: {self._current_humidity}%")

        # Update mode
        for key, value in MODES_MAPPING.get("Dmod").items():
            if value == self._dhOptions["Dmod"]:
                self._mode = key
                break
        _LOGGER.debug(f"{self._name}: Mode: {self._mode}")

        # Update fan mode
        wd_spd = self._dhOptions["WdSpd"]
        if wd_spd == 0:
            self._fan_mode = "auto"
        elif wd_spd == 1:
            self._fan_mode = "low"
        elif wd_spd == 3:
            self._fan_mode = "medium"
        elif wd_spd == 5:
            self._fan_mode = "high"
        _LOGGER.debug(f"{self._name}: Fan mode: {self._fan_mode}")

        # Update swing
        self._swing_on = self._dhOptions["SwUpDn"] == 1

        # Update temperature sensor
        if self._has_temp_sensor and self._dhOptions["TemSen"] is not None:
            if self._temp_sensor_offset is None:
                temp_c = self._process_temp_sensor(self._dhOptions["TemSen"])
            else:
                if self._temp_sensor_offset is True:
                    temp_c = self._dhOptions["TemSen"] - TEMSEN_OFFSET
                elif self._temp_sensor_offset is False:
                    temp_c = self._dhOptions["TemSen"]
            self._current_temperature = temp_c
            _LOGGER.debug(f"{self._name}: Current temperature: {self._current_temperature}°C")

        # Update status indicators
        self._water_tank_full = self._dhOptions["DwatFul"] == 1
        self._filter_needs_cleaning = self._dhOptions["Dfltr"] == 1
        self._error_state = self._dhOptions["AllErr"] == 1
        self._pm25_level = self._dhOptions["PM2P5"]
        self._air_quality = self._dhOptions["airQlt"]

    async def SyncState(self, dhOptions={}):
        """Sync device state."""
        _LOGGER.debug(f"{self._name}: Starting device state sync")

        # Check for optional sensors on first run
        if self._has_temp_sensor is None:
            try:
                temp_sensor = await self.GreeGetValues(["TemSen"])
                if temp_sensor:
                    self._has_temp_sensor = True
                    _LOGGER.debug("Device has a built-in temperature sensor")
                else:
                    self._has_temp_sensor = False
            except Exception:
                _LOGGER.debug("Could not determine temperature sensor availability")

        optionsToFetch = self._optionsToFetch

        try:
            currentValues = await self.GreeGetValues(optionsToFetch)
        except Exception as e:
            _LOGGER.warning(f"{self._name}: Failed to communicate with device {self._ip_addr}:{self._port}: {str(e)}")
            if not self._disable_available_check:
                self._device_online = False
        else:
            if not self._disable_available_check:
                self._device_online = True

            self._dhOptions = self.SetDhOptions(self._dhOptions, optionsToFetch, currentValues)

            if not (dhOptions == {}):
                self._dhOptions = self.SetDhOptions(self._dhOptions, dhOptions)

            if not self._firstTimeRun:
                if not (dhOptions == {}):
                    try:
                        await self.SendStateToDh()
                    except Exception as e:
                        _LOGGER.warning(f"{self._name}: Failed to send state to device: {str(e)}")
                        if not self._disable_available_check:
                            self._device_online = False
            else:
                self._firstTimeRun = False

            self.UpdateHAState()
            _LOGGER.debug(f"{self._name}: Finished device state sync")

    @property
    def should_poll(self):
        return True

    @property
    def available(self):
        if self._disable_available_check:
            return True
        return self._device_online if self._device_online is not None else True

    async def async_update(self):
        """Retrieve latest state."""
        _LOGGER.debug("async_update()")
        if not self._encryption_key:
            if self.encryption_version == 1:
                key = await GetDeviceKey(self._mac_addr, self._ip_addr, self._port)
                if key:
                    self._encryption_key = key
                    self.CIPHER = AES.new(self._encryption_key, AES.MODE_ECB)
                    await self.SyncState()
            elif self.encryption_version == 2:
                key = await GetDeviceKeyGCM(self._mac_addr, self._ip_addr, self._port)
                if key:
                    self._encryption_key = key
                    self.CIPHER = GetGCMCipher(self._encryption_key)
                    await self.SyncState()
        else:
            await self.SyncState()

    @property
    def name(self):
        return self._name

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._mac_addr)},
            name=self._name,
            manufacturer="Gree",
            model="Dehumidifier",
        )

    @property
    def is_on(self) -> bool:
        """Return True if the device is on."""
        return self._is_on

    @property
    def mode(self) -> str:
        """Return the current mode."""
        return self._mode

    @property
    def available_modes(self) -> list:
        """Return available modes."""
        return self._available_modes

    @property
    def target_humidity(self) -> int:
        """Return the target humidity."""
        return self._target_humidity

    @property
    def current_humidity(self) -> int:
        """Return the current humidity."""
        return self._current_humidity

    @property
    def min_humidity(self) -> int:
        """Return the minimum humidity."""
        return MIN_HUMIDITY

    @property
    def max_humidity(self) -> int:
        """Return the maximum humidity."""
        return MAX_HUMIDITY

    @property
    def supported_features(self):
        """Return supported features."""
        return SUPPORT_FLAGS

    @property
    def extra_state_attributes(self):
        """Return additional state attributes."""
        attributes = {}

        if self._current_temperature is not None:
            attributes["current_temperature"] = self._current_temperature
            attributes["temperature_unit"] = "°C"

        if self._water_tank_full:
            attributes["water_tank_full"] = self._water_tank_full

        if self._filter_needs_cleaning:
            attributes["filter_needs_cleaning"] = self._filter_needs_cleaning

        if self._pm25_level is not None:
            attributes["pm25_level"] = self._pm25_level

        if self._air_quality is not None:
            attributes["air_quality"] = self._air_quality

        if self._error_state:
            attributes["error"] = self._error_state

        attributes["fan_mode"] = self._fan_mode
        attributes["swing_on"] = self._swing_on

        return attributes if attributes else None

    async def async_turn_on(self, **kwargs):
        """Turn the device on."""
        await self.SyncState({"Pow": 1})
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        """Turn the device off."""
        await self.SyncState({"Pow": 0})
        self.async_write_ha_state()

    async def async_set_humidity(self, humidity: int):
        """Set target humidity."""
        # Convert humidity percentage to Dwet value (3=30%, 13=80%)
        # Round to nearest 5%
        humidity = max(MIN_HUMIDITY, min(MAX_HUMIDITY, humidity))
        humidity_rounded = round(humidity / 5) * 5
        dwet_value = (humidity_rounded - 15) // 5
        
        await self.SyncState({"Dwet": dwet_value})
        _LOGGER.debug(f"{self._name}: Set target humidity to {humidity_rounded}% (Dwet={dwet_value})")
        self.async_write_ha_state()

    async def async_set_mode(self, mode: str):
        """Set the dehumidifier mode."""
        if mode not in self._available_modes:
            _LOGGER.error(f"Invalid mode: {mode}")
            return

        dmod_value = MODES_MAPPING.get("Dmod").get(mode)
        await self.SyncState({"Dmod": dmod_value})
        _LOGGER.debug(f"{self._name}: Set mode to {mode} (Dmod={dmod_value})")
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        _LOGGER.info("Gree dehumidifier device added to hass()")
        await self.async_update()