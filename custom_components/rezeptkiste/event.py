"""Ereignis, wenn eine Backphase oder ein Koch-Timer abläuft."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_BAKE, KIND_COOK
from .coordinator import RezeptkisteConfigEntry, Timer, TimerCoordinator
from .entity import RezeptkisteEntity

PARALLEL_UPDATES = 0
EVENT_FINISHED = "finished"
KEYS = {KIND_BAKE: "timer", KIND_COOK: "cook_timer"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RezeptkisteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Je Art ein Ereignis, wenn sie verfügbar ist."""
    if timers := entry.runtime_data.timers:
        async_add_entities(TimerEvent(timers, KEYS[kind], kind) for kind in sorted(timers.kinds))


class TimerEvent(RezeptkisteEntity[TimerCoordinator], EventEntity):
    """Meldet jede abgelaufene Phase und jeden Koch-Timer einmal."""

    _attr_event_types = [EVENT_FINISHED]

    def __init__(self, coordinator: TimerCoordinator, key: str, kind: str) -> None:
        """Welche Art gemeldet wird."""
        super().__init__(coordinator, key)
        self._kind = kind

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
        if timer.kind != self._kind:
            return
        self._trigger_event(EVENT_FINISHED, timer.details)
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Abfragen allein ändern nichts am letzten Ereignis."""
