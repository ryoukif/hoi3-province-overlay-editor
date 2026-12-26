import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from hoi3_province_editor.parsers import ProvinceDocument
from hoi3_province_editor.project import Hoi3Project
from hoi3_province_editor.validators import numeric_summary, validate_field


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def edit(row, key, value):
    if value is None:
        row.base_fields.pop(key, None)
    else:
        row.base_fields[key] = value
    row.refresh_base_dirty_key(key)


class Fixture:
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.hist = Path("history/provinces")
        self.rel = self.hist / "group/2 - Old.txt"
        self.mod = self.root / "tfh/mod/demo"
        self.mod.mkdir(parents=True)
        self.definition = write(self.mod.with_suffix(".mod"), b'path = "tfh/mod/demo" # main\n')
        write(self.root / "common/countries.txt", b'AAA = "a"\nBBB = "b"\n')
        write(self.root / self.rel, b'owner=AAA industry=6 energy=1 1939.1.1={ infra=3 }\n')
        write(self.root / "tfh" / self.rel, b'# top\r\nowner=AAA industry=5\r\n')
        write(self.root / self.hist / "10.txt", b'owner=BBB infra=4\n')
        write(self.root / "localisation/province_names.csv", b'PROV2;Old;;Alt;\nPROV10;Ten;;;\n')
        write(self.root / "tfh/localisation/province_names.csv", b'PROV2;Town;;St\xe4dtchen;\n')
        self.p = Hoi3Project()
        self.p.load(self.root, self.definition)


class ParserTests(unittest.TestCase):
    def test_scenario_rename_preserves_inline_comments(self):
        data = b"1941.1.1={ # do not drop\r\n infra=1 }\r\n"
        doc = ProvinceDocument(data)
        out = doc.render({}, {}, {"1942.1.1": {"infra": "3"}})
        self.assertEqual(out, data.replace(b"1941", b"1942").replace(b"infra=1", b"infra=3"))

    def test_patch_preserves_comments_quotes_and_legacy_bytes(self):
        data = (b'#owner = BBB\r\n# caf\xe9\r\nPoints=1  infra=4  infra = 6# keep\r\n'
                b'custom="foo # test" 1940.1.1={add_core=AAA add_core=BBB air_base=3}\r\n')
        d = ProvinceDocument(data)
        self.assertFalse(d.problem)
        self.assertEqual(d.base, {"points": "1", "infra": "6"})
        self.assertEqual(d.extras, {"custom": "foo # test"})
        self.assertEqual(d.blocks["1940.1.1"]["add_core"], ["AAA", "BBB"])
        self.assertEqual(d.render(*d.fields), data)
        d2 = ProvinceDocument(data)
        d2.base["infra"] = "8"
        d2.blocks["1940.1.1"]["air_base"] = "5"
        self.assertEqual(d.render(*d2.fields), data.replace(b"6#", b"8#").replace(b"base=3", b"base=5"))

    def test_duplicate_keys_delete_and_add_block(self):
        doc = ProvinceDocument(b'\xef\xbb\xbfinfra=3 infra=4 # keep\nowner=AAA')
        new = doc.render({"owner": "AAA", "metal": "0"}, {}, {"1940.1.1": {"add_core": ["AAA", "BBB"]}})
        self.assertTrue(new.startswith(b'\xef\xbb\xbf'))
        self.assertIn(b"# keep", new)
        self.assertNotIn(b"infra", new)
        self.assertEqual(new.count(b"add_core = "), 2)

    def test_malformed_and_nested_structures_locked(self):
        for data in (b"1940.2.31={}", b"special={a=1}", b"1940.1.1={a={b=1}}", b"owner AAA", b"foo={"):
            with self.subTest(data=data):
                doc = ProvinceDocument(data)
                self.assertTrue(doc.problem)
                with self.assertRaises(ValueError):
                    doc.render(*doc.fields)

    def test_invalid_values(self):
        for value in ("NaN", "inf", "1_000", "-1", "1.5", "1e10", "abc"):
            self.assertFalse(validate_field("infra", value)[0], value)
        self.assertTrue(validate_field("energy", "2.75")[0])


