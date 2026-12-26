"""Read-only evaluation of province history at a scenario start date."""
from __future__ import annotations

from datetime import date

from .models import ProvinceRecord
from .validators import scenario_date


def fields_at(record: ProvinceRecord, day: date) -> dict:
    """Apply dated assignments up to and including day without changing editor data."""
    result = {}
    cores = []

    def apply(entries):
        if ("owner" in entries and "controller" not in entries
                and result.get("controller") == result.get("owner")):
            result["controller"] = entries["owner"]
        for key, value in entries.items():
            if key == "add_core":
                for tag in value:
                    if tag not in cores:
                        cores.append(tag)
            elif key == "remove_core":
                cores[:] = [tag for tag in cores if tag not in value]
            else:
                result[key] = value

    apply(record.base_fields)
    apply(record.extra_fields)
    dated = [(scenario_date(name), entries) for name, entries in record.scenario_blocks.items()]
    for when, entries in sorted(dated, key=lambda pair: pair[0]):
        if when > day:
            break
        apply(entries)
    result["add_core"] = cores
    return result
