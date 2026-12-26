"""Aktionen der Rezeptkiste."""

import probatio
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service

from .api import RezeptkisteAuthError, RezeptkisteDisabledError, RezeptkisteError, RezeptkisteRateLimitError
from .const import AREA_SUGGESTION, DOMAIN
from .coordinator import RezeptkisteConfigEntry

SERVICE_SUGGEST = "suggest_recipe"
ATTR_ENTRY = "config_entry_id"
ATTR_VEGETARIAN = "vegetarian"
ATTR_QUICK = "quick"

SUGGEST_SCHEMA = probatio.Schema(
    {
        probatio.Optional(ATTR_VEGETARIAN, default=False): cv.boolean,
        probatio.Optional(ATTR_QUICK, default=False): cv.boolean,
        probatio.Optional(ATTR_ENTRY): cv.string,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Aktionen anmelden."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_SUGGEST,
        _suggest,
        schema=SUGGEST_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )


async def _suggest(call: ServiceCall) -> ServiceResponse:
    """Ein Rezept vorschlagen. Passt keins, sind die Felder leer, damit Automationen weiterlaufen."""
    entry: RezeptkisteConfigEntry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data.get(ATTR_ENTRY)
    )
    if AREA_SUGGESTION not in entry.runtime_data.info.data["areas"]:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="suggestion_unavailable")
    try:
        data = await entry.runtime_data.client.suggestion(call.data[ATTR_VEGETARIAN], call.data[ATTR_QUICK])
    except RezeptkisteAuthError as err:
        # Home Assistant fragt dann nach einem neuen Token
        entry.async_start_reauth(call.hass)
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="auth_failed") from err
    except RezeptkisteDisabledError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="suggestion_unavailable"
        ) from err
    except RezeptkisteRateLimitError as err:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="rate_limited") from err
    except RezeptkisteError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": str(err)},
        ) from err
    recipe = data["recipe"] or {}
    return {
        "title": recipe.get("title"),
        "url": recipe.get("url"),
        "minutes": data.get("minutes"),
        "count": data.get("count", 0),
    }
