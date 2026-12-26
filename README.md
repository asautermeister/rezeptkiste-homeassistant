# Rezeptkiste für Home Assistant

Zeigt Wochenplan, Timer und Einkaufsliste aus der
[Rezeptkiste](https://github.com/asautermeister/rezeptkiste) in Home Assistant.

*[English version below](#english)*

<img src="docs/uebersicht.png" width="336" alt="Rezeptkiste in Home Assistant: Einkaufsliste, heute geplante Rezepte, nächster Back-Timer und Wochenplan">

## Was du bekommst

| In Home Assistant | Inhalt |
|---|---|
| Kalender **Wochenplan** | ein ganztägiger Eintrag pro geplantem Rezept, mit Menge, Dauer und Link |
| Sensor **Heute geplant** | die Titel von heute, sonst „Nichts geplant“. Die Rezepte einzeln im Attribut `recipes` |
| Sensor **Wird gerade gebacken** | das Rezept, das gerade gebacken wird, bei mehreren alle mit Komma getrennt. Sonst „Nichts“ |
| Sensor **Nächster Back-Timer** | wann die nächste Backphase endet, mit Bezeichnung, Person und Rezept |
| Sensor **Offene Backphasen** | wie viele laufen, für alle im Haushalt. Abgelaufene zählen mit, bis jemand weiterschaltet |
| Ereignis **Back-Timer** | meldet jede abgelaufene Backphase einmal |
| Sensor **Nächster Koch-Timer** | wann der nächste Timer aus einem Rezeptschritt endet, mit Rezept, Schritt und Person |
| Sensor **Laufende Koch-Timer** | wie viele laufen, für alle im Haushalt |
| Ereignis **Koch-Timer** | meldet jeden abgelaufenen Koch-Timer einmal |
| To-do-Liste **Einkaufsliste** | die neueste Liste, nur lesen. Abhaken geht in der Rezeptkiste |

Was in der Rezeptkiste ausgeschaltet ist oder das Token nicht lesen darf, erscheint nicht. Änderungen daran übernimmt die
Integration innerhalb von 15 Minuten.

## Voraussetzungen

- Home Assistant ab 2026.11
- Rezeptkiste ab 1.6.5, für Koch-Timer ab 1.7.0

<!-- ha-marketplace:exclude-start -->
## Installation

[![Rezeptkiste im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=asautermeister&repository=rezeptkiste-homeassistant&category=integration)

Der Link öffnet diese Integration im Marketplace deines Home Assistant. Bestätige dort, dass sie als eigenes Repository
hinzugefügt wird, und installiere sie. Home Assistant muss dafür mit GitHub verbunden sein. Updates erscheinen danach unter
*Einstellungen → Updates*.

<details>
<summary>Von Hand installieren</summary>

`rezeptkiste.zip` aus dem [neuesten Release](https://github.com/asautermeister/rezeptkiste-homeassistant/releases/latest)
laden. Im Konfigurationsordner von Home Assistant (dort, wo die `configuration.yaml` liegt) den Ordner
`custom_components/rezeptkiste` anlegen, das Paket **darin** entpacken und Home Assistant neu starten. Die `manifest.json`
liegt dann direkt in diesem Ordner.

Zum Aktualisieren den Inhalt des Ordners durch das neue Paket ersetzen und neu starten. Die Einrichtung bleibt erhalten.

</details>
<!-- ha-marketplace:exclude-end -->

## Einrichten

1. In der Rezeptkiste unter *Verwaltung → Funktionen* die Schnittstelle einschalten und unter
   *Verwaltung → Schnittstelle* ein Token mit den Bereichen Wochenplan, Backen, Koch-Timer und
   Einkaufsliste anlegen.
2. In Home Assistant unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* nach **Rezeptkiste** suchen, Adresse
   und Token eintragen.

## Beispiel: Nachricht aufs Handy

```yaml
alias: Backphase fertig
triggers:
  - trigger: state
    entity_id: event.rezeptkiste_back_timer
    not_from: unavailable
    not_to: [unavailable, unknown]
actions:
  - action: notify.mobile_app_dein_handy
    data:
      title: "{{ trigger.to_state.attributes.recipe }}"
      message: "{{ trigger.to_state.attributes.label }} ist fertig ({{ trigger.to_state.attributes.person }})"
```

Weitere Attribute: `next` (nächste Phase), `phase`, `phases` und `url`.

Für Koch-Timer dasselbe mit `event.rezeptkiste_koch_timer`. Dort gibt es statt der Phasen das Attribut `minutes`, die
eingestellte Dauer.

Die Entität heißt bei dir vielleicht anders: Der Name richtet sich nach der Sprache deines Home Assistant und dem Bereich, dem
das Gerät zugeordnet ist, z. B. `event.kuche_rezeptkiste_back_timer`. Die genaue ID steht in den Details der Entität.

## Gut zu wissen

- **Abfrage:** Timer alle 30 Sekunden, Einkaufsliste alle 5 Minuten, Wochenplan alle 15 Minuten. Das Ende eines bekannten
  Timers meldet Home Assistant trotzdem auf die Sekunde.
- **Neu gestartet:** Läuft ein Timer ab, während Home Assistant aus ist, wird er nicht nachgemeldet.
- **Koch-Timer** aus den Rezeptschritten fehlen noch, sie leben bisher nur im Browser.

## Sicherheit

- Die Integration liest nur und spricht nur mit der eingetragenen Adresse. Umleitungen folgt sie nicht.
- Nimm https. Ohne lässt sich das Token im Netz mitlesen.
- Home Assistant speichert das Token auf seinem Gerät und in seinen Backups. Geht eins verloren, widerrufe das Token in der
  Rezeptkiste. Home Assistant fragt dann nach einem neuen.
- Die Diagnose zum Herunterladen enthält weder Adresse und Token noch Namen oder Rezepte.

## Entwickeln

```bash
pip install -r requirements-test.txt
```

```bash
pytest
```

```bash
ruff check . && ruff format --check .
```

Konzept und Diskussion: [asautermeister/rezeptkiste#78](https://github.com/asautermeister/rezeptkiste/issues/78)

Eine neue Version erscheint von selbst, sobald auf `main` eine höhere `version` in der `manifest.json` steht.
Was neu ist, gehört vorher in die [CHANGELOG.md](CHANGELOG.md), daraus entstehen die Release-Notizen.

## English

Shows the meal plan, baking timers and shopping list from the self-hosted recipe app
[Rezeptkiste](https://github.com/asautermeister/rezeptkiste) in Home Assistant. The interface is available in German and English.

- **Calendar** with one all-day entry per planned recipe, and a sensor with today's recipes
- **Baking timers** of everyone in the household: current recipe, next end time, number of open phases, and an event when a phase finishes
- **Cooking timers** from recipe steps: next end time, number of running timers, and an event when one finishes (Rezeptkiste 1.7.0 or later)
- **Shopping list** as a read-only to-do list

Requires Home Assistant 2026.11 and Rezeptkiste 1.6.5 or later. Install it with the badge above, turn on the API in Rezeptkiste
(*Administration → Features*) and create a token with access to the meal plan, baking, cooking timers and shopping list. Then add
**Rezeptkiste** under *Settings → Devices & services*.

## Lizenz

[Apache-2.0](LICENSE), wie die Rezeptkiste
