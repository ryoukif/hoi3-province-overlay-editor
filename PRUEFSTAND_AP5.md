# AP 5 · Mehrfachbearbeitung und Rückgängig-Funktion

Stand 26.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Abnahme AP 4](PRUEFSTAND_AP4.md)

## Abgeschlossener Stand

Die feste Provinzspalte und die übrige Tabelle teilen sich die Mehrfachauswahl. Strg+Klick schaltet einzelne Zeilen um, Umschalt+Klick wählt einen Bereich und Strg+A markiert alle sichtbaren Zeilen. Beim Filtern fallen ausgeblendete Datensätze aus der Auswahl. Die Seitenleiste zeigt für die aktiven ausgewählten Provinzen die Feldsummen und die Anzahl vorhandener Werte. Die Fußzeile bleibt auf alle sichtbaren aktiven Provinzen bezogen.

Über **Bearbeiten → Mehrfachbearbeitung** oder **Strg+B** öffnet sich die [Vorschau](hoi3_province_editor/bulk_dialog.py). [Berechnung und Rundung](hoi3_province_editor/bulk.py) arbeiten mit Dezimalzahlen. Eingaben mit Komma oder Punkt sind möglich. Eine Änderung der Parameter verwirft die Vorschau. Die Ansichten für Änderungen und übersprungene Zeilen dienen der Kontrolle. Die Übernahme bezieht sich auf alle in der Vorschau berechneten Änderungen.

| Rechenart | Verhalten |
|---|---|
| Setzen | Schreibt den Zielwert auch in bisher fehlende Felder. |
| Addieren | Addiert eine vorzeichenbehaftete Zahl. |
| Multiplizieren | Multipliziert den vorhandenen Wert mit dem Faktor. |
| Ändern um % | Multipliziert den vorhandenen Wert mit 1 + Prozentsatz / 100. |

- Nur Setzen ergänzt fehlende Felder. Gesperrte Pfade, ungültige Datensätze und unzulässige Ergebnisse werden mit Begründung übersprungen. Null ist ein vorhandener Wert.
- Rundung pro Provinz mit kaufmännischer Rundung bei einer 5. Für Ressourcen sind 0 bis 6 Nachkommastellen einstellbar, voreingestellt sind 3. Gebäude und Siegpunkte bleiben ganzzahlig. Vorher- und Nachhersummen berücksichtigen alle zulässigen Zeilen, auch unveränderte.
- Das [Tabellenmodell](hoi3_province_editor/table_model.py) übernimmt eine Vorschau als einen Befehl. Einzelne Zelländerungen, Zusatzfelder und Szenarien nutzen denselben Verlauf. Strg+Z macht eine Aktion rückgängig. Strg+Y und Strg+Umschalt+Z wiederholen sie.
- Strg+S speichert die geänderten ausgewählten Zeilen über die Stapelprüfung aus AP 1. Strg+Umschalt+S umfasst alle Änderungen. Rückgängig nach dem Speichern verändert zunächst den Arbeitsspeicher. Erneutes Speichern ist nötig, um die Datei zu aktualisieren. Ein erfolgreiches Neuladen oder ein Projektwechsel leert den Verlauf.

## Referenztest mit 15 % mehr Energie

Verwendet wurden Basis und TFH aus der GOG-Installation sowie eine leere temporäre Mod außerhalb der Installation. Die Anwendung lief mit deutscher Oberfläche und englischen Provinznamen. Der Eigentümerfilter GER ergab 263 Provinzen. Nach absteigender Energiesortierung wurde die dritte Zeile bewusst abgewählt.

| Prüfung | Beobachtung |
|---|---:|
| Ausgewählte Provinzen | 262 |
| Zeilen mit Energie | 26 |
| Wegen fehlendem Energiefeld übersprungen | 236 |
| Energiesumme vorher | 488,000 |
| Energiesumme nachher | 561,200 |
| Geschriebene und erneut geladene Dateien | 26 |

