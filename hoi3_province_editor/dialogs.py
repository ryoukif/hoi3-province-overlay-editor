from __future__ import annotations

from collections import OrderedDict

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QHeaderView, QTableWidgetItem, QListWidget, QListWidgetItem, QLabel,
    QInputDialog, QMessageBox, QAbstractItemView
)


class KeyValueDialog(QDialog):
    def __init__(self, title: str, data: OrderedDict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 520)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Key", "Value"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        btn_add = QPushButton("Add")
        btn_remove = QPushButton("Remove Selected")
        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Cancel")
        btn_add.clicked.connect(self.add_row)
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
                self.add_row(str(key), str(value))

    def add_row(self, key: str = "", value: str = ""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(key))
        self.table.setItem(row, 1, QTableWidgetItem(value))

    def remove_selected_rows(self):
        rows = sorted({idx.row() for idx in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)

    def get_data(self) -> OrderedDict[str, str]:
        data: OrderedDict[str, str] = OrderedDict()
        for row in range(self.table.rowCount()):
            key_item = self.table.item(row, 0)
            val_item = self.table.item(row, 1)
            key = key_item.text().strip() if key_item else ""
            val = val_item.text().strip() if val_item else ""
            if key:
                data[key] = val
        return data


class ScenarioDialog(QDialog):
    def __init__(self, scenario_data: OrderedDict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scenario Blocks")
        self.resize(960, 560)
        self.data = OrderedDict((k, OrderedDict(v)) for k, v in (scenario_data or OrderedDict()).items())

        self.block_list = QListWidget()
        self.block_list.currentItemChanged.connect(self.on_block_changed)

        self.fields_table = QTableWidget(0, 2)
        self.fields_table.setHorizontalHeaderLabels(["Key", "Value"])
        self.fields_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.fields_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.fields_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        btn_add_block = QPushButton("Add Block")
        btn_rename_block = QPushButton("Rename Block")
        btn_remove_block = QPushButton("Remove Block")
        btn_add_field = QPushButton("Add Field")
        btn_remove_field = QPushButton("Remove Selected")
        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Cancel")

        btn_add_block.clicked.connect(self.add_block)
        btn_rename_block.clicked.connect(self.rename_block)
        btn_remove_block.clicked.connect(self.remove_block)
        btn_add_field.clicked.connect(self.add_field)
        btn_remove_field.clicked.connect(self.remove_field)
        btn_ok.clicked.connect(self.accept_dialog)
        btn_cancel.clicked.connect(self.reject)

        left = QVBoxLayout()
        left.addWidget(QLabel("Scenario Dates"))
        left.addWidget(self.block_list)
        left.addWidget(btn_add_block)
        left.addWidget(btn_rename_block)
        left.addWidget(btn_remove_block)

        right = QVBoxLayout()
        right.addWidget(QLabel("Entries"))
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

    def save_current_block(self):
        name = self.current_block()
        if not name:
            return
        block = OrderedDict()
        for row in range(self.fields_table.rowCount()):
            k_item = self.fields_table.item(row, 0)
            v_item = self.fields_table.item(row, 1)
            key = k_item.text().strip() if k_item else ""
            val = v_item.text().strip() if v_item else ""
            if key:
                block[key] = val
        self.data[name] = block

    def load_block(self, name: str):
        self.fields_table.setRowCount(0)
        for key, value in self.data.get(name, {}).items():
            row = self.fields_table.rowCount()
            self.fields_table.insertRow(row)
            self.fields_table.setItem(row, 0, QTableWidgetItem(str(key)))
            self.fields_table.setItem(row, 1, QTableWidgetItem(str(value)))

    def on_block_changed(self, current: QListWidgetItem | None, previous: QListWidgetItem | None):
        if previous is not None:
            self.save_current_block()
        if current is not None:
            self.load_block(current.text())
        else:
            self.fields_table.setRowCount(0)

    def add_block(self):
        name, ok = QInputDialog.getText(self, "New Scenario Block", "Date (e.g. 1940.1.1):")
        name = name.strip()
        if not ok or not name:
            return
        if name in self.data:
            QMessageBox.warning(self, "Exists", "Scenario block already exists.")
            return
        self.save_current_block()
        self.data[name] = OrderedDict()
        self.block_list.addItem(name)
        self.block_list.setCurrentRow(self.block_list.count() - 1)

    def rename_block(self):
        old_name = self.current_block()
        if not old_name:
            return
        new_name, ok = QInputDialog.getText(self, "Rename Scenario Block", "New date:", text=old_name)
        new_name = new_name.strip()
        if not ok or not new_name:
            return
        if new_name != old_name and new_name in self.data:
            QMessageBox.warning(self, "Exists", "Scenario block already exists.")
            return
        self.save_current_block()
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
        if QMessageBox.question(self, "Remove Block", f"Scenario block '{name}' entfernen?") != QMessageBox.StandardButton.Yes:
            return
        self.data.pop(name, None)
        self.block_list.takeItem(row)
        if self.block_list.count():
            self.block_list.setCurrentRow(min(row, self.block_list.count() - 1))
        else:
            self.fields_table.setRowCount(0)

    def add_field(self):
        row = self.fields_table.rowCount()
        self.fields_table.insertRow(row)
        self.fields_table.setItem(row, 0, QTableWidgetItem(""))
        self.fields_table.setItem(row, 1, QTableWidgetItem(""))

    def remove_field(self):
        rows = sorted({idx.row() for idx in self.fields_table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.fields_table.removeRow(row)

    def accept_dialog(self):
        self.save_current_block()
        self.accept()

    def get_data(self) -> OrderedDict:
        return self.data
