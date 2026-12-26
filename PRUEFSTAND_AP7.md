# AP 7 · Interaktive Provinzkarte

Stand 27.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Abnahme AP 6](PRUEFSTAND_AP6.md) · [Gesamtprüfung](GESAMTPRUEFUNG.md)

## Abgeschlossener Stand

**View → Map** bzw. **Ansicht → Karte** öffnet mit **Strg+M** ein zweites Fenster. Tabelle und Karte bleiben gleichzeitig bedienbar. Englisch bleibt die Vorgabe für Oberfläche und Namen. Das Kartenfenster folgt beiden Spracheinstellungen getrennt.

- Eine Tabellenzeile zentriert die Provinz. Ein Kartenklick wählt die zugehörige Tabellenzeile aus. Strg+Klick schaltet einzelne Provinzen hinzu oder wieder ab. Ziehen verschiebt den Ausschnitt, das Mausrad zoomt am Mauszeiger. **Welt** zeigt die Gesamtkarte, **Zentrieren** führt zur Einzelauswahl zurück.
- Die Legende zählt die IDs der ganzen Karte. Die Tabellenfilter begrenzen die Auswahl. Ein einfacher Klick auf eine ausgefilterte oder gesperrte Fläche hebt eine vorherige Auswahl auf und zeigt den Grund. Strg+Klick auf solche Flächen erhält die bisherige Auswahl.
- Infrastruktur, Industrie, Energie, Metall, seltene Materialien und Rohöl zeigen die aktuellen Werte vor datierten Szenarioeffekten. Die Infrastruktur verwendet ganzzahlige Stufen. Die Legende trennt fehlende Felder, explizite Nullen, ungültige Werte, Konflikte, Meer und unbekannte Farben.
- Bei **Mehrfachbearbeitung** ist in der Vorschau aus AP 5 das angezeigte Kartenfeld ausgewählt. Alle ausgewählten Zeilen müssen auf der Karte eindeutig markiert und bearbeitbar sein. Rückgängig und Wiederholen verwenden den gemeinsamen Verlauf. Gespeichert wird über das Hauptfenster.
- Ein erfolgreicher Projektwechsel schließt die bisherige Karte. Ein abgebrochener Ladevorgang erhält Karte und Projekt.

## Dateien und Zuordnung

Der [Kartenleser](hoi3_province_editor/map_data.py) sucht bei regulären Projekten jede Datei in der Reihenfolge Mod, TFH und Basis. Maßgeblich sind `map/default.map`, die dort benannten Farbdefinitionen und die Provinz-Bitmap. Die Dateipfade stehen im Tooltip der Legendenüberschrift. Die RGB-Zuordnung akzeptiert eindeutige IDs von 1 bis 65.535. Zeilen ohne ID bleiben ungenutzt. Bei doppelten IDs oder Farben wird die Karte mit einer Fehlermeldung abgewiesen. Die Tabelle bleibt verwendbar.

Die [Kartenansicht](hoi3_province_editor/map_canvas.py) zeigt Norden oben. Als Zielpunkt dient die Mitte eines möglichst breiten waagerechten Abschnitts der Provinz. Damit liegen auch die Zielpunkte geteilter Provinzen auf der zugehörigen Fläche. Seegebiete folgen der expliziten Liste `sea_starts`. Für Landprovinzen zählt ausschließlich der aktive Datensatz der numerischen ID. Das [Kartenfenster](hoi3_province_editor/map_dialog.py) übernimmt die sichtbare Auswahl der Tabelle.

NumPy wird erst beim Öffnen der Karte benötigt und steht in [requirements.txt](requirements.txt). Spielressourcen und lokale Bildschirmaufnahmen bleiben außerhalb des Repositories.

## Prüfergebnisse unter Windows