Ein separater Sollwertvergleich prüfte jede betroffene Datei sowie die Werte und Änderungsmarkierungen aller übrigen Pfade. Rückgängig stellte die ursprünglichen Zeichenfolgen und den unveränderten Zustand in einem Schritt wieder her. Wiederholen stellte alle 26 Änderungen wieder her. Nach Auswahl speichern enthielt die externe Mod ausschließlich die erwarteten Dateien. Die 21.000 erfassten Referenzdateien blieben im SHA-256-Abgleich unverändert.

## Gesamtauswahl ohne Schreibzugriff

Der lokale Test `ap5_large.py` markierte alle 10.616 aktiven Provinzen und setzte Energie im Arbeitsspeicher auf 10. Dabei änderten sich 10.593 Zeilen. Rückgängig, Wiederholen und erneutes Rückgängigmachen funktionierten, alle ursprünglichen Felder und Änderungsmarkierungen stimmten wieder überein. Im Mod-Ordner entstanden keine Provinzdateien.

Die Auswahl wird aus zusammenhängenden Zeilenbereichen ermittelt und für die Aktualisierung der Seitenleiste wiederverwendet. Die Zeiten sind Einzelmessungen in Sekunden für dasselbe Szenario, einschließlich der Qt-Ereignisverarbeitung.

| Vorgang | Vor der Anpassung | Nach der Anpassung |
|---|---:|---:|
| Alle auswählen | 1,970 | 0,576 |
| Berechnung der Vorschau | 0,122 | 0,099 |
| Übernehmen | 2,508 | 0,850 |
| Rückgängig | 1,581 | 0,241 |
| Wiederholen | 1,617 | 0,242 |

## Abnahme und Regression

- 55 automatisierte Tests mit `python -m unittest discover -v`, davon zehn [Tests für AP 5](tests/test_bulk.py). Die Testdaten umfassen Konflikte, negative Werte, fehlende Felder, explizite Nullen, Baugrenzen, Abbruch, bestehende Entwürfe und einen externen Dateikonflikt beim Speichern einer Auswahl.
- Ein Test mit nicht benachbarten Datensätzen deckte eine falsche Sortierreihenfolge nach dem Rückgängigmachen auf. Das Modell meldet die gesamte betroffene Zeilenspanne nun in einem Schritt. Der Test prüft Reihenfolge und ausgewählte IDs vor und nach Rückgängig und Wiederholen.
- Die 21 Projektwechsel sowie die Layoutprüfung in beiden Sprachen bei 1366 × 768 und 1920 × 1080 mit 100, 125, 150 und 200 % Skalierung bestanden.
- Sechs Runden mit je vier Aktionen haben Mehrfachänderungen, Kernländer, Zusatzfelder und Szenarien kombiniert. Jede Runde speicherte zuerst zwei der vier Provinzen, wechselte den Filter, nahm alle vier Befehle zurück, wiederholte sie und speicherte die übrigen zwei Provinzen. Nach jedem Schritt wurden die Änderungsmarkierungen gegen die separat gespeicherten Stände und die Dateien auf dem Datenträger geprüft. Alle 24 Befehle und zwölf Teilspeicherungen sowie das abschließende Neuladen bestanden.
- Eine Vorschau mit 4.001 Testzeilen enthielt 2.000 Validierungsfehler, 1.000 gesperrte Pfade, 1.000 fehlende Werte und eine gültige Änderung. Die neuen Filter trennen diese Gründe und zeigen ihre Anzahl. Die Suche findet ID, Namen, relative Pfade mit beiden Schrägstrichen und übersetzte Gründe auch ohne Akzente. Die Vorschau behält beim Suchen ihren ursprünglichen Änderungsumfang.
- Referenztest, Gesamtauswahl und die 16 Layoutkombinationen wurden nach den Anpassungen erneut geprüft. Die Mehrfachbearbeitung umfasst die numerischen Spalten der Haupttabelle. Das erneute Einlesen erfolgte durch den Editor. Ein Start des Spiels mit der Testmod wurde nicht durchgeführt.
