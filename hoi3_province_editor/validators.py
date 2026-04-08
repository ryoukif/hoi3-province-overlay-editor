from __future__ import annotations

import re
from collections import OrderedDict
from typing import Iterable

from .models import CountryTagRegistry, ProvinceRecord


TAG_RE = re.compile(r"^[A-Z0-9]{3}$")

NUMERIC_KEYS = {
    "points", "energy", "metal", "rare_materials", "crude_oil",
    "industry", "manpower", "leadership", "infra", "anti_air",
    "air_base", "naval_base", "land_fort", "coastal_fort",
}
TAG_KEYS = {"owner", "controller", "add_core"}


def coerce_display_value(key: str, value: str):
    if key == "add_core":
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    return value.strip()


def validate_field(key: str, value, registry: CountryTagRegistry | None = None) -> tuple[bool, str]:
    if value is None or value == "":
        return True, ""

    if key == "add_core":
        tags = value if isinstance(value, list) else [str(value)]
        for tag in tags:
            if not TAG_RE.fullmatch(tag):
                return False, f"Ungültiger Tag: {tag}"
            if registry and not registry.is_valid_tag(tag):
                return False, f"Unbekannter Tag: {tag}"
        return True, ""

    if key in {"owner", "controller"}:
        text = str(value)
        if not TAG_RE.fullmatch(text):
            return False, f"Ungültiger Tag: {text}"
        if registry and not registry.is_valid_tag(text):
            return False, f"Unbekannter Tag: {text}"
        return True, ""

    if key in NUMERIC_KEYS:
        text = str(value)
        try:
            float(text)
        except ValueError:
            return False, f"Keine Zahl: {text}"
        return True, ""

    return True, ""


def numeric_summary(records: Iterable[ProvinceRecord]) -> OrderedDict[str, float]:
    keys = [
        "points", "industry", "manpower", "leadership", "energy", "metal",
        "rare_materials", "crude_oil", "infra", "anti_air", "air_base",
        "naval_base", "land_fort", "coastal_fort",
    ]
    result: OrderedDict[str, float] = OrderedDict((key, 0.0) for key in keys)
    for record in records:
        for key in keys:
            value = record.base_fields.get(key)
            if value in (None, ""):
                continue
            try:
                result[key] += float(str(value))
            except ValueError:
                pass
    return result
