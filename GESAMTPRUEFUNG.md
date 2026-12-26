# Gesamtprüfung des HOI3 Province Overlay Editors

27.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Bedienung](README.md) · [Abnahme der Karte](PRUEFSTAND_AP7.md)

**Alle sieben Arbeitspakete sind für die geprüften Editorabläufe abgenommen.** 76 automatisierte Tests bestanden. In neun Projektansichten ließen sich alle 95.410 aktiven Datensätze validieren und unverändert bytegenau ausgeben. Dabei werden Provinzen, die in mehreren Projekten vorkommen, je Projekt gezählt.

Geprüft wurde unter Windows mit der GOG-Fassung von HOI3 und TFH, Python 3.14.4, PyQt6 6.11.0 und NumPy 2.4.2. Die Tests verwendeten eigene Einstellungen, temporäre Schreibziele und vorhandene Spielstände. Der Vergleich vor und nach den Tests umfasste 40.796 Dateien aus Provinzgeschichte, Lokalisierung, gemeinsamen Daten und Karten sowie Mod-Definitionen und vorhandene Editor-Sicherungen. **Keine Datei in diesem Bestand wurde angelegt, entfernt oder inhaltlich verändert.** Auch das ältere Inventar von 21.000 Quelldateien stimmte überein.

## Ergebnisse nach Arbeitsbereich

| Bereich | Prüfung und Ergebnis |
|---|---|
| Start und Projektverwaltung | Start über `run_editor.py` mit isolierten Einstellungen. Oberfläche und Namen starteten auf Englisch. Laden von Spiel und Mod, Neuladen, Wiederherstellen von Projekt und Filtern, Sprachwechsel, Abbruch und Speichern beim Schließen bestanden. Neue Mod mit einer isolierten Kopie der Berliner Provinz- und Länderdaten erstellt und aktiviert. |
| [AP 1 und AP 2](PRUEFSTAND_AP1_AP2.md) | Szenarioblöcke in Antwerpen hinzugefügt, umbenannt, gelöscht, gewechselt und geändert. Zusatzfeld gespeichert und wieder geladen. Zwei Kernländer in Bata erhalten. Ein ungültiges Land verhinderte die gesamte Schreibserie. Simulierter Schreibfehler und Rollback im automatisierten Test bestanden. |
| [AP 3](PRUEFSTAND_AP3.md) | 21 vollständige Projektladungen in drei Durchläufen. Numerisches Sortieren, Filterkombinationen, verdeckte Auswahl, Abbruch eines laufenden Ladevorgangs, Speichern nach Zeilenverschiebung und Freigabe alter Projekte bestanden. |
| [AP 4](PRUEFSTAND_AP4.md) | Spaltenprofile, feste Provinzspalte, Übersicht, Vergleich, Zeitleiste, Fehlerliste und Tastaturbedienung geprüft. Hauptfenster, Mehrfachbearbeitung, Auswertung und Karte in 16 Kombinationen aus Englisch und Deutsch, 1366 × 768 und 1920 × 1080 sowie 100, 125, 150 und 200 % Skalierung geprüft. |
| [AP 5](PRUEFSTAND_AP5.md) | Bei 262 ausgewählten deutschen Provinzen erhielten 26 einen neuen Energiewert. Die Summe der geeigneten Zeilen stieg von 488 auf 561,2. Genau 26 Dateien wurden in einer externen Testmod gespeichert und neu geladen. Ein weiterer Test änderte 10.593 von 10.616 markierten Zeilen im Speicher und prüfte Rückgängig und Wiederholen. |
| [AP 6](PRUEFSTAND_AP6.md) | 196 Vergleiche aus sieben TFH-Projekten, zwei Referenzen und 14 Zahlenfeldern. 14 vollständige CSV-Exporte zurückgelesen. Nativer Windows-Speicherdialog mit Abbrechen, Unicode-Ziel und Endung in beiden Sprachen geprüft. Calc las drei Varianten mit jeweils 263 Zeilen, 18 Spalten, 607 Zahlen und 708 leeren Zellen korrekt ein. |
| [AP 7](PRUEFSTAND_AP7.md) | Alle sechs Kartenebenen in TFH, sechs TFH-Mods und zwei älteren Kartenmods geprüft. Auswahl in beide Richtungen, Filter, Konflikte, Meer, Zoom, Verschieben und Kartenbearbeitung über die Vorschau bestanden. Berlin und Königsberg wurden in einer externen Mod geändert, neu geladen, gesichert und bytegenau wiederhergestellt. |

