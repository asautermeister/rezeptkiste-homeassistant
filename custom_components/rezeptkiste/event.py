"""Ereignis, wenn eine Backphase abläuft."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RezeptkisteConfigEntry, Timer, TimerCoordinator
from .entity import RezeptkisteEntity

PARALLEL_UPDATES = 0
EVENT_FINISHED = "finished"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RezeptkisteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ereignis anlegen, wenn Backphasen verfügbar sind."""
    if timers := entry.runtime_data.timers:
        async_add_entities([TimerEvent(timers, "timer")])


class TimerEvent(RezeptkisteEntity[TimerCoordinator], EventEntity):
    """Meldet jede abgelaufene Phase einmal."""

    _attr_event_types = [EVENT_FINISHED]

    @property
    def available(self) -> bool:
        """Immer verfügbar: Der Ablauf wird auch gemeldet, wenn die Rezeptkiste gerade nicht antwortet."""
        return True

    async def async_added_to_hass(self) -> None:
        """Auf Abläufe hören."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.on_finished(self._finished))

    @callback
    def _finished(self, timer: Timer) -> None:
        self._trigger_event(EVENT_FINISHED, timer.details)
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Abfragen allein ändern nichts am letzten Ereignis."""
