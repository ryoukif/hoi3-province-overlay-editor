"""Read-only comparison of local game data, installed mods and optional start saves."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hoi3_province_editor.history import fields_at
from hoi3_province_editor.validators import BUILDINGS, scenario_date
from hoi3_province_editor.parsers import ProvinceDocument
from hoi3_province_editor.project import Hoi3Project
from hoi3_province_editor.validators import numeric_summary, validate_record


RESOURCES = ("energy", "metal", "rare_materials", "crude_oil")
SCALARS = ("manpower", "leadership", "points")
LEVELS = sorted(BUILDINGS)
TAGS = ("owner", "controller")


def save_fields(block):
    """Match only province fields, never resource pools or current building damage."""
    flat = dict(re.findall(r'(?m)^\t(\w+)="?([-\w.]+)', block))
    levels = {k: float(v) for k, v in re.findall(
        r"(?m)^\t(\w+)=\s*\{\s*[\d.]+\s+([\d.]+)\s*\}", block)}
    resource = re.search(r"(?ms)^\tmax_producing=\s*\{(.*?)^\t\}", block)
    production = dict(re.findall(r"(\w+)=([\d.]+)", resource[1])) if resource else {}
    return {
        **{k: flat.get(k, "") for k in TAGS},
        "add_core": sorted(set(re.findall(r'(?m)^\tcore="(\w+)"', block))),
        **{k: float(flat.get(k, 0)) for k in SCALARS},
        **{k: levels.get(k, 0.0) for k in LEVELS},
        **{k: float(production.get(k, 0)) for k in RESOURCES},
    }


def differences(record, day, actual):
    fields = fields_at(record, day)
    result = {}
    for key, value in actual.items():
        if key == "add_core":
            expected = sorted(fields[key])
        elif key in TAGS:
            expected = fields.get(key, "")
        else:
            expected = float(fields.get(key, 0))
        if value != expected:
            result[key] = (expected, value)
    return result


def compare_save(path, active, conflicts=None, detail=False):
    text = path.read_bytes().decode("latin-1").replace("\r\n", "\n")
    stamp = re.search(r'(?m)^date="(\d+\.\d+\.\d+)\.(\d+)"', text)
    if not stamp:
        raise ValueError(f"{path.name} is not a plain-text dated start save.")
    day = scenario_date(stamp[1])
    conflicts = conflicts or {}
    found = set()
    diff = Counter()
    examples = []
    # Leader IDs also start at column zero, but their opening brace is indented.
    for match in re.finditer(r"(?ms)^(\d+)=\n\{\n(.*?)^\}", text):
        number, block = int(match[1]), match[2]
        if number in conflicts and detail:
            observed = save_fields(block)
            for candidate in conflicts[number]:
                print(f"  {candidate.relative_path}: {differences(candidate, day, observed) or 'match'}")
        if number not in active:
            continue
        if number in found:
            raise ValueError(f"Multiple top-level blocks for province {number}")
        found.add(number)
        changes = differences(active[number], day, save_fields(block))
        diff.update(changes.keys())
        if changes and (detail or len(examples) < 5):
            examples.append((number, changes))
    if not found:
        raise ValueError("No matching province blocks in save")
    missing = len(active) - len(found)
    print(f"{path.name} ({day}) matched={len(found)} missing={missing} "
          f"differences={dict(diff)} samples(editor/save)={examples}")
    return missing + sum(diff.values())


def audit(project):
    active = {}
    locked = Counter()
    invalid = []
    for row in project.provinces:
        if row.exclusion_reason:
            locked[row.exclusion_reason] += 1
            if row.effective_write_path:
                raise RuntimeError(f"Excluded file is writable: {row.relative_path}")
            continue
        if row.numeric_id in active:
            raise RuntimeError(f"Duplicate active ID {row.numeric_id}")
        active[row.numeric_id] = row
        try:
            validate_record(row, project.country_registry, project.building_limits)
            doc = ProvinceDocument(row.source_bytes)
            data = doc.render(row.base_fields, row.extra_fields, row.scenario_blocks)
            if data != row.source_bytes:
                raise ValueError("An unedited file changed during round-trip")
        except ValueError as exc:
            invalid.append((str(row.relative_path), str(exc)))
    total = numeric_summary(active.values())
    label = project.mod_root.name if project.mod_root else "Base + TFH"
    print(f"{label}: paths={len(project.provinces)} active={len(active)} "
          f"conflicting IDs={sorted(project.conflicts)} empty={locked['Empty override']} "
          f"other exclusions={sum(locked.values()) - locked['Empty override'] - sum(map(len, project.conflicts.values()))} "
          f"English names={sum(bool(x.localised_names.get('english')) for x in active.values())} "
          f"IC={total['industry']:g} energy={total['energy']:.3f} errors={len(invalid)}")
    if invalid:
        print(invalid[:10])
    return active, len(invalid)


def audit_map(project, active):
    """Report source IDs that cannot be selected and verify every computed target."""
    from hoi3_province_editor.map_data import ProvinceMap

    data = ProvinceMap.load(project)
    for n, (x, y) in data.centres.items():
        if data.ids[y, x] != n:
            raise RuntimeError(f"Map centre for {n} hits a different province")
    for n, record in data.records.items():
        if active.get(n) is not record or n in data.sea or n in project.conflicts:
            raise RuntimeError(f"Invalid record on map: {n}")
    missing = sorted(active.keys() - data.records.keys())
    print(f"  bitmap={data.paths[2]} IDs={len(data.centres)} land records={len(data.records)} "
          f"sea={len(data.centres.keys() & data.sea)} unknown pixels={int((data.ids == 0).sum())} "
          f"active without selectable map area={len(missing)} {missing[:20]}")
    return len(missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    mods = parser.add_mutually_exclusive_group()
    mods.add_argument("--all-mods", action="store_true", help="Check descriptors in tfh/mod and mod")
    mods.add_argument("--mod", type=Path, help="Compare saves with this mod rather than base + TFH")
    parser.add_argument("--details", action="store_true", help="List all mismatches and candidate files for conflicting IDs")
    parser.add_argument("--map", action="store_true", help="Check map centres and report unselectable active IDs")
    parser.add_argument("--strict", action="store_true", help="Fail on save differences or active IDs missing from a checked map")
    parser.add_argument("--save", action="append", type=Path, default=[])
    args = parser.parse_args()
    project = Hoi3Project()
    project.load(args.game, args.mod)
    def check_project():
        active, errors = audit(project)
        if args.map:
            missing = audit_map(project, active)
            if args.strict:
                errors += missing
        return active, errors

    active, errors = check_project()
    for path in args.save:
        count = compare_save(path, active, project.conflicts, args.details)
        if args.strict:
            errors += count
    if args.all_mods:
        for folder in (args.game / "tfh/mod", args.game / "mod"):
            for path in sorted(folder.glob("*.mod")):
                try:
                    project.load_mod(path)
                    _, count = check_project()
                    errors += count
                except (OSError, ValueError) as exc:
                    print(f"{path.name}: {exc}", file=sys.stderr)
                    errors += 1
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
