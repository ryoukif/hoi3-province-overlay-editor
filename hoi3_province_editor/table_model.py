"""Source records are addressed by relative file path. View rows exist only in the proxy."""
from __future__ import annotations

from copy import deepcopy
from math import isfinite

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QUndoCommand, QUndoStack

from .i18n import UiText
from .localisation import DEFAULT_LANGUAGE, searchable
from .validators import NUMERIC_KEYS, coerce_display_value, record_issues, validate_field


DIRTY_BG = QColor("#604819")
INVALID_BG = QColor("#7e3541")
DEFAULT_BG = QColor("#15212e")
NONEDITABLE_BG = QColor("#1c2b39")
MOD_OVERRIDE_BG = QColor("#1a3551")
MOD_OVERRIDE_NONEDIT_BG = QColor("#1d3d59")
DIFF_TFH_BG = QColor("#1a403e")
DIFF_MOD_BG = QColor("#34436a")
CELL_FG = QColor("#e6edf3")
CELL_FG_MUTED = QColor("#bed0df")


Role = Qt.ItemDataRole


class ProvinceEdits(QUndoCommand):
    """One user action, independent of current filter, sort order and selection."""

    def __init__(self, model, key, changes):
        super().__init__()
        self.model = model
        self.key = key
        self.changes = changes

    def _apply(self, forward):
        for record, before, after in self.changes:
            value = after if forward else before
            if self.key == "__scenario__":
                record.scenario_blocks = deepcopy(value)
                record.refresh_scenario_dirty()
            elif self.key == "__extras__":
                record.extra_fields = deepcopy(value)
                record.refresh_extras_dirty()
            else:
                if value is None:
                    record.base_fields.pop(self.key, None)
                else:
                    record.base_fields[self.key] = deepcopy(value)
                record.refresh_base_dirty_key(self.key)
        self.model.refresh_many([r for r, _, _ in self.changes])
        self.model.recordsChanged.emit()

    def undo(self):
        self._apply(False)

    def redo(self):
        self._apply(True)


