import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QInputDialog, QMessageBox

from hoi3_province_editor.dialogs import KeyValueDialog, ScenarioDialog
from hoi3_province_editor.main_window import ProvinceEditorMainWindow
from tests.test_project import Fixture, write


class QtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])


class ScenarioTests(QtTest):
    def setUp(self):
        self.data = {"1940.5.28": {"controller": "AAA", "add_core": ["AAA", "BBB"]},
                     "1943.2.1": {"anti_air": "2", "coastal_fort": "2"}}
        self.dialog = ScenarioDialog(self.data)

    def test_visit_and_accept(self):
        d = self.dialog
        d.block_list.setCurrentRow(1)
        self.assertEqual(d.fields_table.item(0, 0).text(), "anti_air")
        d.block_list.setCurrentRow(0)
        d.accept_dialog()
        self.assertEqual(d.get_data(), self.data)

    def test_edit_switch_add_rename_remove(self):
        d = self.dialog
        d.fields_table.item(1, 1).setText("BBB, AAA")
        d.block_list.setCurrentRow(1)
        self.assertEqual(d.data["1940.5.28"]["add_core"], ["BBB", "AAA"])
        self.assertEqual(self.data["1940.5.28"]["add_core"], ["AAA", "BBB"])
        with patch.object(QInputDialog, "getText", return_value=("1944.1.1", True)):
            d.add_block()
        self.assertEqual(d.fields_table.rowCount(), 0)
        with patch.object(QInputDialog, "getText", return_value=("1944.2.1", True)):
            d.rename_block()
        self.assertIn("1944.2.1", d.data)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            d.remove_block()
        d.accept_dialog()
        self.assertEqual(list(self.data), list(d.data))
        self.assertEqual(d.data["1943.2.1"], self.data["1943.2.1"])

    def test_invalid_date_or_duplicate(self):
        d = self.dialog
        with patch.object(QMessageBox, "warning") as warn:
            for day in ("1940.2.30", "1940.05.28", "wrong"):
                with patch.object(QInputDialog, "getText", return_value=(day, True)):
                    d.add_block()
            self.assertEqual(warn.call_count, 3)
        self.assertEqual(d.data, self.data)


