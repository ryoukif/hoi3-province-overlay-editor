from __future__ import annotations

from .i18n import Message, UiText

from collections import OrderedDict
from copy import deepcopy

from PyQt6.QtCore import QSignalBlocker
from .parsers import canonical, KNOWN_KEYS
from .validators import coerce_display_value, scenario_date, validate_field

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QHeaderView, QTableWidgetItem, QListWidget, QListWidgetItem, QLabel,
    QInputDialog, QMessageBox, QAbstractItemView
)


def fit_dialog(dialog, width, height):
    parent = dialog.parentWidget()
    if parent is not None:
        width = min(width, max(440, parent.width() - 32))
        height = min(height, max(260, parent.height() - 48))
    dialog.resize(width, height)


def _display(value):
    return ", ".join(value) if isinstance(value, list) else str(value)


def _entries(table, extras=False):
    data = OrderedDict()
    for row in range(table.rowCount()):
        raw_key = table.item(row, 0).text().strip()
        text = table.item(row, 1).text().strip()
        if not raw_key and not text:
            continue
        key = canonical(raw_key)
        if not key or not text:
            raise ValueError(Message("Row {} needs a name and a value.", row + 1))
        if extras and key in KNOWN_KEYS:
            raise ValueError(Message("Edit {} in the main table.", key))
        if key in data:
            raise ValueError(Message("Duplicate field {}. Enter multiple core tags separated by commas.", key))
        value = coerce_display_value(key, text)
        valid, reason = validate_field(key, value)
        if not valid:
            raise ValueError(Message("{} — {}", key, reason))
        data[key] = value
    return data


