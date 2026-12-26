# Prüfstand AP 1 und AP 2

Stand 26.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Start und Bedienung](README.md)

Die erste Umsetzung wurde lokal mit Python 3.14.4 und PyQt6 6.11.0 unter Windows geprüft. Sie baut auf `dccc80f` auf. Die englische Oberfläche und die englischen Provinznamen sind voreingestellt. **Names** wechselt die Provinznamen auf Deutsch, die Oberfläche bleibt englisch.

## AP 1 · Schreibschutz

- 24 automatisierte Tests in `tests/` betreffen beide Pakete. Alle bestanden mit `python -m unittest discover -v`. Berücksichtigt sind unter anderem externe Änderungen, ungültige Werte im zweiten Datensatz, Fehler beim zweiten Dateiaustausch, Abbrechen eines Wechsels und eine noch offene Zelleingabe.
- 32 zusätzliche Einzelprüfungen in der lokalen Testkopie bestanden. Die Vergleichsprüfung berücksichtigt, dass ein reiner Besuch im Szenariodialog keine Datei mehr erzeugt. Erst nach einer tatsächlichen Änderung wird das gespeicherte Szenario geprüft. Beim Test der Mod-Umschaltung wurde die neue Rückfrage explizit mit Verwerfen beantwortet.
- Antwerpen 2197 behält beim Wechsel vom 28.05.1940 auf den 01.02.1943 die Werte für Flak und Küstenfort. In Bata 10002 wird `add_core = SPA` auch nach Dialogbesuch und Schreiben korrekt gespeichert. Die unveränderte Berlin-Datei der Modernisierungsmod blieb 331 Bytes lang und byteidentisch.
- Mit der vollständigen Tabelle wurden Stettin und Berlin in eine separate Testmod gespeichert. Eine der beiden Zeilen war ausgeblendet. Genau zwei Dateien entstanden und beide Werte stimmten nach dem Neuladen. Gemessen wurden 0,020 s beim Speichern und 4,54 s beim Neuladen. Diese Einzelmessungen umfassen keine Benutzerinteraktion mit nativen Dateidialogen.
- Ein SHA-256-Vergleich von 21.000 Referenzdateien aus Provinzverzeichnissen, Länderlisten und Mod-Definitionen ergab keine Ergänzungen, Löschungen oder Änderungen.

Der Austausch ist je Datei atomar. Eine bereits geschriebene Serie wird bei gemeldeten Fehlern rückgängig gemacht, soweit der Datenträger zugänglich bleibt und die Dateien nicht zwischenzeitlich fremd geändert wurden. Ein Prozessabbruch oder Stromausfall während einer Serie ist durch diese Prüfung nicht abgedeckt.

## AP 2 · Dateiauswahl, Namen und Referenzdaten

Der [Referenzprüfer](tools/check_reference.py) prüft die aktiven Datensätze jeder Ansicht ohne Schreibzugriff auf die Installation. Die Tabelle erfasst den damaligen Stand von TFH und den sechs TFH-Mods. Die beiden älteren Kartenmods sind in der [Gesamtprüfung](GESAMTPRUEFUNG.md) erfasst. Die numerische ID ist von Dateiname und lokalisiertem Namen getrennt. „Königsberg“ und „Konigsberg“ finden jeweils 1527. Alle aktiven Datensätze der sieben Ansichten haben einen englischen Namen und bestanden Validierung und bytegenaues Wiedereinlesen ohne Bearbeitung.

| Ansicht | Pfade | Aktiv | Leere Dateien | Konflikt-IDs | Industrie | Energie |
|---|---:|---:|---:|---:|---:|---:|
| Basis + TFH | 10.675 | 10.616 | 49 | 5 | 1.770 | 5.278 |
| axis_boost | 10.679 | 10.612 | 49 | 9 | 2.055 | 5.794 |
| FlagellumDei | 10.675 | 10.616 | 49 | 5 | 1.849 | 5.457 |
| modernisierung | 10.675 | 10.615 | 48 | 6 | 1.771 | 6.342,861 |
| modernisierung_jap_a | 10.675 | 10.616 | 49 | 5 | 1.771 | 6.342,861 |
| sov_boost | 10.676 | 10.615 | 49 | 6 | 1.890 | 5.398 |
| testmod | 10.675 | 10.616 | 49 | 5 | 1.772 | 5.278 |

