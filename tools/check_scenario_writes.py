"""Recreate three known reference states in a temporary external mod and check real start saves."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hoi3_province_editor.project import Hoi3Project
from tools.check_reference import compare_save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("saves", type=Path, nargs="+")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        target = root / "probe"
        target.mkdir()
        definition = root / "probe.mod"
        definition.write_text('name="Probe"\npath="probe"\n', encoding="utf-8")
        project = Hoi3Project()
        changes = [(1861, None, "industry", "7"), (2197, "1943.2.1", "coastal_fort", "1"),
                   (10002, "1938.9.1", "add_core", ["SPR"])]
        original = {}

        def reload():
            project.load(args.game, definition)
            records = {r.numeric_id: r for r in project.provinces if not r.exclusion_reason}
            subset = {n: records[n] for n, *_ in changes}
            for record in subset.values():
                if not record.effective_write_path.resolve().is_relative_to(target):
                    raise RuntimeError("The test write target must be inside the temporary mod")
            return subset

        for restore in (False, True):
            rows = reload()
            for number, day, key, probe in changes:
                record = rows[number]
                mapping = record.scenario_blocks[day] if day else record.base_fields
                if not restore:
                    original[number] = (mapping[key], record.source_bytes)
                    if mapping[key] == probe:
                        raise ValueError(f"{number} already contains the test value")
                    mapping[key] = probe
                else:
                    if mapping[key] != probe:
                        raise ValueError(f"{number} did not retain the edit")
                    mapping[key] = original[number][0]
                if day:
                    record.refresh_scenario_dirty()
                else:
                    record.refresh_base_dirty_key(key)
            project.save_all()
        rows = reload()
        for number, record in rows.items():
            if not record.has_mod_override or record.source_bytes != original[number][1]:
                raise ValueError(f"{number} did not restore byte for byte")
        print("Temporary mod: all three changes persisted and restored byte for byte.")
        return int(bool(sum(compare_save(path, rows) for path in args.saves)))


if __name__ == "__main__":
    raise SystemExit(main())
