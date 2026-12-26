# AP 6 · Auswertung und CSV-Export

Stand 27.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Abnahme AP 5](PRUEFSTAND_AP5.md)

## Abgeschlossener Stand

**Datei → Vergleich / CSV** oder **Strg+E** öffnet die [Auswertung](hoi3_province_editor/comparison_dialog.py). Als Bereich stehen die gefilterte Ansicht und bei vorhandener Markierung die ausgewählten Zeilen zur Verfügung. Beim Öffnen sind Energie und, sofern vorhanden, Basis + TFH vorausgewählt. Die Quellansicht bleibt unverändert. Der Vergleich berücksichtigt den aktuellen Entwurf einschließlich ungespeicherter Änderungen. Datiert wirksame Szenarioeffekte werden nicht eingerechnet.

### Vergleichsregeln

Der [Vergleich](hoi3_province_editor/comparison.py) löst die Referenz für das gesamte Projekt auf, bevor die sichtbaren Provinzen nach numerischer ID abgeglichen werden. So kann ein Filter keinen Konflikt verbergen. Eine TFH-Datei ersetzt die Basisdatei am selben relativen Pfad vollständig. Fehlt die Datei, bleibt die Basis wirksam. Eine leere Datei deaktiviert ihren Vorgänger. Bei einem Pfadwechsel kann dieselbe Provinz-ID weiterhin verglichen werden, sofern auf jeder Seite genau ein aktiver Pfad existiert.

- **Provinzen** enthält jede aktive ID einmal und folgt der Tabellenreihenfolge. Die Anzeige lässt sich auf Unterschiede, fehlende Werte, Konflikte der Referenz oder ungültige Einträge eingrenzen.
- **Nach Besitzer** fasst die Vergleichswerte für die gegenwärtige Zuordnung zusammen. Ein Besitzwechsel verschiebt damit beide Seiten des Vergleichs in dieselbe Gruppe. Der Provinzexport enthält beide Besitzer.
- **Ausgeschlossene Pfade** führt gesperrte Quelldateien des gewählten Bereichs mit Pfad und Grund separat auf. ID-Konflikte können hier mehrfach vorkommen. Für alle Pfade im Hauptfenster „Alle Quellpfade“ wählen.
- Referenz und aktueller Stand summieren die jeweils vorhandenen numerischen Werte. Die Differenz ist die Summe der Einzeldifferenzen bei gültigen Wertepaaren. Sie kann von der Differenz beider Spaltensummen abweichen. Fehlende, mehrdeutige oder ungültige Werte erzeugen kein Paar. Eine vorhandene Null wird mitgerechnet.

### CSV

Der [Export](hoi3_province_editor/csv_export.py) schreibt das geöffnete Register für ein Zahlenfeld. Ziel ist eine CSV-Datei außerhalb des Spielordners und der aktiven Mod. Erst nach erfolgreichem Schreiben der temporären Datei wird das Ziel ersetzt. Abbruch und Export verändern weder die Projektdateien noch den Rückgängig-Verlauf.

- UTF-8 mit BOM, englische Spaltennamen und Dezimalpunkt. Voreingestellt ist das Semikolon. Alternativ ein einzelnes druckbares Trennzeichen außer dem doppelten Anführungszeichen oder `\t` für Tabulator wählen.
- `field`, `baseline` und `language` bezeichnen Zahlenfeld, Referenz und angeforderte Namenssprache. `name_language` zeigt den tatsächlichen Rückfall auf Englisch oder den Dateinamen.
- `province_id` ist im Provinzregister eindeutig. `current_path` und `reference_path` sowie die Quellen und Besitzer bleiben getrennt. `unsaved=1` bezeichnet einen Entwurf. Die angegebene aktuelle Quelle ist die zuletzt geladene oder gespeicherte Ebene.
- `reference_state` und `current_state` unterscheiden unter anderem `missing_file`, `empty_file`, `missing_field`, `conflict`, `invalid_file`, `invalid_value` und `ok`. Die Differenz bleibt bei fehlendem Paar leer. Text mit einem einleitenden Formelzeichen erhält ein vorangestelltes Apostroph. Numerische Differenzen bleiben Zahlen.

## Lokale Prüfung

- 63 automatisierte Tests mit `python -m unittest discover -v`, davon acht [Tests für AP 6](tests/test_comparison.py). Geprüft wurden unter anderem Umlaute, Anführungszeichen, fünf Trennzeichen, fehlende Werte, Null, Sprachrückfall, geänderte Pfade, doppelte IDs, Grenzen pro Ebene, Auswahl, Sortierung, ungespeicherte Eingaben, Abbruch und Fehler beim Dateiaustausch.
- GOG-Referenzinstallation mit TFH und sechs lokalen Mods, jeweils mit Basis und Basis + TFH als Referenz. Für alle 14 numerischen Spalten bestanden 196 Vergleiche der Zeilenzahlen und Summen. 14 vollständige Energieexporte wurden wieder eingelesen und auf beiden Wertespalten und Differenzen gegen die Anzeige geprüft.
- Für die Mod modernisierung enthielt der Provinzexport 10.615 eindeutige aktive IDs. Die 78 Besitzergruppen ergaben dieselben Summen. Die 60 ausgeschlossenen Pfade enthielten zwölf Pfade zu sechs Konflikt-IDs.
- Für GER waren 263 aktive Provinzen sichtbar. 27 hatten auf beiden Seiten einen gültigen Energiewert. Die Summe stieg von 554 auf 1.377,086. Zehn Provinzen hatten eine Differenz ungleich null, zusammen +823,086. Der gefilterte Export enthielt genau diese zehn Zeilen.
- Der Dialog passte in die 16 Kombinationen aus Englisch und Deutsch, zwei Fenstergrößen sowie vier Skalierungsfaktoren.

## Abnahme unter Windows am 27.12.2026

- Der Editor hat den echten Windows-Speicherdialog in englischer und deutscher Oberflächensprache geöffnet. Der lokale Test hat je Sprache Abbrechen und Speichern durchlaufen. Beim Abbrechen entstand keine CSV. Ein Ziel mit Umlaut ohne Endung erhielt automatisch die Endung `.csv`. Beim zweiten Speichern mit bereits angegebener Endung blieb diese einfach. Beide Dateien waren bytegleich, einschließlich des Namens „Städtchen“.
- LibreOffice Calc 26.8.3.1 hat drei frische Exporte der 263 GER-Provinzen aus modernisierung mit Semikolon, Komma und Tabulator schreibgeschützt eingelesen. In jeder Variante stimmten 18 Spalten, 263 Datenzeilen, 607 Zahlen, 708 leere Zellen und 36 Texte mit Zeichen außerhalb von ASCII. Verglichen wurden alle Zellen und die Kopfzeile. Die Importprüfung lief ohne sichtbares Fenster über die Calc-Schnittstelle UNO mit eigenem temporärem Profil. Es wurde keine Arbeitsmappe gespeichert.
- Für den Import in Calc UTF-8, das im Editor gewählte Trennzeichen, doppelte Anführungszeichen als Texttrenner und die Importsprache Englisch (USA) einstellen. So werden Dezimalpunkte als Zahlentrenner erkannt. Diese Einstellung ist unabhängig von der Sprache der Provinznamen.
- Die Anwendung selbst benötigt kein Office-Paket. Pro Durchlauf wird ein Zahlenfeld ausgewertet, die Region entspricht der markierten Provinzauswahl.
