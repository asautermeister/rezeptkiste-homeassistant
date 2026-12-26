"""Feste Werte der Rezeptkiste-Integration."""

import logging
from datetime import timedelta

DOMAIN = "rezeptkiste"
LOGGER = logging.getLogger(__package__)

# Fassung der Schnittstelle (/api/v1), die diese Integration versteht
API_VERSION = 1

# Bereiche heißen wie in der Rezeptkiste: im Token und bei den Funktionen
AREA_PLAN = "wochenplan"
AREA_TIMERS = "backen"
AREA_COOKING = "kochen"
AREA_SHOPPING = "einkaufsliste"
AREAS = (AREA_PLAN, AREA_TIMERS, AREA_COOKING, AREA_SHOPPING)

# Arten von Timern in der Schnittstelle, dazu der Bereich, in dem sie stehen
KIND_BAKE = "bake"
KIND_COOK = "cook"
TIMER_KINDS = {AREA_TIMERS: KIND_BAKE, AREA_COOKING: KIND_COOK}

INTERVAL_INFO = timedelta(minutes=15)
INTERVAL_PLAN = timedelta(minutes=15)
INTERVAL_TIMERS = timedelta(seconds=30)
INTERVAL_SHOPPING = timedelta(minutes=5)

# So weit schaut der Wochenplan voraus (für „heute“ und den nächsten Termin)
PLAN_DAYS = 14
# Mehr Tage liefert die Schnittstelle nicht auf einmal
MAX_RANGE_DAYS = 92
