from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtGui import QAction, QColor
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QDialog, QTextEdit, QInputDialog
)

from .dialogs import KeyValueDialog, ScenarioDialog
from .project import Hoi3Project
from .validators import coerce_display_value, numeric_summary, validate_field


DIRTY_BG = QColor(92, 74, 24)
INVALID_BG = QColor(110, 45, 45)
DEFAULT_BG = QColor(36, 36, 36)
NONEDITABLE_BG = QColor(44, 44, 44)
MOD_OVERRIDE_BG = QColor(28, 52, 78)
MOD_OVERRIDE_NONEDIT_BG = QColor(33, 56, 84)
DIFF_TFH_BG = QColor(42, 64, 52)
DIFF_MOD_BG = QColor(48, 60, 92)
CELL_FG = QColor(235, 235, 235)
CELL_FG_MUTED = QColor(170, 170, 170)


class ProvinceEditorMainWindow(QMainWindow):
    COLUMN_DEFS = [
        ("ID", "province_id", "Province-ID / Dateiname ohne .txt"),
        ("Own", "owner", "owner = Eigentümer-Tag"),
        ("Ctrl", "controller", "controller = kontrollierender Tag"),
        ("Core", "add_core", "add_core = Kern-Tag(s), kommasepariert"),
        ("VP", "points", "points = Victory Points"),
        ("IC", "industry", "industry = Industrie"),
        ("MP", "manpower", "manpower = Manpower"),
        ("Ldr", "leadership", "leadership = Forschung/Führung"),
        ("Eng", "energy", "energy = Energie"),
        ("Met", "metal", "metal = Metall"),
        ("Rare", "rare_materials", "rare_materials = Seltene Rohstoffe"),
        ("Oil", "crude_oil", "crude_oil = Rohöl"),
        ("Inf", "infra", "infra = Infrastruktur"),
        ("AA", "anti_air", "anti_air = Flak"),
        ("AB", "air_base", "air_base = Luftwaffenbasis"),
        ("NB", "naval_base", "naval_base = Marinestützpunkt"),
        ("LF", "land_fort", "land_fort = Landfestung"),
        ("CF", "coastal_fort", "coastal_fort = Küstenfestung"),
        ("Scn", "__scenario__", "Zusammenfassung der Scenario-Blöcke"),
        ("X", "__extras__", "Anzahl zusätzlicher unbekannter Felder"),
        ("Diff", "__diff__", "Layer-Diff zwischen Vanilla, TFH und Mod"),
        ("Src", "__source__", "Geladene Layer: base → tfh → mod"),
    ]

    EDITABLE_KEYS = {
        "owner", "controller", "add_core", "points", "industry", "manpower",
        "leadership", "energy", "metal", "rare_materials", "crude_oil",
        "infra", "anti_air", "air_base", "naval_base", "land_fort", "coastal_fort",
    }

    NARROW_KEYS = {"owner", "controller", "points", "industry", "infra", "anti_air", "air_base", "naval_base", "land_fort", "coastal_fort"}
    MEDIUM_KEYS = {"manpower", "leadership", "energy", "metal", "crude_oil"}

    def __init__(self):
        super().__init__()
        self.settings = QSettings("HOI3 Province Editor", "HOI3 Province Overlay Editor")
        self.project = Hoi3Project()
        self._loading_table = False
        self._restoring_settings = False
        self._row_lookup: dict[int, object] = {}
        self.setWindowTitle("HOI3 Province Overlay Editor")
        self.resize(1680, 860)
        self._build_ui()
        self._apply_dark_table_style()
        self._build_menu()
        self._restore_settings()
        self._update_title()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        self.lbl_project = QLabel("Kein Spielordner geladen")
        self.lbl_summary = QLabel("Σ: -")

        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Textfilter: ID / Pfad / Owner / Controller / Core ...")
        self.txt_filter.textChanged.connect(self.apply_filter)
        self.txt_filter_owner = QLineEdit()
        self.txt_filter_owner.setPlaceholderText("Own filter, z. B. GER")
        self.txt_filter_owner.textChanged.connect(self.apply_filter)
        self.txt_filter_core = QLineEdit()
        self.txt_filter_core.setPlaceholderText("Core filter, z. B. GER")
        self.txt_filter_core.textChanged.connect(self.apply_filter)

        btn_game = QPushButton("Load HOI3 Game Folder")
        btn_mod = QPushButton("Load Mod")
        btn_new_mod = QPushButton("New Mod")
        btn_reload = QPushButton("Reload")
        btn_save = QPushButton("Save Selected")
        btn_save_all = QPushButton("Save All")
        btn_scn = QPushButton("Edit Scenario...")
        btn_extras = QPushButton("Edit Extras...")
        btn_summary = QPushButton("Summary Popup")

        btn_game.clicked.connect(self.load_game_folder)
        btn_mod.clicked.connect(self.load_mod)
        btn_new_mod.clicked.connect(self.create_mod)
        btn_reload.clicked.connect(self.reload_project)
        btn_save.clicked.connect(self.save_selected)
        btn_save_all.clicked.connect(self.save_all)
        btn_scn.clicked.connect(self.edit_selected_scenario)
        btn_extras.clicked.connect(self.edit_selected_extras)
        btn_summary.clicked.connect(self.show_summary_popup)

        self.btn_mod = btn_mod
        self.btn_new_mod = btn_new_mod
        self.btn_save = btn_save
        self.btn_save_all = btn_save_all
        self.btn_scn = btn_scn
        self.btn_extras = btn_extras

        self.table = QTableWidget(0, len(self.COLUMN_DEFS))
        self.table.setHorizontalHeaderLabels([col[0] for col in self.COLUMN_DEFS])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.itemSelectionChanged.connect(self._update_button_states)
        self.table.cellChanged.connect(self.on_cell_changed)
        self.table.setSortingEnabled(False)
        self.table.verticalHeader().setDefaultSectionSize(24)
        header = self.table.horizontalHeader()
        for idx, (_label, key, tooltip) in enumerate(self.COLUMN_DEFS):
            item = self.table.horizontalHeaderItem(idx)
            if item is not None:
                item.setToolTip(tooltip)
            if key in {"province_id", "__scenario__", "__diff__", "__source__"}:
                header.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)
            elif key == "__extras__":
                header.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)
            else:
                header.setSectionResizeMode(idx, QHeaderView.ResizeMode.Interactive)

        top = QHBoxLayout()
        top.addWidget(btn_game)
        top.addWidget(btn_mod)
        top.addWidget(btn_new_mod)
        top.addWidget(btn_reload)
        top.addSpacing(20)
        top.addWidget(btn_save)
        top.addWidget(btn_save_all)
        top.addSpacing(20)
        top.addWidget(btn_scn)
        top.addWidget(btn_extras)
        top.addWidget(btn_summary)
        top.addStretch()

        info = QHBoxLayout()
        info.addWidget(self.lbl_project)
        info.addStretch()

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Text:"))
        filters.addWidget(self.txt_filter, 2)
        filters.addWidget(QLabel("Own:"))
        filters.addWidget(self.txt_filter_owner, 1)
        filters.addWidget(QLabel("Core:"))
        filters.addWidget(self.txt_filter_core, 1)

        status = QHBoxLayout()
        status.addWidget(self.lbl_summary)
        status.addStretch()

        layout = QVBoxLayout(central)
        layout.addLayout(top)
        layout.addLayout(info)
        layout.addLayout(filters)
        layout.addLayout(status)
        layout.addWidget(self.table)
        self._update_button_states()

    def _apply_dark_table_style(self):
        self.table.setStyleSheet(
            "QTableWidget { background: #202020; gridline-color: #505050; color: #ebebeb; }"
            "QHeaderView::section { background: #303030; color: #f0f0f0; padding: 4px; border: 1px solid #4d4d4d; }"
            "QTableWidget::item:selected { background: #5a4b85; color: #ffffff; }"
        )

    def _build_menu(self):
        action_game = QAction("Load Game Folder", self)
        action_game.triggered.connect(self.load_game_folder)
        action_mod = QAction("Load Mod", self)
        action_mod.triggered.connect(self.load_mod)
        action_new_mod = QAction("New Mod", self)
        action_new_mod.triggered.connect(self.create_mod)
        action_reload = QAction("Reload", self)
        action_reload.triggered.connect(self.reload_project)
        action_save_all = QAction("Save All", self)
        action_save_all.triggered.connect(self.save_all)

        menu = self.menuBar().addMenu("File")
        menu.addAction(action_game)
        menu.addAction(action_mod)
        menu.addAction(action_new_mod)
        menu.addAction(action_reload)
        menu.addSeparator()
        menu.addAction(action_save_all)

    def load_game_folder(self, folder: str | Path | None = None):
        if isinstance(folder, bool):
            folder = None
        if folder is None:
            start_dir = self.settings.value("paths/game_root", "", str) or ""
            folder = QFileDialog.getExistingDirectory(self, "Select HOI3 Game Folder", start_dir)
        if not folder:
            return
        try:
            game_root = Path(folder)
            self.project.load_game_root(game_root)
            self.populate_table()
            self._refresh_project_label()
            self.settings.setValue("paths/game_root", str(game_root))
            self.settings.remove("paths/mod_def")
        except Exception as exc:
            QMessageBox.critical(self, "Load failed", str(exc))

    def load_mod(self, mod_file: str | Path | None = None):
        if self.project.game_root is None:
            QMessageBox.information(self, "Load game first", "Bitte zuerst den HOI3-Spielordner laden.")
            return
        if isinstance(mod_file, bool):
            mod_file = None
        if mod_file is None:
            last_mod = self.settings.value("paths/mod_def", "", str) or ""
            mod_start = last_mod or str((self.project.tfh_root or self.project.game_root) / "mod")
            mod_file, _ = QFileDialog.getOpenFileName(
                self,
                "Select Mod Definition",
                mod_start,
                "HOI3 Mod Definition (*.mod)"
            )
        if not mod_file:
            return
        try:
            mod_path = Path(mod_file)
            self.project.load_mod(mod_path)
            self.populate_table()
            self._refresh_project_label()
            self.settings.setValue("paths/mod_def", str(mod_path))
        except Exception as exc:
            QMessageBox.critical(self, "Mod load failed", str(exc))

    def create_mod(self):
        if self.project.game_root is None:
            QMessageBox.information(self, "Load game first", "Bitte zuerst den HOI3-Spielordner laden.")
            return
        name, ok = QInputDialog.getText(self, "New Mod", "Name des neuen Mods:")
        if not ok:
            return
        try:
            mod_def = self.project.create_mod(name)
            self.settings.setValue("paths/mod_def", str(mod_def))
            QMessageBox.information(self, "Mod created", f"Angelegt:\n{mod_def}")
        except Exception as exc:
            QMessageBox.critical(self, "Create mod failed", str(exc))

    def reload_project(self):
        if self.project.game_root is None:
            return
        try:
            game_root = self.project.game_root
            mod_def = self.project.mod_def_path
            self.project.load_game_root(game_root)
            if mod_def is not None:
                self.project.load_mod(mod_def)
            self.populate_table()
            self._refresh_project_label()
        except Exception as exc:
            QMessageBox.critical(self, "Reload failed", str(exc))

    def populate_table(self):
        self._loading_table = True
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self._row_lookup.clear()

        for row, record in enumerate(self.project.provinces):
            self.table.insertRow(row)
            self._row_lookup[row] = record
            for col, (_label, key, tooltip) in enumerate(self.COLUMN_DEFS):
                text = self._display_text(record, key)
                item = QTableWidgetItem(text)
                item.setToolTip(tooltip)
                item.setForeground(CELL_FG)
                if key not in self.EDITABLE_KEYS:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, col, item)
                self._apply_cell_style(row, col)

        self._set_column_widths()
        self._restore_column_widths()
        self.table.blockSignals(False)
        self._loading_table = False
        self.apply_filter()
        if not self._restoring_settings:
            self.settings.setValue("filters/text", self.txt_filter.text())
            self.settings.setValue("filters/owner", self.txt_filter_owner.text())
            self.settings.setValue("filters/core", self.txt_filter_core.text())
        self._update_summary()
        self._update_button_states()
        self._update_title()

    def _set_column_widths(self):
        for idx, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            if key in self.NARROW_KEYS:
                self.table.setColumnWidth(idx, 64)
            elif key in self.MEDIUM_KEYS:
                self.table.setColumnWidth(idx, 76)
            elif key == "add_core":
                self.table.setColumnWidth(idx, 110)
            elif key == "province_id":
                self.table.setColumnWidth(idx, 220)
            elif key == "__diff__":
                self.table.setColumnWidth(idx, 180)
            elif key == "__source__":
                self.table.setColumnWidth(idx, 110)

    def _display_text(self, record, key: str) -> str:
        if key == "province_id":
            return record.province_id
        if key == "__scenario__":
            return record.scenario_summary()
        if key == "__extras__":
            return str(len(record.extra_fields)) if record.extra_fields else "-"
        if key == "__diff__":
            return self._diff_summary(record)
        if key == "__source__":
            return record.source_summary()
        value = record.base_fields.get(key, "")
        if isinstance(value, list):
            return ", ".join(str(v) for v in value)
        return str(value)

    def _format_layer_value(self, value: object) -> str:
        if isinstance(value, list):
            return ", ".join(str(v) for v in value) if value else "<none>"
        if value in (None, ""):
            return "<none>"
        return str(value)

    def _layer_base_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.base_fields
        return record.layer_base_fields.get(layer_name, {})

    def _layer_extra_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.extra_fields
        return record.layer_extra_fields.get(layer_name, {})

    def _layer_scenario_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.scenario_blocks
        return record.layer_scenario_blocks.get(layer_name, {})

    def _transition_changed_keys(self, record, from_layer: str, to_layer: str) -> list[str]:
        source = self._layer_base_snapshot(record, from_layer)
        target = self._layer_base_snapshot(record, to_layer)
        keys = {key for key in source.keys()} | {key for key in target.keys()}
        return [key for key in sorted(keys) if source.get(key) != target.get(key)]

    def _mapping_changed(self, left, right) -> bool:
        return left != right

    def _diff_summary(self, record) -> str:
        parts: list[str] = []
        if record.layer_base_fields.get("tfh"):
            tfh_keys = self._transition_changed_keys(record, "base", "tfh")
            tfh_flags = []
            if tfh_keys:
                tfh_flags.append(str(len(tfh_keys)))
            if self._mapping_changed(self._layer_extra_snapshot(record, "base"), self._layer_extra_snapshot(record, "tfh")):
                tfh_flags.append("X")
            if self._mapping_changed(self._layer_scenario_snapshot(record, "base"), self._layer_scenario_snapshot(record, "tfh")):
                tfh_flags.append("Scn")
            if tfh_flags:
                parts.append("TFH: " + ", ".join(tfh_flags))
        mod_present = record.has_mod_override or record.is_dirty
        if mod_present:
            parent_layer = "tfh" if record.layer_base_fields.get("tfh") else "base"
            mod_keys = self._transition_changed_keys(record, parent_layer, "mod")
            mod_flags = []
            if mod_keys:
                mod_flags.append(str(len(mod_keys)))
            if self._mapping_changed(self._layer_extra_snapshot(record, parent_layer), self._layer_extra_snapshot(record, "mod")):
                mod_flags.append("X")
            if self._mapping_changed(self._layer_scenario_snapshot(record, parent_layer), self._layer_scenario_snapshot(record, "mod")):
                mod_flags.append("Scn")
            if mod_flags:
                parts.append("Mod: " + ", ".join(mod_flags))
        return " | ".join(parts) if parts else "-"

    def _diff_tooltip(self, record) -> str:
        lines = ["Layer diff (base -> tfh -> mod)"]
        for _label, key, tooltip in self.COLUMN_DEFS:
            if key not in self.EDITABLE_KEYS:
                continue
            values = {
                "base": self._layer_base_snapshot(record, "base").get(key),
                "tfh": self._layer_base_snapshot(record, "tfh").get(key),
                "mod": self._layer_base_snapshot(record, "mod").get(key),
            }
            distinct = []
            for layer_name in ("base", "tfh", "mod"):
                value = values[layer_name]
                if value not in distinct:
                    distinct.append(value)
            if len(distinct) > 1:
                lines.append(
                    f"{key}: base={self._format_layer_value(values['base'])} | tfh={self._format_layer_value(values['tfh'])} | mod={self._format_layer_value(values['mod'])}"
                )
        if self._mapping_changed(self._layer_extra_snapshot(record, "base"), self._layer_extra_snapshot(record, "tfh")):
            lines.append("extras: base != tfh")
        if self._mapping_changed(self._layer_extra_snapshot(record, "tfh"), self._layer_extra_snapshot(record, "mod")) and (record.has_mod_override or record.is_dirty):
            lines.append("extras: tfh != mod")
        if self._mapping_changed(self._layer_scenario_snapshot(record, "base"), self._layer_scenario_snapshot(record, "tfh")):
            lines.append("scenario: base != tfh")
        if self._mapping_changed(self._layer_scenario_snapshot(record, "tfh"), self._layer_scenario_snapshot(record, "mod")) and (record.has_mod_override or record.is_dirty):
            lines.append("scenario: tfh != mod")
        return "\n".join(lines) if len(lines) > 1 else "Keine Layer-Unterschiede."

    def _field_diff_tooltip(self, record, key: str, base_tooltip: str) -> str:
        values = {
            "base": self._layer_base_snapshot(record, "base").get(key),
            "tfh": self._layer_base_snapshot(record, "tfh").get(key),
            "mod": self._layer_base_snapshot(record, "mod").get(key),
        }
        distinct = []
        for layer_name in ("base", "tfh", "mod"):
            value = values[layer_name]
            if value not in distinct:
                distinct.append(value)
        if len(distinct) <= 1:
            return base_tooltip
        return (
            f"{base_tooltip}\n"
            f"base = {self._format_layer_value(values['base'])}\n"
            f"tfh = {self._format_layer_value(values['tfh'])}\n"
            f"mod = {self._format_layer_value(values['mod'])}"
        )

    def _update_row_metadata(self, row: int):
        record = self._row_lookup.get(row)
        if record is None:
            return
        for key in ("__scenario__", "__extras__", "__diff__", "__source__"):
            item = self.table.item(row, self._col_index(key))
            if item is not None:
                item.setText(self._display_text(record, key))
                self._apply_cell_style(row, self._col_index(key))

    def _restore_column_widths(self):
        for idx, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            width = self.settings.value(f"columns/{key}", 0, int)
            if width:
                self.table.setColumnWidth(idx, width)

    def _save_settings(self):
        self.settings.setValue("window/geometry", self.saveGeometry())
        for idx, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            self.settings.setValue(f"columns/{key}", self.table.columnWidth(idx))
        self.settings.setValue("filters/text", self.txt_filter.text())
        self.settings.setValue("filters/owner", self.txt_filter_owner.text())
        self.settings.setValue("filters/core", self.txt_filter_core.text())

    def _restore_settings(self):
        self._restoring_settings = True
        try:
            geometry = self.settings.value("window/geometry")
            if geometry is not None:
                self.restoreGeometry(geometry)
            self.txt_filter.setText(self.settings.value("filters/text", "", str) or "")
            self.txt_filter_owner.setText(self.settings.value("filters/owner", "", str) or "")
            self.txt_filter_core.setText(self.settings.value("filters/core", "", str) or "")
            game_root = self.settings.value("paths/game_root", "", str) or ""
            mod_def = self.settings.value("paths/mod_def", "", str) or ""
            if game_root and Path(game_root).exists():
                self.load_game_folder(game_root)
                if mod_def and Path(mod_def).exists():
                    self.load_mod(mod_def)
        finally:
            self._restoring_settings = False

    def selected_record(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self._row_lookup.get(rows[0].row())

    def on_cell_changed(self, row: int, col: int):
        if self._loading_table:
            return
        record = self._row_lookup.get(row)
        if record is None:
            return
        _label, key, _tooltip = self.COLUMN_DEFS[col]
        if key not in self.EDITABLE_KEYS:
            return
        item = self.table.item(row, col)
        text = item.text().strip() if item else ""
        coerced = coerce_display_value(key, text)
        if text:
            record.base_fields[key] = coerced
        else:
            record.base_fields.pop(key, None)
        record.refresh_base_dirty_key(key)
        self._apply_cell_style(row, col)
        self._update_summary()
        self._update_title()

    def _base_bg_for(self, record, editable: bool) -> QColor:
        if record.has_mod_override:
            return MOD_OVERRIDE_BG if editable else MOD_OVERRIDE_NONEDIT_BG
        return DEFAULT_BG if editable else NONEDITABLE_BG

    def _apply_cell_style(self, row: int, col: int):
        record = self._row_lookup.get(row)
        if record is None:
            return
        _label, key, _tooltip = self.COLUMN_DEFS[col]
        item = self.table.item(row, col)
        if item is None:
            return
        if key == "__diff__":
            summary = self._diff_summary(record)
            if summary.startswith("Mod:") or "| Mod:" in summary:
                item.setBackground(DIFF_MOD_BG)
            elif summary.startswith("TFH:"):
                item.setBackground(DIFF_TFH_BG)
            else:
                item.setBackground(self._base_bg_for(record, editable=False))
            item.setForeground(CELL_FG_MUTED)
            item.setToolTip(self._diff_tooltip(record))
            return
        if key not in self.EDITABLE_KEYS:
            item.setBackground(self._base_bg_for(record, editable=False))
            item.setForeground(CELL_FG_MUTED)
            if key == "__source__":
                item.setToolTip(self._diff_tooltip(record))
            return
        value = record.base_fields.get(key, "")
        valid, msg = validate_field(key, value, self.project.country_registry)
        if not valid:
            item.setBackground(INVALID_BG)
            item.setForeground(CELL_FG)
            item.setToolTip(msg)
            return
        if key in record.dirty_keys:
            item.setBackground(DIRTY_BG)
        else:
            item.setBackground(self._base_bg_for(record, editable=True))
        item.setForeground(CELL_FG)
        item.setToolTip(self._field_diff_tooltip(record, key, self.COLUMN_DEFS[col][2]))

    def apply_filter(self):
        needle = self.txt_filter.text().strip().lower()
        own_filter = self.txt_filter_owner.text().strip().upper()
        core_filter = self.txt_filter_core.text().strip().upper()
        for row, record in self._row_lookup.items():
            owner = str(record.base_fields.get("owner", "")).upper()
            controller = str(record.base_fields.get("controller", "")).upper()
            core_value = record.base_fields.get("add_core", [])
            cores = core_value if isinstance(core_value, list) else [str(core_value)] if core_value else []
            text_haystack = " | ".join([
                record.province_id,
                str(record.relative_path),
                owner,
                controller,
                ", ".join(cores),
            ]).lower()

            visible = True
            if needle and needle not in text_haystack:
                visible = False
            if own_filter and own_filter not in owner:
                visible = False
            if core_filter and not any(core_filter in c.upper() for c in cores):
                visible = False
            self.table.setRowHidden(row, not visible)
        self._update_summary()

    def edit_selected_extras(self):
        record = self.selected_record()
        if record is None:
            QMessageBox.information(self, "No selection", "Bitte zuerst eine Provinz auswählen.")
            return
        dlg = KeyValueDialog(f"Extra Fields - {record.province_id}", record.extra_fields, self)
        if dlg.exec():
            record.extra_fields = dlg.get_data()
            record.refresh_extras_dirty()
            row = self.table.currentRow()
            self._update_row_metadata(row)
            self._update_title()

    def edit_selected_scenario(self):
        record = self.selected_record()
        if record is None:
            QMessageBox.information(self, "No selection", "Bitte zuerst eine Provinz auswählen.")
            return
        dlg = ScenarioDialog(record.scenario_blocks, self)
        if dlg.exec():
            record.scenario_blocks = dlg.get_data()
            record.refresh_scenario_dirty()
            row = self.table.currentRow()
            self._update_row_metadata(row)
            self._update_title()

    def save_selected(self):
        record = self.selected_record()
        if record is None:
            QMessageBox.information(self, "No selection", "Bitte zuerst eine Provinz auswählen.")
            return
        try:
            self.project.save_province(record)
            row = self.table.currentRow()
            self._update_row_metadata(row)
            for col, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
                if key in self.EDITABLE_KEYS:
                    self._apply_cell_style(row, col)
            self._update_title()
            QMessageBox.information(self, "Saved", f"Gespeichert: {record.effective_write_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))

    def save_all(self):
        try:
            self.project.save_all()
            for row in range(self.table.rowCount()):
                self._update_row_metadata(row)
                for col, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
                    self._apply_cell_style(row, col)
            self._update_title()
            QMessageBox.information(self, "Saved", "Alle geänderten Provinzen wurden gespeichert.")
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))

    def _apply_noneditable_cells(self, row: int):
        for col, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            if key not in self.EDITABLE_KEYS:
                self._apply_cell_style(row, col)

    def _visible_records(self):
        for row, record in self._row_lookup.items():
            if not self.table.isRowHidden(row):
                yield record

    def _update_summary(self):
        summary = numeric_summary(self._visible_records())
        text = " | ".join([
            f"VP={summary['points']:.2f}",
            f"IC={summary['industry']:.2f}",
            f"MP={summary['manpower']:.2f}",
            f"Ldr={summary['leadership']:.2f}",
            f"Eng={summary['energy']:.2f}",
            f"Met={summary['metal']:.2f}",
            f"Rare={summary['rare_materials']:.2f}",
            f"Oil={summary['crude_oil']:.2f}",
        ])
        self.lbl_summary.setText(f"Σ visible: {text}")

    def show_summary_popup(self):
        summary = numeric_summary(self._visible_records())
        lines = [f"{key}: {value:.2f}" for key, value in summary.items()]
        dlg = QDialog(self)
        dlg.setWindowTitle("Summary")
        dlg.resize(420, 380)
        layout = QVBoxLayout(dlg)
        box = QTextEdit()
        box.setReadOnly(True)
        box.setPlainText("\n".join(lines))
        layout.addWidget(box)
        dlg.exec()

    def _col_index(self, key: str) -> int:
        for idx, (_label, col_key, _tooltip) in enumerate(self.COLUMN_DEFS):
            if col_key == key:
                return idx
        raise KeyError(key)

    def _refresh_project_label(self):
        parts = []
        if self.project.game_root:
            parts.append(f"Game: {self.project.game_root}")
        if self.project.mod_root:
            parts.append(f"Mod: {self.project.mod_root}")
        parts.append(f"Provinces: {len(self.project.provinces)}")
        if self.project.country_registry.source_chain:
            parts.append(f"Tags: {len(self.project.country_registry.tags)}")
        self.lbl_project.setText(" | ".join(parts))
        self._update_title()

    def _update_button_states(self):
        has_project = self.project.game_root is not None
        has_selection = self.selected_record() is not None
        self.btn_mod.setEnabled(has_project)
        self.btn_new_mod.setEnabled(has_project)
        self.btn_save.setEnabled(has_selection)
        self.btn_save_all.setEnabled(has_project)
        self.btn_scn.setEnabled(has_selection)
        self.btn_extras.setEnabled(has_selection)

    def _dirty_count(self) -> int:
        return sum(1 for p in self.project.provinces if p.is_dirty)

    def _update_title(self):
        dirty = self._dirty_count()
        suffix = f" | Unsaved: {dirty}" if dirty else ""
        self.setWindowTitle(f"HOI3 Province Overlay Editor{suffix}")

    def closeEvent(self, event):
        dirty = self._dirty_count()
        if dirty == 0:
            self._save_settings()
            event.accept()
            return
        if QMessageBox.question(self, "Unsaved changes", f"{dirty} Provinz(en) ungespeichert. Trotzdem schließen?") == QMessageBox.StandardButton.Yes:
            self._save_settings()
            event.accept()
        else:
            event.ignore()