class KeyValueDialog(QDialog):
    def __init__(self, title: str, data: OrderedDict | None = None, parent=None):
        super().__init__(parent)
        self.ui = getattr(parent, 'ui', UiText())
        self.setWindowTitle(title)
        fit_dialog(self, 760, 520)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([self.ui("Key"), self.ui("Value")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        btn_add = QPushButton(self.ui("Add"))
        btn_remove = QPushButton(self.ui("Remove Selected"))
        btn_ok = QPushButton(self.ui("OK"))
        btn_cancel = QPushButton(self.ui("Cancel"))
        btn_add.clicked.connect(lambda: self.add_row())
        btn_remove.clicked.connect(self.remove_selected_rows)
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_remove)
        row.addStretch()
        row.addWidget(btn_ok)
        row.addWidget(btn_cancel)
        layout.addLayout(row)

        if data:
            for key, value in data.items():
                self.add_row(str(key), _display(value))

    def add_row(self, key: str = "", value: str = ""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(key))
        self.table.setItem(row, 1, QTableWidgetItem(value))

    def remove_selected_rows(self):
        rows = sorted({idx.row() for idx in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)

    def accept(self):
        try:
            self.get_data()
        except ValueError as exc:
            QMessageBox.warning(self, self.ui("Invalid field"), self.ui(exc))
            return
        super().accept()

    def get_data(self):
        return _entries(self.table, extras=True)


class ScenarioDialog(QDialog):
    def __init__(self, scenario_data: OrderedDict | None = None, parent=None):
        super().__init__(parent)
        self.ui = getattr(parent, 'ui', UiText())
        self.setWindowTitle(self.ui("Scenario Blocks"))
        fit_dialog(self, 960, 560)
        self.data = deepcopy(scenario_data or OrderedDict())

        self.block_list = QListWidget()
        self.block_list.currentItemChanged.connect(self.on_block_changed)

        self.fields_table = QTableWidget(0, 2)
        self.fields_table.setHorizontalHeaderLabels([self.ui("Key"), self.ui("Value")])
        self.fields_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.fields_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.fields_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        btn_add_block = QPushButton(self.ui("Add Block"))
        btn_rename_block = QPushButton(self.ui("Rename Block"))
        btn_remove_block = QPushButton(self.ui("Remove Block"))
        btn_add_field = QPushButton(self.ui("Add Field"))
        btn_remove_field = QPushButton(self.ui("Remove Selected"))
        btn_ok = QPushButton(self.ui("OK"))
        btn_cancel = QPushButton(self.ui("Cancel"))

        btn_add_block.clicked.connect(self.add_block)
        btn_rename_block.clicked.connect(self.rename_block)
        btn_remove_block.clicked.connect(self.remove_block)
        btn_add_field.clicked.connect(self.add_field)
        btn_remove_field.clicked.connect(self.remove_field)
        btn_ok.clicked.connect(self.accept_dialog)
        btn_cancel.clicked.connect(self.reject)

        left = QVBoxLayout()
        left.addWidget(QLabel(self.ui("Scenario Dates")))
        left.addWidget(self.block_list)
        left.addWidget(btn_add_block)
        left.addWidget(btn_rename_block)
        left.addWidget(btn_remove_block)

        right = QVBoxLayout()
        right.addWidget(QLabel(self.ui("Entries")))
        right.addWidget(self.fields_table)
        tools = QHBoxLayout()
        tools.addWidget(btn_add_field)
        tools.addWidget(btn_remove_field)
        right.addLayout(tools)

        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(btn_ok)
        bottom.addWidget(btn_cancel)

        main = QVBoxLayout(self)
        content = QHBoxLayout()
        content.addLayout(left, 1)
        content.addLayout(right, 3)
        main.addLayout(content)
        main.addLayout(bottom)

        for date in self.data:
            self.block_list.addItem(date)
        if self.block_list.count():
            self.block_list.setCurrentRow(0)

    def current_block(self) -> str | None:
        item = self.block_list.currentItem()
        return item.text() if item else None

    def save_current_block(self, name=None):
        name = name or self.current_block()
        if name is None or name not in self.data:
            return True
        try:
            self.data[name] = _entries(self.fields_table)
            return True
        except ValueError as exc:
            QMessageBox.warning(self, self.ui("Invalid scenario"), self.ui(exc))
            return False

    def _valid_date(self, name, previous=None):
        try:
            day = scenario_date(name)
            if any(scenario_date(d) == day for d in self.data if d != previous):
                raise ValueError("This date already exists.")
            return True
        except ValueError as exc:
            QMessageBox.warning(self, self.ui("Invalid scenario date"), self.ui(exc))
            return False

    def load_block(self, name: str):
        self.fields_table.setRowCount(0)
        for key, value in self.data.get(name, {}).items():
            row = self.fields_table.rowCount()
            self.fields_table.insertRow(row)
            self.fields_table.setItem(row, 0, QTableWidgetItem(str(key)))
            self.fields_table.setItem(row, 1, QTableWidgetItem(_display(value)))

    def on_block_changed(self, current: QListWidgetItem | None, previous: QListWidgetItem | None):
        if previous is not None and not self.save_current_block(previous.text()):
            with QSignalBlocker(self.block_list):
                self.block_list.setCurrentItem(previous)
            return
        if current is not None:
            self.load_block(current.text())
        else:
            self.fields_table.setRowCount(0)

    def add_block(self):
        name, ok = QInputDialog.getText(self, self.ui("New Scenario Block"), self.ui("Date (e.g. 1940.1.1):"))
        name = name.strip()
        if not ok or not name:
            return
        if not self._valid_date(name) or not self.save_current_block():
            return
        self.data[name] = OrderedDict()
        self.block_list.addItem(name)
        self.block_list.setCurrentRow(self.block_list.count() - 1)

    def rename_block(self):
        old_name = self.current_block()
        if not old_name:
            return
        new_name, ok = QInputDialog.getText(self, self.ui("Rename Scenario Block"), self.ui("New date:"), text=old_name)
        new_name = new_name.strip()
        if not ok or not new_name:
            return
        if not self._valid_date(new_name, old_name) or not self.save_current_block():
            return
        new_data = OrderedDict()
        for key, value in self.data.items():
            new_data[new_name if key == old_name else key] = value
        self.data = new_data
        current_row = self.block_list.currentRow()
        self.block_list.item(current_row).setText(new_name)

    def remove_block(self):
        row = self.block_list.currentRow()
        if row < 0:
            return
        name = self.block_list.item(row).text()
        if QMessageBox.question(self, self.ui("Remove Block"), self.ui("Remove the scenario for {}?", name)) != QMessageBox.StandardButton.Yes:
            return
        self.data.pop(name, None)
        with QSignalBlocker(self.block_list):
            self.block_list.takeItem(row)
            self.block_list.setCurrentRow(min(row, self.block_list.count() - 1))
        self.load_block(self.current_block())

    def add_field(self):
        if not self.current_block():
            QMessageBox.information(self, self.ui("No date"), self.ui("Add a scenario date first."))
            return
        row = self.fields_table.rowCount()
        self.fields_table.insertRow(row)
        self.fields_table.setItem(row, 0, QTableWidgetItem(""))
        self.fields_table.setItem(row, 1, QTableWidgetItem(""))

    def remove_field(self):
        rows = sorted({idx.row() for idx in self.fields_table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.fields_table.removeRow(row)

    def accept_dialog(self):
        if self.save_current_block():
            self.accept()

    def get_data(self) -> OrderedDict:
        return self.data
