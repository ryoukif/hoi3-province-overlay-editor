"""Preview selected records. Accepting applies only the displayed, valid changes."""
from __future__ import annotations

from collections import Counter

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPushButton, QSpinBox, QTableView, QVBoxLayout,
)

from .bulk import integer_field, number_text, plan_bulk
from .dialogs import fit_dialog
from .localisation import searchable
from .validators import NUMERIC_KEYS


class PreviewModel(QAbstractTableModel):
    def __init__(self, source, parent):
        super().__init__(parent)
        self.ui = source.ui
        self.language = source.language
        self.rows = ()
        self.headers = [self.ui(text) for text in ("ID / Province", "Before", "After", "Status")]

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]
        return super().headerData(section, orientation, role)

    def data(self, index, role):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.TextAlignmentRole and col in (1, 2):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role == Qt.ItemDataRole.ForegroundRole and col == 3:
            return QColor("#6ce2cc" if row.changed else "#eac382" if row.reason else "#a5b7c8")
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        if col == 0:
            if role == Qt.ItemDataRole.ToolTipRole:
                return str(row.record.relative_path)
            return f"{row.record.numeric_id or '—'} · {row.record.display_name(self.language)}"
        if col == 1:
            return row.before if row.before is not None else "—"
        if col == 2:
            return row.after if row.after is not None else "—"
        if row.reason:
            return self.ui("Skipped · {}", self.ui(row.reason))
        return self.ui("Change" if row.changed else "Unchanged")


