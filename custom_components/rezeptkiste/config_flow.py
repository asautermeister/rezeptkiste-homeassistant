"""Einrichten über die Oberfläche."""

from collections.abc import Mapping
from typing import Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    RezeptkisteAuthError,
    RezeptkisteClient,
    RezeptkisteDisabledError,
    RezeptkisteError,
    RezeptkisteRateLimitError,
    RezeptkisteRedirectError,
    RezeptkisteVersionError,
    available_areas,
    normalize_url,
)
from .const import DOMAIN, LOGGER

URL_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
TOKEN_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off"))
USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_FIELD,
        probatio.Required(CONF_TOKEN): TOKEN_FIELD,
        probatio.Required(CONF_VERIFY_SSL, default=True): bool,
    }
)
REAUTH_SCHEMA = probatio.Schema({probatio.Required(CONF_TOKEN): TOKEN_FIELD})
# Beim Ändern darf das Token leer bleiben, dann gilt das bisherige
RECONFIGURE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_FIELD,
        probatio.Optional(CONF_TOKEN): TOKEN_FIELD,
        probatio.Required(CONF_VERIFY_SSL): bool,
    }
)
PLACEHOLDERS = {"example_url": "https://rezepte.example.org"}

ERRORS: tuple[tuple[type[RezeptkisteError], str], ...] = (
    (RezeptkisteAuthError, "invalid_auth"),
    (RezeptkisteRateLimitError, "rate_limited"),
    (RezeptkisteDisabledError, "api_disabled"),
    (RezeptkisteRedirectError, "redirect"),
    (RezeptkisteVersionError, "unsupported_version"),
    (RezeptkisteError, "cannot_connect"),
)


class RezeptkisteConfigFlow(ConfigFlow, domain=DOMAIN):
    """Adresse und Token abfragen und prüfen."""

    VERSION = 1

    async def _check(self, data: dict[str, Any]) -> tuple[dict[str, str], dict[str, Any]]:
        """Zugang prüfen: (Fehler, bereinigte Daten). Setzt bei Erfolg die Kennung der Installation."""
        try:
            url = normalize_url(data[CONF_URL])
        except ValueError:
            return {CONF_URL: "invalid_url"}, data
        data = {**data, CONF_URL: url, CONF_TOKEN: data[CONF_TOKEN].strip()}
        session = async_get_clientsession(self.hass, verify_ssl=data[CONF_VERIFY_SSL])
        try:
            info = await RezeptkisteClient(session, url, data[CONF_TOKEN]).info()
        except RezeptkisteError as err:
            key = next(key for cls, key in ERRORS if isinstance(err, cls))
            return {"base": key}, data
        except Exception:
            LOGGER.exception("Unerwarteter Fehler beim Einrichten")
            return {"base": "unknown"}, data
        if not available_areas(info):
            return {"base": "no_areas"}, data
        await self.async_set_unique_id(info["installation_id"])
        return {}, data

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Neu einrichten."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data = await self._check(user_input)
            if not errors:
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Rezeptkiste", data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, _without_token(user_input)),
            errors=errors,
            description_placeholders=PLACEHOLDERS,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Das Token gilt nicht mehr."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Neues Token abfragen."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            errors, data = await self._check({**entry.data, **user_input})
            if not errors:
                self._abort_if_unique_id_mismatch(reason="wrong_installation")
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Adresse oder Token ändern."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            token = user_input.get(CONF_TOKEN) or ""
            if not token.strip() and _other_host(user_input[CONF_URL], entry.data):
                # Das gespeicherte Token nicht ungefragt an eine andere Adresse schicken
                errors = {CONF_TOKEN: "token_required"}
            else:
                if not token.strip():
                    user_input = {**user_input, CONF_TOKEN: entry.data[CONF_TOKEN]}
                errors, data = await self._check(user_input)
                if not errors:
                    self._abort_if_unique_id_mismatch(reason="wrong_installation")
                    return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA, _without_token(user_input or entry.data)
            ),
            errors=errors,
            description_placeholders=PLACEHOLDERS,
        )


def _other_host(url: str, data: Mapping[str, Any]) -> bool:
    """Zeigt die neue Adresse woandershin als die gespeicherte?"""
    try:
        return normalize_url(url) != data[CONF_URL]
    except ValueError:
        return False


def _without_token(data: Mapping[str, Any] | None) -> dict[str, Any]:
    """Das Token nie wieder an den Browser schicken."""
    return {k: v for k, v in (data or {}).items() if k != CONF_TOKEN}
