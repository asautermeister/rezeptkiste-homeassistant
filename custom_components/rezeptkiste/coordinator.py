"""Regelmäßiges Abfragen der Rezeptkiste."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    RezeptkisteAuthError,
    RezeptkisteClient,
    RezeptkisteDisabledError,
    RezeptkisteError,
    RezeptkisteRateLimitError,
    available_areas,
)
from .const import (
    DOMAIN,
    INTERVAL_INFO,
    INTERVAL_PLAN,
    INTERVAL_SHOPPING,
    INTERVAL_STATUS,
    INTERVAL_TIMERS,
    KIND_COOK,
    LOGGER,
    PLAN_DAYS,
)

type RezeptkisteConfigEntry = ConfigEntry[RezeptkisteData]


@dataclass
class RezeptkisteData:
    """Was zu einer eingerichteten Rezeptkiste gehört. None = Bereich nicht verfügbar."""

    client: RezeptkisteClient
    info: InfoCoordinator
    plan: PlanCoordinator | None = None
    timers: TimerCoordinator | None = None
    shopping: ShoppingCoordinator | None = None
    status: StatusCoordinator | None = None


class RezeptkisteCoordinator[DataT](DataUpdateCoordinator[DataT]):
    """Gemeinsame Fehlerbehandlung."""

    config_entry: RezeptkisteConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
        name: str,
        interval: timedelta,
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"Rezeptkiste {name}",
            update_interval=interval,
            always_update=False,
        )
        self.client = client

    async def _async_update_data(self) -> DataT:
        try:
            return await self._fetch()
        except RezeptkisteAuthError as err:
            # Home Assistant fragt dann nach einem neuen Token
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except RezeptkisteRateLimitError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="rate_limited",
                retry_after=err.retry_after,
            ) from err
        except RezeptkisteDisabledError as err:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="disabled") from err
        except RezeptkisteError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def _fetch(self) -> DataT:
        raise NotImplementedError


class InfoCoordinator(RezeptkisteCoordinator[dict[str, Any]]):
    """Version und verfügbare Bereiche. Ändert sich daran etwas, wird neu geladen."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(hass, entry, client, "Info", INTERVAL_INFO)

    async def _fetch(self) -> dict[str, Any]:
        info = await self.client.info()
        # Ohne die Uhrzeit, sonst gälte jede Antwort als Änderung
        return {
            "installation_id": info["installation_id"],
            "version": info.get("version"),
            "areas": available_areas(info),
        }

    @callback
    def watch(self) -> CALLBACK_TYPE:
        """Neu laden, sobald Version oder Bereiche anders sind als beim Einrichten."""
        before = self.data

        @callback
        def _changed() -> None:
            if self.last_update_success and self.data != before:
                self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

        return self.async_add_listener(_changed)


