from __future__ import annotations

from .i18n import Message, diagnostic

from collections import OrderedDict
from datetime import date
import math
import re
from typing import Iterable

from .models import CountryTagRegistry, ProvinceRecord

TAG_RE = re.compile(r"[A-Z0-9]{3}")
KEY_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9.-]*")
NUMBER_RE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
BUILDINGS = {
    "industry", "infra", "anti_air", "air_base", "naval_base", "land_fort",
    "coastal_fort", "radar_station", "rocket_test", "nuclear_reactor",
}
NUMERIC_KEYS = BUILDINGS | {
    "points", "energy", "metal", "rare_materials", "crude_oil", "manpower",
    "leadership", "supplies", "fuel",
}
MULTI_KEYS = {"add_core", "remove_core"}
TAG_KEYS = {"owner", "controller"} | MULTI_KEYS


def scenario_date(text: str) -> date:
    if re.fullmatch(r"[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,2}", text):
        try:
            return date(*map(int, text.split(".")))
        except ValueError:
            pass
    raise ValueError(Message("Invalid scenario date {!r}. Use YYYY.M.D.", text))


def coerce_display_value(key: str, value: str):
    if key in MULTI_KEYS:
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    return value.strip()


def validate_field(key: str, value, registry: CountryTagRegistry | None = None,
                   limits: dict[str, int] | None = None) -> tuple[bool, str]:
    if value is None or value == "":
        return True, ""
    if not KEY_RE.fullmatch(key):
        return False, Message("Invalid field name {!r}", key)
    if key in TAG_KEYS:
        tags = value if key in MULTI_KEYS and isinstance(value, list) else [value]
        if not tags:
            return False, Message("Enter at least one country tag")
        for tag in tags:
            if not isinstance(tag, str) or not TAG_RE.fullmatch(tag):
                return False, Message("Invalid country tag {!r}", tag)
            if registry is not None and not registry.is_valid_tag(tag):
                return False, Message("Unknown country tag {}", tag)
    elif key in NUMERIC_KEYS or (limits and key in limits):
        text = str(value)
        if not NUMBER_RE.fullmatch(text) or not math.isfinite(float(text)):
            return False, Message("Expected a finite decimal number, got {!r}", text)
        number = float(text)
        if number < 0:
            return False, Message("Negative values are not supported")
        if (key in BUILDINGS or key == "points" or (limits and key in limits)) and not number.is_integer():
            return False, Message("Expected a whole number")
        if limits and key in limits and number > limits[key]:
            return False, Message("Maximum {} level is {}", key, limits[key])
    elif not isinstance(value, str) or any(c in value for c in '"\r\n\0'):
        return False, Message("Expected a single text value without embedded quotation marks")
    return True, ""


def record_issues(record: ProvinceRecord, registry: CountryTagRegistry,
                  limits: dict[str, int] | None = None) -> Iterable[str]:
    """The inspector and the pre-write check must agree on validation errors."""
    seen = set()
    for name in record.scenario_blocks:
        try:
            day = scenario_date(name)
        except ValueError as exc:
            yield diagnostic(exc)
            continue
        if day in seen:
            yield Message("Duplicate scenario date {}", name)
        seen.add(day)
    for section, entries in [("Province", record.base_fields), ("Extras", record.extra_fields),
                             *record.scenario_blocks.items()]:
        for key, value in entries.items():
            ok, reason = validate_field(key, value, registry, limits)
            if not ok or value in (None, ""):
                yield Message("{} / {} — {}", Message(section) if section in ("Province", "Extras") else section, key, reason or Message("Missing value"))


def validate_record(record: ProvinceRecord, registry: CountryTagRegistry,
                    limits: dict[str, int] | None = None) -> None:
    problem = next(iter(record_issues(record, registry, limits)), None)
    if problem:
        raise ValueError(problem)


def numeric_summary(records: Iterable[ProvinceRecord]) -> OrderedDict[str, float]:
    keys = [
        "points", "industry", "manpower", "leadership", "energy", "metal",
        "rare_materials", "crude_oil", "infra", "anti_air", "air_base",
        "naval_base", "land_fort", "coastal_fort",
    ]
    result: OrderedDict[str, float] = OrderedDict((key, 0.0) for key in keys)
    for record in records:
        if record.exclusion_reason:
            continue
        for key in keys:
            value = record.base_fields.get(key)
            if value in (None, ""):
                continue
            try:
                number = float(str(value))
                if math.isfinite(number):
                    result[key] += number
            except ValueError:
                pass
    return result
