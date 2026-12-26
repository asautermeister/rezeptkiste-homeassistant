"""Diagnose zum Herunterladen: nur Zahlen, keine Adresse, kein Token, keine Namen oder Rezepte."""

from typing import Any

from homeassistant.const import CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant

from .coordinator import RezeptkisteConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RezeptkisteConfigEntry
) -> dict[str, Any]:
    """Diagnose einer eingerichteten Rezeptkiste."""
    data = entry.runtime_data
    coordinators = {
        "info": data.info,
        "plan": data.plan,
        "timers": data.timers,
        "shopping": data.shopping,
        "status": data.status,
    }
    return {
        "https": entry.data[CONF_URL].startswith("https://"),
        "verify_ssl": entry.data[CONF_VERIFY_SSL],
        "version": data.info.data["version"],
        "areas": sorted(data.info.data["areas"]),
        "last_update_success": {name: c.last_update_success for name, c in coordinators.items() if c},
        "counts": {
            "planned_days": len(data.plan.data) if data.plan else None,
            "timers": len(data.timers.data) if data.timers else None,
            "problems": data.status.data.problems if data.status else None,
            "shopping_entries": len((data.shopping.data or {}).get("entries", [])) if data.shopping else None,
        },
    }
