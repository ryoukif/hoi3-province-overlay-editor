"""Compare the active draft to complete base or base + TFH files by numeric ID."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite

from .parsers import KNOWN_KEYS
from .validators import NUMERIC_KEYS, NUMBER_RE, validate_field


@dataclass(frozen=True)
class Reference:
    source: str
    path: str
    fields: dict
    state: str = "ok"


@dataclass(frozen=True)
class ReferenceIndex:
    entries: dict[int, Reference]
    limits: dict[str, int]
    current_limits: dict[str, int]


def reference_index(project, baseline):
    """Resolve file replacement before looking for duplicates, across the entire project."""
    if baseline not in ("base", "tfh"):
        raise ValueError("Invalid comparison baseline")
    candidates = defaultdict(list)
    result = {}
    for record in project.provinces:
        number = record.numeric_id
        layer = "tfh" if baseline == "tfh" and "tfh" in record.layer_base_fields else "base"
        if number is None or layer not in record.layer_base_fields:
            continue
        path = record.relative_path
        data = record.layer_base_fields[layer]
        if (path, layer) in project.layer_problems:
            state = "invalid_file"
        elif not (data or record.layer_extra_fields[layer] or record.layer_scenario_blocks[layer]):
            result[number] = Reference(layer, path.as_posix(), {}, "empty_file")
            continue
        else:
            state = "ok"
        candidates[number].append(Reference(layer, path.as_posix(), data, state))
    for number, matches in candidates.items():
        if len(matches) == 1:
            result[number] = matches[0]
        else:
            result[number] = Reference("|".join(r.source for r in matches),
                                       "\n".join(r.path for r in matches), {}, "conflict")
    return ReferenceIndex(result, project.layer_limits.get(baseline, {}), project.building_limits)


@dataclass(frozen=True)
class ProvinceRow:
    province_id: int
    name: str
    name_language: str
    owner: str
    reference_owner: str
    reference_value: Decimal | None
    current_value: Decimal | None
    delta: Decimal | None
    reference_state: str
    current_state: str
    reference_source: str
    current_source: str
    reference_path: str
    current_path: str
    unsaved: bool

    @property
    def category(self):
        if self.reference_state == "conflict":
            return "conflict"
        if self.reference_state.startswith("invalid") or self.current_state.startswith("invalid"):
            return "invalid"
        if self.delta is None:
            return "missing"
        return "changed" if self.delta else "unchanged"


@dataclass(frozen=True)
class ExcludedRow:
    path: str
    province_id: int | None
    name: str
    name_language: str
    current_source: str
    reason: str


@dataclass(frozen=True)
class Totals:
    owner: str
    provinces: int
    reference_value: Decimal | None
    current_value: Decimal | None
    delta: Decimal | None
    pairs: int
    missing: int
    conflicts: int
    invalid: int


def _sum(values):
    present = [v for v in values if v is not None]
    return sum(present, Decimal(0)) if present else None


def totals(rows, owner=""):
    """Individual totals use available values, delta uses only comparable pairs."""
    return Totals(owner, len(rows), _sum(r.reference_value for r in rows),
                  _sum(r.current_value for r in rows), _sum(r.delta for r in rows),
                  sum(r.delta is not None for r in rows),
                  sum(r.category == "missing" for r in rows),
                  sum(r.category == "conflict" for r in rows),
                  sum(r.category == "invalid" for r in rows))


def by_owner(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row.owner].append(row)
    return tuple(totals(groups[owner], owner) for owner in sorted(groups))


def _metric(fields, key, limits):
    if key not in fields:
        return None, "missing_field"
    text = str(fields[key])
    if not NUMBER_RE.fullmatch(text) or not isfinite(float(text)):
        return None, "invalid_value"
    valid, _ = validate_field(key, text, limits=limits)
    # Keep parseable numeric entries in the column sums, just as the editor does.
    return Decimal(text), "ok" if valid else "invalid_value"


def compare(records, key, references, language):
    if key not in NUMERIC_KEYS & KNOWN_KEYS:
        raise ValueError("Invalid comparison field")
    rows, excluded = [], []
    absent = Reference("", "", {}, "missing_file")
    seen = set()
    for record in records:
        number = record.numeric_id
        path = record.relative_path.as_posix()
        source = record.sources[-1].layer_name if record.sources else ""
        name = record.display_name(language)
        name_language = language if record.localised_names.get(language) else (
            "english" if record.localised_names.get("english") else "filename"
        )
        if record.exclusion_reason or number is None:
            excluded.append(ExcludedRow(path, number, name, name_language, source,
                                        record.exclusion_reason or "Missing numeric province ID"))
            continue
        if number in seen:
            raise ValueError("Duplicate active province ID")
        seen.add(number)
        ref = references.entries.get(number, absent)
        before, ref_state = (_metric(ref.fields, key, references.limits)
                             if ref.state == "ok" else (None, ref.state))
        after, state = _metric(record.base_fields, key, references.current_limits)
        delta = after - before if ref_state == state == "ok" else None
        rows.append(ProvinceRow(number, name, name_language, record.base_fields.get("owner", ""),
                                ref.fields.get("owner", ""), before, after, delta, ref_state, state,
                                ref.source, source, ref.path, path, record.is_dirty))
    return tuple(rows), tuple(excluded)
