# AP 3 · Tabellenmodell und Messungen

Stand 26.12.2026 · [Projektplan](PROJEKTPLAN.md) · [Datenprüfung AP 2](PRUEFSTAND_AP1_AP2.md)

## Abgeschlossener Stand

- Die [Daten- und Filtermodelle](hoi3_province_editor/table_model.py) versorgen eine `QTableView`. Die Ansicht fragt Zelltexte, Farben und Tooltips bei Bedarf ab. Ein Edit meldet die betroffene Quellzeile an Qt. Ein Projektwechsel setzt das Modell neu auf.
- Die Zuordnung läuft von der sichtbaren Zeile über den Qt-Proxy zum Datensatz. Der relative Dateipfad ist der eindeutige Schlüssel, auch wenn mehrere Dateien die gleiche numerische ID tragen.
- Klicks auf die Spaltenköpfe sortieren IDs und Zahlen numerisch. Die Textsuche verwendet vorbereitete Suchtexte. Eigentümer, Kernländer und der Statusfilter lassen sich kombinieren. Die Filter berücksichtigen Änderungen sofort.
- Ein abbrechbarer Fortschrittsdialog begleitet das Laden. Bis zur erfolgreichen Übernahme bleibt das bisherige Projekt erhalten. Während der Dateiverarbeitung wird der Abbruch jeweils nach 128 Dateien geprüft. Verzeichnisaufzählung, Lokalisierung und der abschließende Modellwechsel laufen weiter synchron.
- Die Szenariospalte ist in der Grundeinstellung 200 Pixel breit. Der Tooltip zeigt den vollständigen Inhalt. Gespeicherte Spaltenbreiten bleiben erhalten.

## Messungen

Windows, Python 3.14.4, PyQt6 6.11.0, Qt-Offscreen, 1366 × 768, Segoe UI 10 pt. Gleiche lokale Basis mit TFH, 10.675 Pfade und 10.616 aktive Provinzen. Beide Läufe verwendeten getrennte Prozesse, isolierte Einstellungen und den gleichen Ablauf mit einer leeren temporären Mod. Die Werte vor dem Umbau beziehen sich auf den Abschluss von AP 2. Die alten Werte des Erstchecks sind im Projektplan nachzulesen.

| Messung | Ende AP 2 | AP 3 |
|---|---:|---:|
| Laden des Spiels bis zur Tabellenanzeige | 4,981 s | 2,443 s |
| Arbeitsspeicher des Prozesses nach dem Laden | 367,7 MiB | 161,9 MiB |
| Eigentümer GER, Median aus fünf Läufen | 53,52 ms | 27,87 ms |
| Suche Konigsberg, Median aus drei Läufen | 90,08 ms | 10,39 ms |
| Leere Testmod laden | 4,576 s | 2,510 s |
| Zwei Änderungen speichern | 21,23 ms | 21,36 ms |
| Projekt mit Testmod neu laden | 4,913 s | 2,501 s |

Das absteigende Sortieren der vollständigen Tabelle dauerte im AP-3-Lauf 238 ms für IC und 168 ms für die ID. Im neuen Lauf wurde vor dem Bearbeiten zusätzlich sortiert. Beide Durchläufe schrieben Berlin und Stettin, eine davon beim Speichern ausgeblendet. In beiden Fällen wurden genau zwei Dateien angelegt und die Änderungen nach Neuladen bestätigt. Außer den Filtermedianen sind die Werte Einzelmessungen. Die Zeit für das Speichern blieb praktisch gleich.

## Funktionsprüfung

- 34 automatisierte Tests bestanden. Darunter sind numerisches Sortieren, die korrekte Zieldatei nach dynamischer Umsortierung, Auswahlverlust durch Filter, die Trennung von Konfliktpfaden, ein abgebrochener Ladevorgang, unveränderte Einstellungen, eine einzelne Änderungsmeldung und verzögerte Tooltip-Berechnung.
- Zusätzlicher Qt-Test mit der vollständigen Tabelle und Tastatureingabe in einer externen Testmod. Unter GER und absteigender IC-Sortierung wechselte Berlin von Zeile 1 auf 34. Ein Klick auf Cancel während des Ladens einer anderen Mod ließ Auswahl, Schreibziel und Änderung bestehen. Save Selected erzeugte ausschließlich die richtige Datei für ID 1861.
- Mit der installierten Mod modernisierung ergaben sich 263 GER-Zeilen und zwölf gesperrte Pfade zu sechs Konflikt-IDs. Die reine Datenprüfung für Basis plus TFH und alle sechs Mods meldete keine Validierungs- oder Rundlauffehler bei aktiven Daten. 21.000 Referenzdateien blieben laut SHA-256-Vergleich unverändert.
- Drei Durchgänge mit Basis plus TFH und allen sechs Mods, zusammen 21 Ladevorgänge in einem Prozess. Die Tests verglichen Sortierung, Filter, Konfliktzahlen und Summen zwischen den Durchgängen. Nach jedem Wechsel waren altes Projekt, Auswahl und Fortschrittsdialog freigegeben. Der Prozess belegte am Ende der drei Durchgänge jeweils 259,0, 272,3 und 277,2 MiB. Der Test belegt die Freigabe der geprüften Objekte, keine allgemeine Speicherobergrenze.
- Der Test mit langen Pfaden ergab zunächst eine Mindestbreite von über 2.000 logischen Pixeln. Projektzeile und Summen kürzen die Anzeige jetzt mit Auslassungspunkten. Der Tooltip enthält den vollständigen Text. Die Werkzeugleiste bietet bei Bedarf ein Überlaufmenü.
- Qt-Windows-Backend mit 100, 125, 150 und 200 % bei 1366 × 768 und 1920 × 1080 Pixeln. Alle acht Fenstergrößen passten mit höchstens einem Pixel Rundungsabweichung. Pro Skalierung wurde nach dem Größenwechsel eine sortierte und gefilterte Testprovinz geändert und in der temporären Mod geprüft. Die Faktoren wurden pro Prozess gesetzt. Ein physischer Monitorwechsel während der Bearbeitung war kein Teil des Tests.

Die automatisierten Tests starten mit `python -m unittest discover -v`. Die zusätzlichen Messungen verwendeten die lokale Referenzinstallation oder temporäre Testdaten.
