"""Nachgestellte Rezeptkiste für die Tests."""

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.rezeptkiste.const import DOMAIN

URL = "https://rezepte.example.org"
TOKEN = "rezeptkiste_geheim"
INSTALLATION = "0f0c6a52-0000-4000-8000-000000000001"


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations: None) -> None:
    """Eigene Integrationen zulassen."""


def iso(value: datetime) -> str:
    """Zeit wie in der Schnittstelle."""
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Server:
    """Antwortet wie /api/v1. Inhalte lassen sich im Test ändern."""

    def __init__(self, mocker: AiohttpClientMocker) -> None:
        self.mocker = mocker
        self.version = "1.6.7"
        self.api_version = 1
        self.scopes = ["wochenplan", "backen", "einkaufsliste", "wuerfeln", "status"]
        self.features = {"backen": True, "wochenplan": True, "einkaufsliste": True, "wuerfeln": True}
        self.status: dict[str, int] = {}
        self.headers: dict[str, str] = {}
        self.plan: dict[date, list[dict[str, Any]]] = {}
        self.timers: list[dict[str, Any]] = []
        self.list: dict[str, Any] | None = None
        self.suggestion: dict[str, Any] = {"count": 0, "recipe": None, "minutes": None}
        self.summary: dict[str, Any] = {
            "problems": 0,
            "recipes": {"total": 12, "review": 0, "failed": 0},
            "backup": {"nightly": False, "last_at": None, "failed": False, "last_download_at": None},
        }
        self.clock_offset = timedelta()
        for path in ("info", "wochenplan", "timer", "einkaufsliste", "vorschlag", "status"):
            mocker.get(f"{URL}/api/v1/{path}", side_effect=self._answer)

    async def _answer(self, method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        path = url.path.rsplit("/", 1)[1]
        status = self.status.get(path, self.status.get("*", 200))
        if status != 200:
            return AiohttpClientMockResponse(
                method, url, status=status, json={"error": {"code": "x"}}, headers=self.headers
            )
        now = iso(dt_util.utcnow() + self.clock_offset)
        body: dict[str, Any]
        if path == "info":
            body = {
                "installation_id": INSTALLATION,
                "version": self.version,
                "api_version": self.api_version,
                "now": now,
                "scopes": self.scopes,
                "features": self.features,
            }
        elif path == "wochenplan":
            first, last = date.fromisoformat(url.query["von"]), date.fromisoformat(url.query["bis"])
            count = (last - first).days + 1
            assert 1 <= count <= 92, "so viel liefert die echte Schnittstelle nicht"
            days = [first + timedelta(days=i) for i in range(count)]
            body = {
                "now": now,
                "days": [{"date": d.isoformat(), "entries": self.plan.get(d, [])} for d in days],
            }
        elif path == "timer":
            body = {"now": now, "timers": self.timers}
        elif path == "vorschlag":
            body = {"now": now, **self.suggestion}
        elif path == "status":
            body = {"now": now, "version": self.version, **self.summary}
        else:
            body = {"now": now, "list": self.list}
        return AiohttpClientMockResponse(method, url, json=body)

    def calls(self, path: str) -> int:
        """Wie oft wurde diese Adresse abgefragt?"""
        return sum(call[1].path == f"/api/v1/{path}" for call in self.mocker.mock_calls)


def planned(id_: int, title: str, **extra: Any) -> dict[str, Any]:
    """Ein geplantes Rezept."""
    return {
        "id": id_,
        "recipe": {"id": id_, "title": title, "url": f"{URL}/rezept/{id_}"},
        "course": "hauptgericht",
        "servings": 4,
        "servings_unit": "Portionen",
        "prep_min": 25,
        "cook_min": 40,
        "rest_min": None,
        **extra,
    }


def timer(id_: str, ends_at: datetime, **extra: Any) -> dict[str, Any]:
    """Eine laufende Backphase."""
    return {
        "id": id_,
        "kind": "bake",
        "label": "Stückgare",
        "person": "Anna",
        "recipe": {"id": 7, "title": "Bauernbrot", "url": f"{URL}/rezept/7"},
        "phase": 2,
        "phases": 3,
        "next": "Backen",
        "started_at": iso(ends_at - timedelta(hours=1)),
        "ends_at": iso(ends_at),
        **extra,
    }


def cook_timer(id_: str, ends_at: datetime, **extra: Any) -> dict[str, Any]:
    """Ein laufender Koch-Timer."""
    return {
        **timer(id_, ends_at),
        "kind": "cook",
        "label": "Schritt 3",
        "person": "Bernd",
        "recipe": {"id": 9, "title": "Nudelauflauf", "url": f"{URL}/rezept/9"},
        "step": 3,
        "seconds": 600,
        "phase": None,
        "phases": None,
        "next": None,
        **extra,
    }


@pytest.fixture
def server(aioclient_mock: AiohttpClientMocker) -> Server:
    """Die nachgestellte Rezeptkiste."""
    return Server(aioclient_mock)


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Eine eingerichtete Integration."""
    result = MockConfigEntry(
        domain=DOMAIN,
        title="Rezeptkiste",
        unique_id=INSTALLATION,
        data={CONF_URL: URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True},
    )
    result.add_to_hass(hass)
    return result


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Integration laden."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
