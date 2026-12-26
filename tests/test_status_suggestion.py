"""Status der Rezeptkiste und Rezeptvorschlag."""

from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rezeptkiste.const import DOMAIN

from .conftest import URL, Server, setup
from .test_entities import state, tick

STATUS_KEYS = ("problems", "review", "failed", "last_backup")


async def suggest(hass: HomeAssistant, **data: Any) -> dict[str, Any]:
    """Aktion aufrufen."""
    return await hass.services.async_call(DOMAIN, "suggest_recipe", data, blocking=True, return_response=True)


async def test_status(
    hass: HomeAssistant, server: Server, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Zahlen und Zeitpunkt, der Backup-Sensor kommt und geht mit dem nächtlichen Backup."""
    server.summary["problems"] = 2
    server.summary["recipes"] = {"total": 12, "review": 3, "failed": 1}
    await setup(hass, entry)
    assert [state(hass, key).state for key in STATUS_KEYS[:3]] == ["2", "3", "1"]
    assert state(hass, "last_backup") is None

    server.summary["backup"] = {"nightly": True, "last_at": None}
    await tick(hass, freezer, 901)
    await hass.async_block_till_done()
    assert state(hass, "last_backup").state == "unknown"
    server.summary["backup"] = {"nightly": True, "last_at": "2026-12-23T03:30:04.000Z"}
    await tick(hass, freezer, 901)
    assert state(hass, "last_backup").state == "2026-12-23T03:30:04+00:00"

    server.summary["backup"] = {"nightly": False, "last_at": None}
    await tick(hass, freezer, 901)
    await hass.async_block_till_done()
    assert state(hass, "last_backup") is None
    assert state(hass, "problems").state == "2"


async def test_no_status(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Ohne den Bereich keine Sensoren und keine Abfrage."""
    server.scopes = ["wochenplan"]
    await setup(hass, entry)
    assert all(state(hass, key) is None for key in STATUS_KEYS)
    assert server.calls("status") == 0


async def test_suggestion(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Vorschlag mit Filtern, ohne Treffer eine leere Antwort."""
    server.suggestion = {
        "count": 23,
        "recipe": {"id": 41, "title": "Linsen mit Spätzle", "url": f"{URL}/rezept/41"},
        "minutes": 65,
    }
    await setup(hass, entry)
    assert await suggest(hass) == {
        "title": "Linsen mit Spätzle",
        "url": f"{URL}/rezept/41",
        "minutes": 65,
        "count": 23,
    }
    assert dict(server.mocker.mock_calls[-1][1].query) == {}
    server.suggestion = {"count": 0, "recipe": None, "minutes": None}
    assert await suggest(hass, vegetarian=True, quick=True, config_entry_id=entry.entry_id) == {
        "title": None,
        "url": None,
        "minutes": None,
        "count": 0,
    }
    assert dict(server.mocker.mock_calls[-1][1].query) == {"veg": "1", "schnell": "1"}


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"scopes": ["wochenplan"]}, (ServiceValidationError, "suggestion_unavailable")),
        (
            {"features": {"wochenplan": True, "wuerfeln": False}},
            (ServiceValidationError, "suggestion_unavailable"),
        ),
        ({"status": {"vorschlag": 404}}, (ServiceValidationError, "suggestion_unavailable")),
        ({"status": {"vorschlag": 429}}, (HomeAssistantError, "rate_limited")),
        ({"status": {"vorschlag": 500}}, (HomeAssistantError, "update_failed")),
    ],
)
async def test_suggestion_errors(
    hass: HomeAssistant,
    server: Server,
    entry: MockConfigEntry,
    change: dict[str, Any],
    expected: tuple[type[HomeAssistantError], str],
) -> None:
    """Jeder Fehler hat eine verständliche Meldung."""
    error, key = expected
    for name, value in change.items():
        setattr(server, name, value)
    await setup(hass, entry)
    with pytest.raises(error) as caught:
        await suggest(hass)
    assert caught.value.translation_key == key


async def test_suggestion_revoked(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Widerrufenes Token: Home Assistant fragt nach einem neuen."""
    await setup(hass, entry)
    server.status = {"vorschlag": 401}
    with pytest.raises(HomeAssistantError):
        await suggest(hass)
    await hass.async_block_till_done()
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == [SOURCE_REAUTH]


async def test_suggestion_not_loaded(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Entladen: Die Aktion gibt es noch, sie erklärt aber, was fehlt."""
    await setup(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await suggest(hass)