## Geladene Projekte

| Projekt | Aktive Tabellen-IDs | Auswählbar auf der Karte | Konflikt-IDs | Fehler bei aktiven Datensätzen |
|---|---:|---:|---:|---:|
| Basis + TFH | 10.616 | 10.616 | 5 | 0 |
| axis_boost | 10.612 | 10.612 | 9 | 0 |
| FlagellumDei | 10.616 | 10.616 | 5 | 0 |
| modernisierung | 10.615 | 10.615 | 6 | 0 |
| modernisierung_jap_a | 10.616 | 10.616 | 5 | 0 |
| sov_boost | 10.615 | 10.615 | 6 | 0 |
| testmod | 10.616 | 10.616 | 5 | 0 |
| Dies_irae_Gotterdammerung | 10.534 | 10.530 | 71 | 0 |
| Dies_irae_USA | 10.570 | 10.570 | 35 | 0 |

Alle aktiven Zeilen hatten englische Namen. Leerdateien, Syntaxprobleme und konkurrierende befüllte Pfade bleiben getrennt von den aktiven Datensätzen. Die älteren Kartenmods sind schreibgeschützt. Bei Götterdämmerung fehlen die Kartenflächen für die IDs 14151 bis 14154. Die [Kartenabnahme](PRUEFSTAND_AP7.md) erläutert die abweichenden Mod-Pfade und die gesperrten Flächen.

## Abgleich mit dem Spiel

Zehn vorhandene Startspielstände lieferten 106.158 Vergleiche von Provinzdatensätzen mit je 20 Merkmalen. Alle aktiven IDs wurden gefunden. Von 2.123.160 verglichenen Merkmalen wichen 303 ab. Die Verteilung entspricht dem [früheren Szenariovergleich](PRUEFSTAND_AP1_AP2.md).

| Projekt und Datum | Abweichungen |
|---|---|
| TFH am 01.01.1936, 01.09.1938 und 22.06.1941 | Keine |
| TFH am 01.09.1939 | 144 bei `controller` |
| TFH am 10.05.1940 | 130 bei `controller` |
| TFH am 11.12.1941 und 01.02.1943 | Je 7 bei `controller` |
| TFH am 20.06.1944 | 6 bei `controller` |
| modernisierung am 01.01.1936 | Keine |
| modernisierung am 22.06.1941 um 23 Uhr | 9 bei `land_fort`, jeweils im Spielstand um eine Stufe höher |

### Welche Provinzen sind betroffen?

Die 294 Abweichungen bei `controller` betreffen **162 verschiedene Provinz-IDs**. 31 IDs weichen an einem Stichtag ab, 130 an zwei und eine an drei Stichtagen. Bei allen zehn Spielständen stimmen die Eigentümer mit der Dateiauswertung überein.

| Stichtag | Kontrolle laut Provinzgeschichte → Kontrolle laut Spielstand |
|---|---|
| 01.09.1939 | JAP → CHI in 144 Provinzen |
| 10.05.1940 | JAP → CHI in 130 Provinzen |
| 11.12.1941 | PHI → JAP viermal, SOV → FIN, ENG → JAP und USA → JAP je einmal |
| 01.02.1943 | FRA → GER viermal, SOV → FIN, ENG → ITA und ENG → JAP je einmal |
| 20.06.1944 | JAP → USA dreimal, USA → JAP zweimal und SOV → FIN einmal |

Die ersten beiden Termine erklären 274 der 294 Beobachtungen. Ein Beispiel ist Beiping (4979). Die Provinzgeschichte weist die Kontrolle ab 29.07.1937 JAP zu. In den beiden geprüften Spielständen steht CHI. Der Eintrag `owner` ist davon unabhängig.

