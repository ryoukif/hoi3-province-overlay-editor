# AP 4 · Oberfläche und Lokalisierung

Stand 26.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Abnahme AP 3](PRUEFSTAND_AP3.md)

## Umgesetzter Stand

- Die [Provinztabelle](hoi3_province_editor/province_view.py) hält ID und Namen beim horizontalen Scrollen fest. Die feste Spalte und die übrigen Spalten teilen sich dasselbe Filtermodell und dieselbe Auswahl. Beide Ansichten bleiben beim vertikalen Scrollen synchron.
- Die Profile Economy, Infrastructure, Military, Politics und All columns steuern die sichtbaren Felder. Economy ist bei einer neuen Konfiguration voreingestellt. Beim Schließen werden die letzte Profilwahl und die Spaltenbreiten gesichert. Verschwindet die Sortierspalte beim Profilwechsel, gilt wieder die aufsteigende ID.
- Die [Detailansicht](hoi3_province_editor/details.py) zeigt die gespeicherten Werte für Basis, TFH und Mod. Bei Änderungen erscheint zusätzlich Draft. Fehlende Dateien sind mit „No file“ gekennzeichnet, fehlende Schlüssel in vorhandenen Dateien mit „—“. Nullwerte bleiben sichtbar. Die Liste enthält die Felder, die in mindestens einer Ebene oder im Entwurf existieren.
- Timeline ordnet die datierten Zuweisungen des aktuellen Datensatzes chronologisch. Issues nennt die konkreten Feldfehler und bei ID-Konflikten die betroffenen Pfade. Die Fehlerliste verwendet dieselben Feld- und Datumsregeln wie das Speichern. Prüfungen der Dateisicherheit und externer Änderungen erfolgen weiterhin erst vor dem Schreiben.
- Unsaved changes zeigt ungespeicherte Datensätze, Invalid entries die aktiven Datensätze mit Validierungsfehlern. Für gesperrte Pfade gibt es weiterhin ID conflicts und Excluded files. Ein Stern markiert Änderungen, ein Ausrufezeichen Fehler oder Ausschlüsse.
- Strg+F aktiviert die Suche, Strg+S speichert die Auswahl, Strg+Umschalt+S alle Änderungen und F6 schaltet die Detailansicht um. Unter 1.050 logischen Pixeln Fensterbreite klappt sie beim Wechsel in die schmale Ansicht ein. Sie lässt sich dort wieder öffnen.

## Prüfergebnisse

- 45 Tests mit `python -m unittest discover -v` bestanden. Die neuen Tests prüfen die feste Spalte, Sortierung, Tastatur, Profilwechsel, Auswahlverlust, gespeicherte Breiten, Sprachwechsel der Namen, Entwurfswerte, Szenarioreihenfolge, Konflikte, mehrere Fehler pro Datei sowie die Summen nach dem Speichern im Änderungsfilter.
- Bei der ersten Eingabe in eine bislang unveränderte Zelle blieb Strg+S zunächst deaktiviert, bis die Zelle verlassen wurde. Die Speichern-Aktionen reagieren jetzt bereits auf die Eingabe. Ein Test prüft die geschriebene Datei direkt.
- Die lokale Referenzinstallation lieferte mit der Mod modernisierung 263 GER-Provinzen, zwölf gesperrte Pfade zu sechs Konflikt-IDs und keine ungültigen aktiven Einträge. Für Berlin (1861) stehen beim Energiewert 24.00 aus der Basis und 69.410 aus der Mod nebeneinander. An diesem Pfad fehlt die TFH-Datei. Ein testweise eingetragener Industriewert von 0 erschien im Entwurf und wurde vor dem Schließen wieder verworfen. Antwerpen (2197) zeigte vier Szenariotermine.
- Der Test mit 21 Ladevorgängen über Basis plus TFH und sechs Mods bestand auch mit der Detailansicht. Der zusätzliche Eingabetest mit einer temporären externen Mod speicherte nach Sortierung und Ladeabbruch ausschließlich die Berlin-Datei. Der SHA-256-Abgleich von 21.000 Referenzdateien meldete keine Änderung.
- Qt unter Windows mit 1366 × 768 und 1920 × 1080 Pixeln, jeweils bei 100, 125, 150 und 200 %. Alle acht Fenster passten, die feste Spalte blieb ausgerichtet und das manuelle Öffnen der eingeklappten Details funktionierte. Die Tests verwendeten pro Prozess gesetzte Skalierungsfaktoren und isolierte Einstellungen. Es wurde kein Monitorwechsel im laufenden Betrieb simuliert.

Die automatisierten [Oberflächentests](tests/test_ui.py) verwenden temporäre Daten.

## Abschluss der Lokalisierung

Die Menüsprache lässt sich über Interface language bzw. Oberflächensprache zwischen Englisch und Deutsch wechseln. Names bzw. Namen steuert die Provinznamen unabhängig davon. Beide Einstellungen sind bei einer neuen Konfiguration englisch und werden getrennt gespeichert. Der Sprachwechsel aktualisiert die vorhandenen Widgets und erhält die aktuelle Auswahl, die Filter und ungespeicherte Eingaben.

Der [deutsche Katalog](hoi3_province_editor/german.py) umfasst die Bedienelemente, Dialoge, Feldbezeichnungen, Hinweise und Meldungen des Editors. Die [Textaufbereitung](hoi3_province_editor/i18n.py) hält die Argumente von Prüfmeldungen getrennt. Pfade, eingelesene Feldschlüssel und Datumswerte bleiben unverändert. Qt liefert die Standardknöpfe aus qtbase_de, sofern die Datei installiert ist. Native Dateiauswahl und Meldungen des Betriebssystems richten sich nach dem System.

Alle 16 Kombinationen aus zwei Sprachen, zwei Fenstergrößen und vier Skalierungsfaktoren bestanden. Die Tests umfassen die Umschaltung mit offenen Änderungen, das Wiederherstellen der Sprachwahl, übersetzte Validierungsfehler, Strg+F, F6 sowie Szenario- und Zusatzfelddialoge bei 683 × 384 logischen Pixeln. Die Referenztests und Skalierungsbedingungen sind oben beschrieben.
