"""Read-only comparison and export of filtered rows or the current selection."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QMessageBox, QPushButton, QTabBar, QTableView, QVBoxLayout,
)

from .bulk import number_text
from .comparison import by_owner, compare, reference_index, totals
from .csv_export import write_report
from .dialogs import fit_dialog
from .style import EDITOR_STYLE
from .validators import NUMERIC_KEYS


COLUMNS = (
    (("province", "ID / Province"), ("owner", "Owner"), ("reference_value", "Reference"),
     ("current_value", "Current"), ("delta", "Δ"), ("sources", "Sources"), ("state", "Status")),
    (("owner", "Current owner"), ("provinces", "Provinces"), ("reference_value", "Reference"),
     ("current_value", "Current"), ("delta", "Paired Δ"), ("pairs", "Pairs"),
     ("missing", "Missing"), ("conflicts", "Conflicts"), ("invalid", "Invalid")),
    (("province", "ID / Province"), ("current_source", "Source"), ("path", "Path"), ("reason", "Reason")),
)
STATES = {
    "ok": "Available", "missing_field": "Missing field", "missing_file": "No file",
    "empty_file": "Empty override", "conflict": "ID conflict", "invalid_file": "Invalid file",
    "invalid_value": "Invalid value",
}


def display_number(value, signed=False):
    if value is None:
        return "—"
    text = number_text(value)
    return "+" + text if signed and value > 0 else text


class ReportModel(QAbstractTableModel):
    def __init__(self, ui, parent):
        super().__init__(parent)
        self.ui = ui
        self.rows = ()
        self.columns = COLUMNS[0]

    def show(self, tab, rows):
        self.beginResetModel()
        self.columns = COLUMNS[tab]
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.ui(self.columns[section][1])
        return super().headerData(section, orientation, role)

    def _status(self, row):
        if row.delta is not None:
            return self.ui("Changed" if row.delta else "Unchanged")
        if row.reference_state == row.current_state == "missing_field":
            return self.ui("Missing on both sides")
        return "  ·  ".join(self.ui(label) + " / " + self.ui(STATES[state]) for label, state in (
            ("Reference", row.reference_state), ("Current", row.current_state)
        ) if state != "ok")

    def _layer(self, layer):
        return self.ui("Base") if layer == "base" else layer.upper() or "—"

    def data(self, index, role):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        key = self.columns[index.column()][0]
        if role == Qt.ItemDataRole.TextAlignmentRole and key in (
            "reference_value", "current_value", "delta", "provinces", "pairs", "missing", "invalid", "conflicts"
        ):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role == Qt.ItemDataRole.ForegroundRole:
            if key == "delta" and row.delta:
                return QColor("#6ce2cc" if row.delta > 0 else "#f1b58c")
            if key == "reason" or (key == "state" and row.delta is None):
                return QColor("#edc184")
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        if key == "province":
            number = row.province_id if row.province_id is not None else "—"
            return f"{number} · {row.name}"
        if key == "sources":
            if role == Qt.ItemDataRole.ToolTipRole:
                return "\n".join([self.ui("Reference"), row.reference_path or "—",
                                  self.ui("Current"), row.current_path])
            before = self._layer(row.reference_source) if row.reference_state != "conflict" else "!"
            return f"{before} → {self._layer(row.current_source)}" + (" *" if row.unsaved else "")
        if key == "state":
            return self._status(row)
        if key == "current_source":
            return self._layer(row.current_source)
        if key == "reason":
            return self.ui(row.reason)
        value = getattr(row, key)
        if isinstance(value, Decimal):
            return display_number(value, key == "delta")
        return "—" if value in ("", None) else str(value)


class ComparisonDialog(QDialog):
    FILTERS = (("All active", "all"), ("Differences", "changed"), ("Missing values", "missing"),
               ("Reference conflicts", "conflict"), ("Invalid entries", "invalid"))
    TABS = ("Provinces", "By owner", "Excluded paths")

    def __init__(self, source, visible, selected, parent):
        super().__init__(parent)
        self.project = source.project
        self.ui = source.ui
        self.language = source.language
        self.visible = tuple(visible)
        paths = {r.relative_path for r in selected}
        self.selected = tuple(r for r in self.visible if r.relative_path in paths)
        self.references = {}
        self.setWindowTitle(self.ui("Compare and export"))
        self.setObjectName("editor")
        self.setStyleSheet(EDITOR_STYLE + """
            QDialog { background: #101923; }
            QTabBar { background: #101923; }
            QTabBar::tab { background: #101923; }
            QTabBar::tab:selected { background: #1d3140; }
            QLabel#summary { background: #1a2c39; padding: 6px 9px; color: #bdebe2; font-weight: bold; }
            QLabel#note { color: #adc1d2; }
            QTableView::item { padding: 0 5px; }
            QPushButton { background: #233649; border: 1px solid #364a5e; border-radius: 4px; padding: 6px 12px; }
            QPushButton#export:enabled { color: #092721; background: #63d8c4; font-weight: bold; }
            QPushButton:disabled { color: #99adbc; }
            QPushButton:focus { border-color: #80ffe9; }
        """)
        fit_dialog(self, 1070, 645)
        layout = QVBoxLayout(self)
        layout.setSpacing(7)
        controls = QHBoxLayout()
        self.scope = QComboBox()
        self.scope.addItem(self.ui("Visible rows ({})", len(self.visible)), "visible")
        if self.selected:
            self.scope.addItem(self.ui("Selection ({})", len(self.selected)), "selected")
        self.baseline = QComboBox()
        self.baseline.addItem(self.ui("Base"), "base")
        if any("tfh" in r.layer_base_fields for r in self.project.provinces):
            self.baseline.addItem(self.ui("Base + TFH"), "tfh")
            self.baseline.setCurrentIndex(1)
        self.metric = QComboBox()
        for _, key, _ in source.COLUMN_DEFS:
            if key in NUMERIC_KEYS:
                self.metric.addItem(self.ui.field(key), key)
        self.metric.setCurrentIndex(self.metric.findData("energy"))
        for title, combo in (("Scope", self.scope), ("Reference", self.baseline), ("Field", self.metric)):
            label = QLabel(self.ui(title))
            label.setBuddy(combo)
            combo.setAccessibleName(label.text())
            controls.addWidget(label)
            controls.addWidget(combo, 1)
            combo.currentIndexChanged.connect(self.recalculate)
        layout.addLayout(controls)
        views = QHBoxLayout()
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        for text in self.TABS:
            self.tabs.addTab(self.ui(text))
        views.addWidget(self.tabs, 1)
        self.filter = QComboBox()
        self.filter.setAccessibleName(self.ui("Filter by status"))
        self.filter.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        for text, code in self.FILTERS:
            self.filter.addItem(self.ui(text), code)
        views.addWidget(self.filter)
        layout.addLayout(views)
        self.summary = QLabel()
        self.summary.setObjectName("summary")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.model = ReportModel(self.ui, self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(26)
        layout.addWidget(self.table, 1)
        self.note = QLabel()
        self.note.setObjectName("note")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        actions = QHBoxLayout()
        self.delimiter = QComboBox()
        self.delimiter.setEditable(True)
        self.delimiter.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.delimiter.addItems([";", ",", r"\t", "|"])
        self.delimiter.setMinimumWidth(75)
        self.delimiter.setAccessibleName(self.ui("Separator"))
        self.delimiter.setToolTip(self.ui(
            "Enter one separator or \\t for a tab. In Calc, import as UTF-8 with English (USA) for decimal points."))
        actions.addWidget(QLabel(self.ui("Separator")))
        actions.addWidget(self.delimiter)
        self.count = QLabel()
        actions.addWidget(self.count)
        actions.addStretch()
        close = QPushButton(self.ui("Close"))
        close.clicked.connect(self.reject)
        self.export = QPushButton(self.ui("Export CSV…"))
        self.export.setObjectName("export")
        self.export.clicked.connect(self.choose_file)
        actions.addWidget(close)
        actions.addWidget(self.export)
        layout.addLayout(actions)
        self.tabs.currentChanged.connect(self.show_tab)
        self.filter.currentIndexChanged.connect(self.show_tab)
        self.recalculate()

    def recalculate(self):
        baseline = self.baseline.currentData()
        if baseline not in self.references:
            self.references[baseline] = reference_index(self.project, baseline)
        records = self.selected if self.scope.currentData() == "selected" else self.visible
        self.rows, self.excluded = compare(records, self.metric.currentData(), self.references[baseline],
                                           self.language)
        counts = Counter(row.category for row in self.rows)
        counts["all"] = len(self.rows)
        for i, (text, code) in enumerate(self.FILTERS):
            self.filter.setItemText(i, f"{self.ui(text)} ({counts[code]})")
        if not self.rows and self.excluded:
            self.tabs.setCurrentIndex(2)
        elif not self.excluded and self.tabs.currentIndex() == 2:
            self.tabs.setCurrentIndex(0)
        self.show_tab()

    def show_tab(self):
        tab = self.tabs.currentIndex()
        category = self.filter.currentData()
        active = self.rows if category == "all" else tuple(r for r in self.rows if r.category == category)
        groups = by_owner(active)
        for i, rows in enumerate((active, groups, self.excluded)):
            self.tabs.setTabText(i, f"{self.ui(self.TABS[i])} ({len(rows)})")
        self.filter.setEnabled(tab != 2)
        self.metric.setEnabled(tab != 2)
        self.baseline.setEnabled(tab != 2)
        self.model.show(tab, (active, groups, self.excluded)[tab])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        widths = ((204, 76, 105, 105, 88, 140, 214), (136, 93, 107, 107, 106, 76, 91, 94, 86),
                  (210, 85, 345, 280))[tab]
        for col, width in enumerate(widths):
            self.table.setColumnWidth(col, width)
        header.setStretchLastSection(True)
        self.table.scrollToTop()
        self.table.horizontalScrollBar().setValue(0)
        if tab == 2:
            self.summary.setText(self.ui("Excluded files are listed by path and never included in totals."))
            self.note.setText(self.ui("An ID can occur on more than one excluded path."))
        else:
            total = totals(active)
            self.summary.setText(self.ui(
                "Reference  {}     Current  {}     Paired Δ  {}     Pairs  {} / {}",
                display_number(total.reference_value), display_number(total.current_value),
                display_number(total.delta, True), total.pairs, total.provinces))
            self.note.setText(self.ui(
                "Δ uses valid pairs only. — means unavailable. * marks unsaved edits. Groups use the current owner."))
        self.export.setEnabled(bool(self.model.rows))
        self.count.setToolTip("")
        self.count.setText(self.ui("{} rows · UTF-8", len(self.model.rows)))

    def write(self, path):
        return write_report(self.project, path, self.model.rows, key=self.metric.currentData(),
                            baseline=self.baseline.currentData(), language=self.language,
                            delimiter=self.delimiter.currentText())

    def choose_file(self):
        kind = ("provinces", "owners", "excluded")[self.tabs.currentIndex()]
        filename = f"hoi3_{kind}_{self.metric.currentData()}_{self.baseline.currentData()}.csv"
        picker = QFileDialog(self, self.ui("Export CSV…"), str(Path.home() / filename), "CSV (*.csv)")
        picker.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        picker.setDefaultSuffix("csv")
        if picker.exec():
            path = picker.selectedFiles()[0]
            try:
                written = self.write(path)
            except (ValueError, OSError) as exc:
                QMessageBox.critical(self, self.ui("Export failed"), self.ui(exc))
                return
            self.count.setText(self.ui("{} rows exported", written))
            self.count.setToolTip(path)
