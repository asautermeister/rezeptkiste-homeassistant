"""Wochenplan als Kalender."""

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import RezeptkisteError
from .const import DOMAIN, MAX_RANGE_DAYS
from .coordinator import PlanCoordinator, RezeptkisteConfigEntry
from .entity import RezeptkisteEntity

PARALLEL_UPDATES = 0
# Höchstens gut zwei Jahre am Stück, damit eine riesige Abfrage den Server nicht beschäftigt
MAX_REQUESTS = 8


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RezeptkisteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Kalender anlegen, wenn der Wochenplan verfügbar ist."""
    if plan := entry.runtime_data.plan:
        async_add_entities([PlanCalendar(plan, "plan")])


def total_minutes(entry: dict[str, Any]) -> int:
    """Vorbereitung, Kochen und Ruhen zusammen."""
    return sum(entry.get(key) or 0 for key in ("prep_min", "cook_min", "rest_min"))


class PlanCalendar(RezeptkisteEntity[PlanCoordinator], CalendarEntity):
    """Ein ganztägiger Eintrag je geplantem Rezept."""

    def _event(self, day: date, entry: dict[str, Any]) -> CalendarEvent:
        details = []
        if entry["servings"]:
            details.append(f"{entry['servings']:g} {entry['servings_unit'] or ''}".strip())
        if minutes := total_minutes(entry):
            details.append(f"{minutes} min")
        lines = [" · ".join(details), entry["recipe"]["url"] or ""]
        return CalendarEvent(
            start=day,
            end=day + timedelta(days=1),
            summary=entry["recipe"]["title"],
            description="\n".join(line for line in lines if line) or None,
            uid=f"{self.unique_id}_{entry['id']}",
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Nächster Eintrag, heute eingeschlossen."""
        today = dt_util.now().date()
        for day, entries in sorted(self.coordinator.data.items()):
            if day >= today:
                return self._event(day, entries[0])
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Einträge im Zeitraum, in Stücken, wie sie die Schnittstelle erlaubt."""
        first = dt_util.as_local(start_date).date()
        # Das Ende zählt nicht mehr mit: Bis Mitternacht heißt bis zum Vortag
        last = (dt_util.as_local(end_date) - timedelta(microseconds=1)).date()
        events: list[CalendarEvent] = []
        for _ in range(MAX_REQUESTS):
            if first > last:
                break
            until = min(last, first + timedelta(days=MAX_RANGE_DAYS - 1))
            try:
                days = await self.coordinator.days(first, until)
            except RezeptkisteError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="update_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            events += [self._event(day, entry) for day, entries in sorted(days.items()) for entry in entries]
            first = until + timedelta(days=1)
        return events
