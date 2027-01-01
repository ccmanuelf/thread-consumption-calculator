"""Checks a whole settings body before it is saved as a new version, or used with one-run changes.

Each problem names the setting, so a bad value is refused instead of being read as 0 or skipped.
"""

import json
from typing import Any

from app.consumption import (DENSITY_UNITS, MAX_NUMBER, RATIO_PATHS, SHARE_SUM_TOLERANCE, SOURCE_TAGS, THICKNESS_UNITS,
                             plain_number)

TOP_KEYS = {"format", "note", "defaults", "calibration", "coefficients", "shares", "tables", "safety", "machines",
            "events", "catalog", "measured_library"}
MAX_BYTES = 200_000


def _num(problems: list[str], where: str, value: Any, *, minimum: float = 0, strict: bool = True,
         allow_none: bool = False) -> None:
    if value is None and allow_none:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        problems.append(f"{where} must be a number")
    elif not plain_number(value):
        problems.append(f"{where} must be a finite number no larger than {MAX_NUMBER:g}")
    elif (strict and value <= minimum) or (not strict and value < minimum):
        problems.append(f"{where} must be {'greater than' if strict else 'at least'} {minimum:g}")


def _text(problems: list[str], where: str, value: Any, limit: int = 120) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        problems.append(f"{where} must be text of 1 to {limit} characters")


def _source(problems: list[str], where: str, entry: dict[str, Any]) -> None:
    if "source" in entry and entry["source"] not in SOURCE_TAGS:
        problems.append(f"{where}: source tag {entry['source']!r} is not one of {', '.join(SOURCE_TAGS)}")


def _sums_to_100(problems: list[str], where: str, values: list[Any]) -> None:
    for i, v in enumerate(values):
        _num(problems, f"{where} share {i + 1}", v, strict=False)
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
        if abs(sum(values) - 100) > SHARE_SUM_TOLERANCE:
            problems.append(f"{where}: shares add to {sum(values):g}, not 100%")


