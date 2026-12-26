from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from collections import OrderedDict
from typing import Optional


@dataclass
class ProvinceLayerSource:
    layer_name: str  # base, tfh, mod
    file_path: Path
    read_only: bool


@dataclass
class ProvinceRecord:
    province_id: str
    relative_path: Path
    numeric_id: int | None = None
    localised_names: dict[str, str] = field(default_factory=dict)
    exclusion_reason: str = ""
    source_bytes: bytes = field(default=b"", repr=False)
    sources: list[ProvinceLayerSource] = field(default_factory=list)
    base_fields: OrderedDict[str, object] = field(default_factory=OrderedDict)
    extra_fields: OrderedDict[str, object] = field(default_factory=OrderedDict)
    scenario_blocks: OrderedDict[str, OrderedDict[str, object]] = field(default_factory=OrderedDict)
    dirty_keys: set[str] = field(default_factory=set)
    dirty_extras: set[str] = field(default_factory=set)
    scenario_dirty: bool = False
    extras_dirty: bool = False
    write_target_path: Optional[Path] = None
    layer_base_fields: dict[str, OrderedDict[str, object]] = field(default_factory=dict, repr=False)
    layer_extra_fields: dict[str, OrderedDict[str, object]] = field(default_factory=dict, repr=False)
    layer_scenario_blocks: dict[str, OrderedDict[str, OrderedDict[str, object]]] = field(default_factory=dict, repr=False)
    _clean_base_fields: OrderedDict[str, object] = field(default_factory=OrderedDict, repr=False)
    _clean_extra_fields: OrderedDict[str, object] = field(default_factory=OrderedDict, repr=False)
    _clean_scenario_blocks: OrderedDict[str, OrderedDict[str, object]] = field(default_factory=OrderedDict, repr=False)

    def display_name(self, language: str = "english") -> str:
        fallback = self.province_id.partition(" - ")[2] or self.province_id
        return self.localised_names.get(language) or self.localised_names.get("english") or fallback

    @property
    def effective_write_path(self) -> Optional[Path]:
        return self.write_target_path

    @property
    def has_mod_override(self) -> bool:
        return any(src.layer_name == "mod" for src in self.sources)

    @property
    def is_dirty(self) -> bool:
        return bool(self.dirty_keys or self.dirty_extras or self.scenario_dirty or self.extras_dirty)

    @staticmethod
    def _copy_value(value: object) -> object:
        if isinstance(value, list):
            return list(value)
        return value

    @classmethod
    def _copy_mapping(cls, mapping: OrderedDict[str, object]) -> OrderedDict[str, object]:
        return OrderedDict((key, cls._copy_value(value)) for key, value in mapping.items())

    @classmethod
    def _copy_nested_mapping(
        cls,
        mapping: OrderedDict[str, OrderedDict[str, object]],
    ) -> OrderedDict[str, OrderedDict[str, object]]:
        return OrderedDict((date, cls._copy_mapping(entries)) for date, entries in mapping.items())

    def register_layer_data(
        self,
        layer_name: str,
        base_fields: OrderedDict[str, object],
        extra_fields: OrderedDict[str, object],
        scenario_blocks: OrderedDict[str, OrderedDict[str, object]],
    ) -> None:
        self.layer_base_fields[layer_name] = self._copy_mapping(base_fields)
        self.layer_extra_fields[layer_name] = self._copy_mapping(extra_fields)
        self.layer_scenario_blocks[layer_name] = self._copy_nested_mapping(scenario_blocks)

    def mark_clean(self) -> None:
        self._clean_base_fields = self._copy_mapping(self.base_fields)
        self._clean_extra_fields = self._copy_mapping(self.extra_fields)
        self._clean_scenario_blocks = self._copy_nested_mapping(self.scenario_blocks)
        self.dirty_keys.clear()
        self.dirty_extras.clear()
        self.scenario_dirty = False
        self.extras_dirty = False

    def refresh_base_dirty_key(self, key: str) -> None:
        current = self.base_fields.get(key)
        clean = self._clean_base_fields.get(key)
        if current == clean:
            self.dirty_keys.discard(key)
        else:
            self.dirty_keys.add(key)

    def refresh_extras_dirty(self) -> None:
        self.extras_dirty = self.extra_fields != self._clean_extra_fields
        if not self.extras_dirty:
            self.dirty_extras.clear()

    def refresh_scenario_dirty(self) -> None:
        self.scenario_dirty = self.scenario_blocks != self._clean_scenario_blocks

    def scenario_summary(self) -> str:
        if not self.scenario_blocks:
            return "-"
        parts: list[str] = []
        for date, entries in self.scenario_blocks.items():
            if entries:
                keys = ", ".join(entries.keys())
                parts.append(f"{date} ({keys})")
            else:
                parts.append(f"{date} (empty)")
        return " | ".join(parts)

    def source_summary(self) -> str:
        if not self.sources:
            return "-"
        return " -> ".join(src.layer_name for src in self.sources)


@dataclass
class CountryTagRegistry:
    tags: dict[str, str] = field(default_factory=dict)
    source_chain: list[Path] = field(default_factory=list)

    def is_valid_tag(self, tag: str) -> bool:
        return tag in self.tags
