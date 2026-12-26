# Änderungen

## 0.4.0

- Neue Aktion **Rezept vorschlagen** für Automationen, Skripte und Sprache, auf Wunsch nur vegetarisch oder höchstens 30 Minuten
- **Status** der Rezeptkiste: Sensoren „Offene Probleme“, „Ungeprüfte Rezepte“, „Fehlgeschlagene Erkennungen“ und „Letztes Backup“
- Braucht ein Token mit den Bereichen „Rezeptvorschlag“ und „Status“, sonst bleibt alles wie bisher
- Englische Texte nennen das Menü „Administration → Interface“ richtig

*New action "Suggest recipe" and status sensors, including the last backup. Requires a token with access to recipe suggestions and status.*

## 0.3.0

- **Koch-Timer** aus den Rezeptschritten: Sensoren „Nächster Koch-Timer“ und „Laufende Koch-Timer“ sowie das Ereignis „Koch-Timer“ beim Ablauf. Braucht Rezeptkiste 1.6.9 und ein neues Token mit dem Bereich „Koch-Timer“
- Unbekannte Arten von Timern werden übersprungen

*Cooking timers from recipe steps: two sensors and an event. Requires Rezeptkiste 1.6.9 and a new token with access to cooking timers.*

## 0.2.0

- Neuer Sensor **Wird gerade gebacken**: zeigt das Rezept, bei mehreren Backvorgängen alle (#1)
- Die Attribute der Back-Timer haben deutsche und englische Namen

*New sensor "Currently baking" shows the recipe; attribute names of the baking timers are translated.*

## 0.1.0

- Erste Fassung: Wochenplan, Backphasen und Einkaufsliste
