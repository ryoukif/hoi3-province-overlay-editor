from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .models import CountryTagRegistry, ProvinceLayerSource, ProvinceRecord
from .parsers import CountryTagParser, ProvinceParser


class Hoi3Project:
    def __init__(self) -> None:
        self.game_root: Path | None = None
        self.mod_root: Path | None = None
        self.mod_def_path: Path | None = None
        self.base_root: Path | None = None
        self.tfh_root: Path | None = None
        self.country_registry = CountryTagRegistry()
        self.provinces: list[ProvinceRecord] = []
        self._province_by_relpath: dict[Path, ProvinceRecord] = {}

    def load_game_root(self, game_root: Path) -> None:
        self.game_root = game_root
        self.base_root = game_root
        self.tfh_root = game_root / "tfh"
        self.mod_root = None
        self.mod_def_path = None
        self.country_registry = CountryTagRegistry()
        self.provinces = []
        self._province_by_relpath = {}
        self._load_country_registry()
        self._load_province_layers(include_mod=False)

    def load_mod(self, mod_def_path: Path) -> None:
        if self.game_root is None:
            raise ValueError("Game root must be loaded before a mod can be opened.")
        self.mod_def_path = mod_def_path
        mod_data = self._parse_mod_definition(mod_def_path)
        relative_mod_path = mod_data.get("path", "")
        if not relative_mod_path:
            raise ValueError("Mod definition does not contain a path entry.")
        self.mod_root = self._resolve_mod_root(mod_def_path, relative_mod_path)

        self.country_registry = CountryTagRegistry()
        self.provinces = []
        self._province_by_relpath = {}
        self._load_country_registry()
        self._load_province_layers(include_mod=True)

    def create_mod(self, mod_name: str) -> Path:
        if self.tfh_root is None:
            raise ValueError("Load a game folder first.")
        safe_name = mod_name.strip()
        if not safe_name:
            raise ValueError("Mod name cannot be empty.")

        mod_dir = self.tfh_root / "mod" / safe_name
        mod_def = self.tfh_root / "mod" / f"{safe_name}.mod"
        if mod_dir.exists() or mod_def.exists():
            raise ValueError("A mod with that name already exists.")

        (mod_dir / "history" / "provinces").mkdir(parents=True, exist_ok=True)
        (mod_dir / "common").mkdir(parents=True, exist_ok=True)

        mod_def.write_text(
            f'name = "{safe_name}"\npath = "mod/{safe_name}"\n',
            encoding="utf-8",
            newline="\n",
        )
        return mod_def

    def save_province(self, province: ProvinceRecord) -> None:
        target = province.effective_write_path
        if target is None:
            raise ValueError("No writable target path available for this province.")
        target.parent.mkdir(parents=True, exist_ok=True)
        ProvinceParser.write_file(target, province.base_fields, province.extra_fields, province.scenario_blocks)
        if not province.has_mod_override:
            province.sources.append(ProvinceLayerSource(layer_name="mod", file_path=target, read_only=False))
        province.register_layer_data("mod", province.base_fields, province.extra_fields, province.scenario_blocks)
        province.mark_clean()

    def save_all(self) -> None:
        for province in self.provinces:
            if province.is_dirty:
                self.save_province(province)

    def visible_provinces(self) -> Iterable[ProvinceRecord]:
        return self.provinces

    def _load_country_registry(self) -> None:
        chain: list[Path] = []
        if self.base_root:
            chain.append(self.base_root / "common" / "countries.txt")
        if self.tfh_root:
            chain.append(self.tfh_root / "common" / "countries.txt")
        if self.mod_root:
            chain.append(self.mod_root / "common" / "countries.txt")

        merged = CountryTagRegistry()
        for path in chain:
            if path.exists():
                partial = CountryTagParser.parse_file(path)
                merged.source_chain.extend(partial.source_chain)
                merged.tags.update(partial.tags)
        self.country_registry = merged

    def _load_province_layers(self, include_mod: bool) -> None:
        layers: list[tuple[str, Path, bool]] = []
        if self.base_root:
            layers.append(("base", self.base_root / "history" / "provinces", True))
        if self.tfh_root:
            layers.append(("tfh", self.tfh_root / "history" / "provinces", True))
        if include_mod and self.mod_root:
            layers.append(("mod", self.mod_root / "history" / "provinces", False))

        for layer_name, provinces_root, read_only in layers:
            if not provinces_root.exists():
                continue
            for path in sorted(provinces_root.rglob("*.txt")):
                rel = path.relative_to(provinces_root)
                record = self._province_by_relpath.get(rel)
                if record is None:
                    record = ProvinceRecord(province_id=path.stem, relative_path=rel)
                    self._province_by_relpath[rel] = record
                    self.provinces.append(record)
                record.sources.append(ProvinceLayerSource(layer_name=layer_name, file_path=path, read_only=read_only))
                base_fields, extra_fields, scenario_blocks = ProvinceParser.parse_file(path)
                record.register_layer_data(layer_name, base_fields, extra_fields, scenario_blocks)
                record.base_fields.update(base_fields)
                record.extra_fields.update(extra_fields)
                record.scenario_blocks.update(scenario_blocks)

        if include_mod and self.mod_root:
            mod_province_root = self.mod_root / "history" / "provinces"
            for record in self.provinces:
                record.write_target_path = mod_province_root / record.relative_path
        else:
            for record in self.provinces:
                record.write_target_path = None

        for record in self.provinces:
            record.mark_clean()

        self.provinces.sort(key=lambda r: (self._safe_int(r.province_id), r.province_id.lower(), str(r.relative_path).lower()))

    def _resolve_mod_root(self, mod_def_path: Path, relative_mod_path: str) -> Path:
        raw = Path(relative_mod_path.replace("\\", "/"))
        candidates: list[Path] = []
        if raw.is_absolute():
            candidates.append(raw)
        else:
            if self.tfh_root is not None:
                candidates.append((self.tfh_root / raw).resolve())
                if raw.parts and raw.parts[0].lower() == "tfh" and self.game_root is not None:
                    candidates.append((self.game_root / raw).resolve())
            if self.game_root is not None:
                candidates.append((self.game_root / raw).resolve())
            candidates.append((mod_def_path.parent.parent / raw.name).resolve())
            candidates.append((mod_def_path.parent / raw.name).resolve())

        normalized: list[Path] = []
        seen = set()
        for candidate in candidates:
            candidate = candidate.resolve()
            if candidate not in seen:
                normalized.append(candidate)
                seen.add(candidate)

        for candidate in normalized:
            if candidate.exists():
                return candidate
        return normalized[0]

    @staticmethod
    def _safe_int(text: str) -> int:
        try:
            return int(text)
        except ValueError:
            return 10**12

    @staticmethod
    def _parse_mod_definition(path: Path) -> dict[str, str]:
        data: dict[str, str] = {}
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = ProvinceParser.strip_inline_comment(raw_line)
                if not line or "=" not in line:
                    continue
                key, value = map(str.strip, line.split("=", 1))
                data[key] = value.strip().strip('"')
        return data
