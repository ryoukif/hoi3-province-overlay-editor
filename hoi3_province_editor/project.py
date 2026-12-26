from __future__ import annotations

from .i18n import Message, diagnostic

from collections import defaultdict
from pathlib import Path
import re
from typing import Callable, Iterable

from .localisation import load_names
from .models import CountryTagRegistry, ProvinceLayerSource, ProvinceRecord
from .parsers import CountryTagParser, ProvinceDocument, building_limits, decode_text, strip_comment
from .storage import checked_path, commit_changes, prepare_change


class Hoi3Project:
    def __init__(self) -> None:
        self.game_root: Path | None = None
        self.mod_root: Path | None = None
        self.mod_def_path: Path | None = None
        self.classic_map_mod = False
        self.base_root: Path | None = None
        self.tfh_root: Path | None = None
        self.country_registry = CountryTagRegistry()
        self.building_limits: dict[str, int] = {}
        self.layer_limits: dict[str, dict[str, int]] = {}
        self.provinces: list[ProvinceRecord] = []
        self._province_by_relpath: dict[Path, ProvinceRecord] = {}
        self.conflicts: dict[int, list[ProvinceRecord]] = {}
        self.layer_problems: dict[tuple[Path, str], str] = {}
        self.last_backup: Path | None = None

    def load_game_root(self, game_root: Path) -> None:
        self.load(game_root)

    def load_mod(self, mod_def_path: Path) -> None:
        if self.game_root is None:
            raise ValueError("Load a game folder first.")
        self.load(self.game_root, mod_def_path)

    def load(self, game_root: Path, mod_def_path: Path | None = None, *,
             progress: Callable[[int, int], None] | None = None) -> None:
        # A failed load must leave the previous project and its pending changes intact.
        candidate = Hoi3Project()
        candidate.game_root = candidate.base_root = game_root.resolve(strict=True)
        if not (candidate.game_root / "history/provinces").is_dir():
            raise ValueError("Select the HOI3 folder containing history/provinces.")
        candidate.tfh_root = candidate.game_root / "tfh"
        if mod_def_path is not None:
            candidate.mod_def_path = mod_def_path.resolve(strict=True)
            candidate.mod_root, candidate.classic_map_mod = candidate._read_mod_definition(candidate.mod_def_path)
        candidate._load_layers(progress)
        self.__dict__.update(candidate.__dict__)

    @property
    def writable(self) -> bool:
        return self.mod_root is not None and not self.classic_map_mod

    def _read_mod_definition(self, definition: Path) -> tuple[Path, bool]:
        if definition.suffix.lower() != ".mod":
            raise ValueError("Select a .mod definition.")
        data = {}
        extends, replaces = set(), set()
        for raw in decode_text(definition.read_bytes())[0].splitlines():
            line = strip_comment(raw)
            if "=" not in line:
                continue
            key, value = map(str.strip, line.split("=", 1))
            if key.lower() in {"replace_path", "dependencies", "archive"}:
                raise ValueError(Message("Unsupported mod directive {}. Cannot determine effective files.", key))
            if key.lower() == "path" and "path" in data:
                raise ValueError("Multiple mod paths in definition.")
            value = value.strip('"')
            if key.lower() == "extend":
                extends.add(value.casefold())
            elif key.lower() == "replace":
                replaces.add(value.casefold())
            else:
                data[key.lower()] = value

        if replaces or extends:
            # Pre-TFH map replacements have no path entry. Only the matching
            # sibling folder in the base game's mod directory is unambiguous.
            if (definition.parent != self.game_root / "mod" or "path" in data
                    or replaces != {"map"} or "map" in extends
                    or not {"common", "history", "localisation"} <= extends):
                raise ValueError("Unsupported legacy mod layout.")
            folder = checked_path(self.game_root, Path("mod") / definition.stem)
            if not folder.is_dir():
                raise ValueError("Unsupported legacy mod layout.")
            return folder, True
        if not data.get("path"):
            raise ValueError("Missing mod path.")
        return self._resolve_mod_root(definition, data["path"]), False

    def _resolve_mod_root(self, mod_def_path: Path, relative_mod_path: str) -> Path:
        raw = Path(relative_mod_path.replace("\\", "/"))
        if not raw.parts or ".." in raw.parts or (raw.anchor and not raw.is_absolute()):
            raise ValueError("Invalid mod path.")
        allowed = [self.tfh_root / "mod", self.game_root / "mod"]
        if raw.is_absolute():
            options = [raw]
        else:
            options = [self.tfh_root / raw, self.game_root / raw, mod_def_path.parent / raw]
        for path in dict.fromkeys(options):
            if not path.is_dir() or path.resolve() != path:
                continue
            # External mods must be in a separate folder beside their own descriptor.
            if path.is_relative_to(self.game_root):
                if any(path.parent == folder for folder in allowed):
                    return path
            elif path.parent == mod_def_path.parent and not self.game_root.is_relative_to(path):
                return path
        raise ValueError("Unsafe or missing mod folder. Use a dedicated folder under tfh/mod or mod, "
                         "or a separate external folder next to its .mod file.")

    def create_mod(self, mod_name: str) -> Path:
        if self.tfh_root is None:
            raise ValueError("Load a game folder first.")
        name = mod_name.strip()
        if (not name or name.endswith(".") or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
                or re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?", name)):
            raise ValueError("Use a valid single folder name.")
        folder = checked_path(self.tfh_root, Path("mod") / name)
        definition = checked_path(self.tfh_root, Path("mod") / f"{name}.mod")
        if folder.exists() or definition.exists():
            raise ValueError("A mod with that name already exists.")
        folder.mkdir(parents=True)
        (folder / "history/provinces").mkdir(parents=True)
        (folder / "common").mkdir()
        with definition.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(f'name = "{name}"\npath = "mod/{name}"\n')
        return definition

    def _load_layers(self, progress=None):
        layers = [("base", self.base_root)]
        if not self.classic_map_mod:
            layers.append(("tfh", self.tfh_root))
        if self.mod_root:
            layers.append(("mod", self.mod_root))
        if progress:
            progress(0, 0)
        names = load_names([root for _, root in layers])
        files = {layer: sorted((root / "history/provinces").rglob("*.txt")) for layer, root in layers}
        total = sum(len(paths) for paths in files.values())
        done = 0
        for layer, root in layers:
            buildings = root / "common/buildings.txt"
            if buildings.is_file():
                self.building_limits = building_limits(buildings)
            self.layer_limits[layer] = self.building_limits.copy()
            countries = root / "common/countries.txt"
            if countries.exists():
                partial = CountryTagParser.parse_file(countries)
                self.country_registry.source_chain.extend(partial.source_chain)
                self.country_registry.tags.update(partial.tags)
            directory = root / "history/provinces"
            for path in files[layer]:
                if progress and done % 128 == 0:
                    progress(done, total)
                done += 1
                rel = path.relative_to(directory)
                record = self._province_by_relpath.get(rel)
                if record is None:
                    match = re.match(r"^([0-9]+)(?=\s|-|$)", path.stem)
                    number = int(match[1]) if match else None
                    record = ProvinceRecord(path.stem, rel, numeric_id=number,
                                            localised_names=names.get(number, {}))
                    self._province_by_relpath[rel] = record
                    self.provinces.append(record)
                record.sources.append(ProvinceLayerSource(layer, path, layer != "mod" or not self.writable))
                record.source_bytes = path.read_bytes()
                doc = ProvinceDocument(record.source_bytes)
                record.register_layer_data(layer, *doc.fields)
                if doc.problem:
                    self.layer_problems[rel, layer] = doc.problem
                # Same relative path means a complete replacement, even for an empty file.
                record.base_fields, record.extra_fields, record.scenario_blocks = doc.fields
                record.exclusion_reason = doc.problem
        active = defaultdict(list)
        for record in self.provinces:
            if record.numeric_id is None:
                record.exclusion_reason = "Missing numeric province ID"
            elif not (record.base_fields or record.extra_fields or record.scenario_blocks
                      or record.exclusion_reason):
                record.exclusion_reason = "Empty override"
            else:
                active[record.numeric_id].append(record)
        self.conflicts = {key: items for key, items in active.items() if len(items) > 1}
        for number, items in self.conflicts.items():
            for record in items:
                record.exclusion_reason = Message("ID conflict {} ({} files)", number, len(items))
        for record in self.provinces:
            if self.writable and not record.exclusion_reason:
                record.write_target_path = self.mod_root / "history/provinces" / record.relative_path
            record.mark_clean()
        self.provinces.sort(key=lambda r: (r.numeric_id is None, r.numeric_id,
                                           bool(r.exclusion_reason), str(r.relative_path).casefold()))
        if progress:
            progress(total, total)

    def save_province(self, province: ProvinceRecord) -> None:
        self.save_provinces([province])

    def save_all(self) -> None:
        self.save_provinces(self.provinces)

    def save_provinces(self, records: Iterable[ProvinceRecord]) -> None:
        if not self.mod_def_path or not self.mod_root:
            raise ValueError("Open a mod before saving.")
        if not self.writable:
            raise ValueError("Legacy map mods are read only.")
        if self._read_mod_definition(self.mod_def_path) != (self.mod_root, False):
            raise ValueError("Mod path changed. Reload before saving.")
        changes = []
        for record in records:
            if self._province_by_relpath.get(record.relative_path) is not record:
                raise ValueError("This province belongs to a different project.")
            if not record.is_dirty:
                continue
            try:
                changes.append(prepare_change(self.mod_root, record, self.country_registry, self.building_limits))
            except (OSError, ValueError) as exc:
                raise ValueError(Message("{} — {}", record.relative_path, diagnostic(exc))) from exc
        self.last_backup = commit_changes(self.mod_root, changes)
        for change in changes:
            record = change.record
            if not record.has_mod_override:
                record.sources.append(ProvinceLayerSource("mod", change.target, False))
            record.source_bytes = change.content
            record.register_layer_data("mod", record.base_fields, record.extra_fields, record.scenario_blocks)
            record.mark_clean()

    def visible_provinces(self) -> Iterable[ProvinceRecord]:
        return self.provinces
