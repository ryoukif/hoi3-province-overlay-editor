# Projektplan · HOI3 Province Overlay Editor

Ausgangspunkt ist der Funktionscheck von `dccc80f` am 26.12.2026. Ziel ist ein verlässlicher Windows-Editor für das Modding von Hearts of Iron III mit TFH. Englisch ist Standardsprache für die Oberfläche und die Provinznamen. Landes- und Provinzkennungen bleiben sprachunabhängig.

[Prüfstand AP 1 und AP 2](PRUEFSTAND_AP1_AP2.md) · [Bedienung und Tests](README.md)

## Reihenfolge und Abhängigkeiten

| AP | Ergebnis | Voraussetzung | Stand |
|---|---|---|---|
| 1 | Schutz vor Datenverlust | Testfälle aus dem Erstcheck | Abgeschlossen, Schreibschutz und Wiederherstellung geprüft |
| 2 | Parser, Dateiüberlagerung und eindeutige Provinz-IDs | Mit AP 1 verzahnt | Abgeschlossen, Abweichungen dokumentiert |
| 3 | Tabellenmodell, Sortierung und Reaktionszeit | AP 1 und 2 | Abgeschlossen, Projektwechsel und Skalierung geprüft |
| 4 | Arbeitsoberfläche mit Detailansicht und Sprachwahl | AP 3 | Abgeschlossen, Englisch und Deutsch in 16 Fensterkonfigurationen geprüft |
| 5 | Mehrfachbearbeitung und Rückgängig-Funktion | AP 1, 3 und 4 | Abgeschlossen, Teilspeicherungen und große Fehlerlisten geprüft |
| 6 | Vergleichsauswertung und CSV-Export | AP 2 und 3 | Abgeschlossen, Calc-Import und Windows-Dateiauswahl geprüft |
| 7 | Interaktive Provinzkarte | AP 2 bis 4, Auswahl aus AP 5 | Abgeschlossen, sechs Kartenebenen, Schreibprobe und zwei ältere Mod-Karten geprüft |

Alle sieben Arbeitspakete sind am 27.12.2026 lokal abgenommen. Die [Gesamtprüfung](GESAMTPRUEFUNG.md) dokumentiert die 76 automatisierten Tests, die Prüfungen mit der Referenzinstallation und die Abweichungen gegenüber zehn vorhandenen Spielständen. Der [Prüfstand zur Karte](PRUEFSTAND_AP7.md) enthält die Ergebnisse der Schreibprobe und die Einschränkungen bei älteren Mods.

## AP 1 · Schreibschutz und Bearbeitung

- Szenariowechsel, Hinzufügen, Umbenennen und Löschen isolieren. Listen von Kernländern erhalten. Ohne Mod nur lesen. Neue Mod sofort aktivieren und das Schreibziel anzeigen.
- Beim Wechsel, Neuladen und Schließen Speichern, Verwerfen oder Abbrechen anbieten. Bei Fehlern den bisherigen Arbeitsstand erhalten.
- Vor der ersten Änderung alle ausgewählten Dateien auf Tags, Zahlen, Datum, Syntax, externe Änderungen und Zielpfade prüfen. Unveränderte Dateien überspringen. Sicherungen, atomarer Austausch je Datei und Rücknahme bei Fehlern einer Serie vorsehen.
- **Abnahme** anhand von Antwerpen und Bata, einem absichtlich fehlerhaften zweiten Datensatz und einem simulierten Schreibfehler. Reines Betrachten und Speichern ohne Änderungen müssen byteidentisch bleiben. Die Referenzinstallation bleibt unverändert.

## AP 2 · Dateiformat und effektive Daten

- Kommentare, Anführungszeichen, Inline-Blöcke, wiederholte Einträge und ursprüngliche Textkodierung erhalten. Unbekannte Strukturen diagnostizieren und vor verlustbehafteter Bearbeitung schützen.
- Pro relativem Pfad die letzte vorhandene Datei verwenden. Eine leere Datei deaktiviert ihren Vorgänger. Numerische ID, Dateipfad und Anzeigename getrennt führen. Mehrere aktive Pfade pro ID als Konflikt anzeigen, von Summen ausschließen und gegen Änderungen sperren.
- Englische `PROV`-Namen aus den verfügbaren Ebenen laden. Deutsche Namen optional anbieten, englischen Rückfall und die Suche nach ID, Dateinamen und Namen mit oder ohne Akzente testen.
- **Abnahme** mit synthetischen Randfällen, allen sechs vorhandenen Mods und einem Abgleich gegen Startspielstände. 2272 darf keine 8 IC liefern, 8088 darf nicht zugleich Kanada und den USA zugerechnet werden. Abweichungen zur Engine einschließlich späterer Szenariodaten dokumentieren.

