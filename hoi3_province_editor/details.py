"""Read-only, per-selection inspection of sources and pending edits."""
from __future__ import annotations

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QListWidget, QSizePolicy,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .i18n import UiText
from .validators import numeric_summary, scenario_date


class ElidedLabel(QLabel):
    """Keep long file paths and totals accessible without forcing a wide window."""

    def __init__(self, text=""):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, event):
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, rect.width())
        painter = QPainter(self)
        painter.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)


def _date_key(text):
    try:
        return scenario_date(text)
    except ValueError:
        return date.max


def _value(value):
    return ", ".join(map(str, value)) if isinstance(value, list) else str(value)


class ProvinceDetails(QWidget):
    def __init__(self, ui=None, bulk_action=None):
        super().__init__()
        self.ui = ui or UiText()
        self.setObjectName("details")
        self.setMinimumWidth(290)
        self.title = ElidedLabel()
        self.title.setObjectName("provinceTitle")
        self.source = ElidedLabel()
        self.source.setObjectName("source")
        self.tabs = QTabWidget()
        self.compare = QTableWidget()
        self.compare.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.compare.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.compare.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.compare.setAlternatingRowColors(True)
        self.compare.setShowGrid(False)
        self.compare.setWordWrap(False)
        self.compare.verticalHeader().hide()
        self.compare.verticalHeader().setDefaultSectionSize(max(25, self.fontMetrics().height() + 8))
        header = self.compare.horizontalHeader()
        header.setMinimumSectionSize(54)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.compare)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        self.legend.setObjectName("legend")
        layout.addWidget(self.legend)
        self.tabs.addTab(page, self.ui("Compare"))
        self.timeline = QTreeWidget()
        self.timeline.setHeaderHidden(True)
        self.timeline.setIndentation(15)
        self.tabs.addTab(self.timeline, self.ui("Timeline"))
        self.issues = QListWidget()
        self.issues.setWordWrap(True)
        self.tabs.addTab(self.issues, self.ui("Issues"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(5)
        layout.addWidget(self.title)
        layout.addWidget(self.source)
        layout.addWidget(self.tabs, 1)
        self.selection_totals = QTableWidget(0, 3)
        self.selection_totals.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.selection_totals.verticalHeader().hide()
        self.selection_totals.setShowGrid(False)
        self.selection_totals.setAlternatingRowColors(True)
        self.selection_totals.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.selection_totals.verticalHeader().setDefaultSectionSize(26)
        layout.addWidget(self.selection_totals, 1)
        self.bulk = QToolButton()
        if bulk_action:
            self.bulk.setDefaultAction(bulk_action)
        layout.addWidget(self.bulk)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.retranslate()
        self.show_record(None, None)

    def retranslate(self):
        self.selection_totals.setHorizontalHeaderLabels([
            self.ui("Field"), self.ui("With value"), self.ui("Selection total")
        ])
        self.legend.setText(self.ui("No file = absent layer    ·    — = missing field    ·    0 = zero"))
        for i, label in enumerate(("Compare", "Timeline", "Issues")):
            self.tabs.setTabText(i, self.ui(label))

    def show_selection(self, records, model):
        if len(records) <= 1:
            self.show_record(records[0] if records else None, model)
            return
        self.show_record(None, model)
        self.title.setText(self.ui("{} rows selected", len(records)))
        editable = sum(bool(record.effective_write_path) for record in records)
        self.source.setText(self.ui("{} editable · {} unsaved", editable, sum(r.is_dirty for r in records)))
        active = [r for r in records if not r.exclusion_reason]
        totals = numeric_summary(active)
        self.selection_totals.setRowCount(len(totals))
        for row, (key, total) in enumerate(totals.items()):
            count = sum(key in r.base_fields for r in active)
            values = [self.ui.field(key), str(count), f"{total:.3f}".rstrip("0").rstrip(".") if count else "—"]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.selection_totals.setItem(row, col, item)
        self.selection_totals.show()
        self.bulk.show()

    def show_record(self, record, model):
        self.selection_totals.hide()
        self.bulk.hide()
        self.compare.clear()
        self.compare.setRowCount(0)
        self.timeline.clear()
        self.issues.clear()
        self.tabs.setVisible(record is not None)
        if record is None:
            self.title.setText(self.ui("Province details"))
            self.source.setText(self.ui("Select a row to compare its sources."))
            return
        name = record.display_name(model.language)
        number = record.numeric_id
        suffix = self.ui("  ·  Unsaved") if record.is_dirty else ""
        self.title.setText((f"{number}  ·  {name}" if number is not None else name) + suffix)
        layer = record.sources[-1].layer_name.upper() if record.sources else ""
        self.source.setText(f"{self.ui(layer)}   /   {record.relative_path}")
        self._compare(record, model)
        self._timeline(record)
        problems = list(model.issues(record))
        if record.exclusion_reason:
            problems.insert(0, record.exclusion_reason)
        self.tabs.setTabText(2, self.ui("Issues ({})").format(len(problems)))
        for problem in problems:
            self.issues.addItem("!  " + self.ui(problem))
        if not problems:
            self.issues.addItem(self.ui("No validation errors."))
        elif record.numeric_id in model.project.conflicts:
            for other in model.project.conflicts[record.numeric_id]:
                self.issues.addItem(str(other.relative_path))

    def _compare(self, record, model):
        columns = [self.ui("Field"), self.ui("Base"), self.ui("TFH"), self.ui("Mod")]
        layers = []
        for layer in ("base", "tfh", "mod"):
            if layer in record.layer_base_fields:
                layers.append({**record.layer_base_fields[layer], **record.layer_extra_fields[layer]})
            else:
                layers.append(None)
        if record.is_dirty:
            columns.append(self.ui("Draft"))
            layers.append({**record.base_fields, **record.extra_fields})

        table = self.compare
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 114)
        keys = set().union(*(fields.keys() for fields in layers if fields is not None))
        order = [key for _, key, _ in model.COLUMN_DEFS if key in keys]
        order.extend(sorted(keys.difference(order)))
        table.setRowCount(len(order))
        for row, key in enumerate(order):
            label = QTableWidgetItem(self.ui.field(key))
            label.setToolTip(key)
            label.setData(Qt.ItemDataRole.UserRole, key)
            table.setItem(row, 0, label)
            previous = None
            for column, fields in enumerate(layers, 1):
                if fields is None:
                    text = self.ui("No file")
                elif key not in fields:
                    text = "—"
                else:
                    text = _value(fields[key])
                cell = QTableWidgetItem(text)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                cell.setToolTip(f"{columns[column]} / {key}  ·  {text}")
                if fields is None or key not in fields:
                    cell.setForeground(QColor("#93a6b8"))
                if fields is not None:
                    if previous is not None and fields.get(key) != previous.get(key):
                        cell.setForeground(QColor("#6ce2cc"))
                        font = cell.font()
                        font.setBold(True)
                        cell.setFont(font)
                    previous = fields
                table.setItem(row, column, cell)

    def _timeline(self, record):
        blocks = record.scenario_blocks
        self.tabs.setTabText(1, self.ui("Timeline ({})").format(len(blocks)))
        if not blocks:
            QTreeWidgetItem(self.timeline, [self.ui("No dated changes.")])
        for day in sorted(blocks, key=_date_key):
            group = QTreeWidgetItem(self.timeline, [day])
            for key, value in blocks[day].items():
                text = f"{key} = {_value(value)}"
                QTreeWidgetItem(group, [text]).setToolTip(0, text)
            group.setExpanded(True)