Die Summen berücksichtigen ausschließlich aktive Zeilen vor Anwendung datierter Szenarien. Von 10.622 unterschiedlichen numerischen IDs in Basis + TFH sind fünf mehrdeutig und eine weitere, 10929, hat ausschließlich eine leere Datei. Die übrigen leeren Pfade stehen neben einem anderen Pfad derselben ID. In drei Basisdateien erkannte Syntaxfehler sind durch lesbare TFH-Dateien überlagert.

### Bekannte Konflikte

**ID conflicts** zeigt die konkurrierenden Dateien. Der Tooltip der ersten Spalte nennt den Pfad. Keine der konkurrierenden Zeilen wird in den Summen mitgezählt. Eine manuelle Konfliktauflösung ist noch offen.

| ID | Pfade relativ zu history/provinces | Auffälligkeit |
|---|---|---|
| 3948 | `portugal/3948 - Baiona.txt` und `spain/3948 - Baiona.txt` | Infrastruktur 4 bzw. 7 |
| 3949 | `portugal/3949 - ACaniza.txt` und `spain/3949 - ACaniza.txt` | Infrastruktur 4 bzw. 6 |
| 4592 | `portugal/4592 - Portalegre.txt` und `spain/4592 - Portalegre.txt` | Zwei befüllte Dateien, gleiche Hauptwerte |
| 4647 | `portugal/4647 - Monforte.txt` und `spain/4647 - Monforte.txt` | Infrastruktur 7 bzw. 8 |
| 4905 | `spain/4905 - Aracena.txt` und `spain/4905 - Azuaga.txt` | Zwei befüllte Dateien, gleiche Hauptwerte |
| 6291 | `japan/6291 - NorthPalau.txt` und `japan/6291 - Palau.txt` | Zusätzlich in modernisierung. Die zweite Datei setzt nur den Flugplatz auf 2. |

In axis_boost kommen 3090, 3227, 3289 und 3362 hinzu, in sov_boost die ID 8999. Bei 2272 ist die TFH-Datei „Kielce“ leer. „Styr“ zählt einmal mit 4 IC. Bei 8088 unterdrückt der TFH-Kommentar am kanadischen Pfad die bisher zusätzlich gezählten Basisdaten. Der aktive Eintrag gehört den USA.

### Abgleich mit Spielständen vom 1. Januar 1936

Mit `--save` wurde jeweils die Ansicht Basis + TFH für 10.616 aktive IDs mit den Eigentümern, dem zweiten Industriewert und der maximalen Energieproduktion des Spielstands verglichen. Alle IDs wurden jeweils gefunden. Die Zahlen in der Tabelle sind Anzahlen abweichender Felder.

| Spielstand | Eigentümer | Industrie | Energie |
|---|---:|---:|---:|
| Deutscher V0-Spielstand, 23 Uhr | 0 | 0 | 0 |
| Sowjetischer Startspielstand, 0 Uhr | 1 | 26 | 15 |
| Zweiter deutscher Startspielstand, 0 Uhr | 0 | 7 | 2 |

Die Abweichungen der beiden weiteren Vergleichsstände bleiben offen. Ihre ursprüngliche Mod-Konfiguration ist nicht gesichert. Der V0-Vergleich stützt die Dateiauswahl für die drei geprüften Felder. Er belegt weder die Behandlung mehrdeutiger IDs noch die Auswertung späterer Datumsblöcke. Es wurde kein neuer Spielstart mit den erzeugten Dateien durchgeführt.

## Abschluss AP 2 · Abgleich der späteren Szenarien

Der Abnahmepunkt im [Projektplan](PROJEKTPLAN.md) ist erfüllt. Die Auswertung in `history.fields_at` wendet die Datumsblöcke bis einschließlich Stichtag chronologisch an. Kernländer werden hinzugefügt oder entfernt. Wechseln Eigentümer und Kontrolle ohne ausdrückliche Angabe des neuen Kontrolleurs, wird bei bisheriger Eigenkontrolle der neue Eigentümer als Kontrolleur angenommen. Das ist eine aus den Vergleichsdaten abgeleitete Regel. Die Tabellenansicht zeigt weiterhin die editierbaren undatierten Werte.

### Spielstände und Grenzen

