"""Zoomable north-up raster, with the same transform for painting and picking."""
from __future__ import annotations

from collections import Counter
import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget


PALETTE = {
    5: "#ffac62", 4: "#f0d483", 3: "#89d1a2", 2: "#42a9a2", 1: "#397a97", "0": "#727996",
    "Missing field": "#445768", "Invalid value": "#e68bd6", "ID conflict": "#fe6469",
    "No active file": "#947565", "Sea": "#102c40", "Unknown colour": "#243643",
    "Selection": "#eefbff",
}
_SWATCHES = {key: i for i, key in enumerate(PALETTE)}
_COLOURS = [QColor(c) for c in PALETTE.values()]
_TABLE = [c.rgb() for c in _COLOURS] + [c.darker(148).rgb() for c in _COLOURS]


class MapCanvas(QWidget):
    picked = pyqtSignal(int, bool)
    hovered = pyqtSignal(int)
    zoomed = pyqtSignal(str)

    def __init__(self, data):
        super().__init__()
        self.data = data
        self.h, self.w = data.ids.shape
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setMinimumSize(220, 150)
        self._scale = 0.0  # Zero follows the window size.
        self._centre = QPointF(self.w / 2, self.h / 2)
        self._press = None
        self._drag = False
        self._image = QImage()
        self._selection = set()
        self._classes = np.zeros(65536, dtype=np.uint8)
        self._marker = ""

    def layer(self, key):
        classes = {n: self.data.category(n, key) for n in self.data.centres}
        self._classes[0] = _SWATCHES["Unknown colour"]
        for number, name in classes.items():
            self._classes[number] = _SWATCHES[name]
        self._render()
        return Counter(classes.values())

    def select(self, numbers, marker):
        self._marker = marker
        if numbers != self._selection:
            self._selection = numbers
            self._render()
        else:
            self.update()

    def _render(self):
        # A palette image needs one byte per pixel even with borders and selection.
        lookup = self._classes.copy()
        if self._selection:
            lookup[list(self._selection)] = _SWATCHES["Selection"]
        pixels = lookup[self.data.ids]
        np.add(pixels, len(_SWATCHES), out=pixels, where=self.data.edges)
        self._image = QImage(pixels.data, self.w, self.h, self.w, QImage.Format.Format_Indexed8).copy()
        self._image.setColorTable(_TABLE)
        self.update()

    @property
    def fit_scale(self):
        return min(self.width() / self.w, self.height() / self.h)

    @property
    def scale(self):
        return self._scale or self.fit_scale

    def _middle(self):
        return QPointF(self.width() / 2, self.height() / 2)

    def _map_point(self, pos):
        return self._centre + (QPointF(pos) - self._middle()) / self.scale

    def screen_point(self, number):
        x, y = self.data.centres[number]
        return self._middle() + (QPointF(x + .5, y + .5) - self._centre) * self.scale

    def province_at(self, pos):
        pt = self._map_point(pos)
        if 0 <= pt.x() < self.w and 0 <= pt.y() < self.h:
            return int(self.data.ids[math.floor(pt.y()), math.floor(pt.x())])
        return -1

    def _constrain(self):
        if self._scale <= self.fit_scale:
            self._scale = 0.0

        def clamp(value, size, viewport):
            half = min(size / 2, viewport / (2 * self.scale))
            return min(size - half, max(half, value))

        self._centre = QPointF(clamp(self._centre.x(), self.w, self.width()),
                               clamp(self._centre.y(), self.h, self.height()))
        self.zoomed.emit(f"{self.scale:.0%}")
        self.update()

    def fit(self):
        self._scale = 0.0
        self._constrain()

    def locate(self, number):
        x, y = self.data.centres[number]
        self._scale = max(self.scale, 3.0)
        self._centre = QPointF(x + .5, y + .5)
        self._constrain()

    def zoom(self, factor, anchor=None):
        if anchor is None:
            anchor = self._middle()
        before = self._map_point(anchor)
        self._scale = min(max(16.0, self.fit_scale * 4), max(self.fit_scale, self.scale * factor))
        self._centre += before - self._map_point(anchor)
        self._constrain()

    def resizeEvent(self, event):
        self._constrain()

    def wheelEvent(self, event):
        self.zoom(1.3 ** (event.angleDelta().y() / 120), event.position())
        self.hovered.emit(self.province_at(event.position()))
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = self._last = event.position()
            self._drag = False
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._press is not None:
            if (pos - self._press).manhattanLength() >= QApplication.startDragDistance():
                self._drag = True
            if self._drag:
                self._centre -= (pos - self._last) / self.scale
                self._last = pos
                self._constrain()
        self.hovered.emit(self.province_at(pos))

    def leaveEvent(self, event):
        self.hovered.emit(-1)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        pos = event.position()
        if not self._drag and (pos - self._press).manhattanLength() < QApplication.startDragDistance():
            number = self.province_at(pos)
            if number >= 0:
                self.picked.emit(number, bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier))
        self._press = None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#0c1721"))
        top = self._map_point(QPointF())
        view = QRectF(top.x(), top.y(), self.width() / self.scale, self.height() / self.scale)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.scale < 1)
        painter.drawImage(QRectF(self.rect()), self._image, view)
        if len(self._selection) == 1:
            point = self.screen_point(next(iter(self._selection)))
            if self.rect().contains(point.toPoint()):
                self._pin(painter, point)

    def _pin(self, painter, point):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = QColor("#081928")
        for colour, width in ((dark, 4), (QColor("white"), 2)):
            painter.setPen(QPen(colour, width))
            painter.drawEllipse(point, 9, 9)
        metrics = painter.fontMetrics()
        text = metrics.elidedText(self._marker, Qt.TextElideMode.ElideRight, self.width() - 24)
        w, h = metrics.horizontalAdvance(text) + 18, metrics.height() + 8
        x = max(3, min(self.width() - w - 3, point.x() - w / 2))
        y = point.y() - 15 - h if point.y() > h + 18 else point.y() + 15
        box = QRectF(x, y, w, h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dark)
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(QColor("white"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