Die neun Unterschiede bei `land_fort` betreffen in `modernisierung` die IDs 470, 580, 657, 697, 739, 3306, 3577, 3579 und 3778. In fünf Provinzen stehen im Spielstand 1 statt 0, in je einer 4 statt 3 und 5 statt 4 sowie in zwei Provinzen 7 statt 6. Verglichen wurde die maximale Gebäudestufe. Der Spielstand stammt von 23 Uhr am Starttag.

### Wie sind die Unterschiede zu prüfen?

1. Installation, aktive Mod und Szenario des Spielstands abgleichen. Zwei ältere Stichproben mit ungeklärter Mod-Konfiguration aus [AP 2](PRUEFSTAND_AP1_AP2.md) sind in den zehn Vergleichen nicht enthalten.
2. Die ID in der Tabelle suchen. Unter **Vergleich** die Quelldateien und unter **Verlauf** die Einträge bis einschließlich Stichtag prüfen. Die Tabelle und die Karte zeigen die undatierten Werte.
3. Den unkomprimierten Spielstand mit `--save` und `--details` prüfen. Für einen Mod-Spielstand zusätzlich die passende Definition mit `--mod` angeben. Die Ausgabe nennt je Feld zuerst den berechneten Wert und dann den Spielstandswert.

Die Ursache bleibt offen. Der Referenzprüfer wertet datierte Provinzgeschichte aus. Er simuliert keine Ereignisse, Startskripte oder Truppenbewegungen. Die Beobachtungen führen zu keiner automatischen Korrektur der Quelldateien. Ein neuer Spielstart mit den Teständerungen war nicht Teil der Prüfung.

Die separate Szenario-Schreibprobe veränderte Berlin, Antwerpen und Bata in einer Testmod. Alle Änderungen überstanden das Neuladen. Nach der Wiederherstellung entsprachen die Dateien bytegenau den Quellen. Die drei Provinzen stimmten in allen acht TFH-Spielständen überein.

## Messwerte

Ein separater lokaler Lauf mit 1366 × 768 und Qt im Offscreen-Modus ergab 2,33 s für das Laden von TFH, 164 MiB Prozessspeicher nach dem Laden, 19,5 ms im Median für den GER-Filter und 9,9 ms für die Suche nach Konigsberg. Das Speichern zweier geänderter Zeilen dauerte 20,4 ms. Die Werte hängen vom Dateicache und der Auslastung ab.

## Wiederholung

Im Projektordner mit installierten Abhängigkeiten aus `requirements.txt` ausführen.

```powershell
python -m unittest discover -v
$game = Read-Host "HOI3-Installationsordner"
python tools/check_reference.py "$game" --all-mods --map
python tools/check_map_writes.py "$game"
```

Der Referenzprüfer meldet Differenzen. Mit `--strict` führen zusätzlich fehlende Kartenflächen aktiver Datensätze und Spielstandsdifferenzen zu einem Fehlerstatus. In dieser Installation betrifft das insbesondere die vier fehlenden Flächen bei Götterdämmerung. Der [Szenariotest](tools/check_scenario_writes.py) erwartet zusätzlich die Pfade der unkomprimierten TFH-Startspielstände.

Für einen einzelnen Mod-Spielstand lässt sich die Abweichungsliste im selben PowerShell-Fenster erzeugen.

```powershell
$mod = Read-Host "Pfad zur Mod-Definition (.mod)"
$save = Read-Host "Pfad zum unkomprimierten Spielstand (.hoi3)"
python tools/check_reference.py "$game" --mod "$mod" --save "$save" --details
```

Die Tests der GUI nutzten isolierte Qt-Fenster und automatisierte Eingaben. Der native Windows-Exportdialog und LibreOffice Calc wurden separat mit eigenen Testdateien ausgeführt. Lokale Prüfprotokolle, Prüfsummen, Spielressourcen und Spielstände bleiben außerhalb des Repositories.
