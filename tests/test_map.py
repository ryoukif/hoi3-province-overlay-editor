import os
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings, Qt, QPoint, QPointF
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from hoi3_province_editor.bulk_dialog import BulkDialog
from hoi3_province_editor.main_window import ProvinceEditorMainWindow, LoadCancelled
from hoi3_province_editor.map_data import ProvinceMap
from tests.test_project import Fixture, write
from tools.check_reference import audit_map


class MapTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.config = write(self.root / "map/default.map",
                            b'sea_starts = {\n 6 # 10 is land\n}\nprovinces = "world.bmp"\n')
        write(self.root / "map/definition.csv", b"2;99;0;0\n")
        self.colours = write(self.root / "tfh/map/definition.csv",
            b"province;red;green;blue;x;x\n2;2;0;0;Other name;x\n10;10;0;0\n"
            b"6;6;0;0\n7;7;0;0\n8;8;0;0\n;11;0;0;x;x\n")
        directory = self.mod / "map"
        directory.mkdir()
        image = QImage(13, 6, QImage.Format.Format_RGB32)
        # Top of the file becomes south on the map. The two parts of 2 are split by sea.
        for y in range(image.height()):
            for x, n in enumerate(([2, 2, 6, 6, 6, 6, 2, 2, 2, 8, 8, 11, 11] if y < 3 else
                                   [7, 7, 7, 7, 7, 7, 10, 10, 10, 10, 10, 10, 10])):
                image.setPixel(x, y, 0xFF000000 | n << 16)
        self.bitmap = directory / "world.bmp"
        self.assertTrue(image.save(str(self.bitmap)))
        write(self.root / self.hist / "7.txt", b"owner=AAA energy=0")
        write(self.root / self.hist / "dup/7.txt", b"owner=AAA energy=1")
        write(self.root / self.hist / "6.txt", b"owner=BBB energy=1")
        write(self.root / self.hist / "8.txt", b"# suppressed")
        write(self.root / self.hist / "old/2.txt", b"# suppressed")
        write(self.root / self.hist / "10.txt", b"owner=BBB infra=4 energy=0")
        self.p.load(self.root, self.definition)

    def window(self):
        settings = QSettings(str(self.root / "map.ini"), QSettings.Format.IniFormat)
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            w = ProvinceEditorMainWindow()
        w._open(self.root, self.definition)
        w.show()
        self.addCleanup(w.hide)
        self.addCleanup(lambda: w.map_dialog and w.map_dialog.close())
        w.btn_map.trigger()
        self.app.processEvents()
        return w

    def click(self, dialog, n, ctrl=False):
        canvas = dialog.canvas
        pos = canvas.screen_point(n)
        self.assertTrue(canvas.rect().contains(pos.toPoint()))
        self.assertEqual(canvas.province_at(pos), n)
        QTest.mouseClick(canvas, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.ControlModifier if ctrl else Qt.KeyboardModifier.NoModifier,
                         pos.toPoint())
        self.app.processEvents()

    def test_file_overlays_north_up_and_split_province(self):
        data = ProvinceMap.load(self.p)
        self.assertEqual(data.paths, (self.config, self.colours, self.bitmap))
        self.assertEqual(data.ids[0, 0], 7)
        self.assertEqual(data.ids[-1, -1], 0)
        self.assertEqual(data.sea, {6})
        self.assertEqual(data.records.keys(), {2, 10})
        self.assertEqual(data.records[2].display_name(), "Town")
        for number, (x, y) in data.centres.items():
            self.assertEqual(number, data.ids[y, x])
        self.assertEqual(data.centres[2][0], 7)

    def test_audit_reports_active_files_without_a_selectable_area(self):
        write(self.root / self.hist / "12.txt", b"owner=BBB energy=1")
        self.p.load(self.root, self.definition)
        active = {r.numeric_id: r for r in self.p.provinces if not r.exclusion_reason}
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(audit_map(self.p, active), 2)
        self.assertIn("2 [6, 12]", output.getvalue())  # Sea and absent ID.

    def test_missing_zero_invalid_and_unsupported_pixels(self):
        data = ProvinceMap.load(self.p)
        self.assertEqual([data.category(n, "energy") for n in (0, 2, 6, 7, 8, 10)],
                         ["Unknown colour", "Missing field", "Sea", "ID conflict", "No active file", "0"])
        data.records[10].base_fields["energy"] = "-1"
        self.assertEqual(data.category(10, "energy"), "Invalid value")

    def test_ambiguous_malformed_or_empty_map_is_rejected(self):
        for line in (b"3;2;0;0", b"2;222;0;0", b"3;256;0;0", b"3;bad;1;2"):
            with self.subTest(line=line):
                write(self.mod / "map/definition.csv", self.colours.read_bytes() + line)
                with self.assertRaises(ValueError):
                    ProvinceMap.load(self.p)
        write(self.mod / "map/definition.csv", b"1;123;123;123\n")
        with self.assertRaisesRegex(ValueError, "No matching"):
            ProvinceMap.load(self.p)
        self.bitmap.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "bitmap"):
            ProvinceMap.load(self.p)

    def test_unsafe_map_reference_does_not_break_table(self):
        self.config.write_text('sea_starts = {}\nprovinces = "../file.bmp"\n')
        with patch.object(QMessageBox, "warning") as warn:
            w = self.window()
        self.assertIsNone(w.map_dialog)
        self.assertIn("Invalid map filename", warn.call_args.args[2])
        self.assertGreater(w.proxy.rowCount(), 0)

    def test_table_selection_sort_filters_and_map_toggle(self):
        w = self.window()
        d = w.map_dialog
        w.table.sortByColumn(0, Qt.SortOrder.DescendingOrder)
        self.click(d, 2)
        self.assertIs(w.selected_record(), d.data.records[2])
        self.click(d, 10, True)
        self.assertEqual({r.numeric_id for r in w.selected_records()}, {2, 10})
        self.click(d, 2, True)
        self.assertEqual(w.selected_record().numeric_id, 10)
        w.txt_filter_owner.setText("AAA")
        self.assertEqual(d.counts["Selection"].text(), "0")
        w.table.selectRow(w.proxy.index_for(d.data.records[2]).row())
        self.assertIn("Town", d.status.text())
        w.set_ui_language("german")
        self.assertIn("Town", d.status.text())
        self.assertEqual(d.windowTitle(), "Provinzkarte")
        w.language.setCurrentIndex(w.language.findData("german"))
        self.assertIn("Städtchen", d.status.text())
        self.click(d, 10)
        self.assertEqual(w.txt_filter_owner.text(), "AAA")
        self.assertIn("ausgeblendet", d.status.text())
        self.assertFalse(d.edit.isEnabled())
        self.assertFalse(w.selected_records())

    def test_sea_conflict_and_excluded_are_not_editable(self):
        w = self.window()
        d = w.map_dialog
        for n, reason in ((6, "Sea"), (7, "ID conflict"), (8, "No active file"), (0, "Unknown colour")):
            self.click(d, 2)
            self.assertTrue(d.edit.isEnabled())
            if n:
                self.click(d, n)
            else:
                d.pick(n)
            self.assertFalse(w.selected_records())
            self.assertIn(reason, d.status.text())
            self.assertFalse(d.edit.isEnabled())
        w.scope.setCurrentIndex(w.scope.findData("all"))
        w.table.selectAll()
        self.assertFalse(d.edit.isEnabled())

    def test_map_bulk_preview_undo_redo_and_saved_state(self):
        w = self.window()
        d = w.map_dialog
        self.click(d, 2)
        self.click(d, 10, True)
        d.layer.setCurrentIndex(d.layer.findData("industry"))

        def confirm(dialog):
            self.assertIs(dialog.parent(), d)
            self.assertEqual(dialog.field.currentData(), "industry")
            dialog.operation.setCurrentIndex(dialog.operation.findData("set"))
            dialog.amount.setText("8")
            dialog.preview_button.click()
            self.assertEqual(len(dialog.plan.changes), 2)
            self.assertEqual(w._dirty_count(), 0)
            dialog.apply_button.click()
            return dialog.result()

        with patch.object(BulkDialog, "exec", confirm):
            d.edit.click()
        self.assertEqual(w._dirty_count(), 2)
        self.assertEqual(d.counts[4].text(), "2")
        self.assertEqual(w.model.undo_stack.count(), 1)
        w.undo_action.trigger()
        self.assertEqual(w._dirty_count(), 0)
        self.assertEqual(d.counts[4].text(), "0")
        w.redo_action.trigger()
        self.click(d, 2)
        self.assertIn("*", d.status.text())
        self.assertTrue(w.save_all())
        self.assertNotIn("*", d.status.text())
        self.assertIn(b"industry=8", (self.mod / self.rel).read_bytes())

    def test_zoom_anchor_and_drag_do_not_select(self):
        w = self.window()
        c = w.map_dialog.canvas
        anchor = c.screen_point(10)
        c.zoom(2.5, anchor)
        self.assertLess((c.screen_point(10) - anchor).manhattanLength(), .01)
        start = c.rect().center()
        QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(c, start + QPoint(40, 0))
        QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=start + QPoint(40, 0))
        self.assertGreater(c.screen_point(10).x(), anchor.x())
        self.assertFalse(w.selected_records())
        c.fit()
        self.assertEqual(c.province_at(QPointF(-1, -1)), -1)

    def test_small_map_and_layer_specific_legend(self):
        w = self.window()
        d = w.map_dialog
        for lang in ("german", "english"):
            w.set_ui_language(lang)
            d.resize(651, 336)
            self.app.processEvents()
            self.assertLessEqual(d.width(), 651)
            self.assertLessEqual(d.height(), 336)
            self.assertGreater(d.legend.verticalScrollBar().maximum(), 0)
            d.layer.setCurrentIndex(d.layer.findData("infra"))
            self.assertEqual(d.labels[2].text(), "3 – 4")
            self.assertEqual(d.counts[2].text(), "1")
            d.layer.setCurrentIndex(d.layer.findData("industry"))
            self.assertEqual(d.labels[3].text(), "3 < x ≤ 5")
            self.assertEqual(d.counts[3].text(), "1")

    def test_classic_replacement_is_read_only_without_tfh_or_map_fallback(self):
        classic = self.root / "mod/old"
        definition = write(classic.with_suffix(".mod"), b'extend="history"\nextend="common"\n'
                           b'extend="localisation"\nreplace="map"\n')
        write(classic / self.hist / "10.txt", b"owner=AAA industry=4\n")
        write(classic / self.hist / "12.txt", b"owner=BBB energy=1\n")
        write(classic / "map/default.map", self.config.read_bytes())
        write(classic / "map/world.bmp", self.bitmap.read_bytes())
        self.p.load(self.root, definition)
        with self.assertRaisesRegex(ValueError, "Missing map file"):
            ProvinceMap.load(self.p)
        write(classic / "map/definition.csv", self.colours.read_bytes())
        w = self.window()
        self.assertTrue(w._open(self.root, definition))
        self.assertFalse(w.project.writable)
        self.assertIn("READ ONLY", w.lbl_project.text())
        w.show_map()
        d = w.map_dialog
        self.assertTrue(all(path.parent == classic / "map" for path in d.data.paths))
        self.assertEqual(d.data.records[2].display_name(), "Old")
        self.assertEqual(d.data.records[2].base_fields["industry"], "6")
        self.assertEqual(d.data.records[10].source_summary(), "base -> mod")
        self.assertTrue(d.data.records[10].has_mod_override)
        self.assertTrue(all(s.read_only for r in w.project.provinces for s in r.sources))
        d.pick(10)
        self.assertFalse(d.edit.isEnabled())
        self.assertIn("Read only", d.status.text())
        row = next(r for r in w.project.provinces if r.numeric_id == 12)
        frozen = w.table.frozen
        self.app.processEvents()
        point = frozen.visualRect(w.proxy.index_for(row)).center()
        QTest.mouseClick(frozen.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        self.assertIs(w.selected_record(), row)
        self.assertIn("No matching map province", d.status.text())
        self.assertFalse(d.locate.isEnabled())
        with self.assertRaisesRegex(ValueError, "read only"):
            w.project.save_all()
        self.assertTrue(w._open(self.root, self.definition))
        self.assertTrue(w.project.writable)

    def test_legacy_replacement_cannot_be_mixed_with_path_or_other_replacements(self):
        legacy = b'extend="history"\nextend="common"\nextend="localisation"\nreplace="map"\n'
        folder = self.root / "mod/old"
        folder.mkdir(parents=True)
        for extra in (b'path="mod/old"', b'replace="history"', b'extend="map"'):
            definition = write(folder.with_suffix(".mod"), legacy + extra)
            with self.assertRaisesRegex(ValueError, "legacy"):
                self.p.load_mod(definition)
        with self.assertRaisesRegex(ValueError, "legacy"):
            self.p.load_mod(write(self.definition, legacy))
        self.assertTrue(self.p.writable)
        with self.assertRaises(ValueError):
            self.p.save_all()

    def test_reload_and_cancel_preserve_project_identity(self):
        w = self.window()
        d = w.map_dialog
        with patch("hoi3_province_editor.main_window.Hoi3Project.load", side_effect=LoadCancelled):
            self.assertFalse(w._open(self.root))
        self.assertIs(w.map_dialog, d)
        self.assertTrue(d.isEnabled())
        self.assertTrue(w._open(self.root, self.definition))
        self.assertIsNone(w.map_dialog)
        self.assertFalse(d.isVisible())
        w.show_map()
        self.assertIsNot(w.map_dialog, d)
        self.assertIs(w.map_dialog.data.records[2], w.project.provinces[0])
