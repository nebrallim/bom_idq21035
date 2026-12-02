"""Sensor platform for BOM IDQ21035 warnings."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .coordinator import BomWarningCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the warning sensor."""
    coordinator: BomWarningCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BomIDQ21035Sensor(coordinator)])


class BomIDQ21035Sensor(CoordinatorEntity[BomWarningCoordinator], SensorEntity):
    """Expose the parsed BOM product as a Home Assistant sensor."""

    _attr_has_entity_name = True
    _attr_name = "Warnings"
    _attr_icon = "mdi:weather-lightning"
    _attr_attribution = "Data provided by the Australian Bureau of Meteorology"

    def __init__(self, coordinator: BomWarningCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = "bom_idq21035_warnings"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "IDQ21035")},
            name="BOM Southeast Queensland",
            manufacturer="Australian Bureau of Meteorology",
            model="Warnings for product IDQ21035",
        )

    @property
    def native_value(self) -> int | None:
        """Return the number of non-cancelled warning-area records."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data["count"]

    @property
    def extra_state_attributes(self) -> dict:
        """Expose warnings in the BoM-style format used by compatible cards."""
        if self.coordinator.data is None:
            return {}
        result = dict(self.coordinator.data["metadata"])
        result["warnings"] = self.coordinator.data["warnings"]
        result["zone_count"] = self.coordinator.data["zone_count"]
        result["added_areas"] = self.coordinator.data["metadata"].get("added_areas", [])
        result["removed_areas"] = self.coordinator.data["metadata"].get("removed_areas", [])
        return result