class ProvinceTableModel(QAbstractTableModel):
    recordsChanged = pyqtSignal()
    COLUMN_DEFS = [
        ("ID / Province", "province_id", "Province ID and localised name"),
        ("Own", "owner", "owner = owner tag"),
        ("Ctrl", "controller", "controller = controller tag"),
        ("Core", "add_core", "add_core = core tags, comma-separated"),
        ("VP", "points", "points = Victory Points"),
        ("IC", "industry", "industry = Industry"),
        ("MP", "manpower", "manpower = Manpower"),
        ("Ldr", "leadership", "leadership = Leadership"),
        ("Eng", "energy", "energy = Energy"),
        ("Met", "metal", "metal = Metal"),
        ("Rare", "rare_materials", "rare_materials = Rare materials"),
        ("Oil", "crude_oil", "crude_oil = Crude oil"),
        ("Inf", "infra", "infra = Infrastructure"),
        ("AA", "anti_air", "anti_air = Anti-air"),
        ("AB", "air_base", "air_base = Air base"),
        ("NB", "naval_base", "naval_base = Naval base"),
        ("LF", "land_fort", "land_fort = Land fort"),
        ("CF", "coastal_fort", "coastal_fort = Coastal fort"),
        ("Scn", "__scenario__", "Scenario summary"),
        ("X", "__extras__", "Number of extra fields"),
        ("Diff", "__diff__", "Changes between base, TFH and mod"),
        ("Src", "__source__", "Loaded layers: base → tfh → mod"),
    ]

    EDITABLE_KEYS = {
        "owner", "controller", "add_core", "points", "industry", "manpower",
        "leadership", "energy", "metal", "rare_materials", "crude_oil",
        "infra", "anti_air", "air_base", "naval_base", "land_fort", "coastal_fort",
    }

    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.ui = getattr(parent, "ui", UiText())
        self.undo_stack = QUndoStack(self)
        self.language = DEFAULT_LANGUAGE
        self.set_project(project)

    def set_project(self, project):
        self.undo_stack.clear()
        self.beginResetModel()
        self.project = project
        self.rows = project.provinces
        self.by_path = {r.relative_path: i for i, r in enumerate(self.rows)}
        self.search_text = [self._search_text(r) for r in self.rows]
        self.sort_keys = {}
        self._issues = {}
        self.endResetModel()

    @staticmethod
    def _search_text(record):
        return searchable(" | ".join([
            record.province_id, str(record.relative_path), *record.localised_names.values(),
            record.base_fields.get("owner", ""), record.base_fields.get("controller", ""),
            ", ".join(record.base_fields.get("add_core", [])),
        ]))

    def issues(self, record):
        path = record.relative_path
        if path not in self._issues:
            self._issues[path] = tuple(record_issues(
                record, self.project.country_registry, self.project.building_limits
            ))
        return self._issues[path]

    def retranslate(self):
        self.sort_keys.clear()
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.columnCount() - 1)
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, self.columnCount() - 1),
                                  [Role.DisplayRole, Role.ToolTipRole])

    def _hint(self, key, hint):
        if self.ui.language == "german" and key in NUMERIC_KEYS:
            return f"{key} = {self.ui.field(key)}"
        return self.ui(hint)

    def set_language(self, code):
        self.language = code
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 0), [Role.DisplayRole])

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.COLUMN_DEFS)

    def headerData(self, section, orientation, role=Role.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.COLUMN_DEFS):
            title, key, hint = self.COLUMN_DEFS[section]
            if role == Role.DisplayRole:
                return self.ui(title)
            if role == Role.ToolTipRole:
                return self._hint(key, hint)
        return super().headerData(section, orientation, role)

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and self.COLUMN_DEFS[index.column()][1] in self.EDITABLE_KEYS:
            if self.rows[index.row()].effective_write_path:
                flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    def data(self, index, role=Role.DisplayRole):
        if not index.isValid():
            return None
        record = self.rows[index.row()]
        _, key, hint = self.COLUMN_DEFS[index.column()]
        if role in (Role.DisplayRole, Role.EditRole):
            return self._display_text(record, key)
        if role == Role.UserRole:
            return str(record.relative_path)
        editable = key in self.EDITABLE_KEYS
        if role == Role.ForegroundRole:
            return CELL_FG if editable else CELL_FG_MUTED
        if role == Role.TextAlignmentRole and key in NUMERIC_KEYS:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role not in (Role.ToolTipRole, Role.BackgroundRole):
            return None
        if editable:
            valid, reason = validate_field(key, record.base_fields.get(key), self.project.country_registry,
                                           self.project.building_limits)
            if not valid:
                return self.ui(reason) if role == Role.ToolTipRole else INVALID_BG
            if role == Role.ToolTipRole:
                return self._field_diff_tooltip(record, key, self._hint(key, hint))
            if key in record.dirty_keys:
                return DIRTY_BG
        elif role == Role.ToolTipRole:
            if key in ("__source__", "__diff__"):
                return self._diff_tooltip(record)
            if key == "province_id":
                return "\n".join(filter(None, [str(record.relative_path), self.ui(record.exclusion_reason),
                                                *map(self.ui, self.issues(record)),
                                                str(record.effective_write_path or self.ui("Read only"))]))
            if key == "__scenario__":
                return record.scenario_summary().replace("(empty)", self.ui("(empty)"))
            return self.ui(hint)
        elif key == "province_id" and record.exclusion_reason:
            return INVALID_BG
        elif key == "__diff__":
            summary = self._diff_summary(record)
            if "Mod:" in summary:
                return DIFF_MOD_BG
            if "TFH:" in summary:
                return DIFF_TFH_BG
        if record.has_mod_override:
            return MOD_OVERRIDE_BG if editable else MOD_OVERRIDE_NONEDIT_BG
        return DEFAULT_BG if editable else NONEDITABLE_BG

    def setData(self, index, value, role=Role.EditRole):
        if role != Role.EditRole or not (self.flags(index) & Qt.ItemFlag.ItemIsEditable):
            return False
        record = self.rows[index.row()]
        key = self.COLUMN_DEFS[index.column()][1]
        text = str(value).strip()
        before = record.base_fields.get(key)
        after = coerce_display_value(key, text) if text else None
        if before != after:
            self.undo_stack.push(ProvinceEdits(self, key, [(record, before, after)]))
        return True

    def edit_section(self, record, key, after):
        if key not in ("__extras__", "__scenario__") or not record.effective_write_path:
            return False
        before = record.extra_fields if key == "__extras__" else record.scenario_blocks
        if before != after:
            self.undo_stack.push(ProvinceEdits(self, key, [(record, deepcopy(before), deepcopy(after))]))
        return True

    def apply_bulk(self, plan):
        changes = []
        if plan.key not in NUMERIC_KEYS & self.EDITABLE_KEYS:
            return False
        for item in plan.changes:
            record = item.record
            row = self.by_path.get(record.relative_path)
            if (row is None or self.rows[row] is not record or not record.effective_write_path
                    or record.exclusion_reason or record.base_fields.get(plan.key) != item.before
                    or self.issues(record)):
                return False
            changes.append((record, item.before, item.after))
        if not changes:
            return False
        self.undo_stack.push(ProvinceEdits(self, plan.key, changes))
        return True

    def refresh_many(self, records):
        changed = []
        for record in records:
            row = self.by_path[record.relative_path]
            if self.rows[row] is not record:
                raise ValueError("Stale province reference")
            self.search_text[row] = self._search_text(record)
            self.sort_keys.pop(row, None)
            self._issues.pop(record.relative_path, None)
            changed.append(row)
        if not changed:
            return
        # All new values are already visible to lessThan(). Notify Qt in one
        # interval so a sparse batch cannot binary-search a partly unsorted list.
        self.dataChanged.emit(self.index(min(changed), 0),
                              self.index(max(changed), self.columnCount() - 1))

    def sort_key(self, row, column):
        # Cache only the latest column used for each row, never the full cell matrix.
        cached = self.sort_keys.get(row)
        if cached is not None and cached[0] == column:
            return cached[1]
        record = self.rows[row]
        key = self.COLUMN_DEFS[column][1]
        if key == "province_id":
            result = (record.numeric_id is None, record.numeric_id or 0, bool(record.exclusion_reason))
        elif key == "__extras__":
            result = (len(record.extra_fields),)
        elif key in NUMERIC_KEYS:
            value = record.base_fields.get(key)
            try:
                number = float(value)
                result = (1, number) if isfinite(number) else (2, str(value))
            except (TypeError, ValueError):
                result = (0, 0) if not value else (2, str(value))
        else:
            result = (searchable(self._display_text(record, key)),)
        self.sort_keys[row] = (column, result)
        return result

    def _display_text(self, record, key: str) -> str:
        if key == "province_id":
            label = record.display_name(self.language)
            prefix = f"{record.numeric_id} - " if record.numeric_id is not None else ""
            status = f" [{self.ui(record.exclusion_reason)}]" if record.exclusion_reason else ""
            marker = "! " if record.exclusion_reason or self.issues(record) else ""
            if record.is_dirty:
                marker += "* "
            return marker + prefix + label + status
        if key == "__scenario__":
            return record.scenario_summary().replace("(empty)", self.ui("(empty)"))
        if key == "__extras__":
            return str(len(record.extra_fields)) if record.extra_fields else "-"
        if key == "__diff__":
            return self._diff_summary(record)
        if key == "__source__":
            return record.source_summary()
        value = record.base_fields.get(key, "")
        if isinstance(value, list):
            return ", ".join(str(v) for v in value)
        return str(value)

    def _format_layer_value(self, value: object) -> str:
        if isinstance(value, list):
            return ", ".join(str(v) for v in value) if value else self.ui("<none>")
        if value in (None, ""):
            return self.ui("<none>")
        return str(value)

    def _layer_base_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.base_fields
        return record.layer_base_fields.get(layer_name, {})

    def _layer_extra_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.extra_fields
        return record.layer_extra_fields.get(layer_name, {})

    def _layer_scenario_snapshot(self, record, layer_name: str):
        if layer_name == "mod" and (record.has_mod_override or record.is_dirty):
            return record.scenario_blocks
        return record.layer_scenario_blocks.get(layer_name, {})

    def _transition_changed_keys(self, record, from_layer: str, to_layer: str) -> list[str]:
        source = self._layer_base_snapshot(record, from_layer)
        target = self._layer_base_snapshot(record, to_layer)
        keys = {key for key in source.keys()} | {key for key in target.keys()}
        return [key for key in sorted(keys) if source.get(key) != target.get(key)]

    def _mapping_changed(self, left, right) -> bool:
        return left != right

    def _diff_summary(self, record) -> str:
        parts: list[str] = []
        if "tfh" in record.layer_base_fields:
            tfh_keys = self._transition_changed_keys(record, "base", "tfh")
            tfh_flags = []
            if tfh_keys:
                tfh_flags.append(str(len(tfh_keys)))
            if self._mapping_changed(self._layer_extra_snapshot(record, "base"), self._layer_extra_snapshot(record, "tfh")):
                tfh_flags.append("X")
            if self._mapping_changed(self._layer_scenario_snapshot(record, "base"), self._layer_scenario_snapshot(record, "tfh")):
                tfh_flags.append("Scn")
            if tfh_flags:
                parts.append("TFH: " + ", ".join(tfh_flags))
        mod_present = record.has_mod_override or record.is_dirty
        if mod_present:
            parent_layer = "tfh" if "tfh" in record.layer_base_fields else "base"
            mod_keys = self._transition_changed_keys(record, parent_layer, "mod")
            mod_flags = []
            if mod_keys:
                mod_flags.append(str(len(mod_keys)))
            if self._mapping_changed(self._layer_extra_snapshot(record, parent_layer), self._layer_extra_snapshot(record, "mod")):
                mod_flags.append("X")
            if self._mapping_changed(self._layer_scenario_snapshot(record, parent_layer), self._layer_scenario_snapshot(record, "mod")):
                mod_flags.append("Scn")
            if mod_flags:
                parts.append("Mod: " + ", ".join(mod_flags))
        return " | ".join(parts) if parts else "-"

    def _field_diff_tooltip(self, record, key: str, base_tooltip: str) -> str:
        layers = list(record.layer_base_fields)
        if record.is_dirty and "mod" not in layers:
            layers.append("mod")
        values = [(layer, self._layer_base_snapshot(record, layer).get(key)) for layer in layers]
        if all(value == values[0][1] for _, value in values):
            return base_tooltip
        return "\n".join([base_tooltip] + [
            f"{layer} = {self._format_layer_value(value)}" for layer, value in values
        ])

    def _diff_tooltip(self, record) -> str:
        lines = [str(record.relative_path), record.source_summary()]
        if record.exclusion_reason:
            lines.append(self.ui(record.exclusion_reason))
        for _, key, _ in self.COLUMN_DEFS:
            if key in self.EDITABLE_KEYS:
                info = self._field_diff_tooltip(record, key, key)
                if info != key:
                    lines.append(info.replace("\n", " | "))
        lines.append(self._diff_summary(record))
        return "\n".join(lines)



