import csv
from decimal import Decimal
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtWidgets import QApplication

from hoi3_province_editor.comparison import by_owner, compare, reference_index, totals
from hoi3_province_editor.comparison_dialog import ComparisonDialog
from hoi3_province_editor.csv_export import write_report
from hoi3_province_editor.main_window import ProvinceEditorMainWindow
from tests.test_project import Fixture, write


class ComparisonTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        output = TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.csv = Path(output.name) / "report.csv"

    def report(self, field="energy", baseline="tfh"):
        self.p.load(self.root, self.definition)
        return compare(self.p.provinces, field, reference_index(self.p, baseline), "german")

    def export(self, rows, sep=";"):
        n = write_report(self.p, self.csv, rows, key="energy", baseline="tfh",
                         language="german", delimiter=sep)
        self.assertTrue(self.csv.read_bytes().startswith(b"\xef\xbb\xbf"))
        with self.csv.open(encoding="utf-8-sig", newline="") as stream:
            data = list(csv.DictReader(stream, delimiter="\t" if sep == r"\t" else sep))
        self.assertEqual(len(data), n)
        return data

    def test_tfh_is_a_file_overlay_not_a_field_overlay(self):
        write(self.mod / self.rel, b"owner=BBB energy=0")
        write(self.mod / self.hist / "3.txt", b"owner=AAA energy=2.50")
        rows, _ = self.report()
        zero, new, missing = rows
        self.assertEqual(zero.reference_state, "missing_field")
        self.assertEqual(zero.current_value, Decimal(0))
        self.assertIsNone(zero.delta)
        self.assertEqual(new.reference_state, "missing_file")
        self.assertEqual(missing.reference_source, "base")
        self.assertEqual(missing.current_state, "missing_field")
        self.assertEqual(totals(rows).current_value, Decimal("2.50"))
        self.assertIsNone(totals(rows).delta)
        base, _ = self.report(baseline="base")
        self.assertEqual(base[0].delta, Decimal("-1"))
        self.assertEqual(base[0].reference_owner, "AAA")
        self.assertEqual(base[0].owner, "BBB")

    def test_reference_duplicates_suppression_renamed_paths_and_invalid_files(self):
        write(self.root / self.hist / "a/9.txt", b"owner=AAA energy=3.25")
        write(self.root / self.hist / "b/9.txt", b"owner=BBB energy=1")
        write(self.root / "tfh" / self.hist / "b/9.txt", b"# suppressed")
        write(self.mod / self.hist / "a/9.txt", b"")
        write(self.mod / self.hist / "c/9.txt", b"owner=AAA energy=5")
        write(self.root / self.hist / "11.txt", b"owner=BBB energy=1")
        write(self.root / "tfh" / self.hist / "11.txt", b"")
        write(self.mod / self.hist / "11.txt", b"owner=AAA energy=3")
        write(self.root / self.hist / "12.txt", b"energy=1 bad={")
        write(self.mod / self.hist / "12.txt", b"owner=BBB energy=3")
        base, _ = self.report(baseline="base")
        duplicate = next(r for r in base if r.province_id == 9)
        self.assertEqual(duplicate.category, "conflict")
        self.assertIsNone(duplicate.delta)
        self.assertEqual(duplicate.reference_path.splitlines(), ["a/9.txt", "b/9.txt"])
        rows, excluded = self.report()
        self.assertEqual(len(excluded), 2)
        self.assertEqual(len(set(r.province_id for r in rows)), len(rows))
        data = {r.province_id: r for r in rows}
        self.assertEqual(data[9].reference_path, "a/9.txt")
        self.assertEqual(data[9].current_path, "c/9.txt")
        self.assertEqual(data[9].delta, Decimal("1.75"))
        self.assertEqual(data[11].reference_state, "empty_file")
        self.assertEqual(data[12].reference_state, "invalid_file")

    def test_limits_are_evaluated_in_the_correct_layer(self):
        write(self.root / "common/buildings.txt", b"industry={max_level=6}")
        write(self.mod / "common/buildings.txt", b"industry={max_level=3}")
        write(self.mod / self.rel, b"owner=BBB industry=5")
        rows, _ = self.report(field="industry")
        self.assertEqual(rows[0].reference_state, "ok")
        self.assertEqual(rows[0].current_state, "invalid_value")
        self.assertIsNone(rows[0].delta)
        self.assertEqual(totals(rows).invalid, 1)

    def test_conflict_paths_never_duplicate_a_province_or_inflate_sums(self):
        write(self.root / self.hist / "dup/2.txt", b"owner=BBB energy=100")
        rows, excluded = self.report()
        self.assertEqual([r.province_id for r in rows], [10])
        self.assertIsNone(totals(rows).current_value)
        data = self.export(excluded)
        self.assertEqual(len({r["path"] for r in data}), 2)
        self.assertTrue(all("ID conflict" in r["reason"] for r in data))

    def test_csv_unicode_quotes_zero_absence_language_and_decimal_totals(self):
        write(self.root / self.hist / "3.txt", b"owner=AAA energy=0")
        write(self.root / self.hist / "4.txt", b"owner=BBB energy=4.125")
        write(self.mod / self.hist / "3.txt", b"owner=BBB energy=1.5")
        write(self.mod / self.hist / "4.txt", b"owner=BBB energy=0")
        rows, _ = self.report()
        self.p.provinces[1].localised_names["english"] = 'München; "West", Ost | Nord'
        rows, _ = compare(self.p.provinces, "energy", reference_index(self.p, "tfh"), "german")
        for sep in (";", ",", "|", r"\t", "^"):
            data = self.export(rows, sep)
            self.assertEqual(data[0]["name"], "Städtchen")
            self.assertEqual(data[0]["name_language"], "german")
            self.assertEqual(data[0]["current_value"], "")
            self.assertEqual(data[1]["name"], 'München; "West", Ost | Nord')
            self.assertEqual(data[1]["language"], "german")
            self.assertEqual(data[1]["name_language"], "english")
            self.assertEqual(data[1]["reference_value"], "0")
            self.assertEqual(data[2]["current_value"], "0")
            self.assertEqual(data[2]["delta"], "-4.125")
            self.assertEqual(sum(Decimal(x["delta"] or 0) for x in data), Decimal("-2.625"))
        groups = self.export(by_owner(rows))
        self.assertEqual(sum(int(x["provinces"]) for x in groups), len(rows))
        self.assertEqual(sum(Decimal(x["current_value"] or 0) for x in groups), totals(rows).current_value)

    def test_csv_protection_and_failed_replacement(self):
        self.p.provinces[0].localised_names["german"] = "=1+2"
        rows, _ = compare(self.p.provinces, "energy", reference_index(self.p, "base"), "german")
        self.assertEqual(self.export(rows)[0]["name"], "'=1+2")
        before = self.csv.read_bytes()
        for separator in ("", "ab", '"', "\n"):
            with self.assertRaises(ValueError):
                self.export(rows, separator)
        for path in (self.root / "localisation/report.csv", self.mod / "dump.csv", self.csv.with_suffix(".txt")):
            with self.assertRaises(ValueError):
                write_report(self.p, path, rows, key="energy", baseline="base", language="german")
            self.assertFalse(path.exists())
        with patch("hoi3_province_editor.csv_export.os.replace", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                self.export(rows)
        self.assertEqual(self.csv.read_bytes(), before)
        self.assertEqual(list(self.csv.parent.iterdir()), [self.csv])

    def test_export_button_cancel_failure_and_success(self):
        self.app = QApplication.instance() or QApplication([])
        settings = QSettings(str(self.root / "export.ini"), QSettings.Format.IniFormat)
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            w = ProvinceEditorMainWindow()
        self.addCleanup(w.hide)
        w._open(self.root, self.definition)
        dialog = ComparisonDialog(w.model, w._visible_records(), [], w)
        with patch("hoi3_province_editor.comparison_dialog.QFileDialog") as picker:
            picker.return_value.exec.return_value = 0
            dialog.export.click()
            self.assertFalse(self.csv.exists())
            picker.return_value.exec.return_value = 1
            picker.return_value.selectedFiles.return_value = [str(self.csv)]
            dialog.delimiter.setEditText("xx")
            with patch("hoi3_province_editor.comparison_dialog.QMessageBox.critical") as error:
                dialog.export.click()
                error.assert_called_once()
            self.assertFalse(self.csv.exists())
            dialog.delimiter.setEditText("|")
            dialog.export.click()
            with self.csv.open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream, delimiter="|"))), 2)
            self.assertEqual(dialog.count.toolTip(), str(self.csv))

    def test_dialog_uses_visible_sorted_rows_draft_and_selection(self):
        self.app = QApplication.instance() or QApplication([])
        settings = QSettings(str(self.root / "report.ini"), QSettings.Format.IniFormat)
        write(self.root / self.hist / "3.txt", b"owner=AAA energy=2.5")
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            w = ProvinceEditorMainWindow()
        self.addCleanup(w.hide)
        w._open(self.root, self.definition)
        w.txt_filter_owner.setText("AAA")
        w.table.sortByColumn(0, Qt.SortOrder.DescendingOrder)
        w.table.selectRow(0)
        w.proxy.setData(w.proxy.index(0, 8), "7.125")
        record = w.selected_record()
        self.assertEqual(record.numeric_id, 3)

        def inspect(dialog):
            self.assertEqual([row.province_id for row in dialog.model.rows], [3, 2])
            self.assertEqual(dialog.rows[0].delta, Decimal("4.625"))
            dialog.scope.setCurrentIndex(1)
            self.assertEqual(dialog.write(self.csv), 1)
            with self.csv.open(encoding="utf-8-sig", newline="") as stream:
                row, = csv.DictReader(stream, delimiter=";")
            self.assertEqual(row["province_id"], "3")
            self.assertEqual(row["unsaved"], "1")
            self.assertEqual(row["current_value"], "7.125")
            dialog.filter.setCurrentIndex(dialog.filter.findData("missing"))
            self.assertFalse(dialog.export.isEnabled())
            dialog.scope.setCurrentIndex(0)
            self.assertEqual([r.province_id for r in dialog.model.rows], [2])
            dialog.tabs.setCurrentIndex(1)
            self.assertEqual(dialog.model.rows[0].provinces, 1)
            return 0

        with patch.object(ComparisonDialog, "exec", inspect):
            w.btn_report.trigger()
        self.assertIs(w.selected_record(), record)
        self.assertTrue(record.is_dirty)
        self.assertEqual(w.model.undo_stack.count(), 1)
        self.assertFalse(record.effective_write_path.exists())