## AP 3 · Tabellenmodell

[Umsetzung, Messwerte und Abnahme](PRUEFSTAND_AP3.md)

`QTableView`, `QAbstractTableModel` und `QSortFilterProxyModel` einführen. Zeilen über stabile Schlüssel statt Ansichtsindizes adressieren. Nur geänderte Bereiche neu zeichnen, Tooltips bei Bedarf erzeugen und Ladevorgänge abbrechbar machen.

**Abnahme** durch numerische Sortierung, Filterwechsel und anschließendes Speichern der richtigen Provinz. Den gleichen vollständigen Datensatz vor und nach dem Umbau messen. Vergleichswerte des Erstchecks sind 4,70 s für das Laden, 63 ms für GER, 2,22 s für zwei Änderungen und 368 MiB nach Projektstart.

## AP 4 · Oberfläche und Lokalisierung

[Umsetzung und Abnahme](PRUEFSTAND_AP4.md)

Feststehende ID und Name, Spaltenprofile für Wirtschaft, Infrastruktur, Militär und Politik. Rechts Vergleich von Basis, TFH und Mod, Szenario-Zeitleiste und Fehlerliste. Übersetzbare Oberfläche mit Englisch als Vorgabe. Filter für Änderungen, Konflikte und ungültige Einträge. Tastaturbedienung und farbunabhängige Statussymbole.

**Abnahme** bei 1366 × 768 und 1920 × 1080 sowie erhöhter Skalierung. Ausgeblendete Zeilen dürfen keine Einzelauswahl behalten. Fehlende Datei, fehlender Schlüssel und Null müssen unterscheidbar sein.

## AP 5 · Mehrfachbearbeitung

[Umsetzung und Abnahme](PRUEFSTAND_AP5.md)

Gemeinsame Auswahl, Setzen, Addieren, Multiplizieren und prozentuale Anpassung. Vorschau mit Rundung, Ausnahmen und Vorher/Nachher-Summen. Eine Aktion entspricht einem rücknehmbaren Befehl. Speichern nutzt AP 1.

**Abnahme** mit einer Erhöhung der Energie um 15 Prozent in einer gefilterten Auswahl. Nicht ausgewählte und gesperrte Zeilen bleiben unverändert. Rückgängig und Wiederholen stellen Werte und Änderungsmarkierungen exakt wieder her.

## AP 6 · Auswertung und Export

[Vergleichsregeln, CSV-Format und Abnahme](PRUEFSTAND_AP6.md)

Differenzen pro Provinz, Eigentümer oder ausgewählter Region gegen Basis und TFH anzeigen. Konflikte und fehlende Werte separat ausweisen. CSV mit eindeutiger ID, Quellen, Sprache und frei wählbarem Trennzeichen exportieren.

**Abnahme** durch Rücklesen eines Exports mit Umlauten, Dezimalwerten und fehlenden Feldern. Zeilenzahl und Summen müssen zur aktuellen Ansicht passen.

## AP 7 · Karte

[Bedienung, Prüfung und Abnahme](PRUEFSTAND_AP7.md)

Farben aus `map/definition.csv` mit der effektiven `provinces.bmp` verbinden. Verschieben, Zoomen, bidirektionale Auswahl, thematische Ebenen und Legenden für Ressourcen, Industrie und Infrastruktur umsetzen. Lokale Spielressourcen bleiben außerhalb des Repositories.

**Abnahme** durch Auswahl bekannter Provinzen auf Karte und Tabelle, einschließlich IDs mit abweichenden Dateinamen, Meer und Konfliktfällen. Eine Kartenänderung durchläuft dieselbe Vorschau, Validierung und Rücknahme wie AP 5.
