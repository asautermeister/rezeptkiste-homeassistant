"""Inhalte, Timer, Ausfälle."""

from datetime import date, timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.rezeptkiste.const import DOMAIN
from custom_components.rezeptkiste.diagnostics import async_get_config_entry_diagnostics

from .conftest import INSTALLATION, TOKEN, Server, cook_timer, iso, planned, setup, timer

START = "2026-12-23 17:20:00+00:00"
TODAY = date(2026, 12, 23)


@pytest.fixture(autouse=True)
async def _time(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(START)


def state(hass: HomeAssistant, key: str) -> State | None:
    """Zustand über die feste Kennung finden, unabhängig von der Sprache."""
    registry = er.async_get(hass)
    for platform in ("calendar", "event", "sensor", "todo"):
        if entity_id := registry.async_get_entity_id(platform, DOMAIN, f"{INSTALLATION}_{key}"):
            return hass.states.get(entity_id)
    return None


async def tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    """Zeit vergehen lassen."""
    freezer.tick(seconds)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_plan(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Heute, Kalender und der Wechsel um Mitternacht."""
    server.plan = {
        TODAY: [planned(1, "Linsen"), planned(2, "Salat")],
        TODAY + timedelta(days=1): [planned(3, "Gans", servings=2.5, servings_unit=None)],
        TODAY + timedelta(days=200): [planned(4, "Spargel")],
    }
    await setup(hass, entry)
    today = state(hass, "today")
    assert today.state == "Linsen, Salat"
    assert today.attributes["recipes"][0]["minutes"] == 65
    calendar = state(hass, "plan")
    assert calendar.state == "on" and calendar.attributes["message"] == "Linsen"
    assert calendar.attributes["all_day"] is True

    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": calendar.entity_id,
            "start_date_time": "2026-12-23 00:00:00",
            "duration": {"days": 365},
        },
        blocking=True,
        return_response=True,
    )
    events = result[calendar.entity_id]["events"]
    assert [(e["start"], e["end"], e["summary"]) for e in events] == [
        ("2026-12-23", "2026-12-24", "Linsen"),
        ("2026-12-23", "2026-12-24", "Salat"),
        ("2026-12-24", "2026-12-25", "Gans"),
        ("2027-07-11", "2027-07-12", "Spargel"),
    ]
    assert events[2]["description"].startswith("2.5 · 65 min\nhttps://")

    # Mitternacht in Berlin; die Rezeptkiste ist gerade weg, der Tag wechselt trotzdem
    freezer.move_to("2026-12-23 23:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert state(hass, "today").state == "Gans"


async def test_empty(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Nichts geplant, kein Timer, keine Liste."""
    await setup(hass, entry)
    assert state(hass, "today").state == "nothing"
    assert state(hass, "plan").state == "off"
    assert state(hass, "baking").state == "nothing"
    assert state(hass, "next_timer").state == "unknown"
    assert state(hass, "running_timers").state == "0"
    assert state(hass, "timer").state == "unknown"
    assert state(hass, "shopping_list").state == "0"


async def test_long_title(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Home Assistant nimmt höchstens 255 Zeichen."""
    server.plan = {TODAY: [planned(i, "x" * 60) for i in range(6)]}
    await setup(hass, entry)
    assert len(state(hass, "today").state) == 255


async def test_timer_finishes_on_time(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Genau zum Ende, genau einmal, mit allen Angaben."""
    end = dt_util.utcnow() + timedelta(seconds=100)
    server.timers = [timer("bake-1-0", end), timer("bake-2-0", end + timedelta(hours=1), person="Bernd")]
    await setup(hass, entry)
    assert dt_util.parse_datetime(state(hass, "next_timer").state) == end
    assert state(hass, "running_timers").state == "2"
    await tick(hass, freezer, 99)
    assert state(hass, "timer").state == "unknown"
    await tick(hass, freezer, 1.1)
    event = state(hass, "timer")
    assert event.attributes["event_type"] == "finished"
    assert (event.attributes["label"], event.attributes["person"], event.attributes["recipe"]) == (
        "Stückgare",
        "Anna",
        "Bauernbrot",
    )
    assert state(hass, "next_timer").attributes["person"] == "Bernd"
    assert state(hass, "running_timers").state == "2"
    for _ in range(4):
        await tick(hass, freezer, 31)
    assert state(hass, "timer").state == event.state


async def test_baking(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Welche Rezepte: nach Ende sortiert, jedes einmal, auch nach dem Ablauf."""
    now = dt_util.utcnow()
    rolls = {"id": 8, "title": "Brötchen", "url": None}
    server.timers = [
        timer("bake-1-0", now + timedelta(hours=2)),
        timer("bake-2-0", now + timedelta(seconds=20), recipe=rolls),
        timer("bake-3-0", now + timedelta(hours=1), person="Bernd"),
    ]
    await setup(hass, entry)
    baking = state(hass, "baking")
    assert baking.state == "Brötchen, Bauernbrot"
    assert [t["person"] for t in baking.attributes["timers"]] == ["Anna", "Bernd", "Anna"]
    assert baking.attributes["timers"][0]["ends_at"].startswith("2026-12-23T17:20:20")
    await tick(hass, freezer, 21)
    assert state(hass, "baking").state == "Brötchen, Bauernbrot"
    server.timers = server.timers[:1]
    await tick(hass, freezer, 31)
    assert state(hass, "baking").state == "Bauernbrot"
    server.timers = []
    await tick(hass, freezer, 31)
    assert state(hass, "baking").state == "nothing"


async def test_cook_timers(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Koch-Timer und Backphasen bleiben getrennt, unbekannte Arten außen vor."""
    now = dt_util.utcnow()
    server.scopes = [*server.scopes, "kochen"]
    server.timers = [
        cook_timer("cook-1", now + timedelta(seconds=20)),
        {"id": "grill-1", "kind": "grill", "ends_at": iso(now + timedelta(seconds=5))},
        timer("bake-1-0", now + timedelta(seconds=60)),
        cook_timer("cook-2", now + timedelta(minutes=9)),
    ]
    await setup(hass, entry)
    assert state(hass, "baking").state == "Bauernbrot"
    assert state(hass, "running_timers").state == "1"
    assert state(hass, "running_cook_timers").state == "2"
    cook = state(hass, "next_cook_timer")
    assert cook.state == "2026-12-23T17:20:20+00:00"
    assert (cook.attributes["recipe"], cook.attributes["minutes"]) == ("Nudelauflauf", 10)
    assert "phase" not in cook.attributes
    assert state(hass, "next_timer").attributes["recipe"] == "Bauernbrot"

    await tick(hass, freezer, 21)
    done = state(hass, "cook_timer")
    assert done.attributes["event_type"] == "finished"
    assert (done.attributes["label"], done.attributes["person"]) == ("Schritt 3", "Bernd")
    assert state(hass, "timer").state == "unknown"
    assert state(hass, "next_cook_timer").state == "2026-12-23T17:29:00+00:00"

    # Ausgeschaltet, dann endet die Backphase: Der Koch-Timer meldet sich nicht noch einmal
    server.timers = server.timers[2:]
    await tick(hass, freezer, 40)
    assert state(hass, "running_cook_timers").state == "1"
    assert state(hass, "timer").attributes["recipe"] == "Bauernbrot"
    assert state(hass, "cook_timer").state == done.state


async def test_only_cook_timers(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Token nur für Koch-Timer: Backen, Plan und Liste fehlen."""
    server.scopes = ["kochen"]
    await setup(hass, entry)
    assert len(hass.states.async_all()) == 3
    assert state(hass, "running_cook_timers").state == "0"
    assert state(hass, "next_cook_timer").state == "unknown"
    assert state(hass, "cook_timer").state == "unknown"


async def test_two_at_once(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Zwei gleichzeitige Abläufe sind zwei Ereignisse."""
    end = dt_util.utcnow() + timedelta(seconds=10)
    server.timers = [timer("bake-1-0", end), timer("bake-2-0", end, person="Bernd")]
    await setup(hass, entry)
    changes = async_capture_events(hass, "state_changed")
    await tick(hass, freezer, 10.1)
    persons = [
        e.data["new_state"].attributes["person"]
        for e in changes
        if e.data["entity_id"] == state(hass, "timer").entity_id
    ]
    assert persons == ["Anna", "Bernd"]


async def test_timer_changed_at_the_last_second(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Kurz vor dem Ende verlängert: erst zum neuen Ende melden."""
    end = dt_util.utcnow() + timedelta(seconds=20)
    server.timers = [timer("bake-1-0", end)]
    await setup(hass, entry)
    server.timers = [timer("bake-1-0", end + timedelta(minutes=5))]
    await tick(hass, freezer, 20.1)
    assert state(hass, "timer").state == "unknown"
    await tick(hass, freezer, 300)
    assert state(hass, "timer").state != "unknown"


async def test_timer_moved_on(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Schon weitergeschaltet: nicht mehr melden."""
    server.timers = [timer("bake-1-0", dt_util.utcnow() + timedelta(seconds=20))]
    await setup(hass, entry)
    server.timers = []
    await tick(hass, freezer, 20.1)
    assert state(hass, "timer").state == "unknown"


async def test_timer_while_offline(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Antwortet die Rezeptkiste gerade nicht, wird trotzdem gemeldet."""
    server.timers = [timer("bake-1-0", dt_util.utcnow() + timedelta(seconds=100))]
    await setup(hass, entry)
    server.status = {"*": 500}
    await tick(hass, freezer, 40)
    assert state(hass, "running_timers").state == "unavailable"
    await tick(hass, freezer, 60.1)
    assert state(hass, "timer").attributes["person"] == "Anna"


async def test_old_timer_not_reported(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Beim Start schon abgelaufen: keine Meldung."""
    server.timers = [timer("bake-1-0", dt_util.utcnow() - timedelta(minutes=5))]
    await setup(hass, entry)
    await tick(hass, freezer, 31)
    assert state(hass, "timer").state == "unknown"
    assert state(hass, "running_timers").state == "1"


async def test_clock_difference(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Die Uhr der Rezeptkiste geht drei Minuten vor."""
    server.clock_offset = timedelta(minutes=3)
    server.timers = [timer("bake-1-0", dt_util.utcnow() + timedelta(minutes=3, seconds=50))]
    await setup(hass, entry)
    await tick(hass, freezer, 45)
    assert state(hass, "timer").state == "unknown"
    await tick(hass, freezer, 5.1)
    assert state(hass, "timer").state != "unknown"


async def test_shopping_list(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Offene und erledigte Einträge, ohne Möglichkeit zum Ändern."""
    server.list = {
        "title": "Einkauf",
        "url": "https://rezepte.example.org/einkaufsliste/3",
        "entries": [
            {"id": 31, "text": "500 g Linsen", "note": "rote", "done": False},
            {"id": 32, "text": "Spätzle", "note": None, "done": True},
        ],
    }
    await setup(hass, entry)
    todo = state(hass, "shopping_list")
    assert todo.state == "1" and todo.attributes["title"] == "Einkauf"
    assert not todo.attributes.get("supported_features")
    result = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": todo.entity_id, "status": ["needs_action", "completed"]},
        blocking=True,
        return_response=True,
    )
    assert [(i["summary"], i["status"]) for i in result[todo.entity_id]["items"]] == [
        ("500 g Linsen", "needs_action"),
        ("Spätzle", "completed"),
    ]


async def test_revoked_token(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Widerrufen: nicht verfügbar statt „alles leer“, und Home Assistant fragt nach einem neuen Token."""
    await setup(hass, entry)
    server.status = {"*": 401}
    await tick(hass, freezer, 901)
    for key in ("today", "plan", "next_timer", "running_timers", "shopping_list"):
        assert state(hass, key).state == "unavailable", key
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == [SOURCE_REAUTH]


async def test_rate_limit(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Bei 429 so lange warten, wie die Rezeptkiste verlangt."""
    await setup(hass, entry)
    server.status, server.headers = {"timer": 429}, {"Retry-After": "300"}
    await tick(hass, freezer, 31)
    before = server.calls("timer")
    await tick(hass, freezer, 200)
    assert server.calls("timer") == before
    server.status = {}
    await tick(hass, freezer, 110)
    assert state(hass, "running_timers").state == "0"


async def test_areas_change(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Ausgeschaltete Funktionen verschwinden und kommen unter demselben Namen zurück."""
    server.scopes = ["wochenplan", "backen"]
    await setup(hass, entry)
    assert state(hass, "shopping_list") is None and server.calls("einkaufsliste") == 0
    registry = er.async_get(hass)
    registry.async_update_entity(state(hass, "running_timers").entity_id, new_entity_id="sensor.brot")
    await hass.async_block_till_done()

    server.features = {"wochenplan": True, "backen": False}
    await tick(hass, freezer, 901)
    assert state(hass, "running_timers") is None and state(hass, "today").state == "nothing"
    server.features = {"wochenplan": True, "backen": True}
    await tick(hass, freezer, 901)
    assert state(hass, "running_timers").entity_id == "sensor.brot"


@pytest.mark.parametrize(
    ("status", "expected"), [(401, ConfigEntryState.SETUP_ERROR), (500, ConfigEntryState.SETUP_RETRY)]
)
async def test_setup_fails(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, status: int, expected: ConfigEntryState
) -> None:
    """Beim Start nicht erreichbar oder abgelehnt."""
    server.status = {"*": status}
    await setup(hass, entry)
    assert entry.state is expected


async def test_unload_and_diagnostics(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    """Die Diagnose verrät nichts Persönliches, danach sauber entladen."""
    server.plan = {TODAY: [planned(1, "Geheimrezept")]}
    server.timers = [timer("bake-1-0", dt_util.utcnow() + timedelta(minutes=5))]
    await setup(hass, entry)
    text = str(await async_get_config_entry_diagnostics(hass, entry))
    for secret in (TOKEN, "example.org", "Anna", "Geheimrezept", INSTALLATION):
        assert secret not in text
    assert "'timers': 1" in text
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert TOKEN not in caplog.text