class BulkDialog(QDialog):
    GROUPS = (("All rows", "all"), ("Changes only", "changes"), ("Unchanged", "unchanged"),
              ("Skipped only", "skipped"), ("Validation errors", "errors"),
              ("Missing field", "missing"), ("Locked rows", "locked"))

    def __init__(self, source, records, parent):
        super().__init__(parent)
        self.source = source
        self.records = tuple(records)
        self.ui = source.ui
        self.plan = None
        self.setWindowTitle(self.ui("Bulk edit"))
        fit_dialog(self, 860, 565)
        self.setStyleSheet("""
            QDialog { background: #101923; color: #e3ebf2; }
            QLabel { color: #d3e2ec; }
            QLabel#totals { color: #7de1ce; font-weight: bold; }
            QLineEdit, QComboBox, QSpinBox, QPushButton {
                color: #e3ebf2; background: #1d2b39; padding: 5px;
                border: 1px solid #364a5e; border-radius: 4px;
            }
            QComboBox QAbstractItemView { background: #192735; color: #e3ebf2; }
            QPushButton:hover { background: #304657; }
            QPushButton#apply:enabled { color: #092721; background: #63d8c4; }
            QPushButton:disabled { color: #94a5b5; }
            QTableView { color: #e3ebf2; background: #15212e; alternate-background-color: #192836;
                         border: none; selection-background-color: #225876; }
            QTableView::item { padding: 0 7px; }
            QHeaderView::section { color: #d3e2ec; background: #233649; border: none; padding: 6px; }
        """)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.ui("{} selected · Changes stay in memory until saved.", len(records))))
        self.field = QComboBox()
        for _, key, _ in source.COLUMN_DEFS:
            if key in NUMERIC_KEYS:
                self.field.addItem(self.ui.field(key), key)
        self.field.setCurrentIndex(self.field.findData("energy"))
        self.operation = QComboBox()
        for key, label in (("percent", "Adjust by %"), ("set", "Set"), ("add", "Add number"),
                           ("multiply", "Multiply by")):
            self.operation.addItem(self.ui(label), key)
        self.amount = QLineEdit()
        self.amount.setPlaceholderText(self.ui("Enter a value"))
        self.precision = QSpinBox()
        self.precision.setRange(0, 6)
        self.precision.setValue(3)
        controls = QGridLayout()
        for i, (name, widget) in enumerate((
            ("Field", self.field), ("Operation", self.operation), ("Value", self.amount),
            ("Decimals", self.precision),
        )):
            label = QLabel(self.ui(name))
            label.setBuddy(widget)
            widget.setAccessibleName(label.text())
            controls.addWidget(label, 0, i)
            controls.addWidget(widget, 1, i)
        layout.addLayout(controls)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        filters = QHBoxLayout()
        self.scope = QComboBox()
        for name, code in self.GROUPS:
            self.scope.addItem(self.ui(name), code)
        self.scope.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.scope.currentIndexChanged.connect(self.filter_preview)
        filters.addWidget(self.scope)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(self.ui("Search ID, name, path or reason"))
        self.search.setAccessibleName(self.search.placeholderText())
        self.search.textChanged.connect(self.filter_preview)
        filters.addWidget(self.search, 1)
        self.matches = QLabel()
        filters.addWidget(self.matches)
        layout.addLayout(filters)
        self.preview = PreviewModel(source, self)
        table = QTableView()
        table.setModel(self.preview)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setWordWrap(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        table.setColumnWidth(1, 100)
        table.setColumnWidth(2, 100)
        layout.addWidget(table, 1)
        self.totals = QLabel()
        self.totals.setObjectName("totals")
        self.totals.setWordWrap(True)
        layout.addWidget(self.totals)
        buttons = QHBoxLayout()
        self.preview_button = QPushButton(self.ui("Preview"))
        self.preview_button.setDefault(True)
        self.preview_button.clicked.connect(self.calculate)
        self.apply_button = QPushButton(self.ui("Apply changes"))
        self.apply_button.setObjectName("apply")
        self.apply_button.setAutoDefault(False)
        self.apply_button.clicked.connect(self.accept)
        cancel = QPushButton(self.ui("Cancel"))
        cancel.clicked.connect(self.reject)
        buttons.addWidget(self.preview_button)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.apply_button)
        layout.addLayout(buttons)
        self.field.currentIndexChanged.connect(self.invalidate)
        self.operation.currentIndexChanged.connect(self.invalidate)
        self.amount.textChanged.connect(self.invalidate)
        self.precision.valueChanged.connect(self.invalidate)
        self.invalidate()
        self.amount.setFocus()

    def filter_preview(self):
        if not self.plan:
            return
        scope = self.scope.currentData()
        query = searchable(self.search.text().strip().replace("\\", "/"))
        rows = tuple(row for row, text in zip(self.plan.rows, self._search_text)
                     if (scope == "all" or row.category == scope or (scope == "skipped" and row.reason))
                     and query in text)
        self.preview.set_rows(rows)
        self.matches.setText(f"{len(rows)} / {len(self.plan.rows)}")

    def invalidate(self):
        self.plan = None
        self.scope.setCurrentIndex(0)
        self.scope.setEnabled(False)
        self._search_text = ()
        self.search.clear()
        self.search.setEnabled(False)
        self.matches.clear()
        for i, (name, _) in enumerate(self.GROUPS):
            self.scope.setItemText(i, self.ui(name))
        self.preview.set_rows(())
        self.apply_button.setEnabled(False)
        self.apply_button.setText(self.ui("Apply changes"))
        self.precision.setEnabled(not integer_field(self.field.currentData(), self.source.project))
        if self.operation.currentData() == "set":
            self.hint.setText(self.ui("Set creates missing fields. Values are rounded per province."))
        else:
            self.hint.setText(self.ui("Missing fields are skipped. Values are rounded per province."))
        self.totals.setText(self.ui("Preview the results before applying changes."))

    def calculate(self):
        self.invalidate()
        try:
            self.plan = plan_bulk(self.source.project, self.records, self.field.currentData(),
                                  self.operation.currentData(), self.amount.text(), self.precision.value())
        except ValueError as exc:
            self.totals.setText(self.ui(exc))
            return
        self._search_text = tuple(searchable(" ".join((
            str(row.record.numeric_id), row.record.display_name(self.source.language),
            row.record.relative_path.as_posix(), self.ui(row.reason),
        ))) for row in self.plan.rows)
        counts = Counter(row.category for row in self.plan.rows)
        counts["all"] = len(self.plan.rows)
        counts["skipped"] = counts["missing"] + counts["errors"] + counts["locked"]
        for i, (name, code) in enumerate(self.GROUPS):
            self.scope.setItemText(i, f"{self.ui(name)} ({counts[code]})")
        self.scope.setEnabled(True)
        self.search.setEnabled(True)
        self.filter_preview()
        changed, skipped = counts["changes"], counts["skipped"]
        self.totals.setText(self.ui(
            "Changes  {} · Skipped  {} · Eligible total  {} → {}",
            changed, skipped, number_text(self.plan.before), number_text(self.plan.after),
        ))
        self.apply_button.setText(self.ui("Apply changes ({})", changed))
        self.apply_button.setEnabled(bool(changed))

    def accept(self):
        if self.plan and self.plan.changes:
            super().accept()