Pro aktivem Datensatz werden 20 Merkmale verglichen. Dazu gehören Eigentümer, Kontrolle, Kernländer, Siegpunkte, Mannstärke, Führung, zehn Gebäudestufen sowie die maximale Produktion von vier Ressourcen. Maßgeblich sind die Maximalstufen der Gebäude, keine momentanen Schäden. Die Auswertung vergleicht Dateiinhalt und Spielstand. Sie simuliert keine Diplomatie, Einheitenbewegungen oder Startskripte.

| Basis + TFH | Vollständig zugeordnete IDs | Abweichende Kontrolle | Andere abweichende Felder |
|---|---:|---:|---:|
| 01.01.1936 V0, 23 Uhr | 10.616 | 0 | 0 |
| 01.09.1938 S2 | 10.616 | 0 | 0 |
| 01.09.1939 S3 | 10.616 | 144 | 0 |
| 10.05.1940 S4 | 10.616 | 130 | 0 |
| 22.06.1941 S5 | 10.616 | 0 | 0 |
| 11.12.1941 S6 | 10.616 | 7 | 0 |
| 01.02.1943 S7 | 10.616 | 7 | 0 |
| 20.06.1944 S8 | 10.616 | 6 | 0 |

S2 bis S8 sind gespeicherte Schweizer Starts um 0 Uhr. Ein Beispiel für eine Abweichung ist Beiping 4979. Die Provinzgeschichte setzt am 29.07.1937 die Kontrolle auf JAP. In S3 und S4 enthält der Spielstand CHI. Der Grund ist ungeklärt. Die Quelldateien bleiben unverändert.

Für **modernisierung** stimmen am 01.01.1936 um 0 Uhr alle 20 Merkmale der 10.615 aktiven IDs überein. Am 22.06.1941 um 23 Uhr ist in neun Provinzen die Landfestung im Spielstand um eine Stufe höher als in der Dateiauswertung. Betroffen sind 470, 580, 657, 697, 739, 3306, 3577, 3579 und 3778. Die verglichenen Zeitpunkte sind nicht alle unmittelbar nach dem Start.

### Quellenwahl und Schreibprobe

- Bei 3948, 3949 und 4647 entsprechen die beobachteten Infrastrukturwerte 7, 6 und 8 jeweils dem Pfad unter `spain`. Bei 4592 und 4905 passen beide Kandidaten. Bei 6291 in modernisierung passt nur `NorthPalau` vollständig zu beiden Mod-Spielständen. Übereinstimmende Werte belegen keine allgemeine Verzeichnispriorität. Deshalb bleiben alle mehrfach befüllten IDs gemäß Plan gesperrt.
- Für 3.550 aktive IDs unterscheiden sich die englischen Namen von Basis und TFH. In allen Fällen liefert der Editor den Namen der TFH-Ebene. Gleichrangige abweichende englische Einträge wurden in den untersuchten Basis- und TFH-CSV-Dateien nicht gefunden. Mod-Vorrang, leere Übersetzungen, Sonderzeichen und der englische Rückfall wurden zusätzlich synthetisch geprüft.
- Eine temporäre Mod änderte die Industrie von Berlin, das Küstenfort Antwerpens am 01.02.1943 und die Kernländer von Bata am 01.09.1938. Nach Neuladen wurden die Änderungen überprüft und mit dem Editor zurückgeschrieben. Alle drei Dateien stimmten bytegenau mit den Quellen überein. Die wiederhergestellten Werte passten in allen acht Startspielständen. Das sind 24 Provinzvergleiche mit vorhandenen Spielständen. Ein neuer Spielstart mit den absichtlich abweichenden Testwerten fand nicht statt.

### Wiederholung

```powershell
python -m unittest discover -v
python tools/check_reference.py "$game" --all-mods
python tools/check_reference.py "$game" --save '<Startspielstand>' --details
python tools/check_reference.py "$game" --mod '<Mod-Definition>' --save '<passender Mod-Spielstand>'
python tools/check_scenario_writes.py "$game" '<Startspielstand>' '<weiterer Startspielstand>'
```

`--save` kann mehrfach angegeben werden. `--strict` setzt bei fehlenden oder abweichenden aktiven IDs einen Fehlerstatus. `--details` zeigt auch die Kandidaten der Konflikt-IDs. Spielstände, lokale Spielressourcen und temporäre Schreibkopien gehören nicht zum Repository.
