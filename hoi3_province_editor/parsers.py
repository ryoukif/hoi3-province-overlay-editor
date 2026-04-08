from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import re

from .models import CountryTagRegistry


COMMENT_RE = re.compile(r"\s+#.*$")
TOKEN_RE = re.compile(r'"[^"]*"|\{|\}|=|[^\s\{\}=]+')


class ProvinceParser:
    KNOWN_KEYS = {
        "owner",
        "controller",
        "add_core",
        "points",
        "energy",
        "metal",
        "rare_materials",
        "crude_oil",
        "industry",
        "manpower",
        "leadership",
        "infra",
        "anti_air",
        "air_base",
        "naval_base",
        "land_fort",
        "coastal_fort",
    }

    MULTI_KEYS = {"add_core"}

    @staticmethod
    def strip_inline_comment(line: str) -> str:
        return COMMENT_RE.sub("", line).strip()

    @classmethod
    def parse_file(cls, path: Path) -> tuple[OrderedDict[str, object], OrderedDict[str, object], OrderedDict[str, OrderedDict[str, object]]]:
        base_fields: OrderedDict[str, object] = OrderedDict()
        extra_fields: OrderedDict[str, object] = OrderedDict()
        scenario_blocks: OrderedDict[str, OrderedDict[str, object]] = OrderedDict()

        text = path.read_text(encoding="utf-8", errors="ignore")
        cleaned = "\n".join(cls.strip_inline_comment(line) for line in text.splitlines())
        tokens = [tok for tok in TOKEN_RE.findall(cleaned) if tok and not tok.isspace()]

        i = 0
        n = len(tokens)
        while i < n:
            key = tokens[i]
            if key in {"{", "}", "="}:
                i += 1
                continue
            if i + 1 >= n or tokens[i + 1] != "=":
                i += 1
                continue

            i += 2  # skip key and '='
            if i >= n:
                break

            # block: DATE = { ... }
            if tokens[i] == "{":
                i += 1
                block = scenario_blocks.setdefault(key, OrderedDict())
                while i < n and tokens[i] != "}":
                    inner_key = tokens[i]
                    if inner_key in {"{", "}", "="}:
                        i += 1
                        continue
                    if i + 1 < n and tokens[i + 1] == "=":
                        i += 2
                        if i < n and tokens[i] not in {"{", "}", "="}:
                            cls._insert_entry(block, inner_key, cls._normalize_token(tokens[i]))
                            i += 1
                        else:
                            # nested block is not expected here; skip gracefully
                            continue
                    else:
                        i += 1
                if i < n and tokens[i] == "}":
                    i += 1
                continue

            value = cls._normalize_token(tokens[i])
            target = base_fields if key in cls.KNOWN_KEYS else extra_fields
            cls._insert_entry(target, key, value)
            i += 1

        return base_fields, extra_fields, scenario_blocks

    @staticmethod
    def _normalize_token(token: str) -> str:
        token = token.strip()
        if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
            return token[1:-1]
        return token

    @classmethod
    def _insert_entry(cls, mapping: OrderedDict[str, object], key: str, value: str) -> None:
        if key in cls.MULTI_KEYS:
            existing = mapping.get(key)
            if existing is None:
                mapping[key] = [value]
            elif isinstance(existing, list):
                existing.append(value)
            else:
                mapping[key] = [existing, value]
        else:
            mapping[key] = value

    @classmethod
    def write_file(
        cls,
        path: Path,
        base_fields: OrderedDict[str, object],
        extra_fields: OrderedDict[str, object],
        scenario_blocks: OrderedDict[str, OrderedDict[str, object]],
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        ordered_main_keys = [
            "owner", "controller", "add_core",
            "points",
            "energy", "metal", "rare_materials", "crude_oil",
            "industry", "manpower", "leadership",
            "infra", "anti_air", "air_base", "naval_base",
            "land_fort", "coastal_fort",
        ]
        with path.open("w", encoding="utf-8", newline="\n") as f:
            written: set[str] = set()
            for key in ordered_main_keys:
                if key in base_fields:
                    cls._write_key_value(f, key, base_fields[key])
                    written.add(key)
            for key, value in base_fields.items():
                if key not in written:
                    cls._write_key_value(f, key, value)
            if extra_fields:
                if base_fields:
                    f.write("\n")
                for key, value in extra_fields.items():
                    cls._write_key_value(f, key, value)
            if scenario_blocks:
                f.write("\n")
                for date, entries in scenario_blocks.items():
                    f.write(f"{date} = {{\n")
                    for key, value in entries.items():
                        cls._write_key_value(f, key, value, indent="    ")
                    f.write("}\n\n")

    @staticmethod
    def _write_key_value(f, key: str, value: object, indent: str = "") -> None:
        if isinstance(value, list):
            for item in value:
                item_text = str(item).strip()
                if item_text:
                    f.write(f"{indent}{key} = {item_text}\n")
        else:
            value_text = str(value).strip()
            if value_text:
                f.write(f"{indent}{key} = {value_text}\n")


class CountryTagParser:
    @staticmethod
    def parse_file(path: Path) -> CountryTagRegistry:
        registry = CountryTagRegistry()
        registry.source_chain.append(path)
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = ProvinceParser.strip_inline_comment(raw_line)
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = map(str.strip, line.split("=", 1))
                value = value.strip().strip('"')
                if key:
                    registry.tags[key] = value
        return registry
