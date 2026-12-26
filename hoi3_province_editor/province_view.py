"""One selection and one proxy for the fixed province column and scrolling fields."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QLineEdit, QStyledItemDelegate, QTableView


class CellDelegate(QStyledItemDelegate):
    pendingEdit = pyqtSignal()

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            editor.textEdited.connect(self.pendingEdit)
        return editor


class ProvinceView(QTableView):
    def __init__(self, proxy):
        super().__init__()
        self.setModel(proxy)
        self.setItemDelegate(CellDelegate(self))
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.frozen = QTableView(self)
        self.frozen.setModel(proxy)
        self.frozen.setSelectionModel(self.selectionModel())
        for view in (self, self.frozen):
            view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            view.setWordWrap(False)
            view.verticalHeader().hide()
            view.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            view.verticalHeader().setDefaultSectionSize(max(26, self.fontMetrics().height() + 8))
            view.horizontalHeader().setMinimumSectionSize(42)

        self.frozen.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.frozen.setFrameShape(QTableView.Shape.NoFrame)
        self.frozen.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.frozen.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for column in range(1, proxy.columnCount()):
            self.frozen.hideColumn(column)
        self.verticalScrollBar().valueChanged.connect(self.frozen.verticalScrollBar().setValue)
        self.frozen.verticalScrollBar().valueChanged.connect(self.verticalScrollBar().setValue)
        header = self.horizontalHeader()
        fixed = self.frozen.horizontalHeader()
        fixed.setSectionsClickable(True)
        fixed.sectionClicked.connect(self._sort_province)
        fixed.sectionResized.connect(self._resize_province)
        header.sectionResized.connect(self._sync_width)
        header.sortIndicatorChanged.connect(self._show_sort)
        header.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        self._show_sort(0, Qt.SortOrder.AscendingOrder)
        self.setSortingEnabled(True)
        self.frozen.show()

    def _sort_province(self, column):
        header = self.horizontalHeader()
        descending = (header.sortIndicatorSection() == 0
                      and header.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder)
        self.sortByColumn(0, Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder)

    def _show_sort(self, column, order):
        fixed = self.frozen.horizontalHeader()
        fixed.setSortIndicatorShown(column == 0)
        fixed.setSortIndicator(0, order)

    def _resize_province(self, column, old, width):
        self.setColumnWidth(0, width)

    def _sync_width(self, column, old, width):
        if column == 0:
            self._place_frozen()

    def _place_frozen(self):
        if not hasattr(self, "frozen"):
            return
        viewport = self.viewport().geometry()
        header = self.horizontalHeader()
        width = self.columnWidth(0)
        if self.isVisible() and viewport.width() > 300 and width > viewport.width() // 2:
            width = viewport.width() // 2
            self.setColumnWidth(0, width)
        self.frozen.setColumnWidth(0, width)
        self.frozen.horizontalHeader().setFixedHeight(header.height())
        self.frozen.setGeometry(viewport.x(), header.y(), width, header.height() + viewport.height())
        self.frozen.verticalScrollBar().setValue(self.verticalScrollBar().value())

    def updateGeometries(self):
        super().updateGeometries()
        self._place_frozen()

    def scrollTo(self, index, hint=QAbstractItemView.ScrollHint.EnsureVisible):
        # Keyboard navigation must never move the editor behind the pinned column.
        bar = self.horizontalScrollBar()
        previous = bar.value()
        super().scrollTo(index, hint)
        if index.column() == 0:
            bar.setValue(previous)
        elif index.isValid() and not self.isColumnHidden(index.column()):
            overlap = self.columnWidth(0) - self.visualRect(index).left()
            if overlap > 0:
                bar.setValue(bar.value() - overlap)