class WindowTests(Fixture, QtTest):
    def setUp(self):
        super().setUp()
        settings = QSettings(str(self.root / "qa.ini"), QSettings.Format.IniFormat)
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            self.w = ProvinceEditorMainWindow()
        self.w.load_game_folder(self.root)
        self.addCleanup(self.w.hide)

    def test_long_paths_and_totals_fit_small_windows(self):
        w = self.w
        w.show()
        for label in (w.lbl_project, w.lbl_summary):
            label.setText("Long path " * 100)
            self.assertEqual(label.toolTip(), label.text())
        w.resize(683, 384)
        self.app.processEvents()
        self.assertLessEqual(w.width(), 683)
        self.assertGreater(w.table.viewport().height(), 100)

    def test_interface_switch_preserves_project_draft_selection_and_name_language(self):
        w = self.w
        self.assertEqual(w.ui.language, "english")
        w.load_mod(self.definition)
        w.show()
        w.txt_filter_owner.setText("AAA")
        w.table.selectRow(0)
        record = w.selected_record()
        w.proxy.setData(w.proxy.index(0, 5), "7")
        w.ui_languages.actions()[1].trigger()
        self.assertEqual(w.settings.value("ui/language"), "german")
        self.assertEqual(w.language.currentData(), "english")
        self.assertEqual(w.profile.currentText(), "Wirtschaft")
        self.assertEqual(w.btn_save.text(), "Auswahl speichern")
        self.assertEqual(w.details.compare.horizontalHeaderItem(4).text(), "Entwurf")
        self.assertIn("Town", w.details.title.text())
        self.assertEqual(w.txt_filter_owner.text(), "AAA")
        self.assertIs(w.selected_record(), record)
        self.assertEqual(record.base_fields["industry"], "7")
        self.assertTrue(record.is_dirty)
        w.language.setCurrentIndex(1)
        w.ui_languages.actions()[0].trigger()
        self.assertEqual(w.ui.language, "english")
        self.assertEqual(w.language.currentData(), "german")
        self.assertIn("Städtchen", w.details.title.text())
        self.assertEqual(w.details.compare.horizontalHeaderItem(4).text(), "Draft")

    def test_localised_errors_dialogs_and_reopening(self):
        w = self.w
        w.load_mod(self.definition)
        w.set_ui_language("german")
        self.addCleanup(w.set_ui_language, "english")
        w.table.selectRow(0)
        w.proxy.setData(w.proxy.index(0, 1), "ZZZ")
        self.assertIn("Unbekanntes Länderkürzel ZZZ", w.details.issues.item(0).text())
        with patch.object(QMessageBox, "critical") as error:
            self.assertFalse(w.save_selected())
            self.assertIn("Unbekanntes Länderkürzel ZZZ", error.call_args.args[2])
            self.assertIn("2 - Old.txt", error.call_args.args[2])
        dialog = ScenarioDialog({}, w)
        self.assertEqual(dialog.windowTitle(), "Szenarioblöcke")
        with patch.object(QMessageBox, "warning") as warn:
            self.assertFalse(dialog._valid_date("1940.2.31"))
            self.assertIn("Ungültiges Szenariodatum", warn.call_args.args[2])
        extras = KeyValueDialog("", parent=w)
        self.assertEqual(extras.table.horizontalHeaderItem(0).text(), "Schlüssel")
        with patch("hoi3_province_editor.main_window.QSettings", return_value=w.settings):
            other = ProvinceEditorMainWindow()
        self.assertEqual(other.ui.language, "german")
        self.assertEqual(other.language.currentData(), "english")
        self.assertEqual(other.btn_game.text(), "Spiel laden")
        other.set_ui_language("english")
        other.close()
        w.set_ui_language("english")
        self.assertIn("Unknown country tag ZZZ", w.details.issues.item(0).text())

    def test_german_keyboard_and_compact_dialogs(self):
        w = self.w
        w.load_mod(self.definition)
        w.set_ui_language("german")
        self.addCleanup(w.set_ui_language, "english")
        w.resize(683, 384)
        w.show()
        self.app.processEvents()
        self.assertLessEqual(w.width(), 683)
        QTest.keyClick(w.table, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.txt_filter.hasFocus())
        QTest.keyClick(w.txt_filter, Qt.Key.Key_F6)
        self.assertTrue(w.details.isVisible())
        for dialog in (ScenarioDialog({}, w), KeyValueDialog("Zusatzfelder", parent=w)):
            dialog.show()
            self.app.processEvents()
            self.assertLessEqual(dialog.width(), 683)
            self.assertLessEqual(dialog.height(), 384)
            dialog.reject()

    def test_profiles_keep_selection_and_hidden_widths(self):
        w = self.w
        w.load_mod(self.definition)
        w.show()
        w.table.setCurrentIndex(w.proxy.index(0, 5))
        selected = w.selected_record()
        self.assertEqual(w.profile.currentData(), "economy")
        w.table.setColumnWidth(5, 96)
        for code, visible, hidden in (("military", 16, 5), ("politics", 3, 12),
                                      ("infrastructure", 12, 4), ("all", 21, None)):
            w.profile.setCurrentIndex(w.profile.findData(code))
            self.assertIs(w.selected_record(), selected)
            self.assertFalse(w.table.isColumnHidden(visible))
            if hidden is not None:
                self.assertTrue(w.table.isColumnHidden(hidden))
            w._save_settings()
            self.assertEqual(w.settings.value("columns/industry", type=int), 96)
        self.assertEqual(w.table.columnWidth(5), 96)
        w.language.setCurrentIndex(1)
        self.assertIn("Städtchen", w.details.title.text())

    def test_frozen_column_click_sort_scroll_and_keyboard(self):
        w = self.w
        for num in range(20, 75):
            write(self.root / self.hist / f"{num}.txt", b"owner=AAA")
        w.load_mod(self.definition)
        w.profile.setCurrentIndex(w.profile.findData("all"))
        w.resize(900, 520)
        w.show()
        self.app.processEvents()
        table = w.table
        frozen = table.frozen
        self.assertIs(frozen.selectionModel(), table.selectionModel())
        table.horizontalScrollBar().setValue(table.horizontalScrollBar().maximum())
        table.verticalScrollBar().setValue(table.verticalScrollBar().maximum())
        self.app.processEvents()
        self.assertGreater(table.horizontalScrollBar().value(), 0)
        self.assertEqual(frozen.columnViewportPosition(0), 0)
        self.assertEqual(frozen.rowAt(4), table.rowAt(4))
        self.assertEqual(frozen.viewport().height(), table.viewport().height())
        target = w.proxy.record(table.rowAt(4))
        QTest.mouseClick(frozen.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(15, 4))
        self.assertIs(w.selected_record(), target)
        QTest.mouseClick(frozen.horizontalHeader().viewport(), Qt.MouseButton.LeftButton, pos=QPoint(15, 4))
        self.assertEqual(w.proxy.record(0).numeric_id, 74)
        self.assertIs(w.selected_record(), target)
        table.setCurrentIndex(w.proxy.index_for(target, 1))
        self.assertGreaterEqual(table.visualRect(table.currentIndex()).left(), frozen.width())

    def test_compare_absent_file_missing_field_zero_and_saved_draft(self):
        w = self.w
        w.load_mod(self.definition)
        w.table.selectRow(0)
        table = w.details.compare
        def cells(key):
            row = next(i for i in range(table.rowCount())
                       if table.item(i, 0).data(Qt.ItemDataRole.UserRole) == key)
            return [table.item(row, i).text() for i in range(1, table.columnCount())]
        self.assertEqual(cells("energy"), ["1", "—", "No file"])
        w.proxy.setData(w.proxy.index(0, 8), "0")
        self.assertEqual(cells("energy"), ["1", "—", "No file", "0"])
        self.assertTrue(w.save_selected())
        self.assertEqual(cells("energy"), ["1", "—", "0"])
        w.proxy.setData(w.proxy.index(0, 8), "8")
        self.assertEqual(cells("energy"), ["1", "—", "0", "8"])

    def test_timeline_calendar_order_and_conflict_details(self):
        w = self.w
        write(self.root / self.hist / "3.txt",
              b"owner=AAA 1940.10.1={infra=1} 1940.2.1={infra=2}")
        write(self.root / self.hist / "dup/2.txt", b"owner=AAA")
        w.load_mod(self.definition)
        w.table.selectRow(0)
        tree = w.details.timeline
        self.assertEqual([tree.topLevelItem(i).text(0) for i in range(2)], ["1940.2.1", "1940.10.1"])
        w.scope.setCurrentIndex(w.scope.findData("conflicts"))
        self.assertIsNone(w.selected_record())
        self.assertEqual(tree.topLevelItemCount(), 0)
        w.table.selectRow(0)
        self.assertIn("ID conflict", w.details.issues.item(0).text())
        self.assertEqual(w.details.issues.count(), 3)
        self.assertFalse(w.btn_scn.isEnabled())

    def test_invalid_filter_reacts_to_loaded_errors_and_corrections(self):
        w = self.w
        write(self.root / self.hist / "3.txt", b"owner=ZZZ industry=-2")
        w.load_mod(self.definition)
        w.scope.setCurrentIndex(w.scope.findData("invalid"))
        self.assertEqual(w.proxy.rowCount(), 1)
        w.table.selectRow(0)
        self.assertEqual(w.details.issues.count(), 2)
        self.assertIn("!", w.proxy.index(0, 0).data())
        w.proxy.setData(w.proxy.index(0, 1), "AAA")
        self.assertEqual(w.details.issues.count(), 1)
        w.proxy.setData(w.proxy.index(0, 5), "4")
        self.assertEqual(w.proxy.rowCount(), 0)
        self.assertIsNone(w.selected_record())
        self.assertEqual(w.details.compare.rowCount(), 0)
        self.assertTrue(w.btn_save_all.isEnabled())

    def test_saving_in_changed_scope_clears_selection_and_updates_totals(self):
        w = self.w
        w.load_mod(self.definition)
        for row in (0, 1):
            w.proxy.setData(w.proxy.index(row, 5), "6")
        w.scope.setCurrentIndex(w.scope.findData("changed"))
        w.table.selectRow(0)
        self.assertIn("*", w.proxy.index(0, 0).data())
        self.assertTrue(w.save_selected())
        self.assertEqual(w.proxy.rowCount(), 1)
        self.assertIn("IC=6.00", w.lbl_summary.text())
        self.assertIsNone(w.selected_record())
        self.assertFalse(w.btn_save.isEnabled())
        self.assertTrue(w.save_all())
        self.assertEqual(w.proxy.rowCount(), 0)
        self.assertIn("IC=0.00", w.lbl_summary.text())

    def test_hidden_selection_is_not_recreated_by_profile_switch(self):
        w = self.w
        w.load_mod(self.definition)
        w.table.setCurrentIndex(w.proxy.index(0, 5))
        w.txt_filter_owner.setText("BBB")
        self.assertIsNone(w.selected_record())
        w.profile.setCurrentIndex(w.profile.findData("politics"))
        self.assertIsNone(w.selected_record())
        self.assertTrue(w.details.tabs.isHidden())

    def test_keyboard_shortcuts_commit_first_cell_and_find(self):
        w = self.w
        w.load_mod(self.definition)
        w.show()
        self.app.processEvents()
        index = w.proxy.index(0, 5)
        w.table.setCurrentIndex(index)
        w.table.edit(index)
        self.app.processEvents()
        entry = w.table.focusWidget()
        entry.selectAll()
        QTest.keyClicks(entry, "8")
        QTest.keyClick(entry, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertTrue((self.mod / self.rel).is_file())
        self.assertIn(b"industry=8", (self.mod / self.rel).read_bytes())
        QTest.keyClick(w.table, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.txt_filter.hasFocus())
        QTest.keyClick(w.txt_filter, Qt.Key.Key_F6)
        self.assertTrue(w.details.isHidden())

    def test_sort_edit_and_save_selected(self):
        w = self.w
        write(self.root / self.hist / "3.txt", b"owner=AAA industry=10")
        w.load_mod(self.definition)
        def ids():
            return [r.numeric_id for r in w._visible_records()]
        self.assertEqual(ids(), [2, 3, 10])
        w.table.sortByColumn(0, Qt.SortOrder.DescendingOrder)
        self.assertEqual(ids(), [10, 3, 2])
        w.txt_filter_owner.setText("AAA")
        w.table.sortByColumn(5, Qt.SortOrder.DescendingOrder)
        self.assertEqual(ids(), [3, 2])
        w.table.selectRow(0)
        self.assertTrue(w.proxy.setData(w.proxy.index(0, 5), "1"))
        self.assertEqual(ids(), [2, 3])
        self.assertEqual(w.selected_record().numeric_id, 3)
        w.txt_filter_owner.clear()
        self.assertTrue(w.save_selected())
        self.assertEqual((self.mod / self.hist / "3.txt").read_bytes(), b"owner=AAA industry=1")
        self.assertFalse((self.mod / self.rel).exists())

    def test_conflict_rows_have_distinct_keys_and_cannot_be_edited(self):
        w = self.w
        write(self.root / self.hist / "other/2.txt", b"owner=BBB industry=5")
        w.load_mod(self.definition)
        w.scope.setCurrentIndex(w.scope.findData("conflicts"))
        self.assertEqual(w.proxy.rowCount(), 2)
        keys = [w.proxy.index(i, 0).data(Qt.ItemDataRole.UserRole) for i in range(2)]
        self.assertNotEqual(*keys)
        self.assertFalse(w.proxy.setData(w.proxy.index(0, 5), "9"))
        self.assertIn("IC=0.00", w.lbl_summary.text())

    def test_cancel_load_retains_dirty_project_and_settings(self):
        w = self.w
        w.load_mod(self.definition)
        w.proxy.setData(w.proxy.index(0, 5), "7")
        previous = w.project
        with (patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Discard),
              patch("hoi3_province_editor.main_window.QProgressDialog.wasCanceled",
                    side_effect=[False, True])):
            w.load_game_folder(self.root)
        self.assertIs(w.project, previous)
        self.assertEqual(w.settings.value("paths/mod_def"), str(self.definition))
        self.assertEqual(w.proxy.index(0, 5).data(), "7")
        self.assertEqual(w._dirty_count(), 1)

    def test_lazy_tooltip_and_change_range(self):
        w = self.w
        w.load_mod(self.definition)
        ranges = []
        w.model.dataChanged.connect(lambda a, b, roles: ranges.append((a.row(), b.row())))
        with patch.object(w.model, "_diff_tooltip", wraps=w.model._diff_tooltip) as tooltip:
            w.proxy.setData(w.proxy.index(0, 5), "4")
            self.assertEqual(ranges, [(0, 0)])
            tooltip.assert_not_called()
            self.assertIn("industry", w.proxy.index(0, 20).data(Qt.ItemDataRole.ToolTipRole))
            tooltip.assert_called_once()

    def test_read_only_and_language(self):
        w = self.w
        w.table.selectRow(0)
        self.assertEqual(w.language.currentData(), "english")
        self.assertIn("Town", w.proxy.index(0, 0).data())
        self.assertFalse(w.proxy.index(0, 1).flags() & Qt.ItemFlag.ItemIsEditable)
        self.assertFalse(w.btn_save.isEnabled() or w.btn_scn.isEnabled())
        w.language.setCurrentIndex(1)
        self.assertIn("Städtchen", w.proxy.index(0, 0).data())
        w.txt_filter.setText("stadtchen")
        self.assertEqual(len(list(w._visible_records())), 1)
        w.txt_filter.setText("Old")
        self.assertEqual(len(list(w._visible_records())), 1)

    def test_filter_refresh_and_hidden_selection(self):
        w = self.w
        w.load_mod(self.definition)
        w.txt_filter_owner.setText("AAA")
        w.table.selectRow(0)
        self.assertTrue(w.proxy.setData(w.proxy.index(0, 1), "BBB"))
        self.assertEqual(w.proxy.rowCount(), 0)
        self.assertIsNone(w.selected_record())
        self.assertFalse(w.btn_save.isEnabled())
        self.assertTrue(w.btn_save_all.isEnabled())
        self.assertIn("Mod: 1", w.model.index(0, 20).data())
        self.assertIn("IC=0.00", w.lbl_summary.text())

    def test_cancel_failed_save_and_discard(self):
        w = self.w
        w.load_mod(self.definition)
        self.assertTrue(w.proxy.setData(w.proxy.index(0, 1), "ZZZ"))
        buttons = QMessageBox.StandardButton
        with patch.object(QMessageBox, "question", return_value=buttons.Cancel):
            w.reload_project()
            self.assertEqual(w._dirty_count(), 1)
            self.assertFalse(w.close())
        with (patch.object(QMessageBox, "question", return_value=buttons.Save),
              patch.object(QMessageBox, "critical") as error):
            w.load_game_folder(self.root)
            error.assert_called_once()
            self.assertEqual(w._dirty_count(), 1)
            self.assertEqual(w.project.mod_root, self.mod)
        with patch.object(QMessageBox, "question", return_value=buttons.Discard):
            w.reload_project()
        self.assertEqual(w._dirty_count(), 0)
        self.assertEqual(w.proxy.index(0, 1).data(), "AAA")

    def test_close_checks_pending_cell_editor(self):
        w = self.w
        w.show()
        w.load_mod(self.definition)
        self.app.processEvents()
        w.table.setCurrentIndex(w.proxy.index(0, 5))
        w.table.edit(w.proxy.index(0, 5))
        self.app.processEvents()
        entry = w.table.focusWidget()
        entry.selectAll()
        QTest.keyClicks(entry, "8")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel):
            self.assertFalse(w.close())
        self.assertEqual(w._dirty_count(), 1)

    def test_new_mod_activated_and_save_on_leave(self):
        w = self.w
        w.load_mod(self.definition)
        self.assertTrue(w.proxy.setData(w.proxy.index(0, 1), "BBB"))
        with (patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Save),
              patch.object(QMessageBox, "information"),
              patch.object(QInputDialog, "getText", return_value=("Next", True))):
            w.create_mod()
        self.assertEqual(w.project.mod_root, self.mod.parent / "Next")
        self.assertIn(b"owner=BBB", (self.mod / self.rel).read_bytes())
        self.assertEqual(w.proxy.index(0, 1).data(), "AAA")
