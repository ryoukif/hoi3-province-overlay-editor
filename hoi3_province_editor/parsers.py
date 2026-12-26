from __future__ import annotations

from .i18n import Message, diagnostic

from collections import defaultdict, OrderedDict
from dataclasses import dataclass
from pathlib import Path
import re

from .models import CountryTagRegistry
from .validators import KEY_RE, MULTI_KEYS, scenario_date

TOKEN_RE = re.compile(r'#[^\r\n]*|"[^"\r\n]*"|[{}="]|[^\s{}="#]+')
KNOWN_KEYS = {
    "owner", "controller", "add_core", "points", "energy", "metal", "rare_materials",
    "crude_oil", "industry", "manpower", "leadership", "infra", "anti_air", "air_base",
    "naval_base", "land_fort", "coastal_fort",
}


def decode_text(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    for codec in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(codec), codec
        except UnicodeDecodeError:
            continue
    raise ValueError("Unsupported text encoding")


def strip_comment(line: str) -> str:
    quoted = False
    for index, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        if char == "#" and not quoted:
            return line[:index].strip()
    return line.strip()


def canonical(key: str) -> str:
    lower = key.lower()
    return lower if lower in KNOWN_KEYS or lower in MULTI_KEYS else key


def building_limits(path: Path) -> dict[str, int]:
    lines = decode_text(path.read_bytes())[0].splitlines()
    text = "\n".join(strip_comment(line) for line in lines)
    limits = {}
    for key, block in re.findall(r"(\w+)\s*=\s*\{([^{}]*)\}", text):
        level = re.search(r"\bmax_level\s*=\s*(\d+)\b", block)
        if level:
            limits[key] = int(level[1])
    return limits


def quote(text: str, force: bool = False) -> str:
    if re.search(r'["\r\n\0]', text):
        raise ValueError("Invalid text value")
    if force or not text or re.search(r'[\s#={}]', text):
        return f'"{text}"'
    return text


@dataclass(frozen=True)
class Assignment:
    start: int
    value_start: int
    end: int


class ProvinceDocument:
    """Track character spans so editing one field leaves unrelated source text intact."""

    def __init__(self, data: bytes):
        self.text, self.encoding = decode_text(data)
        newline = re.search(r"\r\n|\n|\r", self.text)
        self.nl = newline[0] if newline else "\n"
        self.base = OrderedDict()
        self.extras = OrderedDict()
        self.blocks = OrderedDict()
        self.entries = defaultdict(list)
        self.ranges = defaultdict(list)
        self.problem = ""
        try:
            self._parse()
        except ValueError as exc:
            self.problem = diagnostic(exc)

    @property
    def fields(self):
        return self.base, self.extras, self.blocks

    def _parse(self):
        tokens = [m for m in TOKEN_RE.finditer(self.text) if not m[0].startswith("#")]
        current = None
        i = 0
        while i < len(tokens):
            key = tokens[i]
            if key[0] == "}" and current is not None:
                self.ranges[current].append((block_start, key.start(), key.end()))
                current = None
                i += 1
                continue
            if i + 2 >= len(tokens) or tokens[i + 1][0] != "=":
                raise ValueError(Message("Unexpected token {!r} at offset {}", key[0], key.start()))
            token = tokens[i + 2]
            i += 3
            if token[0] == "{":
                if current is not None:
                    raise ValueError(Message("Unsupported nested block {}", key[0]))
                scenario_date(key[0])
                current = key[0]
                block_start = key.start()
                self.blocks.setdefault(current, OrderedDict())
                continue
            if not KEY_RE.fullmatch(key[0]) or token[0] in ('"', "}", "="):
                raise ValueError(Message("Invalid assignment at offset {}", key.start()))
            name = canonical(key[0])
            value = token[0][1:-1] if token[0].startswith('"') else token[0]
            target = self.base if name in KNOWN_KEYS else self.extras
            if current is not None:
                target = self.blocks[current]
            self.entries[current, name].append(Assignment(key.start(), token.start(), token.end()))
            if name in MULTI_KEYS:
                target.setdefault(name, []).append(value)
            else:
                target[name] = value
        if current is not None:
            raise ValueError(Message("Missing closing brace for {}", current))

    def render(self, base, extras, blocks) -> bytes:
        if self.problem:
            raise ValueError(self.problem)
        if any(canonical(key) in KNOWN_KEYS for key in extras):
            raise ValueError("Edit standard province fields in the main table")
        edits = []
        nl = self.nl

        def patch_fields(section, previous, updated):
            additions = []
            indent = "    " if section else ""
            for key in dict.fromkeys([*previous, *updated]):
                if previous.get(key) == updated.get(key):
                    continue
                spans = self.entries[section, key]
                value = updated.get(key)
                values = value if isinstance(value, list) else ([] if value is None else [value])
                # Keep earlier repeated scalars and edit the effective (last) assignment.
                if key not in MULTI_KEYS and values:
                    spans = spans[-1:]
                for index, span in enumerate(spans):
                    if index >= len(values):
                        edits.append((span.start, span.end, ""))
                    else:
                        quoted = self.text[span.value_start] == '"'
                        edits.append((span.value_start, span.end, quote(str(values[index]), quoted)))
                for item in values[len(spans):]:
                    additions.append(f"{indent}{key} = {quote(str(item))}{nl}")
            if additions:
                if section is None:
                    pos = min((v[0][0] for v in self.ranges.values()), default=len(self.text))
                else:
                    pos = self.ranges[section][-1][1]
                prefix = nl if pos and self.text[pos-1] not in "\r\n" else ""
                edits.append((pos, pos, prefix + "".join(additions)))

        patch_fields(None, {**self.base, **self.extras}, {**base, **extras})
        # A renamed date should only change its date token, including on inline blocks.
        renamed = {}
        if len(self.blocks) == len(blocks):
            renamed = {a: b for a, b in zip(self.blocks, blocks)
                       if a not in blocks and b not in self.blocks}
        for name, old in self.blocks.items():
            new_name = renamed.get(name, name)
            if new_name not in blocks:
                for start, _, end in self.ranges[name]:
                    edits.append((start, end, ""))
            else:
                if new_name != name:
                    for start, _, _ in self.ranges[name]:
                        edits.append((start, start + len(name), new_name))
                patch_fields(name, old, blocks[new_name])
        text = self.text
        for start, end, replacement in sorted(edits, reverse=True):
            text = text[:start] + replacement + text[end:]
        for name, fields in blocks.items():
            if name in self.blocks or name in renamed.values():
                continue
            if text and not text.endswith(("\n", "\r")):
                text += nl
            text += f"{name} = {{{nl}"
            for key, value in fields.items():
                for v in value if isinstance(value, list) else [value]:
                    text += f"    {key} = {quote(str(v))}{nl}"
            text += "}" + nl
        data = text.encode(self.encoding)
        check = ProvinceDocument(data)
        if (check.problem or check.base != dict(base) or check.extras != dict(extras)
                or check.blocks.keys() != blocks.keys()
                or any(dict(check.blocks[k]) != dict(v) for k, v in blocks.items())):
            raise ValueError("The generated file did not pass the read-back check")
        return data


class ProvinceParser:
    KNOWN_KEYS = KNOWN_KEYS
    MULTI_KEYS = MULTI_KEYS
    strip_inline_comment = staticmethod(strip_comment)

    @staticmethod
    def parse_file(path: Path):
        doc = ProvinceDocument(path.read_bytes())
        if doc.problem:
            raise ValueError(f"{path}: {doc.problem}")
        return doc.fields

    @staticmethod
    def write_file(path: Path, base_fields, extra_fields, scenario_blocks) -> None:
        doc = ProvinceDocument(path.read_bytes() if path.exists() else b"")
        data = doc.render(base_fields, extra_fields, scenario_blocks)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


class CountryTagParser:
    @staticmethod
    def parse_file(path: Path) -> CountryTagRegistry:
        registry = CountryTagRegistry()
        registry.source_chain.append(path)
        for raw_line in decode_text(path.read_bytes())[0].splitlines():
            line = strip_comment(raw_line)
            if "=" in line:
                key, value = map(str.strip, line.split("=", 1))
                if key:
                    registry.tags[key] = value.strip('"')
        return registry
