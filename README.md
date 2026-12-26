# Rezeptkiste für Home Assistant

Zeigt Wochenplan, Backphasen und Einkaufsliste aus der
[Rezeptkiste](https://github.com/asautermeister/rezeptkiste) in Home Assistant.

*Home Assistant integration for the self-hosted recipe app Rezeptkiste: meal plan, baking timers and shopping list. The interface is available in German and English.*

> **Stand: 0.1.0, erste Testfassung.** Noch nicht im Marketplace, Installation von Hand (siehe unten).

## Was du bekommst

| In Home Assistant | Inhalt |
|---|---|
| Kalender **Wochenplan** | ein ganztägiger Eintrag pro geplantem Rezept, mit Menge, Dauer und Link |
| Sensor **Heute geplant** | die Titel von heute, sonst „Nichts geplant“. Die Rezepte einzeln im Attribut `recipes` |
| Sensor **Nächster Back-Timer** | wann die nächste Backphase endet, mit Bezeichnung, Person und Rezept |
| Sensor **Offene Backphasen** | wie viele laufen, für alle im Haushalt. Abgelaufene zählen mit, bis jemand weiterschaltet |
| Ereignis **Back-Timer** | meldet jede abgelaufene Backphase einmal |
| To-do-Liste **Einkaufsliste** | die neueste Liste, nur lesen. Abhaken geht in der Rezeptkiste |

Was in der Rezeptkiste ausgeschaltet ist oder das Token nicht lesen darf, erscheint nicht. Änderungen daran übernimmt die
Integration innerhalb von 15 Minuten.

## Voraussetzungen

- Home Assistant ab 2026.11
- Rezeptkiste ab 1.6.5

## Installation

1. `rezeptkiste.zip` aus dem [neuesten Release](https://github.com/asautermeister/rezeptkiste-homeassistant/releases/latest)
   laden. Im Konfigurationsordner von Home Assistant (dort, wo die `configuration.yaml` liegt) den Ordner
   `custom_components/rezeptkiste` anlegen und das Paket **darin** entpacken. Die `manifest.json` liegt dann direkt in
   diesem Ordner.
2. Home Assistant neu starten.
3. In der Rezeptkiste unter *Verwaltung → Funktionen* die Schnittstelle einschalten und unter
   *Verwaltung → Schnittstelle* ein Token mit den Bereichen Wochenplan, Backen und Einkaufsliste anlegen.
4. In Home Assistant unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* nach **Rezeptkiste** suchen, Adresse
   und Token eintragen.

Zum Aktualisieren den Inhalt des Ordners durch das neue Paket ersetzen und neu starten. Die Einrichtung bleibt erhalten.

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

Weitere Attribute: `next` (nächste Phase), `phase`, `phases` und `url`. Die Namen der Entitäten hängen von der Sprache deines
Home Assistant ab.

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

## Lizenz

[Apache-2.0](LICENSE), wie die Rezeptkiste
