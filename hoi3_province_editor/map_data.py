"""Read the effective HOI3 map. A pixel with ID 0 is never selectable."""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
from .qt import QImage

from .i18n import Message
from .models import ProvinceRecord
from .parsers import decode_text, strip_comment
from .storage import checked_path
from .validators import validate_field


def band_limits(field):
    """Upper bounds for the first four positive bands. The fifth is open."""
    return (2, 4, 6, 8) if field == "infra" else (1, 3, 5, 10)


def band_label(field, band):
    bounds = (0, *band_limits(field))
    low = bounds[band - 1]
    if field == "infra":  # Infrastructure is always an integer.
        return f"{low + 1} – {bounds[band]}" if band < 5 else f"≥ {low + 1}"
    return f"{low} < x ≤ {bounds[band]}" if band < 5 else f"x > {low}"


def _resolve(project, name):
    relative = Path(name)
    if not name or relative.anchor or ".." in relative.parts:
        raise ValueError(Message("Invalid map filename {}", name))
    roots = (project.mod_root,) if project.classic_map_mod else (project.mod_root, project.tfh_root, project.base_root)
    for root in roots:
        if root:
            path = checked_path(root, Path("map") / relative)
            if path.is_file():
                return path
    raise ValueError(Message("Missing map file {}", name))


def _settings(project):
    path = _resolve(project, "default.map")
    lines = decode_text(path.read_bytes())[0].splitlines()
    text = "\n".join(strip_comment(line) for line in lines)
    sea = re.search(r"(?m)^sea_starts\s*=\s*\{([^}]*)\}", text)
    if not sea or not re.fullmatch(r"[0-9\s]*", sea[1]):
        raise ValueError(Message("Expected a sea_starts ID list in {}", path))

    def asset(key, default):
        match = re.search(r'(?m)^' + key + r'\s*=\s*(?:"([^"]+)"|([^\s"]+))\s*$', text)
        return _resolve(project, (match[1] or match[2]) if match else default)

    return (path, asset("definitions", "definition.csv"), asset("provinces", "provinces.bmp"),
            set(map(int, sea[1].split())))


def _colours(path):
    # A direct RGB lookup is temporary. Keep the much smaller uint16 ID raster.
    lookup = np.zeros(1 << 24, dtype=np.uint16)
    seen = set()
    for line, raw in enumerate(decode_text(path.read_bytes())[0].splitlines(), 1):
        fields = raw.split(";", 4)
        head = fields[0].strip()
        if not head or head.lower() == "province" or head.startswith("#"):
            continue  # TFH includes unused colours with no province ID.
        try:
            number, r, g, b = map(int, fields[:4])
            if not (0 < number <= 65535 and all(0 <= c <= 255 for c in (r, g, b))):
                raise ValueError
        except ValueError:
            raise ValueError(Message("Invalid map definition in {} at line {}", path, line)) from None
        rgb = r << 16 | g << 8 | b
        if lookup[rgb] or number in seen:
            raise ValueError(Message("Duplicate ID or colour in {} at line {}", path, line))
        seen.add(number)
        lookup[rgb] = number
    if not seen:
        raise ValueError(Message("No province definitions in {}", path))
    return lookup


def _index(ids):
    # Use the middle of a widest horizontal run. A bounding-box centre can be
    # outside the province, e.g. for an island chain or a crescent-shaped coast.
    edges = np.empty_like(ids, dtype=bool)
    edges[:, 0] = True
    edges[:, 1:] = ids[:, 1:] != ids[:, :-1]
    starts = np.flatnonzero(edges)
    widths = np.diff(starts, append=ids.size)
    numbers = ids.ravel()[starts]
    longest = np.zeros(65536, dtype=np.int32)
    np.maximum.at(longest, numbers, widths)
    best = (widths == longest[numbers]) & (numbers != 0)
    y, x = np.divmod(starts[best] + widths[best] // 2, ids.shape[1])
    centres = {int(n): (int(a), int(b)) for n, a, b in zip(numbers[best], x, y)}
    edges[:, 0] = False
    edges[1:] |= ids[1:] != ids[:-1]
    return centres, edges


@dataclass
class ProvinceMap:
    paths: tuple[Path, Path, Path]
    ids: np.ndarray
    centres: dict[int, tuple[int, int]]
    edges: np.ndarray
    sea: set[int]
    records: dict[int, ProvinceRecord]
    conflicts: set[int]
    limits: dict[str, int]

    @classmethod
    def load(cls, project):
        config, definition, bitmap, sea = _settings(project)
        lookup = _colours(definition)
        image = QImage(str(bitmap)).convertToFormat(QImage.Format.Format_RGB32)
        if image.isNull():
            raise ValueError(Message("Cannot read province bitmap {}", bitmap))
        ptr = image.constBits()
        if hasattr(ptr, "setsize"):  # PySide returns an already sized memoryview.
            ptr.setsize(image.sizeInBytes())
        rgb = np.frombuffer(ptr, np.uint32).reshape(image.height(), image.width())
        # HOI3 stores north at the bottom of the decoded bitmap.
        ids = lookup[rgb[::-1] & 0xFFFFFF]
        del rgb, ptr, image, lookup
        centres, edges = _index(ids)
        if not centres:
            raise ValueError(Message("No matching province colours in {}", bitmap))
        records = {r.numeric_id: r for r in project.provinces if not r.exclusion_reason
                   and r.numeric_id in centres and r.numeric_id not in sea}
        return cls((config, definition, bitmap), ids, centres, edges, sea, records,
                   set(project.conflicts), project.building_limits)

    def category(self, number, field) -> int | str:
        """Return a positive band number or a separate state such as zero or sea."""
        if not number:
            return "Unknown colour"
        if number in self.sea:
            return "Sea"
        if number in self.conflicts:
            return "ID conflict"
        record = self.records.get(number)
        if not record:
            return "No active file"
        raw = record.base_fields.get(field)
        if raw is None or raw == "":
            return "Missing field"
        if not validate_field(field, raw, limits=self.limits)[0]:
            return "Invalid value"
        value = float(raw)
        if value == 0:
            return "0"
        return 1 + bisect_left(band_limits(field), value)
