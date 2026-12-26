"""Rezeptkiste: Wochenplan, Timer und Einkaufsliste in Home Assistant."""

from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import RezeptkisteClient
from .const import AREA_COOKING, AREA_PLAN, AREA_SHOPPING, AREA_STATUS, AREA_TIMERS, DOMAIN, TIMER_KINDS
from .coordinator import (
    InfoCoordinator,
    PlanCoordinator,
    RezeptkisteConfigEntry,
    RezeptkisteData,
    ShoppingCoordinator,
    StatusCoordinator,
    TimerCoordinator,
)
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.CALENDAR, Platform.EVENT, Platform.SENSOR, Platform.TODO]

# Welche Entität gehört zu welchem Bereich?
ENTITY_AREAS = {
    "plan": AREA_PLAN,
    "today": AREA_PLAN,
    "baking": AREA_TIMERS,
    "next_timer": AREA_TIMERS,
    "running_timers": AREA_TIMERS,
    "timer": AREA_TIMERS,
    "next_cook_timer": AREA_COOKING,
    "running_cook_timers": AREA_COOKING,
    "cook_timer": AREA_COOKING,
    "shopping_list": AREA_SHOPPING,
    "problems": AREA_STATUS,
    "review": AREA_STATUS,
    "failed": AREA_STATUS,
    "last_backup": AREA_STATUS,
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Aktionen anmelden. Sie gibt es immer, damit Automationen auch bei Ausfällen gültig bleiben."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RezeptkisteConfigEntry) -> bool:
    """Eine Rezeptkiste einrichten."""
    client = RezeptkisteClient(
        async_get_clientsession(hass, verify_ssl=entry.data[CONF_VERIFY_SSL]),
        entry.data[CONF_URL],
        entry.data[CONF_TOKEN],
    )
    data = RezeptkisteData(client=client, info=InfoCoordinator(hass, entry, client))
    await data.info.async_config_entry_first_refresh()
    areas = data.info.data["areas"]

    if AREA_PLAN in areas:
        data.plan = PlanCoordinator(hass, entry, client)
        await data.plan.async_config_entry_first_refresh()
    if kinds := frozenset(kind for area, kind in TIMER_KINDS.items() if area in areas):
        data.timers = TimerCoordinator(hass, entry, client, kinds)
        await data.timers.async_config_entry_first_refresh()
    if AREA_SHOPPING in areas:
        data.shopping = ShoppingCoordinator(hass, entry, client)
        await data.shopping.async_config_entry_first_refresh()
    if AREA_STATUS in areas:
        data.status = StatusCoordinator(hass, entry, client)
        await data.status.async_config_entry_first_refresh()
    entry.runtime_data = data

    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, str(entry.unique_id))},
        entry_type=dr.DeviceEntryType.SERVICE,
        name="Rezeptkiste",
        manufacturer="Rezeptkiste",
        sw_version=data.info.data["version"],
        configuration_url=entry.data[CONF_URL],
    )
    keys = {key for key, area in ENTITY_AREAS.items() if area in areas}
    if data.status and not data.status.data.nightly:
        keys.discard("last_backup")
    _remove_unavailable(hass, entry, keys)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(data.info.watch())
    if data.timers:
        entry.async_on_unload(data.timers.watch())
    if data.status:
        entry.async_on_unload(data.status.watch())
    return True


def _remove_unavailable(hass: HomeAssistant, entry: RezeptkisteConfigEntry, keys: set[str]) -> None:
    """Entitäten entfernen, die es nicht mehr gibt. Kommen sie zurück, stellt HA Name und ID wieder her."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id.removeprefix(f"{entry.unique_id}_") not in keys:
            registry.async_remove(entity.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: RezeptkisteConfigEntry) -> bool:
    """Eine Rezeptkiste entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
