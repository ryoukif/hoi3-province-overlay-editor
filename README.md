# HOI3 Province Overlay Editor

A Qt 6 desktop editor for Hearts of Iron III province history. The interface and province names default to English. **Interface language** switches the editor between English and German. **Names** changes province names independently. Both settings are remembered. Search matches IDs, filenames, relative paths, tags and localised names, including searches without accents.

[Run the editor](#run) · [Province map](#province-map) · [Known differences](#known-differences) · [Verification](#verification)

## Run

### Windows x64

Download the **windows-x64.zip** file from the [latest release](https://github.com/ryoukif/hoi3-province-overlay-editor/releases/latest). Extract the entire folder outside the game and run **HOI3ProvinceEditor.exe**. Keep the `_internal` folder next to the executable. No Python installation is required. The Qt source archive is for developers and is optional. The executable is unsigned. To check the download, compare the result of `Get-FileHash .\HOI3-Province-Overlay-Editor-*-windows-x64.zip` with the matching entry in `SHA256SUMS.txt`.

By default the editor remembers settings for the current Windows user. Launch `HOI3ProvinceEditor.exe --portable` from a writable folder to keep settings in `editor.ini` beside the executable instead. This file may contain local game and mod paths.

### From source

Use Python 3.10 or later. From the repository directory, run the following commands.

```powershell
python -m pip install -r requirements.txt
python run_editor.py
```

### First project

1. **Load Game** opens the installation containing `history/provinces` and `common/countries.txt`. TFH is loaded automatically when present. This view is read-only.
2. **Load Mod** opens a directory-based `.mod` definition. **New Mod** creates a folder under `tfh/mod` and activates it. Check the displayed destination before editing.
3. Edit cells, scenario dates or extra fields. Use comma-separated country codes for multiple cores. Clearing a field removes its assignments in the new file. Enter `0` for an explicit zero.
4. **Save Selected** (Ctrl+S) writes all changed rows in the current selection. **Save All** (Ctrl+Shift+S) includes hidden changes. Changing projects, reloading or closing prompts for unsaved work.

Click a column header to sort. IDs and numeric values are sorted numerically. A row can move when its sort value changes. The selection follows the record unless a filter hides it. Cancelling a load retains the previous project and its pending changes.

## Table and province details

- Choose **Economy** (default), **Infrastructure**, **Military**, **Politics** or **All columns**. The first column stays visible during horizontal scrolling. Changing profiles preserves the selection. If the sort column disappears, the table returns to ascending province ID. The last profile and column widths are saved on close.
- Use Ctrl+F to search. The status filter, text, owner and core filters work together. **Unsaved changes** shows pending edits marked `*`. **Invalid entries** lists active records with validation errors. The `!` marker flags errors or excluded records. Conflicts and excluded files have separate filters.
- **Details** (F6) toggles the right panel. It initially closes on narrow windows. **Compare** shows fields from each saved file, plus a separate **Draft** column during edits. **No file** means that layer has no file at this path, **—** means a field is absent from an existing file, and **0** is an explicit value.
- **Timeline** lists dated assignments in the current record in calendar order. **Issues** lists errors for the selected province, including the paths involved in an ID conflict. Filtering drops hidden rows from the selection. Clearing the filter does not reselect them.
- Switching the interface language retains the project, filters, selection and pending edits. File paths and raw HOI3 keys remain unchanged. Native operating system dialogs may use the system language.

## Bulk edits and undo

1. Filter the table. Use Ctrl+click to toggle rows, Shift+click for a range or Ctrl+A in the table for all visible rows. The side panel shows totals for selected active rows. The footer covers the entire filtered view.
2. Open **Edit → Bulk edit** (Ctrl+B). Select a numeric field and choose **Set**, **Add number**, **Multiply by** or **Adjust by %**. For a 15% increase, choose **Energy**, **Adjust by %** and enter `15`. Both decimal points and decimal commas are accepted.
3. Choose **Preview**. Only **Set** creates missing fields. Locked or invalid records and out-of-range results are skipped with a reason. Totals cover eligible rows, including unchanged values. Rounding is half up per province, with three decimal places by default and whole numbers for buildings and victory points. Use the preview filters to separate validation errors, missing fields and locked rows. Search for a name, ID, path or reason. Filtering the preview only changes which results are shown. The button count always refers to the entire batch.
4. **Apply changes** updates the project in memory. Ctrl+Z reverses the whole action. Ctrl+Y or Ctrl+Shift+Z reapplies it. Individual table edits, extra fields and scenario edits share the history. Use Ctrl+S or Ctrl+Shift+S to write changes. Undo after saving changes the in-memory values relative to the most recent save. Save again to write those values. Successfully loading a project resets the history.

## Compare and export

Open **File → Compare / CSV** (Ctrl+E) after filtering or selecting rows. Choose the visible rows or the current selection, a numeric field and a reference. **Base + TFH** uses the entire TFH file when present and otherwise uses the base file. An empty replacement suppresses the earlier file. The editor resolves paths across the full project before matching numeric province IDs, even when the main table is filtered.

- **Provinces** lists each active ID once in table order. Unsaved edits are included and marked with an asterisk. Use the status filter to isolate differences, missing values, invalid entries or conflicting reference IDs.
- **By owner** groups both sides by the current owner. Totals for each side include its available numeric values. The delta sums only pairs with a valid value on both sides. A blank is distinct from an explicit zero.
- **Excluded paths** lists locked sources separately, with the original relative path and reason. Choose **All source paths** or **ID conflicts** in the main window to include those paths in the scope.

**Export CSV** writes the displayed report tab, one numeric field per export. Choose a single separator (semicolon by default) or type `\t` for a tab. Use a destination outside the game and active mod. Output uses UTF-8 with a BOM, stable English headers and decimal points. Province rows include the requested name language, the actual fallback language, separate source paths, value states and an unsaved flag. Text beginning with a spreadsheet formula marker is prefixed with an apostrophe. A temporary file is replaced atomically at the destination after writing succeeds.

In LibreOffice Calc, select UTF-8, the chosen separator, double quotes for text and **English (USA)** as the import language so that decimal points are interpreted correctly. This is independent of the language used for province names.

## Province map

Open **View → Map** (Ctrl+M) to use the map alongside the table. The map uses NumPy, included in `requirements.txt`. Existing installations can run the install command above again. The editor loads map data only when requested.

- Select a row to centre the map. Click a province to select its row. Ctrl+click toggles membership in the selection. Drag to pan, use the wheel to zoom around the pointer, **World** to fit the map and **Locate** to return to a single selection.
- Choose infrastructure, industry, energy, metal, rare materials or crude oil. The legend counts all mapped IDs. Hover for the current value and owner. A dash means a missing value. The map includes unsaved changes and uses the same name language as the table.
- Table filters limit selection. A regular click on a hidden, unknown, conflicting or sea province clears the selection and explains why. Ctrl+click on these areas leaves the selection intact. **Bulk edit** (Ctrl+B) starts the usual preview with the displayed field. Every selected row must have a matching, editable map province. Return to the main window to save.
- For standard projects the editor resolves `map/default.map`, its definitions and bitmap separately, preferring the mod, then TFH, then the base game. Hover over the legend heading to see the paths. The map requires a `sea_starts` ID list, unique RGB definitions and numeric IDs from 1 to 65535. Unknown pixels cannot be selected. No game assets are shipped with the editor.

## How files are selected

For each relative province path, the highest available file in base → TFH → mod supplies the entire record. An empty or comment-only file suppresses the previous file at that path. IDs are read from the numeric filename prefix. When multiple populated paths have the same ID, the editor excludes all of them from totals and locks them for inspection.

**Active provinces** is the default view. Use **ID conflicts**, **Excluded files** and **All source paths** to investigate. Hover over the first column to inspect the original path and write destination. Totals refer to active visible records before dated scenario effects.

**Legacy map mods** in the base game's `mod` folder open read-only if the descriptor has no `path`, replaces only `map`, and extends `history`, `common` and `localisation`. The folder must have the same name as the descriptor stem. This view loads base game and mod files without TFH. All map files come from the mod. Conflicting province paths stay locked. A row without a matching map area stays visible in the table and cannot be located on the map.

For editing, only dedicated mod directories under `tfh/mod` or `mod`, and external folders adjacent to their descriptor outside the game, are supported. Archive mods, dependencies and `replace_path` are currently unsupported. The editor rejects those definitions to prevent saving an incomplete view.

## Write safety

The editor validates the complete batch before writing. It checks country codes, numeric values, building limits from `common/buildings.txt` when available, dates, source changes and the generated file contents. A new override starts from the effective source file. Edits preserve unrelated text, comments and repeated scalar assignments. Unsupported syntax locks the affected file.

Existing files are backed up under `<mod>/.province-editor-backups/<timestamp-id>/` with relative paths and a `.bak` suffix. Each destination is replaced separately. On a reported write failure, the editor attempts to restore already replaced files. This is not a crash-proof multi-file transaction. To recover manually, close the editor and copy the desired backup into `<mod>/history/provinces/` at the matching relative path, dropping the final `.bak` suffix.

## Known differences

The main table and map show undated province values. The save checker applies province history through the date of the save. A game in progress may have a different state. Check the game version, mod, date and hour before changing a history file to match a save.

- **Military control.** Across eight TFH saves, 162 province IDs account for 294 differences in `controller`. Of these observations, 274 came from the September 1939 and May 1940 starts. The files assign control to JAP and the saves show CHI. Ownership matched in all ten tested saves.
- **Land forts.** In the `modernisierung` save for 22 June 1941 at 23:00, nine provinces had one more level of `land_fort` than the files specified. The 1936 save for the same mod matched across all checked fields. The cause of both groups of differences remains unresolved.
- **Legacy maps.** The Götterdämmerung bitmap has no area for IDs 14151–14154. Those rows remain in the table. Both tested Dies Irae mods contain province files at paths that differ from the base files for the same IDs. The editor locks those conflicts. Use **ID conflicts** and **Issues** to inspect the competing paths.

See the [comparison by date and province](GESAMTPRUEFUNG.md#abgleich-mit-dem-spiel) and [map checks](PRUEFSTAND_AP7.md) for the scope of the tests. The editor does not adjust values to match these observations.

## Verification

Run the first command without a game installation. For the other checks, enter the path to your HOI3 folder when prompted.

```powershell
python -m unittest discover -v
$game = Read-Host "HOI3 installation folder"
python tools/check_reference.py "$game" --all-mods --map
python tools/check_map_writes.py "$game"
```

The unit and Qt tests use temporary fixtures. The reference checker verifies that each unedited active file can be written back byte for byte in memory. It scans descriptors in both `tfh/mod` and `mod`. The `--map` flag verifies map targets and lists active IDs without selectable areas. The map write test uses the local TFH fixture and a temporary external mod to check map selection, rejected and accepted previews, saving, reloading, backups and byte-exact restoration of Berlin and Königsberg.

For `check_reference.py`, add `--save PATH` once per uncompressed start save. The checker applies province history through the save date and compares 20 fields, including country tags, cores, building levels and maximum resource production. Use `--mod PATH` to select a mod definition, `--details` for conflicting paths and field differences, and `--strict` to fail on missing or differing active save records or unselectable active IDs in a map check. Diplomacy, events and unit movement are outside the file comparison.

For the local TFH fixture, `python tools/check_scenario_writes.py GAME SAVE [SAVE ...]` tests edits to Berlin, Antwerpen and Bata in a temporary external mod, restores their original content through the editor, and compares the reloaded files with existing scenario start saves.

## Build for Windows

Use a clean x64 Python 3.14 environment. The Windows build uses PySide6 Essentials. The source installation above uses PyQt6. Keep these environments separate.

~~~powershell
python -m venv build\win-env
$python = ".\build\win-env\Scripts\python.exe"
& $python -m pip install --only-binary=:all: -r tools\requirements-windows.txt
& $python -m unittest discover
& $python tools\build_windows.py
~~~

The build script verifies the Qt source downloads against pinned SHA-256 digests and caches them under `build`. It writes the application ZIP, matching Qt sources and checksums to `dist`. Distribute all three files together. The Qt libraries can be replaced individually. See `licenses/Third-Party.txt` inside the application ZIP for notices.

## Project documentation

The [project plan](PROJEKTPLAN.md) and [full verification report](GESAMTPRUEFUNG.md) are in German. The individual reports cover [file handling and history](PRUEFSTAND_AP1_AP2.md), [performance](PRUEFSTAND_AP3.md), [interface and localisation](PRUEFSTAND_AP4.md), [bulk editing](PRUEFSTAND_AP5.md), [comparison and export](PRUEFSTAND_AP6.md) and the [province map](PRUEFSTAND_AP7.md).
