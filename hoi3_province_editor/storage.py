"""Preflight the whole batch, then replace individual files on their own volume."""
from __future__ import annotations

from .i18n import Message

from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import tempfile

from .models import ProvinceRecord, CountryTagRegistry
from .parsers import ProvinceDocument
from .validators import validate_record


@dataclass
class Change:
    record: ProvinceRecord
    target: Path
    original: bytes | None
    content: bytes


def checked_path(root: Path, relative: Path) -> Path:
    target = root / relative
    if (relative.is_absolute() or relative.drive or ".." in relative.parts
            or target.resolve() != target or not target.is_relative_to(root)):
        raise ValueError(Message("Unsafe destination {}", target))
    return target


def check_version(change: Change):
    source = change.record.sources[-1].file_path
    if source.read_bytes() != change.record.source_bytes:
        raise ValueError(Message("{} changed on disk. Reload before saving.", source))
    if change.original is None and change.target.exists():
        raise ValueError(Message("{} appeared on disk. Reload before saving.", change.target))


def prepare_change(root: Path, record: ProvinceRecord, registry: CountryTagRegistry,
                   limits: dict[str, int]) -> Change:
    if record.exclusion_reason:
        raise ValueError(record.exclusion_reason)
    target = checked_path(root, Path("history/provinces") / record.relative_path)
    if target != record.effective_write_path:
        raise ValueError("The destination does not belong to the active mod")
    if record.has_mod_override and record.sources[-1].file_path != target:
        raise ValueError("Existing mod source does not match the destination")
    validate_record(record, registry, limits)
    data = ProvinceDocument(record.source_bytes).render(
        record.base_fields, record.extra_fields, record.scenario_blocks
    )
    change = Change(record, target, record.source_bytes if record.has_mod_override else None, data)
    check_version(change)
    return change


def _stage(target: Path, data: bytes) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as handle:
        path = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except OSError:
            handle.close()
            path.unlink(missing_ok=True)
            raise
    return path


def commit_changes(root: Path, changes: list[Change]) -> Path | None:
    if not changes:
        return None
    staged = {}
    committed = []
    backup = None
    try:
        # Keep backups out of history/provinces, including for recursive game scanners.
        if any(c.original is not None for c in changes):
            parent = checked_path(root, Path(".province-editor-backups"))
            parent.mkdir(exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))
        for change in changes:
            if change.original is not None:
                saved = backup / change.record.relative_path
                saved = saved.with_suffix(saved.suffix + ".bak")
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_bytes(change.original)
            staged[change.target] = _stage(change.target, change.content)
        for change in changes:
            checked_path(root, change.target.relative_to(root))
            check_version(change)
            os.replace(staged[change.target], change.target)
            committed.append(change)
    except Exception as error:
        failed = []
        for change in reversed(committed):
            try:
                if change.target.read_bytes() != change.content:
                    raise OSError("File was modified during rollback")
                if change.original is None:
                    change.target.unlink()
                else:
                    staged[change.target] = _stage(change.target, change.original)
                    os.replace(staged[change.target], change.target)
            except OSError as exc:
                failed.append(f"{change.target} — {exc}")
        if failed:
            raise OSError(Message("Rollback incomplete. Backup folder: {}\n{}", backup, "\n".join(failed))) from error
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)
    return backup
