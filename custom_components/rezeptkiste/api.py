"""Zugriff auf die Schnittstelle der Rezeptkiste (nur lesen)."""

from datetime import date
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL

from .const import API_VERSION, AREAS, AREAS_ALWAYS_ON

TIMEOUT = ClientTimeout(total=15)


class RezeptkisteError(Exception):
    """Die Rezeptkiste ist nicht erreichbar oder antwortet mit einem Fehler."""


class RezeptkisteAuthError(RezeptkisteError):
    """Das Token fehlt, ist falsch oder widerrufen."""


class RezeptkisteRateLimitError(RezeptkisteError):
    """Zu viele Anfragen."""

    def __init__(self, retry_after: int) -> None:
        """Wartezeit merken."""
        super().__init__(f"Zu viele Anfragen, neuer Versuch in {retry_after} s")
        self.retry_after = retry_after


class RezeptkisteDisabledError(RezeptkisteError):
    """Schnittstelle oder Funktion ist aus, oder das Token darf den Bereich nicht lesen."""


class RezeptkisteRedirectError(RezeptkisteError):
    """Die Adresse leitet um, z. B. von http auf https."""


class RezeptkisteVersionError(RezeptkisteError):
    """Die Rezeptkiste spricht eine andere Fassung der Schnittstelle."""


def normalize_url(value: str) -> str:
    """Aus der Eingabe nur Protokoll, Host und Port übernehmen (ValueError, wenn unbrauchbar)."""
    url = URL(value.strip())
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError("keine http(s)-Adresse")
    if url.user or url.password:
        raise ValueError("Zugangsdaten gehören nicht in die Adresse")
    return str(url.origin())


def available_areas(info: dict[str, Any]) -> frozenset[str]:
    """Bereiche, die das Token lesen darf und die in der Rezeptkiste eingeschaltet sind.

    Was dort keinen eigenen Schalter hat, fehlt unter „features“ und gilt als eingeschaltet.
    """
    return frozenset(
        area
        for area in AREAS
        if area in info["scopes"] and info["features"].get(area, area in AREAS_ALWAYS_ON) is True
    )


class RezeptkisteClient:
    """Liest von /api/v1."""

    def __init__(self, session: ClientSession, url: str, token: str) -> None:
        """Zugang merken."""
        self._session = session
        self._url = url
        self._token = token

    async def _get(self, path: str, key: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        try:
            # Umleitungen nicht folgen: Das Token geht nur an die eingetragene Adresse
            async with self._session.get(
                f"{self._url}/api/v1/{path}",
                params=params,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                status = response.status
                if status == 401:
                    raise RezeptkisteAuthError("Token abgelehnt")
                if status == 429:
                    wait = response.headers.get("Retry-After", "")
                    raise RezeptkisteRateLimitError(int(wait) if wait.isdecimal() else 60)
                if status in (403, 404):
                    raise RezeptkisteDisabledError(f"{path}: Status {status}")
                if 300 <= status < 400:
                    raise RezeptkisteRedirectError("Adresse leitet um")
                if status != 200:
                    raise RezeptkisteError(f"{path}: Status {status}")
                data = await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            # Nur die Art des Fehlers: Meldungen von aiohttp können die Adresse enthalten
            raise RezeptkisteError(f"{path}: {type(err).__name__}") from err
        if not isinstance(data, dict) or key not in data:
            raise RezeptkisteError(f"{path}: unerwartete Antwort")
        return data

    async def info(self) -> dict[str, Any]:
        """Kennung, Version, Bereiche des Tokens und eingeschaltete Funktionen."""
        data = await self._get("info", "installation_id")
        if data.get("api_version") != API_VERSION:
            raise RezeptkisteVersionError("Fassung der Schnittstelle passt nicht")
        if not isinstance(data.get("scopes"), list) or not isinstance(data.get("features"), dict):
            raise RezeptkisteError("info: unerwartete Antwort")
        return data

    async def plan(self, first: date, last: date) -> dict[str, Any]:
        """Wochenplan, beide Tage eingeschlossen."""
        return await self._get("wochenplan", "days", {"von": first.isoformat(), "bis": last.isoformat()})

    async def timers(self) -> dict[str, Any]:
        """Laufende Backphasen und Koch-Timer."""
        return await self._get("timer", "timers")

    async def shopping_list(self) -> dict[str, Any]:
        """Neueste Einkaufsliste."""
        return await self._get("einkaufsliste", "list")

    async def suggestion(self, vegetarian: bool, quick: bool) -> dict[str, Any]:
        """Ein zufälliges Hauptgericht, bei jedem Aufruf ein anderes. „recipe“ ist None, wenn keins passt."""
        params = {key: "1" for key, wanted in (("veg", vegetarian), ("schnell", quick)) if wanted}
        return await self._get("vorschlag", "recipe", params)

    async def status(self) -> dict[str, Any]:
        """Offene Probleme, Zahl der Rezepte und letztes Backup."""
        return await self._get("status", "problems")