class ProjectTests(Fixture, unittest.TestCase):
    def test_building_limits_follow_mod(self):
        write(self.root / "tfh/common/buildings.txt", b"infra = { max_level = 10 }")
        write(self.mod / "common/buildings.txt", b"infra = { max_level = 6 # cap\n }")
        self.p.load_mod(self.definition)
        edit(self.p.provinces[1], "infra", "7")
        with self.assertRaisesRegex(ValueError, "Maximum infra level is 6"):
            self.p.save_all()
        self.p.load_game_root(self.root)
        self.assertEqual(self.p.building_limits["infra"], 10)

    def test_modified_existing_file_is_not_overwritten(self):
        target = write(self.mod / self.rel, b"owner=AAA industry=4")
        self.p.load_mod(self.definition)
        edit(self.p.provinces[0], "industry", "5")
        target.write_bytes(b"owner=AAA industry=6")
        with self.assertRaisesRegex(ValueError, "changed on disk"):
            self.p.save_all()
        self.assertEqual(target.read_bytes(), b"owner=AAA industry=6")

    def test_whole_file_override_and_language(self):
        a, b = self.p.provinces
        self.assertEqual((a.numeric_id, b.numeric_id), (2, 10))
        self.assertEqual(a.display_name(), "Town")
        self.assertEqual(a.display_name("german"), "Städtchen")
        self.assertEqual(b.display_name("german"), "Ten")
        self.assertNotIn("energy", a.base_fields)
        self.assertFalse(a.scenario_blocks)
        self.assertIn("energy", a.layer_base_fields["base"])
        edit(a, "industry", None)
        self.p.save_province(a)
        self.p.load_mod(self.definition)
        self.assertNotIn("industry", self.p.provinces[0].base_fields)

    def test_empty_override_and_id_conflict(self):
        write(self.root / self.hist / "other/2.txt", b"industry=4")
        write(self.root / "tfh" / self.hist / "other/2.txt", b"# duplicate")
        self.p.load_mod(self.definition)
        self.assertEqual(numeric_summary(self.p.provinces)["industry"], 5)
        self.assertFalse(self.p.conflicts)
        write(self.mod / self.hist / "other/2.txt", b"industry=4")
        self.p.load_mod(self.definition)
        self.assertEqual(set(self.p.conflicts), {2})
        self.assertEqual(numeric_summary(self.p.provinces)["industry"], 0)
        first = self.p.conflicts[2][0]
        self.assertIsNone(first.effective_write_path)
        edit(first, "industry", "6")
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.p.save_all()

    def test_failed_load_preserves_existing_project(self):
        row = self.p.provinces[0]
        edit(row, "industry", "7")
        for raw in [".", "..", "tfh", "tfh/mod", str(self.root), str(self.root / "tfh"), "mod/missing"]:
            file = write(self.mod.parent / "bad.mod", f'path="{raw}"'.encode())
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.p.load_mod(file)
            self.assertIs(self.p.provinces[0], row)
            self.assertTrue(row.is_dirty)

    def test_invalid_new_mod_names(self):
        for name in (".", "..", "CON", "C:/bad", "../bad", 'a"b', "bad.", "a\nb"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.p.create_mod(name)

    def test_read_only_and_foreign_record(self):
        stale = self.p.provinces[0]
        self.p.load_game_root(self.root)
        self.assertIsNone(self.p.provinces[0].effective_write_path)
        with self.assertRaises(ValueError):
            self.p.save_all()
        self.p.load_mod(self.definition)
        with self.assertRaises(ValueError):
            self.p.save_province(stale)

    def test_unchanged_files_and_backup(self):
        row = self.p.provinces[0]
        target = self.mod / self.rel
        self.p.save_province(row)
        self.assertFalse(target.exists())
        edit(row, "industry", "4")
        self.p.save_all()
        original = target.read_bytes()
        self.assertEqual(original, b"# top\r\nowner=AAA industry=4\r\n")
        edit(row, "industry", "7")
        self.p.save_all()
        self.assertEqual(next(self.p.last_backup.rglob("*.bak")).read_bytes(), original)
        self.assertFalse(row.is_dirty)
        self.assertEqual((self.root / "tfh" / self.rel).read_bytes(), b"# top\r\nowner=AAA industry=5\r\n")

    def test_preflight_validates_entire_batch(self):
        first, second = self.p.provinces
        edit(first, "industry", "9")
        second.scenario_blocks["1940.1.1"] = {"controller": "ZZZ"}
        second.refresh_scenario_dirty()
        with self.assertRaisesRegex(ValueError, "1940.1.1.*ZZZ"):
            self.p.save_all()
        self.assertFalse((self.mod / self.hist).exists())
        self.assertTrue(first.is_dirty)

    def test_external_edits_and_path_tampering(self):
        row = self.p.provinces[0]
        edit(row, "owner", "BBB")
        row.write_target_path = self.root / self.rel
        with self.assertRaises(ValueError):
            self.p.save_all()
        row.write_target_path = self.mod / self.rel
        write(row.write_target_path, b"# other process")
        with self.assertRaisesRegex(ValueError, "appeared"):
            self.p.save_all()
        self.assertEqual(row.write_target_path.read_bytes(), b"# other process")

    def test_failure_after_first_replacement_rolls_back(self):
        target = write(self.mod / self.rel, b"owner=AAA industry=4")
        self.p.load_mod(self.definition)
        a, b = self.p.provinces
        edit(a, "industry", "8")
        edit(b, "infra", "7")
        replace = os.replace

        def fail_second(source, dest):
            if dest == b.effective_write_path:
                raise OSError("simulated failure")
            replace(source, dest)

        with patch("hoi3_province_editor.storage.os.replace", side_effect=fail_second):
            with self.assertRaisesRegex(OSError, "simulated failure"):
                self.p.save_all()
        self.assertTrue(a.is_dirty and b.is_dirty)
        self.assertFalse(b.effective_write_path.exists())
        self.assertEqual(target.read_bytes(), b"owner=AAA industry=4")
        self.assertFalse(list(self.mod.rglob("*.tmp")))
