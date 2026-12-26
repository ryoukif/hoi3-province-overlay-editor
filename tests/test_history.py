from collections import OrderedDict
from datetime import date
from pathlib import Path
import tempfile
import unittest

from hoi3_province_editor.history import fields_at
from hoi3_province_editor.localisation import load_names
from hoi3_province_editor.models import ProvinceRecord
from tools.check_reference import compare_save, save_fields


class HistoryTests(unittest.TestCase):
    def test_inclusive_immutable_ordered_history(self):
        r = ProvinceRecord("1", Path("1.txt"))
        r.base_fields.update(owner="AAA", controller="AAA", add_core=["AAA"])
        r.scenario_blocks.update(OrderedDict([
            ("1944.6.20", {"anti_air": "3", "remove_core": ["AAA"]}),
            ("1943.2.1", {"anti_air": "2", "add_core": ["BBB"]}),
            ("1940.5.28", {"owner": "BBB", "radar_station": "1"}),
        ]))
        self.assertNotIn("anti_air", fields_at(r, date(1943, 1, 31)))
        early = fields_at(r, date(1943, 2, 1))
        self.assertEqual(early["anti_air"], "2")
        self.assertEqual(early["controller"], "BBB")
        self.assertEqual(early["add_core"], ["AAA", "BBB"])
        late = fields_at(r, date(1944, 6, 20))
        self.assertEqual(late["radar_station"], "1")
        self.assertEqual(late["anti_air"], "3")
        self.assertEqual(late["add_core"], ["BBB"])
        self.assertEqual(r.base_fields["add_core"], ["AAA"])
        self.assertNotIn("anti_air", r.base_fields)

    def test_ownership_change_preserves_foreign_control(self):
        r = ProvinceRecord("2", Path("2.txt"))
        r.base_fields.update(owner="AAA", controller="CCC")
        r.scenario_blocks["1940.5.10"] = {"owner": "BBB"}
        self.assertEqual(fields_at(r, date(1940, 5, 10))["controller"], "CCC")

    def test_save_uses_maxima_not_damaged_or_stock_values(self):
        actual = save_fields('\tindustry=\n\t{\n 2.00 4.00 \t}\n\tpool=\n\t{\n\t\tenergy=12345\n\t}\n'
                             '\tmax_producing=\n\t{\n\t\tenergy=2.750\n\t}\n\tcore="BBB"\n\tcore="AAA"\n')
        self.assertEqual(actual["energy"], 2.75)
        self.assertEqual(actual["industry"], 4)
        self.assertEqual(actual["add_core"], ["AAA", "BBB"])

    def test_start_save_comparison_counts_missing_and_skips_leaders(self):
        r = ProvinceRecord("1", Path("1.txt"))
        r.scenario_blocks["1941.6.22"] = {"controller": "AAA"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.hoi3"
            path.write_bytes(b'date="1941.6.22.0"\n1=\n{\n\tcontroller="AAA"\n}\n1=\n\t\t{\n\t\t}\n')
            self.assertEqual(compare_save(path, {1: r}), 0)
            self.assertEqual(compare_save(path, {1: r, 2: r}), 1)
            r.scenario_blocks["1941.6.22"]["controller"] = "BBB"
            self.assertEqual(compare_save(path, {1: r}), 1)

    def test_localisation_override_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            roots = [Path(tmp) / layer for layer in ("base", "tfh", "mod")]
            for root, data in zip(roots, (b"PROV2;Old;;Alt;\nPROV3;Keep;;;\n",
                                          b'PROV2;"New; Town";;St\xe4dtchen;\n',
                                          b"\xef\xbb\xbfPROV2;Newest;;;\n")):
                (root / "localisation").mkdir(parents=True)
                (root / "localisation/test.csv").write_bytes(data)
            self.assertEqual(load_names(roots[:2])[2], {"english": "New; Town", "german": "Städtchen"})
            names = load_names(roots)
            self.assertEqual(names[3]["english"], "Keep")
            self.assertEqual(names[2], {"english": "Newest"})
            row = ProvinceRecord("2", Path("2.txt"), localised_names=names[2])
            self.assertEqual(row.display_name("german"), "Newest")
