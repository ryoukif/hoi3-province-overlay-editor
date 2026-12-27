"""Draw the editor's folded map icon at the native Windows icon sizes."""
import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF


def render(size: int) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.scale(size / 64, size / 64)
    painter.setBrush(QColor("#12293c"))
    painter.drawRoundedRect(1, 1, 62, 62, 13, 13)

    def shape(colour, *points):
        painter.setBrush(QColor(colour))
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))

    shape("#92e1c7", (8, 22), (22, 16), (22, 47), (8, 53))
    shape("#38a9a0", (24, 16), (39, 22), (39, 53), (24, 47))
    shape("#79d3b9", (41, 22), (56, 16), (56, 47), (41, 53))
    shape("#12293c", (25, 22), (51, 22), (38, 42))
    painter.drawEllipse(QPointF(38, 20), 13, 13)
    shape("#ffbe57", (28, 22), (48, 22), (38, 37))
    painter.drawEllipse(QPointF(38, 20), 10, 10)
    painter.setBrush(QColor("#12293c"))
    painter.drawEllipse(QPointF(38, 20), 4, 4)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError("Cannot encode Windows icon")
    return bytes(buffer.data())


def write_icon(path: Path):
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    data = bytearray()
    headers = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    for size in sizes:
        png = render(size)
        offset = 6 + 16 * len(sizes) + len(data)
        headers.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset))
        data.extend(png)
    path.write_bytes(headers + data)
