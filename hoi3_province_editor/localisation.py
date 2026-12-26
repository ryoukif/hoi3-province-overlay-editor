from __future__ import annotations

import csv
from pathlib import Path
import re
import unicodedata

from .parsers import decode_text

DEFAULT_LANGUAGE = "english"
LANGUAGES = {"english": 1, "german": 3}


def searchable(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def load_names(roots: list[Path]) -> dict[int, dict[str, str]]:
    """Later layers override names by key. Empty translations fall back to English."""
    names = {}
    for root in roots:
        for path in sorted((root / "localisation").glob("*.csv")):
            data = path.read_bytes()
            if b"PROV" not in data.upper():
                continue
            for line in decode_text(data)[0].splitlines():
                if not line.upper().startswith("PROV"):
                    continue
                row = next(csv.reader([line], delimiter=";"))
                match = re.fullmatch(r"PROV([0-9]+)", row[0], re.IGNORECASE)
                if match:
                    values = {lang: row[col].strip() for lang, col in LANGUAGES.items()
                              if col < len(row) and row[col].strip()}
                    if values:
                        names[int(match[1])] = values
    return names