class PlanCoordinator(RezeptkisteCoordinator[dict[date, list[dict[str, Any]]]]):
    """Wochenplan der nächsten Tage."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(hass, entry, client, "Wochenplan", INTERVAL_PLAN)

    async def _fetch(self) -> dict[date, list[dict[str, Any]]]:
        today = dt_util.now().date()
        return await self.days(today, today + timedelta(days=PLAN_DAYS - 1))

    async def days(self, first: date, last: date) -> dict[date, list[dict[str, Any]]]:
        """Geplante Rezepte je Tag; Tage ohne Rezept fehlen."""
        data = await self.client.plan(first, last)
        return {date.fromisoformat(day["date"]): day["entries"] for day in data["days"] if day["entries"]}


@dataclass(frozen=True)
class Timer:
    """Eine Backphase oder ein Koch-Timer. Der Endzeitpunkt gilt in der Uhr von Home Assistant."""

    id: str
    kind: str
    ends_at: datetime
    # Ende laut Rezeptkiste: verlängert jemand, ist es ein neues Ende
    key: tuple[str, str]
    details: dict[str, Any] = field(compare=False)
    label: str = ""
    person: str = ""


def _details(timer: dict[str, Any]) -> dict[str, Any]:
    """Angaben für Attribute und Ereignisse."""
    details = {
        "label": timer["label"],
        "person": timer["person"],
        "recipe": timer["recipe"]["title"],
        "url": timer["recipe"]["url"],
    }
    if timer["kind"] == KIND_COOK:
        return {**details, "minutes": round(timer["seconds"] / 60)}
    return {**details, "phase": timer["phase"], "phases": timer["phases"], "next": timer["next"]}


class TimerCoordinator(RezeptkisteCoordinator[list[Timer]]):
    """Laufende Backphasen und Koch-Timer. Meldet den Ablauf auf die Sekunde, nicht erst beim Abfragen."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
        kinds: frozenset[str],
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(hass, entry, client, "Timer", INTERVAL_TIMERS)
        self.kinds = kinds
        self._offset = timedelta()
        self._reported: set[tuple[str, str]] = set()
        self._finished_listeners: list[Callable[[Timer], None]] = []
        self._cancel_alarm: CALLBACK_TYPE | None = None

    async def _fetch(self) -> list[Timer]:
        data = await self.client.timers()
        # Gehen die Uhren auseinander, wird umgerechnet. Kleine Abweichungen (Laufzeit der
        # Anfrage) bleiben außen vor, sonst wanderte der Endzeitpunkt bei jeder Abfrage.
        offset = dt_util.parse_datetime(data["now"], raise_on_error=True) - dt_util.utcnow()
        if abs(offset - self._offset) > timedelta(seconds=2):
            self._offset = offset
        timers = [
            Timer(
                id=t["id"],
                kind=t["kind"],
                ends_at=dt_util.parse_datetime(t["ends_at"], raise_on_error=True) - self._offset,
                key=(t["id"], t["ends_at"]),
                label=t["label"],
                person=t["person"],
                details=_details(t),
            )
            # Was eine neuere Rezeptkiste sonst noch liefert, bleibt außen vor
            for t in data["timers"]
            if t["kind"] in self.kinds
        ]
        return sorted(timers, key=lambda t: t.ends_at)

    def of_kind(self, kind: str) -> list[Timer]:
        """Nur Timer einer Art, der früheste zuerst."""
        return [t for t in self.data if t.kind == kind]

    @callback
    def watch(self) -> CALLBACK_TYPE:
        """Ab jetzt Abläufe melden. Was beim Start schon abgelaufen war, wird nicht nachgemeldet."""
        now = dt_util.utcnow()
        self._reported = {t.key for t in self.data if t.ends_at <= now}
        remove = self.async_add_listener(self._check)
        self._set_alarm()

        @callback
        def _stop() -> None:
            remove()
            if self._cancel_alarm:
                self._cancel_alarm()
                self._cancel_alarm = None

        return _stop

    @callback
    def on_finished(self, listener: Callable[[Timer], None]) -> CALLBACK_TYPE:
        """Bei jeder abgelaufenen Phase aufrufen."""
        self._finished_listeners.append(listener)
        return lambda: self._finished_listeners.remove(listener)

    @callback
    def _check(self) -> None:
        """Abgelaufene Phasen melden, jede genau einmal."""
        now = dt_util.utcnow()
        finished = [t for t in self.data if t.ends_at <= now and t.key not in self._reported]
        self._reported = {t.key for t in self.data if t.key in self._reported} | {t.key for t in finished}
        for timer in finished:
            for listener in list(self._finished_listeners):
                listener(timer)
        self._set_alarm()

    @callback
    def _set_alarm(self) -> None:
        """Wecker auf das nächste Ende stellen."""
        if self._cancel_alarm:
            self._cancel_alarm()
            self._cancel_alarm = None
        now = dt_util.utcnow()
        if ends := [t.ends_at for t in self.data if t.ends_at > now]:
            self._cancel_alarm = async_track_point_in_utc_time(self.hass, self._alarm, min(ends))

    async def _alarm(self, _now: datetime) -> None:
        """Vor dem Melden nachfragen: Vielleicht hat gerade jemand verlängert oder weitergeschaltet."""
        self._cancel_alarm = None
        await self.async_refresh()
        # Unverändert oder nicht erreichbar: Dann gibt es keine Rückmeldung, und es gilt der letzte Stand
        self._check()
        self.async_update_listeners()


class ShoppingCoordinator(RezeptkisteCoordinator[dict[str, Any] | None]):
    """Neueste Einkaufsliste, None = es gibt keine."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(hass, entry, client, "Einkaufsliste", INTERVAL_SHOPPING)

    async def _fetch(self) -> dict[str, Any] | None:
        return (await self.client.shopping_list())["list"]


@dataclass(frozen=True)
class Status:
    """Wie es der Rezeptkiste geht."""

    problems: int
    review: int
    failed: int
    # Sichert die App selbst jede Nacht? Nur dann kennt sie den Zeitpunkt
    nightly: bool
    last_backup: datetime | None


class StatusCoordinator(RezeptkisteCoordinator[Status]):
    """Probleme, ungeprüfte Rezepte, letztes Backup."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RezeptkisteConfigEntry,
        client: RezeptkisteClient,
    ) -> None:
        """Abfrage einrichten."""
        super().__init__(hass, entry, client, "Status", INTERVAL_STATUS)

    async def _fetch(self) -> Status:
        data = await self.client.status()
        last = data["backup"]["last_at"]
        return Status(
            problems=data["problems"],
            review=data["recipes"]["review"],
            failed=data["recipes"]["failed"],
            nightly=data["backup"]["nightly"],
            last_backup=dt_util.parse_datetime(last, raise_on_error=True) if last else None,
        )

    @callback
    def watch(self) -> CALLBACK_TYPE:
        """Neu laden, wenn das nächtliche Backup ein- oder ausgeschaltet wurde: Der Sensor kommt oder geht."""
        before = self.data.nightly

        @callback
        def _changed() -> None:
            if self.last_update_success and self.data.nightly != before:
                self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

        return self.async_add_listener(_changed)
