import logging
from homeassistant.components.humidifier import (
    HumidifierEntity,
    HumidifierEntityFeature,
    HumidifierDeviceClass,
)
from homeassistant.const import STATE_ON, STATE_OFF
from .const import DOMAIN, COORDINATORS

_LOGGER = logging.getLogger(__name__)

# Mappings based on your Wireshark analysis
MODE_DEHUMIDIFY = "dehumidify"  # Dmod = 2
MODE_DRY = "dry"                # Dmod = 5
MODE_PURIFY = "purify"          # Dmod = 9

GREE_MODE_MAP = {
    2: MODE_DEHUMIDIFY,
    5: MODE_DRY,
    9: MODE_PURIFY,
}
GREE_MODE_MAP_REVERSE = {v: k for k, v in GREE_MODE_MAP.items()}

async def async_setup_entry(hass, config_entry, async_add_entities):
    """Set up the Gree Humidifier."""
    coordinators = hass.data[DOMAIN][COORDINATORS]
    entities = []

    for coordinator in coordinators:
        # Check if device supports dehumidifier properties (Dmod)
        # We check the raw props dictionary if available, or the patched property
        device = coordinator.device
        if hasattr(device, "dmod") and device.dmod is not None:
             entities.append(GreeDehumidifier(coordinator))
        # Fallback: if dmod is 0 (default), it might still be a dehumidifier if it has Dwet
        elif hasattr(device, "dwet") and device.dwet is not None:
             entities.append(GreeDehumidifier(coordinator))

    async_add_entities(entities)

class GreeDehumidifier(HumidifierEntity):
    """Representation of a Gree Dehumidifier."""

    _attr_device_class = HumidifierDeviceClass.DEHUMIDIFIER
    _attr_supported_features = HumidifierEntityFeature.MODES

    def __init__(self, coordinator):
        self.coordinator = coordinator
        self._device = coordinator.device
        self._attr_name = self._device.name
        self._attr_unique_id = f"{self._device.mac}_humidifier"
        self._attr_available_modes = [MODE_DEHUMIDIFY, MODE_DRY, MODE_PURIFY]

    @property
    def should_poll(self):
        return False

    @property
    def available(self):
        return self.coordinator.last_update_success

    @property
    def is_on(self):
        """Return true if the device is on."""
        return self._device.power

    @property
    def current_humidity(self):
        """Return the current humidity."""
        # DwatSen is already supported by library as 'current_humidity' usually,
        # otherwise we assume the patch adds 'current_humidity_prop'
        # Adjust based on how the library exposes DwatSen. 
        # If it's standard greeclimate, it might be `device.current_humidity`
        return getattr(self._device, "current_humidity", None)

    @property
    def target_humidity(self):
        """Return the humidity we try to reach."""
        # Dwet: 3=30%, 13=80%.
        if self._device.dwet is None:
            return None
        return self._device.dwet * 10

    @property
    def mode(self):
        """Return current mode."""
        return GREE_MODE_MAP.get(self._device.dmod, MODE_DEHUMIDIFY)

    async def async_turn_on(self, **kwargs):
        """Turn the device on."""
        self._device.power = True
        await self.coordinator.push_state_update()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        """Turn the device off."""
        self._device.power = False
        await self.coordinator.push_state_update()
        self.async_write_ha_state()

    async def async_set_humidity(self, humidity):
        """Set new target humidity."""
        # Map 30-80% back to 3-13
        # Clamp values
        val = int(humidity / 10)
        if val < 3: val = 3
        if val > 13: val = 13
        
        self._device.dwet = val
        await self.coordinator.push_state_update()
        self.async_write_ha_state()

    async def async_set_mode(self, mode):
        """Set new mode."""
        if mode not in GREE_MODE_MAP_REVERSE:
            _LOGGER.error("Invalid mode: %s", mode)
            return
        
        self._device.dmod = GREE_MODE_MAP_REVERSE[mode]
        await self.coordinator.push_state_update()
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        """Run when entity about to be added."""
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
