import os
import unittest
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QItemSelectionModel, QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from hoi3_province_editor.bulk import plan_bulk
from hoi3_province_editor.bulk_dialog import BulkDialog
from hoi3_province_editor.main_window import ProvinceEditorMainWindow
from hoi3_province_editor.models import ProvinceRecord
from hoi3_province_editor.parsers import ProvinceDocument
from tests.test_project import Fixture, write


class BulkTests(Fixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        write(self.root / self.hist / "3.txt", b"owner=AAA energy=2.50 industry=4")
        write(self.root / self.hist / "4.txt", b"owner=AAA energy=1.010 industry=10")
        write(self.root / self.hist / "5.txt", b"owner=BBB energy=0")
        write(self.root / self.hist / "6.txt", b"owner=BBB energy=4.0")
        write(self.root / self.hist / "7.txt", b"owner=AAA energy=-1")
        write(self.root / self.hist / "8.txt", b"owner=AAA energy=18")
        write(self.root / self.hist / "dup/8.txt", b"owner=AAA energy=19")
        write(self.root / "common/buildings.txt", b"industry = { max_level = 10 }")
        settings = QSettings(str(self.root / "batch.ini"), QSettings.Format.IniFormat)
        with patch("hoi3_province_editor.main_window.QSettings", return_value=settings):
            self.w = ProvinceEditorMainWindow()
        self.w._open(self.root, self.definition)
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.hide)

    def record(self, number):
        return next(r for r in self.w.project.provinces if r.numeric_id == number)

    def plan(self, records, operation="percent", value="15", key="energy", places=3):
        return plan_bulk(self.w.project, records, key, operation, value, places)

    def test_menu_preview_and_accept_one_undo_step(self):
        w = self.w
        w.txt_filter_owner.setText("AAA")
        w.table.selectAll()
        self.assertTrue(w.details.selection_totals.isVisible())

        def confirm(dialog):
            dialog.amount.setText("15")
            dialog.preview_button.click()
            self.assertEqual(len(dialog.plan.changes), 2)
            self.assertFalse(w._dirty_count())
            dialog.apply_button.click()
            return dialog.result()

        with patch.object(BulkDialog, "exec", confirm):
            w.btn_bulk.trigger()
        self.assertEqual(w.model.undo_stack.count(), 1)
        self.assertEqual(w._dirty_count(), 2)
        w.undo_action.trigger()
        self.assertFalse(w._dirty_count())

    def test_sparse_edits_maintain_sort_order_and_row_identity(self):
        w = self.w
        w.table.sortByColumn(8, Qt.SortOrder.AscendingOrder)
        selected = [self.record(3), self.record(5)]
        for record in selected:
            w.table.selectionModel().select(w.proxy.index_for(record),
                QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        plan = self.plan(selected, "add", "9")
        self.assertTrue(w.model.apply_bulk(plan))
        for action in (None, w.undo_action, w.redo_action):
            if action is not None:
                action.trigger()
            values = [Decimal(r.base_fields["energy"]) for r in w._visible_records() if "energy" in r.base_fields]
            self.assertEqual(values, sorted(values))
            self.assertEqual({r.numeric_id for r in w.selected_records()}, {3, 5})

    def test_mixed_history_across_partial_saves(self):
        w = self.w
        records = [self.record(i) for i in (3, 4, 5, 6)]

        def state(r):
            return deepcopy((dict(r.base_fields), dict(r.extra_fields), dict(r.scenario_blocks)))

        saved = [state(r) for r in records]

        def check():
            for record, (fields, extras, blocks) in zip(records, saved):
                current = record.base_fields
                self.assertEqual(record.dirty_keys, {
                    key for key in fields.keys() | current.keys() if fields.get(key) != current.get(key)
                })
                self.assertEqual(record.extras_dirty, extras != record.extra_fields)
                self.assertEqual(record.scenario_dirty, blocks != record.scenario_blocks)
                path = record.effective_write_path
                if path.exists():
                    self.assertEqual(ProvinceDocument(path.read_bytes()).fields, (fields, extras, blocks))

        def save_pair(pair):
            w.table.clearSelection()
            flags = QItemSelectionModel.SelectionFlag
            for i in pair:
                w.table.selectionModel().select(w.proxy.index_for(records[i]), flags.Select | flags.Rows)
            with patch.object(QMessageBox, "critical") as error:
                self.assertTrue(w.save_selected(), error.call_args)
            for i in pair:
                saved[i] = state(records[i])
            check()

        for turn in range(6):
            w.table.sortByColumn(8, Qt.SortOrder.DescendingOrder if turn % 2 else Qt.SortOrder.AscendingOrder)
            old = [state(r) for r in records]
            self.assertTrue(w.model.apply_bulk(self.plan(records, "add", "0.125")))
            self.assertTrue(w.proxy.setData(w.proxy.index_for(records[0], 3), "AAA, BBB" if turn % 2 else "BBB"))
            w.model.edit_section(records[1], "__extras__", {"qa_field": str(turn)})
            w.model.edit_section(records[2], "__scenario__", {"1940.2.1": {"industry": str(turn + 1)}})
            new = [state(r) for r in records]
            save_pair((0, 2))
            w.txt_filter_owner.setText("BBB")
            for _ in range(4):
                w.undo_action.trigger()
                check()
            self.assertEqual([state(r) for r in records], old)
            for _ in range(4):
                w.redo_action.trigger()
                check()
            self.assertEqual([state(r) for r in records], new)
            w.txt_filter_owner.clear()
            save_pair((1, 3))
            self.assertFalse(w._dirty_count())
        self.assertEqual(w.model.undo_stack.count(), 24)
        w.reload_project()
        self.assertEqual([state(self.record(i)) for i in (3, 4, 5, 6)], saved)
        self.assertFalse(w.model.undo_stack.canUndo())

    def test_thousands_of_preview_issues_are_searchable_without_altering_plan(self):
        w = self.w
        w.set_ui_language("german")
        self.addCleanup(w.set_ui_language, "english")
        records = []
        for i in range(4000):
            r = ProvinceRecord(str(i), Path(f"region/{i} - Ort.txt"), numeric_id=i)
            if i % 4:
                r.write_target_path = self.mod / r.relative_path
            if i % 4 == 1:
                r.base_fields["owner"] = "ZZZ"
            elif i % 4 == 2:
                r.base_fields["energy"] = "-1"
            records.append(r)
        d = BulkDialog(w.model, records + [self.record(3)], w)
        d.amount.setText("15")
        d.calculate()
        self.assertEqual(d.preview.rowCount(), 4001)
        plan = d.plan
        for group, count in (("skipped", 4000), ("locked", 1000), ("missing", 1000),
                             ("changes", 1), ("errors", 2000)):
            d.scope.setCurrentIndex(d.scope.findData(group))
            self.assertEqual(d.preview.rowCount(), count)
        d.search.setText("landerkurzel")
        self.assertEqual(d.preview.rowCount(), 1000)
        d.search.setText("region/3997")
        self.assertEqual(d.preview.rowCount(), 1)
        self.assertEqual(d.preview.rows[0].record.numeric_id, 3997)
        d.search.setText(r"region\3997")
        self.assertEqual(d.preview.rowCount(), 1)
        self.assertIs(d.plan, plan)
        self.assertEqual(len(plan.changes), 1)
        d.amount.clear()
        self.assertFalse(d.apply_button.isEnabled())
        self.assertFalse(w._dirty_count())

    def test_numeric_operations_limits_missing_and_noop(self):
        a, b, c = self.record(3), self.record(4), self.record(2)
        plan = self.plan([a, b, c, a], "percent", "15")
        self.assertEqual(len(plan.rows), 3)
        self.assertEqual([x.after for x in plan.changes], ["2.875", "1.162"])
        self.assertEqual((plan.before, plan.after), (Decimal("3.510"), Decimal("4.037")))
        self.assertEqual(plan.rows[2].reason, "Missing field")
        plan = self.plan([a, b], "add", "1,5", "industry")
        self.assertEqual(plan.changes[0].after, "6")
        self.assertIn("Maximum", plan.rows[1].reason)
        self.assertEqual(self.plan([a], "multiply", "2").after, Decimal("5"))
        self.assertEqual(self.plan([a], "add", "-3").changes, ())
        self.assertEqual(self.plan([a], "set", "2.5").changes, ())
        self.assertEqual(self.plan([b], "percent", "0", places=0).changes, ())
        self.assertEqual(self.plan([a], "percent", "-100").changes[0].after, "0")
        self.assertEqual(self.plan([c], "set", "0").changes[0].after, "0")
        for value in ("NaN", "inf", "1,2.3", "", "2e9"):
            with self.assertRaises(ValueError):
                self.plan([a], value=value)
        self.assertFalse(self.w._dirty_count())

    def test_preview_invalidation_and_cancel(self):
        w = self.w
        w.table.selectAll()
        d = BulkDialog(w.model, w.selected_records(), w)
        d.amount.setText("15")
        d.preview_button.click()
        self.assertTrue(d.apply_button.isEnabled())
        self.assertEqual(d.plan.key, "energy")
        d.scope.setCurrentIndex(d.scope.findData("skipped"))
        self.assertTrue(all(r.reason for r in d.preview.rows))
        d.amount.setText("12")
        self.assertFalse(d.apply_button.isEnabled())
        self.assertEqual(d.preview.rowCount(), 0)
        d.preview_button.click()
        d.field.setCurrentIndex(d.field.findData("industry"))
        self.assertFalse(d.precision.isEnabled())
        self.assertFalse(d.apply_button.isEnabled())
        d.reject()
        self.assertFalse(w._dirty_count())
        self.assertFalse(w.model.undo_stack.canUndo())

    def test_bulk_selection_excludes_conflicts_invalid_and_unselected(self):
        w = self.w
        w.scope.setCurrentIndex(w.scope.findData("all"))
        w.txt_filter_owner.setText("AAA")
        w.table.sortByColumn(8, Qt.SortOrder.DescendingOrder)
        w.table.selectAll()
        w.table.selectionModel().select(
            w.proxy.index_for(self.record(4)),
            QItemSelectionModel.SelectionFlag.Deselect | QItemSelectionModel.SelectionFlag.Rows
        )
        self.assertIsNone(w.selected_record())
        self.assertFalse(w.btn_scn.isEnabled())
        self.assertTrue(w.btn_bulk.isEnabled())
        plan = self.plan(w.selected_records())
        self.assertEqual([x.record.numeric_id for x in plan.changes], [3])
        self.assertEqual(len([x for x in plan.rows if "ID conflict" in x.reason]), 2)
        self.assertTrue(w.model.apply_bulk(plan))
        self.assertFalse(w.model.apply_bulk(plan))
        self.assertEqual(w._dirty_count(), 1)
        self.assertEqual(self.record(3).base_fields["energy"], "2.875")
        w.txt_filter_owner.setText("BBB")
        self.assertEqual(w.selected_records(), [])
        self.assertFalse(w.btn_save.isEnabled())
        self.assertFalse(w.btn_bulk.isEnabled())
        w.undo_action.trigger()
        self.assertFalse(w._dirty_count())
        self.assertEqual(self.record(3).base_fields["energy"], "2.50")
        w.redo_action.trigger()
        self.assertEqual(self.record(3).dirty_keys, {"energy"})
        self.assertFalse(w.save_selected())
        self.assertTrue(w.save_all())
        self.assertEqual(list(self.mod.rglob("*.txt")), [self.mod / self.hist / "3.txt"])

    def test_filtered_sort_undo_redo_and_saved_baseline(self):
        w = self.w
        a, b, missing = self.record(3), self.record(4), self.record(2)
        w.proxy.setData(w.proxy.index_for(a, 8), "7.00")
        w.table.sortByColumn(8, Qt.SortOrder.AscendingOrder)
        w.txt_filter_owner.setText("AAA")
        w.table.selectAll()
        plan = self.plan([a, b, missing], "set", "9")
        self.assertTrue(w.model.apply_bulk(plan))
        self.assertEqual(w.model.undo_stack.count(), 2)
        self.assertEqual(w._dirty_count(), 3)
        w.table.setFocus()
        QTest.keyClick(w.table, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(a.base_fields["energy"], "7.00")
        self.assertEqual(a.dirty_keys, {"energy"})
        self.assertEqual(b.base_fields["energy"], "1.010")
        self.assertNotIn("energy", missing.base_fields)
        self.assertEqual(w._dirty_count(), 1)
        QTest.keyClick(w.table, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w._dirty_count(), 3)
        self.assertTrue(w.save_selected())
        self.assertFalse(w._dirty_count())
        w.undo_action.trigger()
        self.assertEqual(w._dirty_count(), 3)
        w.redo_action.trigger()
        self.assertFalse(w._dirty_count())
        w.reload_project()
        self.assertFalse(w.model.undo_stack.canUndo())
        self.assertFalse(w.model.apply_bulk(plan))
        self.assertEqual(self.record(2).base_fields["energy"], "9")

    def test_partial_filter_selection_and_atomic_save(self):
        w = self.w
        w.table.selectAll()
        w.txt_filter_owner.setText("AAA")
        self.assertEqual({r.numeric_id for r in w.selected_records()}, {2, 3, 4, 7})
        w.txt_filter_owner.clear()
        self.assertEqual({r.numeric_id for r in w.selected_records()}, {2, 3, 4, 7})
        self.assertTrue(w.model.apply_bulk(self.plan(w.selected_records())))
        self.assertEqual(w._dirty_count(), 2)
        other = self.root / self.hist / "4.txt"
        other.write_bytes(b"owner=AAA energy=30")
        with patch.object(QMessageBox, "critical") as error:
            self.assertFalse(w.save_selected())
            error.assert_called_once()
        self.assertEqual(w._dirty_count(), 2)
        self.assertEqual(list(self.mod.rglob("*.txt")), [])

    def test_undo_section_and_cell_and_clearing_redo(self):
        w = self.w
        r = self.record(3)
        w.model.edit_section(r, "__scenario__", {"1940.5.1": {"industry": "2"}})
        w.model.edit_section(r, "__extras__", {"foo": "bar"})
        w.model.undo_stack.undo()
        self.assertFalse(r.extras_dirty)
        self.assertTrue(r.scenario_dirty)
        w.model.undo_stack.undo()
        self.assertFalse(r.is_dirty)
        w.proxy.setData(w.proxy.index_for(r, 8), "5")
        self.assertFalse(w.model.undo_stack.canRedo())
        w.model.undo_stack.undo()
        self.assertFalse(r.is_dirty)
