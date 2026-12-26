"""Modeless map sharing the table's selection, preview and edit history."""
from __future__ import annotations

from PyQt6.QtCore import QItemSelectionModel, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from .details import ElidedLabel
from .dialogs import fit_dialog
from .map_canvas import MapCanvas, PALETTE
from .map_data import band_label
from .style import EDITOR_STYLE


LAYERS = ("infra", "industry", "energy", "metal", "rare_materials", "crude_oil")


class ProvinceMapDialog(QDialog):
    def __init__(self, editor, data):
        super().__init__(editor)
        self.editor = editor
        self.ui = editor.ui
        self.data = data
        self.canvas = MapCanvas(data)
        self._picking = False
        self._hover = -1
        self._selected = set()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.setObjectName("editor")
        self.setStyleSheet(EDITOR_STYLE)
        fit_dialog(self, 1140, 670)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.layer = QComboBox()
        for key in LAYERS:
            self.layer.addItem("", key)
        self.layer.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        controls.addWidget(self.layer)
        controls.addSpacing(6)

        # On narrow screens Qt moves navigation actions into a chevron menu.
        navigation = QToolBar()
        navigation.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        controls.addWidget(navigation, 1)
        self.minus = navigation.addAction("−", lambda: self.canvas.zoom(1 / 1.5))
        zoom = QLabel()
        zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        zoom.setMinimumWidth(zoom.fontMetrics().horizontalAdvance("1600%"))
        self.canvas.zoomed.connect(zoom.setText)
        navigation.addWidget(zoom)
        self.plus = navigation.addAction("+", lambda: self.canvas.zoom(1.5))
        self.fit = navigation.addAction("", self.canvas.fit)
        self.locate = navigation.addAction("", self._locate)
        self.edit = QToolButton()
        self.edit.clicked.connect(self._edit)
        controls.addWidget(self.edit)
        self.edit.setObjectName("saveButton")

        body = QHBoxLayout()
        layout.addLayout(body, 1)
        body.addWidget(self.canvas, 1)
        panel = QWidget()
        panel.setObjectName("details")
        legend = QGridLayout(panel)
        legend.setContentsMargins(14, 14, 14, 14)
        legend.setHorizontalSpacing(10)
        legend.setVerticalSpacing(7)
        self.heading = QLabel()
        self.heading.setObjectName("totals")
        legend.addWidget(self.heading, 0, 0, 1, 3)
        self.labels = {}
        self.counts = {}
        for i, (name, colour) in enumerate(PALETTE.items(), 1):
            swatch = QLabel()
            swatch.setFixedSize(14, 14)
            swatch.setStyleSheet(f"background: {colour}; border: 1px solid #71869a; border-radius: 3px")
            legend.addWidget(swatch, i, 0)
            self.labels[name] = QLabel()
            legend.addWidget(self.labels[name], i, 1)
            self.counts[name] = QLabel()
            self.counts[name].setObjectName("legend")
            legend.addWidget(self.counts[name], i, 2, Qt.AlignmentFlag.AlignRight)
        legend.setRowStretch(len(PALETTE) + 1, 1)
        self.legend = QScrollArea()
        self.legend.setWidget(panel)
        self.legend.setWidgetResizable(True)
        self.legend.setFrameShape(QScrollArea.Shape.NoFrame)
        self.legend.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body.addWidget(self.legend)
        self.status = ElidedLabel()
        self.status.setObjectName("totals")
        self.hint = ElidedLabel()
        self.hint.setObjectName("legend")
        footer = QHBoxLayout()
        layout.addLayout(footer)
        footer.addWidget(self.status, 1)
        for action in (editor.undo_action, editor.redo_action):
            tool = QToolButton()
            tool.setDefaultAction(action)
            tool.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            footer.addWidget(tool)
            self.addAction(action)
        layout.addWidget(self.hint)
        self.canvas.picked.connect(self.pick)
        self.canvas.hovered.connect(self._hovered)
        self.layer.currentIndexChanged.connect(self.refresh)
        self.retranslate()
        self._locate()
        self._connections = (
            (editor.table.selectionModel().selectionChanged, self.sync_selection),
            (editor.model.dataChanged, self.refresh),
        )
        for signal, slot in self._connections:
            signal.connect(slot)
        self.finished.connect(self._detach)

    def _detach(self):
        for signal, slot in self._connections:
            signal.disconnect(slot)
        self.editor.map_dialog = None

    def _layer_name(self, key):
        return self.ui("Infrastructure") if key == "infra" else self.ui.field(key)

    def retranslate(self):
        self.setWindowTitle(self.ui("Province map"))
        self.layer.setAccessibleName(self.ui("Map layer"))
        for index, key in enumerate(LAYERS):
            self.layer.setItemText(index, self._layer_name(key))
        self.minus.setToolTip(self.ui("Zoom out"))
        self.plus.setToolTip(self.ui("Zoom in"))
        self.fit.setText(self.ui("World"))
        self.locate.setText(self.ui("Locate"))
        self.edit.setText(self.ui("Bulk edit…"))
        self.edit.setShortcut("Ctrl+B")
        self.heading.setText(self.ui("All provinces · {}", len(self.data.centres)))
        self.heading.setToolTip("\n".join(map(str, self.data.paths)))
        self.refresh()

    def refresh(self):
        field = self.layer.currentData()
        counts = self.canvas.layer(field)
        for key, label in self.labels.items():
            label.setText(band_label(field, key) if isinstance(key, int) else self.ui(key))
        for name, label in self.counts.items():
            if name not in ("Unknown colour", "Selection"):
                label.setText(str(counts[name]))
        bar = self.legend.verticalScrollBar().sizeHint().width()
        self.legend.setFixedWidth(self.legend.widget().sizeHint().width() + bar)
        self.sync_selection(follow=False)
        self._hovered(self._hover)

    def _describe(self, number):
        key = self.layer.currentData()
        record = self.data.records.get(number)
        category = self.data.category(number, key)
        if record is None:
            return f"{number}  ·  {self.ui(category)}" if number else self.ui(category)
        name = record.display_name(self.editor.model.language)
        owner = record.base_fields.get("owner", "—")
        value = record.base_fields.get(key) or "—"
        suffix = " *" if record.is_dirty else ""
        if category == "Invalid value":
            suffix += "  ·  " + self.ui(category)
        if not self.editor.proxy.index_for(record).isValid():
            suffix += "  ·  " + self.ui("Hidden by table filters")
        return f"{number}  ·  {name}  ·  {owner}  ·  {self._layer_name(key)}  {value}{suffix}"

    def _hovered(self, number):
        self._hover = number
        self.hint.setText(self._describe(number) if number >= 0 else self.ui(
            "Drag to pan · Wheel to zoom · Ctrl+click for multiple provinces · Table filters apply"))

    def sync_selection(self, *args, follow=True):
        records = self.editor.selected_records()
        numbers = {r.numeric_id for r in records if self.data.records.get(r.numeric_id) is r}
        marker = ""
        if len(numbers) == 1:
            number = next(iter(numbers))
            record = self.data.records[number]
            value = record.base_fields.get(self.layer.currentData()) or "—"
            marker = f"{record.display_name(self.editor.model.language)}  ·  {value}"
            if follow and not self._picking and numbers != self._selected:
                self.canvas.locate(number)
        self._selected = numbers
        self.canvas.select(numbers, marker)
        self.locate.setEnabled(len(numbers) == 1)
        self.counts["Selection"].setText(str(len(numbers)))
        # A map edit must cover exactly the rows highlighted on the map.
        self.edit.setEnabled(bool(numbers) and len(numbers) == len(records)
                             and all(r.effective_write_path for r in records))
        if len(records) == len(numbers) == 1:
            text = self._describe(number)
        elif len(records) == 1:
            record = records[0]
            if record.exclusion_reason:
                reason = self.ui(record.exclusion_reason)
            elif record.numeric_id in self.data.sea:
                reason = self.ui("Sea")
            else:
                reason = self.ui("No matching map province")
            text = f"{record.province_id}  ·  {reason}"
        elif records:
            text = self.ui("{} selected in table · {} on map", len(records), len(numbers))
        else:
            text = self.ui("Select a province on the map or in the table.")
        if not self.editor.project.writable:
            text += "  ·  " + self.ui("Read only")
        self.status.setText(text)

    def _locate(self):
        if len(self._selected) == 1:
            self.canvas.locate(next(iter(self._selected)))

    def pick(self, number, toggle=False):
        if self.editor._loading_project:
            return
        record = self.data.records.get(number)
        table = self.editor.table
        selection = table.selectionModel()
        index = self.editor.proxy.index_for(record) if record else None
        if index is None or not index.isValid():
            if not toggle:
                selection.clear()
                self.status.setText(self._describe(number))
            return
        flags = QItemSelectionModel.SelectionFlag
        self._picking = True
        try:
            selection.setCurrentIndex(index, (flags.Toggle if toggle else flags.ClearAndSelect) | flags.Rows)
            table.scrollTo(index)
            self.sync_selection(follow=False)
        finally:
            self._picking = False

    def _edit(self):
        if not self.editor._loading_project and self.edit.isEnabled():
            self.editor.edit_selection(parent=self, field=self.layer.currentData())
