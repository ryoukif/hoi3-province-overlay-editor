"""Plan numeric edits against exact province records without touching the project."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext

from .models import ProvinceRecord
from .parsers import KNOWN_KEYS
from .validators import BUILDINGS, NUMBER_RE, NUMERIC_KEYS, record_issues, validate_field


@dataclass(frozen=True)
class PreviewRow:
    record: ProvinceRecord
    before: str | None
    after: str | None
    reason: str = ""

    @property
    def category(self):
        if not self.reason:
            return "changes" if self.changed else "unchanged"
        if self.record.exclusion_reason or not self.record.effective_write_path:
            return "locked"
        return "missing" if self.reason == "Missing field" else "errors"

    @property
    def changed(self):
        return not self.reason and self.before != self.after


@dataclass(frozen=True)
class BulkPlan:
    key: str
    rows: tuple[PreviewRow, ...]
    before: Decimal
    after: Decimal

    @property
    def changes(self):
        return tuple(row for row in self.rows if row.changed)


def integer_field(key, project):
    return key in BUILDINGS or key == "points" or key in project.building_limits


def number_text(number):
    if not number:
        return "0"
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _result(value, operation, amount):
    if operation == "set":
        return amount
    if operation == "add":
        return value + amount
    if operation == "multiply":
        return value * amount
    return value * (100 + amount) / 100


def plan_bulk(project, records, key, operation, raw_amount, places=3):
    if key not in KNOWN_KEYS & NUMERIC_KEYS or operation not in {"set", "add", "multiply", "percent"}:
        raise ValueError("Invalid bulk operation")
    if not 0 <= places <= 6:
        raise ValueError("Invalid decimal precision")
    text = raw_amount.strip().replace(",", ".")
    if not NUMBER_RE.fullmatch(text):
        raise ValueError("Enter a decimal number.")
    amount = Decimal(text)
    digits = 0 if integer_field(key, project) else places
    quantum = Decimal(1).scaleb(-digits)
    rows = []
    total_before = total_after = Decimal(0)
    seen = set()
    with localcontext() as ctx:
        # Keep the product exact until the single, per-province rounding step.
        ctx.prec = max(40, len(text) + 32)
        for record in records:
            if record.relative_path in seen:
                continue
            seen.add(record.relative_path)
            before = record.base_fields.get(key)
            reason = record.exclusion_reason
            if not reason and not record.effective_write_path:
                reason = "Read only"
            if not reason:
                reason = next(record_issues(record, project.country_registry, project.building_limits), "")
            if not reason and before is None and operation != "set":
                reason = "Missing field"
            if reason:
                rows.append(PreviewRow(record, before, before, reason))
                continue

            ctx.prec = max(ctx.prec, len(text) + len(str(before)) + 16)
            value = Decimal(before) if before is not None else Decimal(0)
            try:
                result = _result(value, operation, amount)
                if result < 0:
                    reason = "Negative values are not supported"
                else:
                    rounded = value if result == value else result.quantize(quantum, rounding=ROUND_HALF_UP)
                    after = number_text(rounded)
                    _, reason = validate_field(key, after, project.country_registry, project.building_limits)
            except DecimalException:
                reason = "Result out of range"
            if reason:
                rows.append(PreviewRow(record, before, before, reason))
                continue
            total_before += value
            total_after += rounded
            if before is not None and value == rounded:
                after = before  # Preserve original spelling for a numeric no-op.
            rows.append(PreviewRow(record, before, after))
    return BulkPlan(key, tuple(rows), total_before, total_after)