def _dict(problems: list[str], where: str, value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        problems.append(f"{where} must be a group of settings")
        return {}
    return value


def _list(problems: list[str], where: str, value: Any) -> list[Any]:
    if not isinstance(value, list):
        problems.append(f"{where} must be a list")
        return []
    return value


def check_settings(body: Any) -> list[str]:
    """Every problem with a settings body, as messages. Never raises: a body whose shape the checks cannot read
    (a list where a group belongs, a group where text belongs) is reported as such, not as a server error."""
    try:
        return _check_settings(body)
    except (TypeError, AttributeError, KeyError, ValueError, IndexError):
        return ["Settings are not in the expected shape: a group, list or value is where another kind belongs"]


def _check_settings(body: Any) -> list[str]:
    problems: list[str] = []
    if not isinstance(body, dict):
        return ["Settings must be a group of settings"]
    if len(json.dumps(body)) > MAX_BYTES:
        return [f"Settings are larger than {MAX_BYTES} bytes"]
    unknown = set(body) - TOP_KEYS
    missing = TOP_KEYS - {"format", "note"} - set(body)
    if unknown:
        problems.append(f"Unknown settings: {', '.join(sorted(unknown))}")
    if missing:
        return problems + [f"Missing settings: {', '.join(sorted(missing))}"]

    d = _dict(problems, "defaults", body["defaults"])
    for key in ("stitch_class", "density", "thickness", "ratio_path", "ratio_table", "count", "order_quantity",
                "waste_percent", "cone_length_m"):
        entry = _dict(problems, f"defaults.{key}", d.get(key))
        if "value" not in entry:
            problems.append(f"defaults.{key} has no value")
            continue
        _source(problems, f"defaults.{key}", entry)
        value = entry["value"]
        if key in ("density", "thickness", "count", "order_quantity", "cone_length_m"):
            _num(problems, f"defaults.{key}", value)
        if key == "waste_percent":
            _num(problems, f"defaults.{key}", value, strict=False)
        if key == "density" and entry.get("unit") not in DENSITY_UNITS:
            problems.append("defaults.density unit must be SPI or st/cm")
        if key == "thickness" and entry.get("unit") not in THICKNESS_UNITS:
            problems.append("defaults.thickness unit must be in or mm")
        if key == "ratio_path" and value not in RATIO_PATHS:
            problems.append("defaults.ratio_path must be parametric, table or measured")
        if key == "stitch_class":
            _text(problems, "defaults.stitch_class", value, 10)
        if key == "ratio_table" and value not in body.get("tables", {}):
            problems.append(f"defaults.ratio_table names no table: {value!r}")

    cal = _dict(problems, "calibration", body["calibration"])
    for key in ("density_min_st_per_cm", "density_max_st_per_cm", "thickness_mm"):
        _num(problems, f"calibration.{key}", _dict(problems, f"calibration.{key}", cal.get(key)).get("value"))

    coefficients = _dict(problems, "coefficients", body["coefficients"])
    _text(problems, "coefficients.name", coefficients.get("name"))
    classes = set()
    for cls, row in _dict(problems, "coefficients.rows", coefficients.get("rows")).items():
        classes.add(cls)
        row = _dict(problems, f"coefficients {cls}", row)
        _num(problems, f"coefficients {cls} A", row.get("A"), strict=False)
        _num(problems, f"coefficients {cls} B", row.get("B"), strict=False)
        if "T" in row:
            _num(problems, f"coefficients {cls} T", row.get("T"), strict=False)
            if plain_number(row.get("T")) and plain_number(row.get("B")) and row["T"] > row["B"]:
                problems.append(f"coefficients {cls} T must be no larger than B")
        if "seam_width_mm" in row:
            _num(problems, f"coefficients {cls} seam_width_mm", row.get("seam_width_mm"))
    for cls, row in (coefficients.get("rows") or {}).items():
        if isinstance(row, dict) and "T_from" in row and row["T_from"] not in classes:
            problems.append(f"coefficients {cls} T_from names no class with coefficients: {row['T_from']!r}")

    shares = _dict(problems, "shares", body["shares"])
    tables_ = _dict(problems, "shares.tables", shares.get("tables"))
    active = _dict(problems, "shares.active", shares.get("active")).get("value")
    if active not in tables_:
        problems.append(f"shares.active names no share table: {active!r}")
    for name, table in tables_.items():
        table = _dict(problems, f"share table {name}", table)
        kind = table.get("kind")
        if kind not in ("interpolated", "fixed"):
            problems.append(f"share table {name}: kind must be interpolated or fixed")
            continue
        for cls, row in _dict(problems, f"share table {name} rows", table.get("rows")).items():
            row = _dict(problems, f"share table {name} {cls}", row)
            if kind == "interpolated":
                for key in ("at4", "at6"):
                    values = _list(problems, f"share table {name} {cls} {key}", row.get(key))
                    if len(values) != 3:
                        problems.append(f"share table {name} {cls} {key} needs needle, looper and cover")
                    else:
                        _sums_to_100(problems, f"share table {name} {cls} {key}", values)
            else:
                _sums_to_100(problems, f"share table {name} {cls}",
                             [row.get("needle"), row.get("looper"), row.get("cover", 0)])

    for name, table in _dict(problems, "tables", body["tables"]).items():
        table = _dict(problems, f"ratio table {name}", table)
        _text(problems, f"ratio table {name} name", table.get("name"))
        _num(problems, f"ratio table {name} basis", table.get("basis_st_per_cm"))
        for cls, row in _dict(problems, f"ratio table {name} rows", table.get("rows")).items():
            row = _dict(problems, f"ratio table {name} {cls}", row)
            _num(problems, f"ratio table {name} {cls} ratio", row.get("ratio"))
            _sums_to_100(problems, f"ratio table {name} {cls}",
                         [row.get("needle"), row.get("looper"), row.get("cover", 0)])

    for cls, entry in _dict(problems, "safety", body["safety"]).items():
        entry = _dict(problems, f"safety {cls}", entry)
        parts = _list(problems, f"safety {cls} parts", entry.get("parts"))
        if not parts:
            problems.append(f"safety {cls} needs at least one part")
        for part in parts:
            if part not in classes:
                problems.append(f"safety {cls} part {part} has no coefficients")
        _num(problems, f"safety {cls} factor", entry.get("factor"))

    known_classes = classes | set(_dict(problems, "safety", body["safety"]))
    ids: set[str] = set()
    for i, m in enumerate(_list(problems, "machines", body["machines"])):
        m = _dict(problems, f"machine {i + 1}", m)
        _text(problems, f"machine {i + 1} id", m.get("id"), 40)
        _text(problems, f"machine {i + 1} name", m.get("name"))
        if str(m.get("maps_to")) not in known_classes:
            problems.append(f"machine {i + 1} maps to {m.get('maps_to')!r}, which has no coefficients")
        _source(problems, f"machine {i + 1}", m)

    for i, e in enumerate(_list(problems, "events", body["events"])):
        e = _dict(problems, f"event {i + 1}", e)
        _text(problems, f"event {i + 1} id", e.get("id"), 40)
        _text(problems, f"event {i + 1} name", e.get("name"))
        _num(problems, f"event {i + 1} thread per event", e.get("value_m"))
        _sums_to_100(problems, f"event {i + 1}", [e.get("needle"), e.get("bobbin")])
        _source(problems, f"event {i + 1}", e)
        if e.get("id") in ids:
            problems.append(f"event id {e.get('id')!r} is used twice")
        ids.add(e.get("id"))

    item_ids: set[str] = set()
    for i, c in enumerate(_list(problems, "catalog", body["catalog"])):
        c = _dict(problems, f"catalog item {i + 1}", c)
        _text(problems, f"catalog item {i + 1} id", c.get("id"), 40)
        _text(problems, f"catalog item {i + 1} name", c.get("name"))
        _num(problems, f"catalog item {i + 1} tex", c.get("tex"), allow_none=True)
        if c.get("color") is not None:
            _text(problems, f"catalog item {i + 1} color", c.get("color"), 40)
        _num(problems, f"catalog item {i + 1} waste %", c.get("waste_percent"), strict=False)
        _num(problems, f"catalog item {i + 1} cone length", c.get("cone_length_m"))
        _num(problems, f"catalog item {i + 1} cone price", c.get("cone_price"), strict=False, allow_none=True)
        _source(problems, f"catalog item {i + 1}", c)
        if c.get("id") in item_ids:
            problems.append(f"catalog id {c.get('id')!r} is used twice")
        item_ids.add(c.get("id"))

    for i, m in enumerate(_list(problems, "measured library", body["measured_library"])):
        m = _dict(problems, f"measured ratio {i + 1}", m)
        _text(problems, f"measured ratio {i + 1} id", m.get("id"), 40)
        _text(problems, f"measured ratio {i + 1} name", m.get("name"))
        _num(problems, f"measured ratio {i + 1} ratio", m.get("ratio"))
        shares_ = _dict(problems, f"measured ratio {i + 1} shares", m.get("shares"))
        _sums_to_100(problems, f"measured ratio {i + 1}",
                     [shares_.get("needle", 0), shares_.get("looper", 0), shares_.get("cover", 0)])
        table_classes = {str(c) for t in body["tables"].values() if isinstance(t, dict)
                         for c in (t.get("rows") or {})}
        if str(m.get("stitch_class")) not in known_classes | table_classes:
            problems.append(f"measured ratio {i + 1}: stitch class {m.get('stitch_class')!r} is unknown")
    return problems


def strip_setting_costs(body: dict[str, Any]) -> dict[str, Any]:
    clean = json.loads(json.dumps(body))
    for item in clean.get("catalog", []):
        item.pop("cone_price", None)
    return clean
