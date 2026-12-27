from __future__ import annotations

from pathlib import Path

from .qt import (
    QAbstractItemView, QAction, QActionGroup, QApplication, QComboBox, QDialog, QFileDialog,
    QHBoxLayout, QInputDialog, QItemSelectionModel, QLabel, QLibraryInfo, QLineEdit, QMainWindow,
    QMessageBox, QProgressDialog, QSettings, QSplitter, QTextEdit, QToolBar, QToolButton,
    QTranslator, QVBoxLayout, QWidget, Qt,
)

from .bulk_dialog import BulkDialog
from .comparison_dialog import ComparisonDialog
from .dialogs import KeyValueDialog, ScenarioDialog, fit_dialog
from .details import ElidedLabel, ProvinceDetails
from .province_view import ProvinceView
from .i18n import UiText
from .project import Hoi3Project
from .localisation import DEFAULT_LANGUAGE, LANGUAGES
from .validators import numeric_summary
from .style import EDITOR_STYLE
from .table_model import ProvinceTableModel, ProvinceProxyModel


class LoadCancelled(Exception):
    pass


class ProvinceEditorMainWindow(QMainWindow):
    COLUMN_DEFS = ProvinceTableModel.COLUMN_DEFS
    PROFILES = {
        "economy": {"owner", "points", "industry", "manpower", "leadership",
                    "energy", "metal", "rare_materials", "crude_oil"},
        "infrastructure": {"owner", "industry", "infra", "anti_air", "air_base", "naval_base"},
        "military": {"controller", "points", "infra", "anti_air", "air_base", "naval_base",
                     "land_fort", "coastal_fort"},
        "politics": {"owner", "controller", "add_core", "points", "__scenario__", "__source__"},
        "all": None,
    }
    NARROW_KEYS = {"owner", "controller", "points", "industry", "infra", "anti_air", "air_base", "naval_base", "land_fort", "coastal_fort"}
    MEDIUM_KEYS = {"manpower", "leadership", "energy", "metal", "crude_oil"}

    def __init__(self, settings: QSettings | None = None):
        super().__init__()
        if settings is None:
            settings = QSettings("HOI3 Province Editor", "HOI3 Province Overlay Editor")
        self.settings = settings
        self.ui = UiText()
        self._qt_translation = QTranslator(self)
        self._text_bindings = []
        self.project = Hoi3Project()
        self.map_dialog = None
        self._loading_project = False
        self.setWindowTitle("HOI3 Province Overlay Editor")
        self.resize(1680, 860)
        self._build_ui()
        self._apply_style()
        self._build_menu()
        self.set_ui_language(self.settings.value("ui/language", DEFAULT_LANGUAGE, str))
        self._restore_settings()
        self._update_title()

    def _bind(self, setter, source):
        self._text_bindings.append((setter, source))
        setter(self.ui(source))

    def _add_choice(self, combo, source, code):
        index = combo.count()
        combo.addItem("", code)
        self._bind(lambda text: combo.setItemText(index, text), source)

    def _tool(self, source, callback):
        action = self.toolbar.addAction(source, callback)
        self._bind(action.setText, source)
        return action

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        self.lbl_project = ElidedLabel()
        self.lbl_summary = ElidedLabel("Σ: -")
        self.lbl_summary.setObjectName("totals")
        self.lbl_project.setObjectName("project")

        self.txt_filter = QLineEdit()
        self._bind(self.txt_filter.setPlaceholderText, "ID, name, path or country tag")
        self.txt_filter.textChanged.connect(self.apply_filter)
        self.txt_filter_owner = QLineEdit()
        self._bind(self.txt_filter_owner.setPlaceholderText, "Owner")
        self.txt_filter_owner.textChanged.connect(self.apply_filter)
        self.txt_filter_core = QLineEdit()
        self._bind(self.txt_filter_core.setPlaceholderText, "Core")
        self.txt_filter_core.textChanged.connect(self.apply_filter)

        self.language = QComboBox()
        for code in LANGUAGES:
            self._add_choice(self.language, code.capitalize(), code)
        saved = self.settings.value("names/language", DEFAULT_LANGUAGE, str)
        self.language.setCurrentIndex(max(0, self.language.findData(saved)))
        self.language.currentIndexChanged.connect(self._change_language)
        self.scope = QComboBox()
        self._add_choice(self.scope, "Active provinces", "active")
        self._add_choice(self.scope, "All source paths", "all")
        self._add_choice(self.scope, "ID conflicts", "conflicts")
        self._add_choice(self.scope, "Excluded files", "excluded")
        self._add_choice(self.scope, "Unsaved changes", "changed")
        self._add_choice(self.scope, "Invalid entries", "invalid")
        self.scope.currentIndexChanged.connect(self.apply_filter)

        self.toolbar = QToolBar(self)
        self._bind(self.toolbar.setWindowTitle, "Project")
        self.toolbar.setMovable(False)
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.btn_game = self._tool("Load Game", self.load_game_folder)
        self.btn_mod = self._tool("Load Mod", self.load_mod)
        self.btn_new_mod = self._tool("New Mod", self.create_mod)
        self.btn_reload = self._tool("Reload", self.reload_project)
        self.toolbar.addSeparator()
        self.btn_save = self._tool("Save Selected", self.save_selected)
        self.btn_save_all = self._tool("Save All", self.save_all)
        self.toolbar.addSeparator()
        self.btn_scn = self._tool("Edit Scenario…", self.edit_selected_scenario)
        self.btn_extras = self._tool("Edit Extras…", self.edit_selected_extras)
        self._tool("Summary", self.show_summary_popup)
        self.toolbar.addSeparator()
        self.btn_bulk = self._tool("Bulk edit…", self.edit_selection)
        self.btn_report = self._tool("Compare / CSV…", self.show_comparison)
        self.btn_map = self._tool("Map…", self.show_map)

        self.model = ProvinceTableModel(self.project, self)
        self.model.set_language(self.language.currentData())
        self.proxy = ProvinceProxyModel(self.model, self)
        self.table = ProvinceView(self.proxy)
        self.table.setObjectName("provinces")
        self._set_column_widths()
        self._restore_column_widths()
        self._widths = {i: self.table.columnWidth(i) for i in range(len(self.COLUMN_DEFS))}
        self.table.horizontalHeader().sectionResized.connect(self._remember_width)
        self.profile = QComboBox()
        for code, label in (("economy", "Economy"), ("infrastructure", "Infrastructure"),
                            ("military", "Military"), ("politics", "Politics"),
                            ("all", "All columns")):
            self._add_choice(self.profile, label, code)
        saved = self.settings.value("view/profile", "economy", str)
        self.profile.setCurrentIndex(max(0, self.profile.findData(saved)))
        for combo in (self.profile, self.scope, self.language):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.profile.setMinimumWidth(100)
        self.scope.setMinimumWidth(120)
        self.profile.currentIndexChanged.connect(self._change_profile)
        self._change_profile()

        self.details = ProvinceDetails(self.ui, self.btn_bulk)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.table)
        self.splitter.addWidget(self.details)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([1200, 400])
        self.action_details = QAction(self)
        self._bind(self.action_details.setText, "Details")
        self.action_details.setCheckable(True)
        self.action_details.setShortcut("F6")
        self.action_details.toggled.connect(self._toggle_details)
        self.action_details.setChecked(True)
        self._auto_details = True
        btn_details = QToolButton()
        btn_details.setDefaultAction(self.action_details)
        btn_details.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.table.selectionModel().selectionChanged.connect(self._update_button_states)
        self.model.recordsChanged.connect(self._after_edit)
        self.table.itemDelegate().pendingEdit.connect(self._pending_edit)
        self.table.itemDelegate().closeEditor.connect(self._update_button_states)

        tools = QHBoxLayout()
        tools.addWidget(self.toolbar, 1)
        names = QLabel()
        self._bind(names.setText, "Names")
        tools.addWidget(names)
        tools.addWidget(self.language)
        filters = QHBoxLayout()
        filters.setSpacing(6)
        filters.addWidget(self.profile)
        filters.addWidget(self.scope)
        filters.addWidget(self.txt_filter, 3)
        filters.addWidget(self.txt_filter_owner, 1)
        filters.addWidget(self.txt_filter_core, 1)
        filters.addWidget(btn_details)
        for widget, hint in (
            (self.profile, "Column profile"), (self.scope, "Filter by status"),
            (self.language, "Province name language"), (self.txt_filter, "Find (Ctrl+F)"),
            (self.txt_filter_owner, "Owner tag"), (self.txt_filter_core, "Core tag"),
        ):
            self._bind(widget.setToolTip, hint)
            self._bind(widget.setAccessibleName, hint)
        self.txt_filter.setClearButtonEnabled(True)
        self.txt_filter_owner.setClearButtonEnabled(True)
        self.txt_filter_core.setClearButtonEnabled(True)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 4, 10, 6)
        layout.setSpacing(6)
        layout.addLayout(tools)
        layout.addWidget(self.lbl_project)
        layout.addLayout(filters)
        layout.addWidget(self.splitter, 1)
        layout.addWidget(self.lbl_summary)
        self._update_button_states()

    def _apply_style(self):
        self.centralWidget().setObjectName("editor")
        self.toolbar.widgetForAction(self.btn_save).setObjectName("saveButton")
        self.centralWidget().setStyleSheet(EDITOR_STYLE)

    def _build_menu(self):
        menu = self.menuBar().addMenu("")
        self._bind(menu.setTitle, "File")
        menu.addActions([self.btn_game, self.btn_mod, self.btn_new_mod, self.btn_reload])
        menu.addSeparator()
        self.btn_save.setShortcut("Ctrl+S")
        self.btn_save_all.setShortcut("Ctrl+Shift+S")
        menu.addActions([self.btn_save, self.btn_save_all])
        menu.addSeparator()
        self.btn_report.setShortcut("Ctrl+E")
        menu.addAction(self.btn_report)
        edit = self.menuBar().addMenu("")
        self._bind(edit.setTitle, "Edit")
        stack = self.model.undo_stack
        self.undo_action = edit.addAction("Undo", stack.undo)
        self.redo_action = edit.addAction("Redo", stack.redo)
        self._bind(self.undo_action.setText, "Undo")
        self._bind(self.redo_action.setText, "Redo")
        self.undo_action.setShortcut("Ctrl+Z")
        self.redo_action.setShortcuts(["Ctrl+Y", "Ctrl+Shift+Z"])
        self.undo_action.setEnabled(False)
        self.redo_action.setEnabled(False)
        stack.canUndoChanged.connect(self.undo_action.setEnabled)
        stack.canRedoChanged.connect(self.redo_action.setEnabled)
        edit.addSeparator()
        select_all = edit.addAction("Select all visible rows", self.table.selectAll)
        self._bind(select_all.setText, "Select all visible rows")
        self.btn_bulk.setShortcut("Ctrl+B")
        edit.addAction(self.btn_bulk)
        view = self.menuBar().addMenu("")
        self._bind(view.setTitle, "View")
        find = view.addAction("Find province", self._focus_search)
        self._bind(find.setText, "Find province")
        find.setShortcut("Ctrl+F")
        view.addAction(self.action_details)
        self.btn_map.setShortcut("Ctrl+M")
        view.addAction(self.btn_map)
        languages = self.menuBar().addMenu("")
        self._bind(languages.setTitle, "Interface language")
        self.ui_languages = QActionGroup(self)
        for label, code in (("English", "english"), ("Deutsch", "german")):
            action = languages.addAction(label)
            action.setCheckable(True)
            action.setData(code)
            self.ui_languages.addAction(action)
        self.ui_languages.triggered.connect(lambda action: self.set_ui_language(action.data()))

    def set_ui_language(self, code):
        self._commit_editor()
        if code not in LANGUAGES:
            code = DEFAULT_LANGUAGE
        self.ui.language = code
        self.settings.setValue("ui/language", code)
        for action in self.ui_languages.actions():
            action.setChecked(action.data() == code)
        # Standard Save / Discard / Cancel buttons are supplied by Qt.
        app = QApplication.instance()
        app.removeTranslator(self._qt_translation)
        if code == "german":
            folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
            if self._qt_translation.load("qtbase_de", folder):
                app.installTranslator(self._qt_translation)
        for setter, source in self._text_bindings:
            setter(self.ui(source))
        self.model.retranslate()
        self.details.retranslate()
        if self.map_dialog:
            self.map_dialog.retranslate()
        self._refresh_project_label()
        self._update_summary()
        self._update_button_states()
        self.statusBar().clearMessage()
        self.statusBar().setToolTip("")

    def _focus_search(self):
        self.txt_filter.setFocus()
        self.txt_filter.selectAll()

    def _change_profile(self):
        self._commit_editor()
        fields = self.PROFILES[self.profile.currentData()]
        for col, (_, key, _) in enumerate(self.COLUMN_DEFS):
            if col:
                self.table.setColumnHidden(col, fields is not None and key not in fields)
        self.table.horizontalScrollBar().setValue(0)
        header = self.table.horizontalHeader()
        if self.table.isColumnHidden(header.sortIndicatorSection()):
            self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        index = self.table.currentIndex()
        if index.isValid() and self.table.isColumnHidden(index.column()):
            self.table.selectionModel().setCurrentIndex(
                index.siblingAtColumn(0), QItemSelectionModel.SelectionFlag.NoUpdate
            )

    def _toggle_details(self, checked):
        self.details.setVisible(checked)
        if checked:
            self._refresh_details()

    def _refresh_details(self, selected=None):
        if not self.details.isHidden():
            self.details.show_selection(self.selected_records() if selected is None else selected, self.model)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "action_details"):
            wide = event.size().width() >= 1050
            if wide != self._auto_details:
                self._auto_details = wide
                self.action_details.setChecked(wide)

    def _may_leave(self):
        self._commit_editor()
        count = self._dirty_count()
        if not count:
            return True
        buttons = QMessageBox.StandardButton
        reply = QMessageBox.question(
            self, self.ui("Unsaved changes"),
            self.ui("Save changes to {} province(s) in {}?", count, self.project.mod_root),
            buttons.Save | buttons.Discard | buttons.Cancel, buttons.Cancel
        )
        return reply == buttons.Discard or (reply == buttons.Save and self.save_all())

    def _open(self, game_root, mod_file=None):
        if self._loading_project:
            return False
        progress = QProgressDialog(self.ui("Reading province files…"), self.ui("Cancel"), 0, 0, self)
        progress.setWindowTitle(self.ui("Loading project"))
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(350)
        progress.setAutoReset(False)
        progress.setAutoClose(False)

        def advance(done, total):
            if total:
                progress.setMaximum(total)
                progress.setValue(done)
            QApplication.processEvents()
            if progress.wasCanceled():
                raise LoadCancelled()

        self._loading_project = True
        # Progress callbacks process events. Keep the old project immutable until the swap.
        self.centralWidget().setEnabled(False)
        self.menuBar().setEnabled(False)
        if self.map_dialog:
            self.map_dialog.setEnabled(False)
        try:
            candidate = Hoi3Project()
            candidate.load(Path(game_root), Path(mod_file) if mod_file else None, progress=advance)
        except LoadCancelled:
            self.statusBar().showMessage(self.ui("Loading cancelled. Previous project retained."), 8000)
            return False
        finally:
            self.centralWidget().setEnabled(True)
            self.menuBar().setEnabled(True)
            if self.map_dialog:
                self.map_dialog.setEnabled(True)
            self._loading_project = False
            progress.close()
            progress.deleteLater()
        if self.map_dialog:
            self.map_dialog.close()
        self.project = candidate
        self.statusBar().clearMessage()
        self.statusBar().setToolTip("")
        self.model.set_project(candidate)
        self.apply_filter()
        self._refresh_project_label()
        self.settings.setValue("paths/game_root", str(self.project.game_root))
        if self.project.mod_def_path:
            self.settings.setValue("paths/mod_def", str(self.project.mod_def_path))
        else:
            self.settings.remove("paths/mod_def")
        return True

    def load_game_folder(self, folder: str | Path | None = None):
        if not folder or isinstance(folder, bool):
            folder = QFileDialog.getExistingDirectory(
                self, self.ui("Select HOI3 Game Folder"), self.settings.value("paths/game_root", "", str)
            )
        if folder and self._may_leave():
            try:
                self._open(folder)
            except Exception as exc:
                QMessageBox.critical(self, self.ui("Load failed"), self.ui(exc))

    def load_mod(self, mod_file: str | Path | None = None):
        if not self.project.game_root:
            QMessageBox.information(self, self.ui("Load game first"), self.ui("Load a game folder first."))
            return
        if not mod_file or isinstance(mod_file, bool):
            start = self.settings.value("paths/mod_def", "", str) or str(self.project.tfh_root / "mod")
            mod_file, _ = QFileDialog.getOpenFileName(
                self, self.ui("Select Mod Definition"), start, self.ui("HOI3 Mod Definition (*.mod)")
            )
        if mod_file and self._may_leave():
            try:
                self._open(self.project.game_root, mod_file)
            except Exception as exc:
                QMessageBox.critical(self, self.ui("Mod load failed"), self.ui(exc))

    def create_mod(self):
        if not self.project.game_root:
            QMessageBox.information(self, self.ui("Load game first"), self.ui("Load a game folder first."))
            return
        name, ok = QInputDialog.getText(self, self.ui("New Mod"), self.ui("New mod name:"))
        if ok and self._may_leave():
            try:
                definition = self.project.create_mod(name)
                if not self._open(self.project.game_root, definition):
                    QMessageBox.information(self, self.ui("Activation cancelled"),
                                            self.ui("Created {}. The previous project is still active.", definition))
                    return
                QMessageBox.information(self, self.ui("Mod created"), self.ui("Active mod folder:\n{}", self.project.mod_root))
            except Exception as exc:
                QMessageBox.critical(self, self.ui("Could not create or activate mod"), self.ui(exc))

    def reload_project(self):
        if not self._loading_project and self.project.game_root and self._may_leave():
            try:
                self._open(self.project.game_root, self.project.mod_def_path)
            except Exception as exc:
                QMessageBox.critical(self, self.ui("Reload failed"), self.ui(exc))

    def _change_language(self):
        code = self.language.currentData()
        self.settings.setValue("names/language", code)
        self.model.set_language(code)
        self._refresh_details()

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
            elif key == "__scenario__":
                self.table.setColumnWidth(idx, 200)
            elif key == "__extras__":
                self.table.setColumnWidth(idx, 55)
            elif key == "__diff__":
                self.table.setColumnWidth(idx, 180)
            elif key == "__source__":
                self.table.setColumnWidth(idx, 110)

    def _restore_column_widths(self):
        for idx, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            width = self.settings.value(f"columns/{key}", 0, int)
            if width:
                self.table.setColumnWidth(idx, width)

    def _remember_width(self, column, old, width):
        # Qt reports zero when a profile hides a column.
        if width > 0:
            self._widths[column] = width

    def _save_settings(self):
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("view/profile", self.profile.currentData())
        for idx, (_label, key, _tooltip) in enumerate(self.COLUMN_DEFS):
            self.settings.setValue(f"columns/{key}", self._widths[idx])
        self.settings.setValue("filters/text", self.txt_filter.text())
        self.settings.setValue("filters/owner", self.txt_filter_owner.text())
        self.settings.setValue("filters/core", self.txt_filter_core.text())

    def _restore_settings(self):
        geometry = self.settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self.txt_filter.setText(self.settings.value("filters/text", "", str) or "")
        self.txt_filter_owner.setText(self.settings.value("filters/owner", "", str) or "")
        self.txt_filter_core.setText(self.settings.value("filters/core", "", str) or "")
        game_root = self.settings.value("paths/game_root", "", str) or ""
        mod_def = self.settings.value("paths/mod_def", "", str) or ""
        if game_root and Path(game_root).exists():
            try:
                self._open(game_root, mod_def if mod_def and Path(mod_def).exists() else None)
            except Exception as exc:
                QMessageBox.warning(self, self.ui("Could not restore project"), self.ui(exc))

    def selected_records(self):
        # Both views select complete rows. Expand Qt's disjoint selection ranges
        # only once, without asking Qt to verify every cell in every row.
        ranges = self.table.selectionModel().selection()
        return [self.proxy.record(row) for span in ranges if span.left() == 0
                for row in range(span.top(), span.bottom() + 1)]

    def selected_record(self):
        rows = self.table.selectionModel().selectedRows()
        return self.proxy.record(rows[0].row()) if len(rows) == 1 else None

    def _after_edit(self):
        self._update_summary()
        self._update_title()
        self._update_button_states()

    def apply_filter(self):
        self.proxy.set_filters(self.scope.currentData(), self.txt_filter.text(),
                               self.txt_filter_owner.text(), self.txt_filter_core.text())
        self._update_summary()
        self._update_button_states()

    def edit_selection(self, checked=False, *, parent=None, field=None):
        self._commit_editor()
        records = self.selected_records()
        if not any(record.effective_write_path for record in records):
            return
        dialog = BulkDialog(self.model, records, parent or self)
        if field:
            dialog.field.setCurrentIndex(dialog.field.findData(field))
        if not dialog.exec():
            return
        visible = {r.relative_path for r in self.selected_records()}
        if visible != {r.relative_path for r in records} or not self.model.apply_bulk(dialog.plan):
            QMessageBox.warning(self, self.ui("Bulk edit"),
                                self.ui("The selection has changed. Preview the changes again."))

    def edit_selected_extras(self):
        record = self.selected_record()
        if record is None or not record.effective_write_path:
            QMessageBox.information(self, self.ui("Read only"), self.ui("Select an editable province in a mod."))
            return
        dlg = KeyValueDialog(self.ui("Extra Fields - {}", record.province_id), record.extra_fields, self)
        if dlg.exec():
            self.model.edit_section(record, "__extras__", dlg.get_data())

    def edit_selected_scenario(self):
        record = self.selected_record()
        if record is None or not record.effective_write_path:
            QMessageBox.information(self, self.ui("Read only"), self.ui("Select an editable province in a mod."))
            return
        dlg = ScenarioDialog(record.scenario_blocks, self)
        if dlg.exec():
            self.model.edit_section(record, "__scenario__", dlg.get_data())

    def _pending_edit(self):
        # The first edit is still in the delegate when the user presses Ctrl+S.
        self.btn_save.setEnabled(True)
        self.btn_save_all.setEnabled(True)

    def _commit_editor(self):
        if self.table.state() == QAbstractItemView.State.EditingState:
            self.table.setFocus()

    def save_selected(self):
        self._commit_editor()
        rows = [r for r in self.selected_records() if r.is_dirty and r.effective_write_path]
        return bool(rows) and self._save_rows(rows)

    def save_all(self):
        self._commit_editor()
        rows = [record for record in self.project.provinces if record.is_dirty]
        return not rows or self._save_rows(rows)

    def _save_rows(self, rows):
        try:
            self.project.save_provinces(rows)
        except Exception as exc:
            QMessageBox.critical(self, self.ui("Save failed"), self.ui(exc))
            return False
        self.model.refresh_many(rows)
        if self.scope.currentData() == "changed":
            self._update_summary()
        self._update_title()
        self._update_button_states()
        path = rows[0].effective_write_path if len(rows) == 1 else self.project.mod_root
        message = self.ui("Saved {} province(s) to {}", len(rows), path)
        if self.project.last_backup:
            message += "\n" + self.ui("Backup: {}", self.project.last_backup)
        status = self.statusBar()
        status.setToolTip(message)
        display = status.fontMetrics().elidedText(
            message.replace("\n", "   |   "), Qt.TextElideMode.ElideMiddle, max(240, self.width() - 70)
        )
        status.showMessage(display, 15000)
        return True

    def _visible_records(self):
        for row in range(self.proxy.rowCount()):
            yield self.proxy.record(row)

    def _update_summary(self):
        visible = list(self._visible_records())
        summary = numeric_summary(visible)
        text = " | ".join(
            f"{self.ui(label)}={summary[key]:.2f}" for label, key, _ in self.COLUMN_DEFS[4:12]
        )
        skipped = sum(bool(r.exclusion_reason) for r in visible)
        self.lbl_summary.setText(self.ui("Σ {} provinces | {} excluded | {}", len(visible) - skipped, skipped, text))

    def show_map(self):
        if self._loading_project or not self.project.game_root:
            return
        self._commit_editor()
        if self.map_dialog:
            self.map_dialog.showNormal()
            self.map_dialog.raise_()
            self.map_dialog.activateWindow()
            return
        # Loading the bitmap and NumPy is only necessary for the map.
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            from .map_data import ProvinceMap
            from .map_dialog import ProvinceMapDialog
            data = ProvinceMap.load(self.project)
        except (OSError, ValueError, ImportError) as exc:
            error = self.ui(exc) if not isinstance(exc, ImportError) else self.ui(
                "Install the map dependencies with python -m pip install -r requirements.txt")
            data = None
        finally:
            QApplication.restoreOverrideCursor()
        if data is None:
            QMessageBox.warning(self, self.ui("Map unavailable"), error)
            return
        self.map_dialog = ProvinceMapDialog(self, data)
        self.map_dialog.show()

    def show_comparison(self):
        self._commit_editor()
        dialog = ComparisonDialog(self.model, self._visible_records(), self.selected_records(), self)
        dialog.exec()
        dialog.deleteLater()

    def show_summary_popup(self):
        summary = numeric_summary(self._visible_records())
        lines = [f"{self.ui.field(key)}: {value:.2f}" for key, value in summary.items()]
        dlg = QDialog(self)
        dlg.setWindowTitle(self.ui("Summary"))
        fit_dialog(dlg, 420, 380)
        layout = QVBoxLayout(dlg)
        box = QTextEdit()
        box.setReadOnly(True)
        box.setPlainText("\n".join(lines))
        layout.addWidget(box)
        dlg.exec()

    def _refresh_project_label(self):
        if not self.project.game_root:
            self.lbl_project.setText(self.ui("No game folder loaded"))
            return
        parts = []
        if self.project.classic_map_mod:
            parts.append(self.ui("READ ONLY — legacy map mod, base game without TFH"))
        if self.project.mod_root:
            parts.append("Mod  ·  {}    |    {}".format(self.project.mod_root.name, self.project.mod_root))
        else:
            parts.append(self.ui("READ ONLY — open or create a mod to edit"))
        if self.project.game_root:
            parts.append(self.ui("Game  ·  {}", self.project.game_root))
        active = sum(not r.exclusion_reason for r in self.project.provinces)
        parts.append(self.ui("Active: {} | Conflicting IDs: {}", active, len(self.project.conflicts)))
        if self.project.country_registry.source_chain:
            parts.append(self.ui("Tags: {}", len(self.project.country_registry.tags)))
        self.lbl_project.setText(" | ".join(parts))
        self._update_title()

    def _update_button_states(self):
        has_project = self.project.game_root is not None
        selected = self.selected_records()
        writable = len(selected) == 1 and bool(selected[0].effective_write_path)
        self.btn_bulk.setEnabled(any(r.effective_write_path for r in selected))
        self.btn_report.setEnabled(has_project and self.proxy.rowCount() > 0)
        self.btn_map.setEnabled(has_project)
        self.btn_reload.setEnabled(has_project)
        self.btn_mod.setEnabled(has_project)
        self.btn_new_mod.setEnabled(has_project)
        self.btn_save.setEnabled(any(r.effective_write_path and r.is_dirty for r in selected))
        can_save = bool(self.project.writable and self._dirty_count())
        self.btn_save_all.setEnabled(can_save)
        self.btn_scn.setEnabled(writable)
        self.btn_extras.setEnabled(writable)
        self._refresh_details(selected)

    def _dirty_count(self) -> int:
        return sum(1 for p in self.project.provinces if p.is_dirty)

    def _update_title(self):
        dirty = self._dirty_count()
        suffix = self.ui(" | Unsaved: {}", dirty) if dirty else ""
        self.setWindowTitle(f"HOI3 Province Overlay Editor{suffix}")

    def closeEvent(self, event):
        if not self._loading_project and self._may_leave():
            if self.map_dialog:
                self.map_dialog.close()
            self._save_settings()
            event.accept()
        else:
            event.ignore()
