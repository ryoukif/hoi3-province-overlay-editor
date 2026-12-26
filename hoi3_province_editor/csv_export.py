"""Write exactly the rows shown on one comparison tab, in their current order."""
from __future__ import annotations

import csv
from dataclasses import fields
from decimal import Decimal
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .bulk import number_text


def delimiter_char(text):
    if text == r"\t":
        return "\t"
    if len(text) != 1 or text == '"' or (text != "\t" and not text.isprintable()):
        raise ValueError("Choose one printable separator other than a double quote, or use \\t.")
    return text


def _cell(value):
    if isinstance(value, Decimal):
        return number_text(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        # Keep spreadsheet applications from evaluating text from mods as formulas.
        return "'" + value
    return value


def write_report(project, destination, rows, *, key, baseline, language, delimiter=";"):
    """Never export to a game or active mod directory. Replace the target only on success."""
    delim = delimiter_char(delimiter)
    path = Path(destination)
    if path.suffix.lower() != ".csv":
        raise ValueError("Choose a file with the .csv extension.")
    if not rows:
        raise ValueError("No rows to export.")
    for root in (project.game_root, project.mod_root):
        if root and (path.resolve().is_relative_to(root) or path.parent.resolve().is_relative_to(root)):
            raise ValueError("Choose an export folder outside the game and active mod.")
    names = [field.name for field in fields(rows[0])]
    temp = None
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8-sig",
                                newline="", delete=False) as handle:
            temp = Path(handle.name)
            writer = csv.writer(handle, delimiter=delim, quoting=csv.QUOTE_MINIMAL)
            writer.writerow(["field", "baseline", "language", *names])
            for row in rows:
                writer.writerow([key, baseline, language, *(_cell(getattr(row, n)) for n in names)])
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return len(rows)
