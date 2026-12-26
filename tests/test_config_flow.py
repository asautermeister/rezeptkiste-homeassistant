"""Einrichten, neues Token, Verbindung ändern."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.rezeptkiste.api import normalize_url
from custom_components.rezeptkiste.const import DOMAIN

from .conftest import INSTALLATION, TOKEN, URL, Server

INPUT = {CONF_URL: URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}


async def test_user(hass: HomeAssistant, server: Server) -> None:
    """Der normale Weg; Pfad und Leerzeichen in der Eingabe stören nicht."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert flow["type"] is FlowResultType.FORM and not flow["errors"]
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**INPUT, CONF_URL: f" {URL}/verwaltung/ ", CONF_TOKEN: f" {TOKEN} "}
    )
    await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"] == INPUT
    assert done["result"].unique_id == INSTALLATION
    assert server.mocker.mock_calls[0][3]["Authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"status": {"*": 401}}, "invalid_auth"),
        ({"status": {"*": 404}}, "api_disabled"),
        ({"status": {"*": 429}}, "rate_limited"),
        ({"status": {"*": 500}}, "cannot_connect"),
        ({"status": {"*": 301}}, "redirect"),
        ({"api_version": 2}, "unsupported_version"),
        ({"scopes": []}, "no_areas"),
        ({"scopes": ["wochenplan", "wuerfeln"], "features": {}}, "no_areas"),
    ],
)
async def test_errors(hass: HomeAssistant, server: Server, change: dict, error: str) -> None:
    """Jeder Fehler hat eine eigene Meldung, danach geht es weiter."""
    before = {key: getattr(server, key) for key in change}
    for key, value in change.items():
        setattr(server, key, value)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await hass.config_entries.flow.async_configure(flow["flow_id"], INPUT)
    assert form["errors"] == {"base": error}
    assert TOKEN not in str([key.description for key in form["data_schema"].schema])
    for key, value in before.items():
        setattr(server, key, value)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], INPUT)
    assert done["type"] is FlowResultType.CREATE_ENTRY


async def test_already_configured(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Dieselbe Rezeptkiste nicht zweimal."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], INPUT)
    assert done["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Ein neues Token ersetzt das alte."""
    flow = await entry.start_reauth_flow(hass)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_TOKEN: "neu"})
    await hass.async_block_till_done()
    assert done["reason"] == "reauth_successful"
    assert entry.data == {**INPUT, CONF_TOKEN: "neu"}


async def test_reconfigure(hass: HomeAssistant, server: Server, entry: MockConfigEntry) -> None:
    """Das gespeicherte Token geht nicht ungefragt an eine andere Adresse."""
    flow = await entry.start_reconfigure_flow(hass)
    form = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_URL: "https://woanders.example.org", CONF_VERIFY_SSL: True}
    )
    assert form["errors"] == {CONF_TOKEN: "token_required"}
    assert not server.mocker.mock_calls
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_URL: URL, CONF_VERIFY_SSL: False}
    )
    await hass.async_block_till_done()
    assert done["reason"] == "reconfigure_successful"
    assert entry.data == {**INPUT, CONF_VERIFY_SSL: False}


async def test_other_installation(hass: HomeAssistant, server: Server) -> None:
    """Eine andere Rezeptkiste ersetzt die eingerichtete nicht."""
    other = MockConfigEntry(domain=DOMAIN, unique_id="andere", data=INPUT)
    other.add_to_hass(hass)
    flow = await other.start_reauth_flow(hass)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_TOKEN: "neu"})
    assert done["reason"] == "wrong_installation"
    assert other.data == INPUT


@pytest.mark.parametrize(
    "value",
    ["", "rezepte.example.org", "ftp://a.example", "javascript:alert(1)", "https://u:p@a.example", "http://"],
)
def test_bad_url(value: str) -> None:
    """Unbrauchbare Adressen."""
    with pytest.raises(ValueError):
        normalize_url(value)


def test_url() -> None:
    """Nur Protokoll, Host und Port bleiben."""
    assert normalize_url("http://192.168.1.2:8080/a?b#c") == "http://192.168.1.2:8080"
    assert normalize_url("https://[fd00::1]:3000/") == "https://[fd00::1]:3000"
