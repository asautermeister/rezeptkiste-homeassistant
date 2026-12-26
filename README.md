<div align="center">

<img src="custom_components/rezeptkiste/brand/icon@2x.png" width="112" alt="Symbol der Rezeptkiste">

# Rezeptkiste für Home Assistant

**Was gibt es heute, was muss ich einkaufen, und wann ist das Brot fertig?**<br>
Bringt Wochenplan, Einkaufsliste und Timer aus der [Rezeptkiste](https://github.com/asautermeister/rezeptkiste) auf dein Dashboard.

[Installation](#installation) · [Einrichten](#einrichten) · [Nachricht aufs Handy](#nachricht-aufs-handy) · [English](#english)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dashboard-dunkel.png">
  <img src="docs/dashboard-hell.png" alt="Dashboard in Home Assistant mit heute geplanten Rezepten, Kalender, laufenden Back- und Koch-Timern und Einkaufsliste">
</picture>

</div>

## Was du bekommst

| | In Home Assistant | Inhalt |
|:---:|---|---|
| 📅 | Kalender **Wochenplan** | ein ganztägiger Eintrag pro geplantem Rezept, mit Menge, Dauer und Link |
| 🍽️ | Sensor **Heute geplant** | die Rezepte von heute, einzeln im Attribut `recipes` |
| 🛒 | To-do-Liste **Einkaufsliste** | die neueste Liste, nur lesen. Abhaken geht in der Rezeptkiste |
| 🍞 | Sensor **Wird gerade gebacken** | das Rezept im Ofen oder in der Gare, bei mehreren alle |
| ⏳ | Sensor **Nächster Back-Timer** | wann die nächste Backphase endet, mit Bezeichnung, Person und Rezept |
| 🔢 | Sensor **Offene Backphasen** | wie viele laufen. Abgelaufene zählen mit, bis jemand weiterschaltet |
| 🔔 | Ereignis **Back-Timer** | meldet jede abgelaufene Backphase einmal |
| ⏲️ | Sensor **Nächster Koch-Timer** | wann der nächste Timer aus einem Rezeptschritt endet, mit Rezept, Schritt und Person |
| 🔢 | Sensor **Laufende Koch-Timer** | wie viele laufen. Abgelaufene zählen mit, bis jemand sie ausschaltet, höchstens 10 Minuten |
| 🔔 | Ereignis **Koch-Timer** | meldet jeden abgelaufenen Koch-Timer einmal |

Timer gelten für alle im Haushalt. Was in der Rezeptkiste ausgeschaltet ist oder das Token nicht lesen darf, erscheint
nicht. Änderungen daran übernimmt die Integration innerhalb von 15 Minuten.

## Voraussetzungen

- Home Assistant ab 2026.11
- Rezeptkiste ab 1.6.5, für Koch-Timer ab 1.6.9

<!-- ha-marketplace:exclude-start -->
## Installation

[![Rezeptkiste im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=asautermeister&repository=rezeptkiste-homeassistant&category=integration)

1. Auf den Knopf klicken. Er öffnet diese Integration im Marketplace deines Home Assistant, das dafür mit GitHub verbunden
   sein muss.
2. Bestätigen, dass sie als eigenes Repository hinzugefügt wird, und installieren.
3. Home Assistant neu starten.

Updates erscheinen danach unter *Einstellungen → Updates*. Auch sie brauchen einen Neustart.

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

**In der Rezeptkiste**

1. Unter *Verwaltung → Funktionen* die Schnittstelle einschalten.
2. Unter *Verwaltung → Schnittstelle* ein Token anlegen, mit Wochenplan, Einkaufsliste, Backen und Koch-Timer.

**In Home Assistant**

3. Unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* nach **Rezeptkiste** suchen.
4. Adresse und Token eintragen, fertig.

> [!TIP]
> Ein Token lässt sich später nicht erweitern. Soll mehr erscheinen, z. B. die Koch-Timer, lege ein neues an und trage es
> über das Drei-Punkte-Menü der Integration unter *Neu konfigurieren* ein.

## Nachricht aufs Handy

```yaml
alias: Timer aus der Rezeptkiste
mode: queued
triggers:
  - trigger: state
    entity_id:
      - event.rezeptkiste_back_timer
      - event.rezeptkiste_koch_timer
    not_from: unavailable
    not_to: [unavailable, unknown]
actions:
  - action: notify.mobile_app_dein_handy
    data:
      title: "{{ trigger.to_state.attributes.recipe }}"
      message: "{{ trigger.to_state.attributes.label }} ist fertig ({{ trigger.to_state.attributes.person }})"
```

Die Entitäten heißen bei dir vielleicht anders: Der Name richtet sich nach der Sprache deines Home Assistant und dem
Bereich, dem das Gerät zugeordnet ist, z. B. `event.kuche_rezeptkiste_back_timer`. Die genaue ID steht in den Details der
Entität.

| Attribut | Inhalt | Back-Timer | Koch-Timer |
|---|---|:---:|:---:|
| `label` | Phase oder Schritt | ✓ | ✓ |
| `person` | wer den Timer gestartet hat | ✓ | ✓ |
| `recipe`, `url` | Rezept und Link dazu | ✓ | ✓ |
| `phase`, `phases`, `next` | aktuelle Phase, Anzahl, nächste Phase | ✓ | |
| `minutes` | eingestellte Dauer | | ✓ |

<details>
<summary><b>Dashboard wie im Bild</b></summary>

Neues Dashboard anlegen, über das Drei-Punkte-Menü den *Raw-Konfigurationseditor* öffnen und einfügen:

```yaml
views:
  - title: Küche
    type: sections
    max_columns: 3
    sections:
      - type: grid
        cards:
          - type: heading
            heading: Essen
            icon: mdi:silverware-fork-knife
          - type: tile
            entity: sensor.rezeptkiste_heute_geplant
            name: Heute geplant
            color: green
            grid_options:
              columns: 12
          - type: calendar
            entities:
              - calendar.rezeptkiste_wochenplan
            initial_view: listWeek
      - type: grid
        cards:
          - type: heading
            heading: Timer
            icon: mdi:timer-outline
          - type: tile
            entity: sensor.rezeptkiste_wird_gerade_gebacken
            name: Wird gerade gebacken
            color: brown
            grid_options:
              columns: 12
          - type: tile
            entity: sensor.rezeptkiste_nachster_back_timer
            name: Nächster Back-Timer
            color: orange
            state_content: [state, label, person]
            grid_options:
              columns: 12
          - type: tile
            entity: sensor.rezeptkiste_nachster_koch_timer
            name: Nächster Koch-Timer
            color: red
            state_content: [state, recipe, label]
            grid_options:
              columns: 12
          - type: tile
            entity: sensor.rezeptkiste_laufende_koch_timer
            name: Laufende Koch-Timer
            color: red
            grid_options:
              columns: 12
      - type: grid
        cards:
          - type: heading
            heading: Einkaufen
            icon: mdi:cart-outline
          - type: todo-list
            entity: todo.rezeptkiste_einkaufsliste
            title: Einkaufsliste
```

</details>

## Gut zu wissen

- **Abfrage:** Timer alle 30 Sekunden, Einkaufsliste alle 5 Minuten, Wochenplan alle 15 Minuten. Das Ende eines bekannten
  Timers meldet Home Assistant trotzdem auf die Sekunde. Nur Timer unter 30 Sekunden können verspätet ankommen.
- **Neu gestartet:** Läuft ein Timer ab, während Home Assistant aus ist, wird er nicht nachgemeldet.
- **Koch-Timer** laufen im Browser. Ohne Verbindung zur Rezeptkiste erfährt Home Assistant davon erst, wenn sie wieder da ist.

## Sicherheit

- Die Integration liest nur und spricht nur mit der eingetragenen Adresse. Umleitungen folgt sie nicht.
- Nimm https. Ohne lässt sich das Token im Netz mitlesen.
- Home Assistant speichert das Token auf seinem Gerät und in seinen Backups. Geht eins verloren, widerrufe das Token in der
  Rezeptkiste. Home Assistant fragt dann nach einem neuen.
- Die Diagnose zum Herunterladen enthält weder Adresse und Token noch Namen oder Rezepte.
- Lücke gefunden? Bitte [vertraulich melden](SECURITY.md).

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

Fehler und Ideen bitte als [Issue](https://github.com/asautermeister/rezeptkiste-homeassistant/issues), auf Deutsch oder Englisch. Zur Entstehung:
[asautermeister/rezeptkiste#78](https://github.com/asautermeister/rezeptkiste/issues/78).

Eine neue Version erscheint von selbst, sobald auf `main` eine höhere `version` in der `manifest.json` steht.
Was neu ist, gehört vorher in die [CHANGELOG.md](CHANGELOG.md), daraus entstehen die Release-Notizen.

## English

**What's for dinner, what do I need to buy, and when is the bread done?** Shows the meal plan, shopping list and timers from the
self-hosted recipe app [Rezeptkiste](https://github.com/asautermeister/rezeptkiste) in Home Assistant, in German or English.

- 📅 **Calendar** with one all-day entry per planned recipe, and a sensor with today's recipes
- 🛒 **Shopping list** as a read-only to-do list
- 🍞 **Baking timers** of everyone in the household: current recipe, next end time, open phases, and an event when a phase ends
- ⏲️ **Cooking timers** from recipe steps: next end time, number of running timers, and an event when one ends

**Requirements:** Home Assistant 2026.11 or later, Rezeptkiste 1.6.5 or later (1.6.9 for cooking timers).

**Setup**

1. Install it with the [badge above](#installation) and restart Home Assistant.
2. In Rezeptkiste, turn on *Interface for other programs* under *Administration → Features*. Then create a token under
   *Administration → Interface* with access to the meal plan, shopping list, baking and cooking timers.
3. In Home Assistant, add **Rezeptkiste** under *Settings → Devices & services* and enter the address and token.

## Lizenz

[Apache-2.0](LICENSE), wie die Rezeptkiste
