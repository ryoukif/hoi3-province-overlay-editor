"""Exercise TFH map clicks, preview, save, undo and reload in a disposable external mod."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from hoi3_province_editor.bulk_dialog import BulkDialog
from hoi3_province_editor.main_window import ProvinceEditorMainWindow


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def open_map(window, game, folder):
    check(window._open(game, folder.with_suffix(".mod")), "Project load cancelled")
    check(window.project.mod_root == folder, "Unexpected mod folder")
    for record in window.project.provinces:
        target = record.effective_write_path
        if target:
            check(target.resolve().is_relative_to(folder), "Target outside temporary mod")
    window.show_map()
    QApplication.processEvents()
    dialog = window.map_dialog
    check(dialog is not None, "Map did not open")
    dialog.layer.setCurrentIndex(dialog.layer.findData("energy"))
    return dialog


def exercise(window, game, folder):
    dialog = open_map(window, game, folder)
    window.txt_filter_owner.setText("GER")
    energy_column = next(i for i, (_, key, _) in enumerate(window.COLUMN_DEFS) if key == "energy")
    window.table.sortByColumn(energy_column, Qt.SortOrder.DescendingOrder)
    numbers = (1861, 1527)
    rows = {n: dialog.data.records[n] for n in numbers}
    files = {n: r.effective_write_path for n, r in rows.items()}
    original = {n: r.source_bytes for n, r in rows.items()}
    energy = {n: r.base_fields["energy"] for n, r in rows.items()}
    expected = {1861: Decimal("27.6"), 1527: Decimal("11.5")}
    dialog.canvas.locate(1861)
    for n, modifier in zip(numbers, (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier)):
        point = dialog.canvas.screen_point(n).toPoint()
        check(dialog.canvas.rect().contains(point) and dialog.canvas.province_at(point) == n,
              f"Cannot locate {n}")
        QTest.mouseClick(dialog.canvas, Qt.MouseButton.LeftButton, modifier, point)
        QApplication.processEvents()
    check({r.numeric_id for r in window.selected_records()} == set(numbers), "Wrong map selection")
    check(dialog.edit.isEnabled(), "Map editing unavailable")

    def confirm(preview):
        check(preview.field.currentData() == "energy", "Wrong field")
        preview.amount.setText("-150")
        preview.preview_button.click()
        check(not preview.apply_button.isEnabled() and not window._dirty_count(), "Invalid preview applied")
        preview.amount.setText("15")
        preview.preview_button.click()
        values = {row.record.numeric_id: Decimal(row.after) for row in preview.plan.changes}
        check(values == expected and not window._dirty_count(), f"Unexpected preview {values}")
        preview.apply_button.click()
        return preview.result()

    with patch.object(BulkDialog, "exec", confirm):
        dialog._edit()
    check(window.model.undo_stack.count() == 1 and window._dirty_count() == 2, "Wrong command count")
    check(window.save_selected(), "Save selected failed")
    check(set(folder.rglob("*.txt")) == set(files.values()), "Unexpected files after save")
    changed = {n: path.read_bytes() for n, path in files.items()}
    for n in numbers:
        before = b"energy = " + (b"24.00" if n == 1861 else b"10.00")
        after = b"energy = " + str(expected[n]).encode("ascii")
        check(changed[n] != original[n] and changed[n] == original[n].replace(before, after, 1),
              f"Unexpected data changed for {n}")
    window.undo_action.trigger()
    check(window._dirty_count() == 2, "Undo after saving did not mark restored values")
    window.redo_action.trigger()
    check(not window._dirty_count(), "Redo did not restore saved state")
    dialog = open_map(window, game, folder)
    for n in numbers:
        row = dialog.data.records[n]
        check(row.has_mod_override and Decimal(row.base_fields["energy"]) == expected[n],
              f"{n} failed to reload")
        dialog.pick(n)
        check(str(expected[n]) in dialog.status.text(), f"Stale map value for {n}")
        index = window.proxy.index_for(row, energy_column)
        check(window.proxy.setData(index, energy[n]), "Restore failed")
    check(window.save_all(), "Restore save failed")
    backup = window.project.last_backup
    check(backup and backup.is_relative_to(folder), "Missing backup directory")
    for n in numbers:
        saved = backup / rows[n].relative_path
        check(saved.with_suffix(".txt.bak").read_bytes() == changed[n], f"Wrong backup for {n}")
    dialog = open_map(window, game, folder)
    check(all(dialog.data.records[n].source_bytes == original[n] for n in numbers),
          "Restored files differ from original")
    print("OK: Berlin 24.00 -> 27.6, Koenigsberg 10.00 -> 11.5, two backups and byte-exact restore.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    game = parser.parse_args().game.resolve(strict=True)
    app = QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        check(not base.is_relative_to(game), "Temporary folder inside installation")
        mod = base / "map_probe"
        mod.mkdir()
        mod.with_suffix(".mod").write_text(f'path="{mod.as_posix()}"\n', encoding="utf-8")
        settings = QSettings(str(base / "check.ini"), QSettings.Format.IniFormat)
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            window = ProvinceEditorMainWindow()
        window.show()
        app.processEvents()
        with patch.object(QMessageBox, "warning") as warn, patch.object(QMessageBox, "critical") as error:
            exercise(window, game, mod)
            check(not warn.called and not error.called, "Unexpected message")
        window.close()
        settings.sync()


if __name__ == "__main__":
    main()
