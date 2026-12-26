"""Gemeinsame Grundlage der Entitäten."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RezeptkisteCoordinator


class RezeptkisteEntity[CoordinatorT: RezeptkisteCoordinator](CoordinatorEntity[CoordinatorT]):
    """Entität einer Rezeptkiste."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CoordinatorT, key: str) -> None:
        """Kennung und Gerät setzen."""
        super().__init__(coordinator)
        installation = str(coordinator.config_entry.unique_id)
        self._attr_translation_key = key
        self._attr_unique_id = f"{installation}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, installation)})
