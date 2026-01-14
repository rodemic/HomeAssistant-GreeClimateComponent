"""Support for Gree sensors."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, TEMP_CELSIUS, CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import GreeEntity, GreeEntityDescription

_LOGGER = logging.getLogger(__name__)


@dataclass
class GreeSensorEntityDescription(GreeEntityDescription, SensorEntityDescription):
    """Describes Gree sensor entity."""
    pass


SENSORS: tuple[GreeSensorEntityDescription, ...] = (
    # Climate sensors
    GreeSensorEntityDescription(
        property_key="outside_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=TEMP_CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: getattr(device, "_current_outside_temperature", None),
        exists_fn=lambda description, device: hasattr(device, "_has_outside_temp_sensor") and device._has_outside_temp_sensor,
    ),
    GreeSensorEntityDescription(
        property_key="room_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: getattr(device, "_current_room_humidity", None),
        exists_fn=lambda description, device: hasattr(device, "_has_room_humidity_sensor") and device._has_room_humidity_sensor,
    ),
    # Dehumidifier sensors
    GreeSensorEntityDescription(
        property_key="current_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=TEMP_CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: getattr(device, "_current_temperature", None),
        exists_fn=lambda description, device: hasattr(device, "_has_temp_sensor") and device._has_temp_sensor and hasattr(device, "_dhOptions"),
    ),
    GreeSensorEntityDescription(
        property_key="current_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: getattr(device, "_current_humidity", None),
        exists_fn=lambda description, device: hasattr(device, "_dhOptions"),
    ),
    GreeSensorEntityDescription(
        property_key="pm25",
        device_class=SensorDeviceClass.PM25,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: getattr(device, "_pm25_level", None),
        exists_fn=lambda description, device: hasattr(device, "_has_pm25_sensor") and device._has_pm25_sensor,
    ),
    GreeSensorEntityDescription(
        property_key="air_quality",
        icon="mdi:air-filter",
        value_fn=lambda device: "excellent" if getattr(device, "_air_quality", None) == 1 else "poor",
        exists_fn=lambda description, device: hasattr(device, "_has_air_quality_sensor") and device._has_air_quality_sensor,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Gree sensor entities based on a config entry."""
    from .const import DOMAIN
    
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    device = entry_data.get("device")
    
    if not device:
        _LOGGER.error(f"No device found for entry {entry.entry_id}")
        return
    
    entities = []
    for description in SENSORS:
        if description.exists_fn(description, device):
            entities.append(GreeSensorEntity(hass, entry, description))
    
    if entities:
        async_add_entities(entities)


class GreeSensorEntity(GreeEntity, SensorEntity):
    """Defines a Gree sensor entity."""

    entity_description: GreeSensorEntityDescription

    @property
    def native_value(self):
        """Return the state of the sensor."""
        if self.entity_description.value_fn:
            return self.entity_description.value_fn(self._device)
        return None