class ProvinceProxyModel(QSortFilterProxyModel):
    def __init__(self, source, parent=None):
        super().__init__(parent)
        self.source = source
        self.scope = "active"
        self.text = self.owner = self.core = ""
        self.setSourceModel(source)
        self.setFilterKeyColumn(-1)
        self.setDynamicSortFilter(True)

    def record(self, view_row):
        source_index = self.mapToSource(self.index(view_row, 0))
        if not source_index.isValid():
            raise IndexError(view_row)
        return self.source.rows[source_index.row()]

    def index_for(self, record, column=0):
        row = self.source.by_path.get(record.relative_path)
        if row is None or self.source.rows[row] is not record:
            return QModelIndex()
        return self.mapFromSource(self.source.index(row, column))

    def lessThan(self, left, right):
        column = left.column()
        return self.source.sort_key(left.row(), column) < self.source.sort_key(right.row(), column)

    def set_filters(self, scope, text, owner, core):
        if hasattr(self, "endFilterChange"):
            self.beginFilterChange()
        self.scope = scope
        self.text = searchable(text.strip())
        self.owner = owner.strip().upper()
        self.core = core.strip().upper()
        if hasattr(self, "endFilterChange"):
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)
        else:
            self.invalidateRowsFilter()

    def filterAcceptsRow(self, source_row, parent):
        record = self.source.rows[source_row]
        if self.scope == "active" and record.exclusion_reason:
            return False
        if self.scope == "changed" and not record.is_dirty:
            return False
        if self.scope == "invalid" and (record.exclusion_reason or not self.source.issues(record)):
            return False
        if self.scope == "excluded" and not record.exclusion_reason:
            return False
        if self.scope == "conflicts" and record.numeric_id not in self.source.project.conflicts:
            return False
        if self.text and self.text not in self.source.search_text[source_row]:
            return False
        if self.owner and self.owner not in record.base_fields.get("owner", "").upper():
            return False
        if self.core and not any(self.core in tag.upper() for tag in record.base_fields.get("add_core", [])):
            return False
        return True
