"""Printer, filament and process settings for a Bambu Studio project."""

import json
from dataclasses import dataclass, field
from pathlib import Path

STUDIO = Path("C:/Program Files/Bambu Studio/bambu-studio.exe")
SYSTEM_FILAMENTS = STUDIO.parent / "resources/profiles/BBL/filament"
PRESET_ONLY = {
    "name",
    "inherits",
    "from",
    "version",
    "instantiation",
    "setting_id",
    "filament_extruder_variant",
    "compatible_printers",
    "compatible_printers_condition",
    "compatible_prints",
    "compatible_prints_condition",
    "description",
}


@dataclass
class Filament:
    preset: str
    colour: str
    changes: dict = field(default_factory=dict)


def apply_process(settings, changes):
    unknown = [key for key in changes if key not in settings]
    if unknown:
        raise KeyError(f"the template project has no setting {unknown}")
    for key, value in changes.items():
        settings[key] = [str(value)] * len(settings[key]) if isinstance(settings[key], list) and not isinstance(value, list) else value
    # The app reloads the stock preset on opening and keeps only the settings named here. The command line does not.
    named = settings["different_settings_to_system"]
    named[0] = ";".join(sorted({key for key in named[0].split(";") if key} | set(changes)))


def apply_filament(settings, slot, filament, user_presets):
    values, base, own = _resolve_preset(filament.preset, user_presets)
    values = {**values, **filament.changes}
    count = len(settings["filament_colour"])
    owners = [int(i) for i in settings["filament_self_index"]]
    for key, value in values.items():
        entries = settings.get(key)
        if key in PRESET_ONLY or not isinstance(entries, list):
            continue
        value = value if isinstance(value, list) else [value]
        if len(entries) == count:
            entries[slot - 1] = value[0]
        elif len(entries) == len(owners):
            mine = [i for i, owner in enumerate(owners) if owner == slot]
            for k, i in enumerate(mine):
                entries[i] = value[min(k, len(value) - 1)]
    for key in ("filament_colour", "filament_multi_colour"):
        settings[key][slot - 1] = filament.colour
    settings["filament_settings_id"][slot - 1] = filament.preset
    if values.get("filament_id") and "filament_ids" in settings:
        settings["filament_ids"][slot - 1] = values["filament_id"]
    settings["inherits_group"][slot] = base
    settings["different_settings_to_system"][slot] = ";".join(sorted(set(own) | set(filament.changes)))


def _resolve_preset(name, user_presets):
    """All of a preset's settings with its parents filled in, the stock preset it rests on, and the keys it changes."""
    stock = {}
    for path in SYSTEM_FILAMENTS.rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and "name" in data:
            stock[data["name"]] = data

    def filled(preset):
        data = stock[preset]
        return _over(filled(data["inherits"]), data) if data.get("inherits") else dict(data)

    own_file = Path(user_presets) / f"{name}.json" if user_presets else None
    if own_file and own_file.is_file():
        data = json.loads(own_file.read_text(encoding="utf-8"))
        own = [key for key in data if key not in PRESET_ONLY and key != "filament_settings_id"]
        return _over(filled(data["inherits"]), data), data["inherits"], own
    return filled(name), name, []


def _over(parent, child):
    """A preset laid over its parent. The entry "nil" in a list keeps the parent's value."""
    result = dict(parent)
    for key, value in child.items():
        if isinstance(value, list) and isinstance(result.get(key), list):
            base = result[key]
            value = [base[min(i, len(base) - 1)] if v == "nil" else v for i, v in enumerate(value)]
        result[key] = value
    return result
