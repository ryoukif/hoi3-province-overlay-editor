# HOI3 Province Overlay Editor

PyQt6-Projekt für HOI3-Provinzdaten mit Layer-Logik:

- Base Game laden
- TFH automatisch darüberlegen
- Mod optional darüberlegen
- Schreiben nur in den Mod-Ordner

## Features

- korrigierter Parser für Inline-Scenario-Blöcke (`1940.1.1 = { air_base = 4 }`)
- Inline-Kommentare werden beim Parsen entfernt
- Provinzen als Tabellenzeilen
- Tooltips für Spaltenabkürzungen
- geänderte Zellen gelb markiert
- ungültige Werte rot markiert
- Scenario- und Extras-Dialoge
- Echtzeit-Summen über sichtbare Zeilen
- Summary-Popup
- Overlay-Modell für Base → TFH → Mod

## Start

```bash
python run_editor.py
```

## Install

```bash
pip install PyQt6
```

## Erwartete Struktur

Game root:

- `common/countries.txt`
- `history/provinces/...`
- optional `tfh/common/countries.txt`
- optional `tfh/history/provinces/...`
- optional `tfh/mod/<modname>.mod`
- optional `tfh/mod/<modname>/...`

## Overlay-Regel

Ladereihenfolge:

1. Base Game
2. TFH (überschreibt Base)
3. Mod (überschreibt TFH)

Speichern erfolgt immer in die Mod-Projektion, nie in Base/TFH.
