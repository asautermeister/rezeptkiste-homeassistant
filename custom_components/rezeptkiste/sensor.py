"""Sensoren: heute geplant, wird gerade gebacken, nächster und laufende Timer, Status."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .calendar import total_minutes
from .const import KIND_BAKE, KIND_COOK
from .coordinator import (
    PlanCoordinator,
    RezeptkisteConfigEntry,
    Status,
    StatusCoordinator,
    Timer,
    TimerCoordinator,
)
from .entity import RezeptkisteEntity

PARALLEL_UPDATES = 0
# Längere Zustände nimmt Home Assistant nicht an
MAX_STATE = 255


@dataclass(frozen=True, kw_only=True)
class StatusDescription(SensorEntityDescription):
    """Woher ein Status-Sensor seinen Wert nimmt."""

    value: Callable[[Status], int | datetime | None]


STATUS_SENSORS = (
    StatusDescription(key="problems", state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.problems),
    StatusDescription(key="review", state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.review),
    StatusDescription(key="failed", state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.failed),
    # Nur beim nächtlichen Backup der App: Sichert ein anderer Container, kennt sie den Zeitpunkt nicht
    StatusDescription(
        key="last_backup", device_class=SensorDeviceClass.TIMESTAMP, value=lambda s: s.last_backup
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RezeptkisteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Sensoren der verfügbaren Bereiche anlegen."""
    data = entry.runtime_data
    entities: list[SensorEntity] = []
    if data.plan:
        entities.append(TodaySensor(data.plan, "today"))
    if data.timers:
        if KIND_BAKE in data.timers.kinds:
            entities.append(BakingSensor(data.timers, "baking", KIND_BAKE))
            entities.append(NextTimerSensor(data.timers, "next_timer", KIND_BAKE))
            entities.append(RunningTimersSensor(data.timers, "running_timers", KIND_BAKE))
        if KIND_COOK in data.timers.kinds:
            entities.append(NextTimerSensor(data.timers, "next_cook_timer", KIND_COOK))
            entities.append(RunningTimersSensor(data.timers, "running_cook_timers", KIND_COOK))
    if data.status:
        entities += [
            StatusSensor(data.status, description)
            for description in STATUS_SENSORS
            if description.key != "last_backup" or data.status.data.nightly
        ]
    async_add_entities(entities)


def title_state(titles: Iterable[str]) -> str:
    """Titel, mit Komma getrennt. „nothing“ wird in der Oberfläche übersetzt."""
    text = ", ".join(titles) or "nothing"
    return text if len(text) <= MAX_STATE else f"{text[: MAX_STATE - 1]}…"


def timer_list(timers: list[Timer]) -> list[dict[str, Any]]:
    """Alle Timer einzeln, der früheste zuerst."""
    return [{**t.details, "ends_at": t.ends_at.isoformat()} for t in timers]


class TodaySensor(RezeptkisteEntity[PlanCoordinator], SensorEntity):
    """Was heute geplant ist."""

    _unrecorded_attributes = frozenset({"recipes"})

    async def async_added_to_hass(self) -> None:
        """Um Mitternacht auf den neuen Tag umschalten, ohne auf die nächste Abfrage zu warten."""
        await super().async_added_to_hass()

        @callback
        def _new_day(_now: datetime) -> None:
            self.async_write_ha_state()

        self.async_on_remove(async_track_time_change(self.hass, _new_day, hour=0, minute=0, second=0))

    @property
    def _entries(self) -> list[dict[str, Any]]:
        return self.coordinator.data.get(dt_util.now().date(), [])

    @property
    def native_value(self) -> str:
        """Titel der geplanten Rezepte."""
        return title_state(e["recipe"]["title"] for e in self._entries)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Die Rezepte einzeln, z. B. für eine eigene Karte."""
        return {
            "recipes": [
                {
                    "title": e["recipe"]["title"],
                    "url": e["recipe"]["url"],
                    "servings": e["servings"],
                    "servings_unit": e["servings_unit"],
                    "minutes": total_minutes(e) or None,
                }
                for e in self._entries
            ]
        }


class TimerSensor(RezeptkisteEntity[TimerCoordinator], SensorEntity):
    """Gemeinsames der Timer-Sensoren: Jeder kennt nur eine Art."""

    def __init__(self, coordinator: TimerCoordinator, key: str, kind: str) -> None:
        """Welche Art gezeigt wird."""
        super().__init__(coordinator, key)
        self._kind = kind

    @property
    def _timers(self) -> list[Timer]:
        return self.coordinator.of_kind(self._kind)


class BakingSensor(TimerSensor):
    """Welche Rezepte gerade gebacken werden. Abgelaufene Phasen zählen mit, bis jemand weiterschaltet."""

    _unrecorded_attributes = frozenset({"timers"})

    @property
    def native_value(self) -> str:
        """Titel, jeder nur einmal, der mit dem frühesten Ende zuerst."""
        return title_state(dict.fromkeys(t.details["recipe"] for t in self._timers))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Phase, Person, Link und Ende je Backvorgang."""
        return {"timers": timer_list(self._timers)}


class NextTimerSensor(TimerSensor):
    """Wann der nächste Timer endet."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def _timer(self) -> Timer | None:
        now = dt_util.utcnow()
        return next((t for t in self._timers if t.ends_at > now), None)

    @property
    def native_value(self) -> datetime | None:
        """Endzeitpunkt, None = es läuft nichts."""
        return timer.ends_at if (timer := self._timer) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Bezeichnung, Person und Rezept."""
        return timer.details if (timer := self._timer) else None


class RunningTimersSensor(TimerSensor):
    """Wie viele Timer offen sind. Abgelaufene zählen mit, bis jemand weiterschaltet oder ausschaltet."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"timers"})

    @property
    def native_value(self) -> int:
        """Anzahl."""
        return len(self._timers)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Alle Timer, der früheste zuerst."""
        return {"timers": timer_list(self._timers)}


class StatusSensor(RezeptkisteEntity[StatusCoordinator], SensorEntity):
    """Eine Zahl oder ein Zeitpunkt aus dem Status."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    entity_description: StatusDescription

    def __init__(self, coordinator: StatusCoordinator, description: StatusDescription) -> None:
        """Beschreibung merken."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | datetime | None:
        """Aktueller Wert."""
        return self.entity_description.value(self.coordinator.data)
