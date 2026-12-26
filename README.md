# Rezeptkiste für Home Assistant

Integration, die Wochenplan, Backphasen und Einkaufsliste aus der
[Rezeptkiste](https://github.com/asautermeister/rezeptkiste) in Home Assistant anzeigt.

> **Stand: in Planung.** Hier gibt es noch nichts zu installieren. Bis dahin geht es mit der eingebauten
> REST-Integration, siehe [Anleitung](https://github.com/asautermeister/rezeptkiste/blob/main/docs/schnittstelle.md#home-assistant).

*Home Assistant integration for the self-hosted recipe app Rezeptkiste. Work in progress, nothing to install yet.*

## Geplant für die erste Version

| In Home Assistant | Inhalt |
|---|---|
| Kalender „Wochenplan“ | ein ganztägiger Eintrag pro geplantem Rezept |
| Sensor „Heute“ | was heute geplant ist |
| Sensoren für Timer | nächster Endzeitpunkt und Anzahl laufender Backphasen, für alle im Haushalt mit Name |
| Ereignis „Timer“ | meldet eine abgelaufene Backphase, z. B. für eine Nachricht aufs Handy |
| To-do-Liste „Einkaufsliste“ | die neueste Liste, zuerst nur lesen |

Was in der Rezeptkiste ausgeschaltet ist, erscheint nicht.

## Rahmen

- Einrichtung über die Oberfläche: Adresse der Rezeptkiste und ein Zugriffstoken, kein YAML
- Home Assistant fragt die Rezeptkiste ab, nie umgekehrt. Sie braucht also keinen Zugang zu Home Assistant.
- Nur lesen, über `/api/v1` der Rezeptkiste (ab Version 1.6.5)
- Home Assistant ab 2026.11
- Domain `rezeptkiste`, Code unter `custom_components/rezeptkiste/`
- Texte von Anfang an deutsch und englisch

Konzept und Diskussion: [asautermeister/rezeptkiste#78](https://github.com/asautermeister/rezeptkiste/issues/78)

## Lizenz

[Apache-2.0](LICENSE), wie die Rezeptkiste