- 76 Tests mit `python -m unittest discover` bestanden, darunter 13 [Kartentests](tests/test_map.py) mit künstlichen Bitmaps und temporären Mods. Sie decken unter anderem die Überlagerung einzelner Kartendateien, ungültige Eingaben, getrennte Landflächen, Sortieren und Filtern, Sprachen, Zoom, Verschieben, Vorschau, Rücknahme, Speichern und Projektwechsel ab.
- Die GOG-Referenzinstallation verwendet die drei TFH-Kartendateien. Für alle 14.168 definierten IDs auf 5.616 × 2.160 Pixeln stimmte die Originalfarbe am berechneten Zielpunkt mit der CSV überein. 16 weitere Farben auf 14.188 Pixeln blieben ohne ID. Sie werden weder einer Nachbarprovinz zugeschlagen noch bearbeitbar gemacht.
- Ohne Mod wurden 10.616 Landprovinzen, 3.547 Seegebiete und fünf Konflikt-IDs ermittelt. Mit `modernisierung` waren es 10.615 Landprovinzen, dieselben Seegebiete und sechs Konflikt-IDs. Alle aktiven Datensätze der Mod hatten einen Kartenpunkt. Die vollständige Legende ergab auf jeder der sechs Ebenen 14.168 IDs.
- In TFH und allen sechs installierten TFH-Mods waren sämtliche aktiven Tabellenzeilen auf der Karte eindeutig zugeordnet. Die 42 Vergleiche der sechs Kartenebenen prüften insbesondere fehlende Felder, Nullwerte und Konflikte. Alle sieben Projekte nutzten die TFH-Bitmap. In `axis_boost` blieben neun Konflikt-IDs gesperrt, in `modernisierung` und `sov_boost` je sechs und in den übrigen Projekten je fünf.
- Kartenklicks trafen Berlin 1861, Königsberg 1527, Antwerpen 2197, Kamienna 2272 (Dateiname Styr), Juneau 8088 (AlexanderArchipelago), Martinique 10627, Yathkyed Lake 10686 und Chushevitsi 710. Die See-ID 10500 und alle sechs Konflikt-IDs blieben gesperrt. Der Filter GER blieb beim Klick auf Antwerpen unverändert.
- Im Entwurf der Mod erhöhte die gemeinsame Energievorschau Berlin von 69,410 auf 79,822 und Königsberg von 10,00 auf 11,5. Beide Änderungen waren ein Befehl. Rückgängig, Wiederholen und erneutes Rückgängigmachen funktionierten. Es wurde nichts in die Installation gespeichert.
- Das Kartenfenster passte bei 1366 × 768 und 1920 × 1080 jeweils in Englisch und Deutsch bei 100, 125, 150 und 200 Prozent Skalierung. Bei wenig Höhe scrollt die Legende. Der Aufruf der Karte im bereits geladenen Projekt bis zur Verarbeitung der ersten Fensterereignisse dauerte im lokalen Test rund 0,3 Sekunden.
- Der Abgleich gegen das vorhandene Inventar von 21.000 Quelldateien ergab keine Änderung. Die sechs separat geprüften Kartendateien aus Basis und TFH waren vor und nach dem Test bytegleich.

## Abnahme mit separater Testmod

Die [wiederholbare Schreibprobe](tools/check_map_writes.py) öffnete die TFH-Karte mit einer leeren externen Mod. Bei Filter GER und absteigender Energiesortierung wählte der Test Berlin und Königsberg direkt über Kartenklicks aus. Ein Abschlag um 150 % blieb in der Vorschau gesperrt. Die anschließende Erhöhung um 15 % wurde als ein Befehl ausgeführt.

| ID | Provinz | Vorher | Nach Speichern und Neuladen |
|---|---|---:|---:|
| 1861 | Berlin | 24,00 | 27,6 |
| 1527 | Königsberg | 10,00 | 11,5 |

Genau die zwei erwarteten Provinzdateien entstanden. In beiden änderte sich nur der Energiewert. Rückgängig nach dem Speichern markierte beide Zeilen als geändert, Wiederholen stellte den gespeicherten Stand her. Nach dem Neuladen zeigte die Karte die neuen Werte an. Das Zurücksetzen über die Tabelle erzeugte zwei Sicherungen mit den geänderten Dateiinhalten. Nach einem weiteren Neuladen entsprachen beide Quelldateien wieder bytegenau dem Ausgangszustand.

## Abnahme mit echten Kartenersetzungen

Die beiden älteren Definitionen unter `mod` verwenden `replace = "map"` und erweitern `common`, `history` und `localisation`. Der Editor öffnet diese Kombination ohne `path` im gleichnamigen Nachbarordner **schreibgeschützt**. Er liest Basis und Mod ohne TFH. Sämtliche Kartendateien müssen aus der Mod stammen. Unvollständige oder gemischte Ersetzungsregeln werden abgewiesen.

| Kartenmod | Karten-IDs | Auswählbare Landprovinzen | Seegebiete | Konflikt-IDs | Ohne aktive Datei |
|---|---:|---:|---:|---:|---:|
| Dies Irae Götterdämmerung | 14.149 | 10.530 | 3.545 | 71 | 3 |
| Dies Irae Stars and Stripes | 14.154 | 10.570 | 3.546 | 35 | 3 |

Für jede ID wurde die RGB-Farbe des Zielpunkts direkt mit der jeweiligen Mod-Bitmap verglichen. Alle sechs Ebenen, Kartenklicks und die gesperrte Bearbeitung wurden je Mod geprüft. Die 40 bzw. vier Mod-Provinzdateien haben andere relative Pfade als ihre Basisvarianten. Nach der Konfliktregel aus AP 2 sind alle diese IDs gesperrt. Die Ansicht zeigt die Quelldaten, eine Spielpriorität für diese Dateien ist nicht belegt.

Bei Götterdämmerung haben die Basis-IDs 14151 bis 14154 keine Kartenfläche. Die Tabelle enthält diese Datensätze weiterhin. Bei Auswahl meldet das Kartenfenster die fehlende Zuordnung und deaktiviert die Zentrierung. Die drei nicht aktiven Landflächen je Karte betreffen Syntaxprobleme in den Basisdateien 697, 3198 und 7669.

Der [Referenzprüfer](tools/check_reference.py) prüft mit `--all-mods --map` die TFH-Projekte und die Mods des Basisspiels. Mit `--strict` führen auch aktive Zeilen ohne auswählbare Fläche zu einem Fehlerstatus. Die vollständige lokale Prüfung und ihre Grenzen sind in der [Gesamtprüfung](GESAMTPRUEFUNG.md) festgehalten.
