"""Thread consumption: a list of sewing operations in, thread per operation, per garment and per order out.

The formulas are SPEC.md section 3. Inside, the math runs in meters and millimeters and never rounds; the screens and
exports convert and round for display only. A missing or unusable input stops the run with a message naming it, and
no value is ever silently zero or borrowed from a neighboring class.
"""

import copy
import math
from dataclasses import dataclass, field
from typing import Any

from app import shared_thread_math as sm
from app.words import flag_code

POSITIONS = ("needle", "looper", "cover")
SAFETY_CLASSES = ("515", "516")
DENSITY_UNITS = ("SPI", "st/cm")
THICKNESS_UNITS = ("in", "mm")
RATIO_PATHS = ("parametric", "table", "measured")
SOURCE_TAGS = ("default", "entered", "table", "measured", "mapped", "derived", "estimated")
CM_PER_INCH = 2.54
# A share split is accepted when it adds to 100 within this much, so 33.3333… shares typed to four decimals pass.
SHARE_SUM_TOLERANCE = 0.01
# No length, count, quantity or setting is larger than this. A guard against absurd input, not a spec value.
MAX_NUMBER = 1e9
MAX_ORDER_NAME = 120  # a guard against absurd input, not a spec value
MAX_PRODUCT = 120  # the product or style the order is for, same guard
MAX_DESCRIPTION = 240  # a line describing the garment, same guard
MAX_OPERATION_NAME = 120  # an operation's name, the same guard as the order name


class RunError(Exception):
    """The run cannot go on. Each problem names its row and the input, so nothing is read as 0."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass
class OpResult:
    row: int
    name: str
    kind: str
    stitch_class: str | None
    path: str
    ratio: float | None
    net_m: float
    positions: dict[str, float]
    items: dict[str, str]
    weighed: bool
    values: list[dict[str, Any]] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)
    # The numbers the math view writes out (mathview.py): the inputs as typed, with their units, and each step's
    # coefficients. Nothing here changes a result.
    basis: dict[str, Any] = field(default_factory=dict)


def plain_number(value: Any) -> bool:
    """A real, finite number no larger than MAX_NUMBER: not a bool, not text, not NaN or infinity. Ints are compared
    before float conversion, so a huge int is refused instead of overflowing."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, int):
        return abs(value) <= MAX_NUMBER
    return math.isfinite(value) and abs(value) <= MAX_NUMBER


def _number(problems: list[str], where: str, value: Any, *, positive: bool = True) -> float | None:
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > MAX_NUMBER:
        problems.append(f"{where} is larger than {MAX_NUMBER:g}")
        return None
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        problems.append(f"{where} is missing or not a number")
        return None
    if abs(value) > MAX_NUMBER:
        problems.append(f"{where} is larger than {MAX_NUMBER:g}")
        return None
    if positive and value <= 0:
        problems.append(f"{where} must be greater than 0, not {value}")
        return None
    if not positive and value < 0:
        problems.append(f"{where} cannot be negative, not {value}")
        return None
    return float(value)


def _operation_name(problems: list[str], where: str, name: Any) -> str:
    """An operation's name as the result keeps it, refused past MAX_OPERATION_NAME characters as the order name is."""
    text = str(name)
    if len(text) > MAX_OPERATION_NAME:
        problems.append(f"{where}: operation name must be text of at most {MAX_OPERATION_NAME} characters")
    return text


def _length_m(problems: list[str], where: str, length: Any) -> float | None:
    if not isinstance(length, dict):
        problems.append(f"{where} is missing")
        return None
    value = _number(problems, where, length.get("value"))
    unit = length.get("unit")
    if value is None:
        return None
    if not isinstance(unit, str) or unit not in sm.METERS_PER_UNIT:
        problems.append(f"{where} has unknown unit {unit!r}; use one of {', '.join(sm.METERS_PER_UNIT)}")
        return None
    return sm.to_meters(value, unit)


def stitch_length_mm(density: float, unit: str) -> float:
    """s (mm) = 25.4 / SPI, or 10 / (st/cm)."""
    if unit == "SPI":
        return sm.MM_PER_INCH / density
    if unit == "st/cm":
        return 10 / density
    raise sm.MathInputError(f"unknown density unit {unit!r}")


def thickness_in_mm(value: float, unit: str) -> float:
    if unit == "in":
        return sm.inches_to_mm(value)
    if unit == "mm":
        return value
    raise sm.MathInputError(f"unknown thickness unit {unit!r}")


def thickness_part(row: dict[str, Any]) -> float:
    """T, the part of B that follows the material thickness; the rest of B (the seam width's part) does not. A row
    without T puts all of B on the thickness, as a lockstitch or chain stitch does (SPEC, *The thickness term*)."""
    return row["T"] if "T" in row else row["B"]


def parametric_ratio(coefficients: dict[str, Any], stitch_class: str, s_mm: float, t_mm: float) -> float:
    """R = A + ((B − T) + (T × t)) / s. At the calibration thickness (1 mm) this is A + B / s, whatever T is.
    A class without coefficients is an error, never a neighbor's line."""
    row = coefficients["rows"].get(stitch_class)
    if row is None:
        raise KeyError(f"class {stitch_class} has no coefficients in the {coefficients['name']} table; "
                       f"no neighboring class is used")
    t_part = thickness_part(row)
    return row["A"] + ((row["B"] - t_part) + (t_part * t_mm)) / s_mm


def amann_shares(share_rows: dict[str, Any], stitch_class: str, st_per_cm: float) -> dict[str, float]:
    """Shares at 4 and 6 st/cm, interpolated linearly in between and held at the end values outside."""
    row = share_rows.get(stitch_class)
    if row is None:
        raise KeyError(f"class {stitch_class} has no thread item shares; no neighboring class is used")
    fraction = min(1.0, max(0.0, (st_per_cm - 4) / (6 - 4)))
    return {p: row["at4"][i] + fraction * (row["at6"][i] - row["at4"][i]) for i, p in enumerate(POSITIONS)}


def check_split(problems: list[str], where: str, shares: dict[str, float]) -> bool:
    """Shares must add to 100 (SPEC KA-6b)."""
    total = sum(shares.values())
    if abs(total - 100) > SHARE_SUM_TOLERANCE:
        problems.append(f"{where} shares add to {total:g}, not 100%; the split is rejected")
        return False
    return True


def event_estimate_m(a: float, b: float, path_mm: float, t_mm: float, stitches: float) -> float:
    """Thread per event (mm) = A × P + B × t × n, returned in meters."""
    return (a * path_mm + b * t_mm * stitches) / 1000


def setting_at(settings: dict[str, Any], path: str) -> Any:
    """The value at a dot path, a list's item named by its id; None where the path does not exist."""
    node: Any = settings
    for part in path.split("."):
        if isinstance(node, list):
            node = next((item for item in node if isinstance(item, dict) and item.get("id") == part), None)
        elif isinstance(node, dict):
            node = node.get(part)
        else:
            return None
    return node


def apply_one_run_changes(settings: dict[str, Any], changes: list[dict[str, Any]]) -> dict[str, Any]:
    """A copy of the settings with each one-run change applied. A path that does not exist is refused.

    A path is dot-separated: "defaults.waste_percent.value", or "catalog.needle-example.waste_percent", where an item
    of a list is named by its id (a plain number still works as a position).
    """
    changed = copy.deepcopy(settings)

    def step(node: Any, part: str) -> Any:
        if isinstance(node, list):
            for item in node:
                if isinstance(item, dict) and item.get("id") == part:
                    return item
            return node[int(part)]
        return node[part]

    problems: list[str] = []
    for change in changes:
        if not isinstance(change, dict):
            problems.append("a one-run change must name a setting path and a value")
            continue
        path = str(change.get("path", ""))
        parts = path.split(".")
        node: Any = changed
        try:
            for part in parts[:-1]:
                node = step(node, part)
            last = parts[-1]
            key: Any = int(last) if isinstance(node, list) else last
            old = node[key]
        except (KeyError, IndexError, ValueError, TypeError):
            problems.append(f"one-run change {path!r} names no setting")
            continue
        new = change.get("value")
        if isinstance(old, dict) or isinstance(old, list):
            problems.append(f"one-run change {path!r} names a group, not one value")
        elif isinstance(old, (int, float)) and not isinstance(old, bool):
            if not plain_number(new):
                problems.append(f"one-run change {path!r} needs a number no larger than {MAX_NUMBER:g}")
            else:
                node[key] = new
        elif old is None or isinstance(old, str):
            if new is not None and not isinstance(new, (str, int, float)):
                problems.append(f"one-run change {path!r} needs a single value")
            else:
                node[key] = new
        else:
            problems.append(f"one-run change {path!r} cannot be changed for one run")
    if problems:
        raise RunError(problems)
    return changed


class Calculator:
    def __init__(self, settings: dict[str, Any]):
        self.s = settings
        self.d = settings["defaults"]

    # ----- one operation -----

    def _value(self, op: OpResult, name: str, value: Any, unit: str, source: str, note: str = "",
               table: str | None = None) -> None:
        entry: dict[str, Any] = {"name": name, "value": value, "unit": unit, "source": source}
        if table:
            entry["table"] = table
        if note:
            entry["note"] = note
        op.values.append(entry)

    def _density(self, problems: list[str], where: str, raw: Any, op: OpResult) -> tuple[float, str] | None:
        if raw is None:
            value, unit, source = self.d["density"]["value"], self.d["density"]["unit"], "default"
        else:
            value, unit, source = raw.get("value") if isinstance(raw, dict) else None, \
                raw.get("unit") if isinstance(raw, dict) else None, "entered"
        number = _number(problems, f"{where}: stitch density", value)
        if number is None:
            return None
        if unit not in DENSITY_UNITS:
            problems.append(f"{where}: stitch density unit {unit!r} is not SPI or st/cm")
            return None
        self._value(op, "stitch density", number, unit, source)
        return number, unit

    def _thickness(self, problems: list[str], where: str, raw: Any, op: OpResult) -> tuple[float, str] | None:
        if raw is None:
            value, unit, source = self.d["thickness"]["value"], self.d["thickness"]["unit"], "default"
        else:
            value, unit, source = raw.get("value") if isinstance(raw, dict) else None, \
                raw.get("unit") if isinstance(raw, dict) else None, "entered"
        number = _number(problems, f"{where}: material thickness", value)
        if number is None:
            return None
        if unit not in THICKNESS_UNITS:
            problems.append(f"{where}: material thickness unit {unit!r} is not in or mm")
            return None
        self._value(op, "material thickness", number, unit, source)
        return number, unit

    def _thickness_limit(self, unit: str) -> float:
        """The calibration thickness in the unit a value was entered in, as the page shows it (0.0394 in for 1 mm)."""
        limit_mm = self.s["calibration"]["thickness_mm"]["value"]
        return round(sm.mm_to_inches(limit_mm), 4) if unit == "in" else limit_mm

    def _off_calibration(self, thickness: tuple[float, str]) -> bool:
        """A thickness away from the calibration value, compared in the unit it was entered in (KA-U)."""
        value, unit = thickness
        return value != self._thickness_limit(unit)

    def _calibration_flags(self, op: OpResult, density: tuple[float, str], thickness: tuple[float, str]) -> None:
        """Compares each entered value with the limit shown in the same unit (SPEC section 3, KA-U)."""
        cal = self.s["calibration"]
        lo, hi = cal["density_min_st_per_cm"]["value"], cal["density_max_st_per_cm"]["value"]
        value, unit = density
        if unit == "SPI":
            lo, hi = round(lo * CM_PER_INCH, 2), round(hi * CM_PER_INCH, 2)
        if value < lo or value > hi:
            op.flags.append(f"stitch density {value:g} {unit} is outside the calibration range {lo:g}–{hi:g} {unit}; "
                            "the ratio is extrapolated")
        value, unit = thickness
        limit = self._thickness_limit(unit)
        if self._off_calibration(thickness):
            op.flags.append(f"material thickness {value:g} {unit} differs from the calibration value {limit:g} {unit}; "
                            "the ratio is extrapolated")

    def _class(self, problems: list[str], where: str, raw: dict[str, Any], op: OpResult) -> str | None:
        machine_id = raw.get("machine")
        if machine_id:
            machine = next((m for m in self.s["machines"] if m["id"] == machine_id), None)
            if machine is None:
                problems.append(f"{where}: special machine {machine_id!r} is not in the machine list")
                return None
            stitch_class = str(machine["maps_to"])
            self._value(op, "stitch class", stitch_class, "ISO 4915", "mapped",
                        f"{machine['name']} mapped to its nearest stitch class")
            op.flags.append(f"{machine['name']} is mapped to class {stitch_class}; the result is an approximation")
            return stitch_class
        if raw.get("stitch_class") in (None, ""):
            stitch_class = str(self.d["stitch_class"]["value"])
            self._value(op, "stitch class", stitch_class, "ISO 4915", "default")
        else:
            stitch_class = str(raw["stitch_class"]).strip()
            self._value(op, "stitch class", stitch_class, "ISO 4915", "entered")
        return stitch_class

    def _items(self, problems: list[str], where: str, raw: dict[str, Any], second: str) -> dict[str, str | None] | None:
        """The needle item is required. The looper (or bobbin) item may be left out only when the operation puts no
        thread in that position; that is checked once the shares are known (_check_second_item)."""
        needle = raw.get("needle_item")
        if needle in (None, ""):
            problems.append(f"{where}: needle thread item is missing")
            return None
        looper = raw.get("looper_item")
        if looper == "":
            looper = None
        for label, item in (("needle", needle), ("looper", looper)):
            if item is None:
                continue
            if not isinstance(item, str):
                problems.append(f"{where}: the {label} thread item must be an item id")
                return None
            if item not in self.catalog:
                problems.append(f"{where}: thread item {item!r} is not in the sewing-thread catalog")
                return None
        return {"needle": needle, second: looper}

    @staticmethod
    def _check_second_item(problems: list[str], where: str, op: "OpResult") -> bool:
        """A missing looper or bobbin item stops the run when that position gets thread; it is never borrowed from
        the needle item."""
        if op.items.get("looper") is None and any(op.positions[p] > 0 for p in POSITIONS if p != "needle"):
            problems.append(f"{where}: looper or bobbin thread item is missing")
            return False
        return True

    def _share_table(self) -> tuple[str, dict[str, Any]]:
        active = self.s["shares"]["active"]["value"]
        if active not in self.s["shares"]["tables"]:
            raise KeyError(f"share table {active!r} is not defined")
        return active, self.s["shares"]["tables"][active]

    def _shares_for(self, stitch_class: str, st_per_cm: float) -> tuple[dict[str, float], str]:
        name, table = self._share_table()
        if table["kind"] == "interpolated":
            return amann_shares(table["rows"], stitch_class, st_per_cm), table["name"]
        row = table["rows"].get(stitch_class)
        if row is None:
            raise KeyError(f"class {stitch_class} has no row in the {table['name']} share table; "
                           "no neighboring class is used")
        return {"needle": row["needle"], "looper": row["looper"], "cover": row.get("cover", 0)}, table["name"]

    def _seam(self, row: int, raw: dict[str, Any], problems: list[str]) -> OpResult | None:
        where = f"Row {row}"
        name = _operation_name(problems, where, raw.get("name") or f"Operation {row}")
        op = OpResult(row=row, name=name, kind="seam", stitch_class=None, path="", ratio=None, net_m=0.0,
                      positions={p: 0.0 for p in POSITIONS}, items={}, weighed=False)
        start = len(problems)
        stitch_class = self._class(problems, where, raw, op)
        length_m = _length_m(problems, f"{where}: seam length", raw.get("length"))
        count_raw = raw.get("count")
        count = _number(problems, f"{where}: count per garment",
                        self.d["count"]["value"] if count_raw is None else count_raw)
        if count is not None:
            self._value(op, "count per garment", count, "per garment", "default" if count_raw is None else "entered")
        density = self._density(problems, where, raw.get("density"), op)
        thickness = self._thickness(problems, where, raw.get("thickness"), op)
        items = self._items(problems, where, raw, "looper")
        path = raw.get("ratio_path")
        if path in (None, ""):
            path = self.d["ratio_path"]["value"]
            path_source = "default"
        else:
            path_source = "entered"
        if path not in RATIO_PATHS:
            problems.append(f"{where}: ratio path {path!r} is not parametric, table or measured")
        if len(problems) > start or stitch_class is None or length_m is None or count is None \
                or density is None or thickness is None or items is None:
            return None
        op.stitch_class, op.path, op.items = stitch_class, path, items
        self._value(op, "ratio path", path, "", path_source)
        if length_m == 0:
            problems.append(f"{where}: seam length must be greater than 0")
            return None
        s_mm = stitch_length_mm(*density)
        t_mm = thickness_in_mm(*thickness)
        st_per_cm = 10 / s_mm
        length = raw.get("length")
        op.basis.update({"length_value": length.get("value"), "length_unit": length.get("unit"), "length_m": length_m,
                         "count": count, "density": density[0], "density_unit": density[1], "s_mm": s_mm,
                         "thickness": thickness[0], "thickness_unit": thickness[1], "t_mm": t_mm,
                         "st_per_cm": st_per_cm})
        op.trace.append(f"s = {s_mm:.4f} mm ({st_per_cm:.4f} st/cm); t = {t_mm:.5f} mm")
        try:
            if path == "parametric":
                ratio, shares = self._parametric(op, stitch_class, s_mm, t_mm, st_per_cm, thickness)
                self._calibration_flags(op, density, thickness)
            elif path == "table":
                ratio, shares = self._table(op, raw, stitch_class, density)
            else:
                measured = self._measured(problems, where, op, raw, stitch_class, st_per_cm, length_m * count, items)
                if measured is None:
                    return None
                ratio, shares = measured
        except KeyError as error:
            problems.append(f"{where}: {error.args[0]}")
            return None
        if not check_split(problems, f"{where}: {stitch_class}", shares):
            return None
        op.ratio = ratio
        op.net_m = length_m * count * ratio
        op.positions = {p: op.net_m * shares.get(p, 0) / 100 for p in POSITIONS}
        op.trace.append(f"net = {length_m:g} m × {count:g} × {ratio:.4f} = {op.net_m:.4f} m")
        if not self._check_second_item(problems, where, op):
            return None
        return op

    @staticmethod
    def _coefficient_basis(row: dict[str, Any]) -> dict[str, Any]:
        """A coefficient row as a result records it: A and B, and T when the row splits B (SPEC, *The thickness
        term*)."""
        out = {"A": row["A"], "B": row["B"]}
        if "T" in row:
            out["T"] = row["T"]
        return out

    def _borrowed_flag(self, op: OpResult, coefficients: dict[str, Any], stitch_class: str,
                       thickness: tuple[float, str]) -> None:
        """A class whose thickness part is taken from a studied neighbor is an estimate once thickness matters. At the
        calibration thickness, as entered (1 mm, or the default 0.0394 in), it is not flagged, as the thickness
        calibration flag is not."""
        row = coefficients["rows"].get(stitch_class, {})
        source = row.get("T_from")
        if source and "T" in row and self._off_calibration(thickness):
            op.flags.append(f"class {stitch_class}: the thickness part follows class {source}'s published study; "
                            "estimated until verified")

    def _parametric(self, op: OpResult, stitch_class: str, s_mm: float, t_mm: float, st_per_cm: float,
                    thickness: tuple[float, str]) -> tuple[float, dict[str, float]]:
        coefficients = self.s["coefficients"]
        if stitch_class in SAFETY_CLASSES and stitch_class in self.s["safety"]:
            safety = self.s["safety"][stitch_class]
            parts = []
            for part in safety["parts"]:
                r = parametric_ratio(coefficients, part, s_mm, t_mm)
                shares, _ = self._shares_for(part, st_per_cm)
                parts.append((part, r, shares))
            total = sum(r for _, r, _ in parts)
            factor = safety["factor"]
            ratio = total * factor
            positions = {p: sum(r * sh[p] for _, r, sh in parts) / total for p in POSITIONS}
            op.basis.update({"ratio_kind": "safety", "factor": factor, "table": coefficients["name"],
                             "parts": [{"class": part, **self._coefficient_basis(coefficients["rows"][part]),
                                        "ratio": r, "shares": sh}
                                       for part, r, sh in parts]})
            joined = " + ".join(safety["parts"])
            if factor == 1:
                # The published method (SPEC, *Safety stitches*): a safety stitch is its two stitches sewn side by
                # side, with no thread shared, so its thread is theirs added.
                op.trace.append(" + ".join(f"R{part} {r:.4f}" for part, r, _ in parts) + f" = {ratio:.4f}")
                self._value(op, "ratio", ratio, "m/m", "table", f"sum of its parts, {joined}")
            else:
                op.trace.append(" + ".join(f"R{part} {r:.4f}" for part, r, _ in parts)
                                + f" = {total:.4f}; × factor {factor:g} = {ratio:.4f}")
                self._value(op, "ratio", ratio, "m/m", "derived",
                            f"sum of parts × safety-stitch factor {factor:g}; derived until verified")
                op.flags.append(f"class {stitch_class} ratio is derived from {joined} "
                                f"× factor {factor:g}; flagged until verified")
            for part, _, _ in parts:
                self._borrowed_flag(op, coefficients, part, thickness)
            return ratio, positions
        ratio = parametric_ratio(coefficients, stitch_class, s_mm, t_mm)
        row = coefficients["rows"][stitch_class]
        op.basis.update({"ratio_kind": "parametric", **self._coefficient_basis(row), "table": coefficients["name"]})
        if "T" in row:
            op.trace.append(f"R = A + ((B − T) + (T × t)) / s = {row['A']:g} + (({row['B']:g} − {row['T']:g}) + "
                            f"({row['T']:g} × {t_mm:.5f})) / {s_mm:.4f} = {ratio:.4f}")
            self._value(op, "ratio", ratio, "m/m", "table", "R = A + ((B − T) + (T × t)) / s",
                        table=coefficients["name"])
        else:
            op.trace.append(f"R = A + B × t / s = {row['A']:g} + {row['B']:g} × {t_mm:.5f} / {s_mm:.4f} = {ratio:.4f}")
            self._value(op, "ratio", ratio, "m/m", "table", "R = A + B × t / s", table=coefficients["name"])
        if "T" in row and "seam_width_mm" in row:
            self._value(op, "seam width", row["seam_width_mm"], "mm", "table", table=coefficients["name"])
        self._borrowed_flag(op, coefficients, stitch_class, thickness)
        shares, share_table = self._shares_for(stitch_class, st_per_cm)
        self._value(op, "shares", {p: round(v, 4) for p, v in shares.items()}, "%", "table", table=share_table)
        return ratio, shares

    def _table(self, op: OpResult, raw: dict[str, Any], stitch_class: str,
               density: tuple[float, str]) -> tuple[float, dict[str, float]]:
        name = raw.get("table") or self.d["ratio_table"]["value"]
        if not isinstance(name, str):
            raise KeyError("the ratio table must be given by name")
        table = self.s["tables"].get(name)
        if table is None:
            raise KeyError(f"ratio table {name!r} is not defined")
        row = table["rows"].get(stitch_class)
        if row is None:
            raise KeyError(f"class {stitch_class} has no row in the {table['name']} table; "
                           "no number is given and no neighboring class is used")
        ratio = row["ratio"]
        shares = {"needle": row["needle"], "looper": row["looper"], "cover": row.get("cover", 0)}
        op.basis.update({"ratio_kind": "table", "table": table["name"], "basis_st_per_cm": table["basis_st_per_cm"]})
        self._value(op, "ratio", ratio, "m/m", "table", f"published at {table['basis_st_per_cm']:g} st/cm",
                    table=table["name"])
        self._value(op, "shares", shares, "%", "table", table=table["name"])
        op.trace.append(f"R = {ratio:g} from the {table['name']} table")
        basis = table["basis_st_per_cm"]
        value, unit = density
        basis_shown = round(basis * CM_PER_INCH, 2) if unit == "SPI" else basis
        if value != basis_shown:
            op.flags.append(f"basis mismatch: the {table['name']} ratio is published at {basis_shown:g} {unit}, "
                            f"used here at {value:g} {unit}")
        return ratio, shares

    def _measured(self, problems: list[str], where: str, op: OpResult, raw: dict[str, Any], stitch_class: str,
                  st_per_cm: float, seam_total_m: float,
                  items: dict[str, str]) -> tuple[float, dict[str, float]] | None:
        measured = raw.get("measured")
        if not isinstance(measured, dict):
            problems.append(f"{where}: the measured path needs a measured ratio")
            return None
        method = measured.get("method")
        if method == "ratio":
            ratio = _number(problems, f"{where}: measured ratio", measured.get("ratio"))
            if ratio is None:
                return None
            try:
                shares, share_table = self._shares_for(stitch_class, st_per_cm)
            except KeyError as error:
                problems.append(f"{where}: {error.args[0]}")
                return None
            self._value(op, "ratio", ratio, "m/m", "measured", "entered for this run only")
            self._value(op, "shares", {p: round(v, 4) for p, v in shares.items()}, "%", "table", table=share_table)
            op.trace.append(f"R = {ratio:g}, measured")
            op.flags.append("measured ratio, used for this run only until a PowerUser or Admin approves it")
            op.basis.update({"ratio_kind": "measured_ratio"})
            return ratio, shares
        if method == "library":
            entry = next((m for m in self.s["measured_library"] if m["id"] == measured.get("id")), None)
            if entry is None:
                problems.append(f"{where}: measured ratio {measured.get('id')!r} is not in the library")
                return None
            if str(entry["stitch_class"]) != stitch_class:
                problems.append(f"{where}: measured ratio {entry['name']!r} is for class {entry['stitch_class']}, "
                                f"not {stitch_class}")
                return None
            shares = {p: entry["shares"].get(p, 0) for p in POSITIONS}
            self._value(op, "ratio", entry["ratio"], "m/m", "measured", entry.get("note", ""), table=entry["name"])
            self._value(op, "shares", shares, "%", "measured", table=entry["name"])
            op.trace.append(f"R = {entry['ratio']:.4f} from the approved measurement {entry['name']}")
            op.basis.update({"ratio_kind": "library", "entry": entry["name"]})
            if entry.get("weighed"):
                op.weighed = True
                op.flags.append("measured by weighing: waste is included, so no waste % is added to it")
            return entry["ratio"], shares
        if method == "unravel":
            sample = _length_m(problems, f"{where}: sample length", measured.get("sample"))
            lengths = {}
            for p in POSITIONS:
                if measured.get(p) is not None:
                    lengths[p] = _length_m(problems, f"{where}: unraveled {p} thread", measured.get(p))
            if sample is None or any(v is None for v in lengths.values()):
                return None
            if not lengths:
                problems.append(f"{where}: unraveled thread lengths are missing")
                return None
            if sample == 0:
                problems.append(f"{where}: sample length must be greater than 0")
                return None
            total = sum(lengths.values())
            if total == 0:
                problems.append(f"{where}: unraveled thread lengths add to 0")
                return None
            ratio = total / sample
            shares = {p: lengths.get(p, 0) / total * 100 for p in POSITIONS}
            op.basis.update({"ratio_kind": "unravel", "sample_m": sample, "lengths_m": lengths})
            self._value(op, "ratio", ratio, "m/m", "measured", "unraveled thread ÷ sample length, this run only")
            self._value(op, "shares", {p: round(v, 4) for p, v in shares.items()}, "%", "measured")
            op.trace.append(" + ".join(f"{p} {v:g} m" for p, v in lengths.items())
                            + f" = {total:g} m in a {sample:g} m sample; R = {ratio:.4f}")
            op.flags.append("measured ratio, used for this run only until a PowerUser or Admin approves it")
            return ratio, shares
        if method == "weighing":
            sewn = _length_m(problems, f"{where}: seam length sewn", measured.get("sewn"))
            grams = {}
            for p, item_key in (("needle", "needle"), ("looper", "looper")):
                value = measured.get(f"{p}_grams")
                if value is not None:
                    grams[p] = _number(problems, f"{where}: {p} cone grams used", value)
            if sewn is None or any(v is None for v in grams.values()):
                return None
            if not grams:
                problems.append(f"{where}: cone grams used are missing")
                return None
            if sewn == 0:
                problems.append(f"{where}: seam length sewn must be greater than 0")
                return None
            meters = {}
            for p, g in grams.items():
                if items.get(p) is None:
                    problems.append(f"{where}: looper or bobbin thread item is missing, needed to weigh it")
                    return None
                item = self.catalog[items[p]]
                tex = item.get("tex")
                if tex is None:
                    problems.append(f"{where}: thread item {item['name']!r} has no tex, needed to weigh it")
                    return None
                meters[p] = sm.meters_from_grams(g, tex)
            total = sum(meters.values())
            ratio = total / sewn
            op.basis.update({"ratio_kind": "weighing", "sewn_m": sewn, "grams": grams,
                             "tex": {p: self.catalog[items[p]]["tex"] for p in grams}, "meters": meters})
            shares = {p: meters.get(p, 0) / total * 100 for p in POSITIONS}
            self._value(op, "ratio", ratio, "m/m", "measured", "by weighing; waste included, no waste % added")
            self._value(op, "shares", {p: round(v, 4) for p, v in shares.items()}, "%", "measured")
            op.trace.append(" + ".join(f"{p} {g:g} g = {meters[p]:.4f} m" for p, g in grams.items())
                            + f"; ÷ {sewn:g} m sewn = R {ratio:.4f}")
            op.flags.append("measured by weighing: waste is included, so no waste % is added to it")
            op.flags.append("measured ratio, used for this run only until a PowerUser or Admin approves it")
            op.weighed = True
            return ratio, shares
        problems.append(f"{where}: measured method {method!r} is not ratio, unravel, weighing or library")
        return None

    def _event(self, row: int, raw: dict[str, Any], problems: list[str]) -> OpResult | None:
        where = f"Row {row}"
        event_id = raw.get("event")
        event = next((e for e in self.s["events"] if e["id"] == event_id), None)
        if event is None:
            problems.append(f"{where}: event type {event_id!r} is not in the event library")
            return None
        name = _operation_name(problems, where, raw.get("name") or event["name"])
        op = OpResult(row=row, name=name, kind="event", stitch_class=None, path="event", ratio=None, net_m=0.0,
                      positions={p: 0.0 for p in POSITIONS}, items={}, weighed=False)
        count_raw = raw.get("count")
        count = _number(problems, f"{where}: event count",
                        self.d["count"]["value"] if count_raw is None else count_raw)
        items = self._items(problems, where, raw, "looper")
        if count is None or items is None:
            return None
        shares = {"needle": event["needle"], "looper": event["bobbin"], "cover": 0}
        if not check_split(problems, f"{where}: {event['name']}", shares):
            return None
        op.items = items
        op.net_m = event["value_m"] * count
        op.basis.update({"event": event["id"], "value_m": event["value_m"], "count": count})
        op.positions = {p: op.net_m * shares[p] / 100 for p in POSITIONS}
        if not self._check_second_item(problems, where, op):
            return None
        self._value(op, "event", event["name"], "", "default")
        self._value(op, "count per garment", count, "per garment", "default" if count_raw is None else "entered")
        self._value(op, "thread per event", event["value_m"], "m", event["source"], event.get("note", ""),
                    table="event library")
        self._value(op, "shares", shares, "%", event["source"], table="event library")
        op.trace.append(f"net = {event['value_m']:g} m × {count:g} = {op.net_m:.4f} m")
        if event["source"] == "estimated":
            op.flags.append(f"{event['name']}: thread per event is estimated until verified by an unravel test "
                            "or a maker figure")
        return op

    # ----- the whole run -----

    def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        problems: list[str] = []
        self.catalog = {item["id"]: item for item in self.s["catalog"]}
        order = inputs.get("order") or {}
        if not isinstance(order, dict):
            raise RunError(["The order must be a group with a quantity"])
        order_name = order.get("name")
        if order_name is None:
            order_name = ""
        if not isinstance(order_name, str) or len(order_name) > MAX_ORDER_NAME:
            problems.append(f"Order name must be text of at most {MAX_ORDER_NAME} characters")
            order_name = ""
        # What the numbers are for, so a reader who did not fill the data knows the garment: optional text, carried
        # into the result and every report as typed, never used in the calculation.
        about: dict[str, str] = {}
        for key, label, limit in (("product", "Product or style", MAX_PRODUCT),
                                  ("description", "Product description", MAX_DESCRIPTION)):
            text = order.get(key)
            if text is None:
                text = ""
            if isinstance(text, str):
                text = text.strip()
            if not isinstance(text, str) or len(text) > limit:
                problems.append(f"{label} must be text of at most {limit} characters")
                text = ""
            about[key] = text
        quantity_raw = order.get("quantity")
        quantity = _number(problems, "Order quantity",
                           self.d["order_quantity"]["value"] if quantity_raw is None else quantity_raw)
        operations = inputs.get("operations")
        if not isinstance(operations, list) or not operations:
            problems.append("The run has no operations; add at least one")
            raise RunError(problems)
        ops: list[OpResult] = []
        for row, raw in enumerate(operations, start=1):
            if not isinstance(raw, dict):
                problems.append(f"Row {row}: not an operation")
                continue
            kind = raw.get("kind") or "seam"
            if kind == "seam":
                op = self._seam(row, raw, problems)
            elif kind == "event":
                op = self._event(row, raw, problems)
            else:
                problems.append(f"Row {row}: kind {kind!r} is not seam or event")
                op = None
            if op is not None:
                ops.append(op)
        if problems:
            raise RunError(problems)
        assert quantity is not None

        # Per thread item: positions mapped to items, weighed parts kept apart so waste is applied once and never on
        # a weighed value.
        nets: dict[str, dict[str, float]] = {}
        for op in ops:
            for p, meters in op.positions.items():
                if meters == 0:
                    continue
                item = op.items["needle"] if p == "needle" else op.items["looper"]
                bucket = nets.setdefault(item, {"net": 0.0, "weighed": 0.0})
                bucket["weighed" if op.weighed else "net"] += meters

        items_out = []
        for item_id, bucket in nets.items():
            item = self.catalog[item_id]
            missing = [label for label, key in (("tex", "tex"), ("cone length", "cone_length_m"),
                                                ("waste %", "waste_percent")) if item.get(key) is None]
            if missing:
                problems.append(f"Thread item {item['name']!r}: {', '.join(missing)} missing in the catalog")
                continue
            per_garment = sm.with_waste(bucket["net"], item["waste_percent"]) + bucket["weighed"]
            per_order = per_garment * quantity
            exact, whole = sm.cones(per_order, item["cone_length_m"])
            grams_garment = sm.grams_from_tex(per_garment, item["tex"])
            grams_order = sm.grams_from_tex(per_order, item["tex"])
            line = {
                "item": item_id,
                "name": item["name"],
                "tex": item["tex"],
                "color": item.get("color"),
                "waste_percent": item["waste_percent"],
                "cone_length_m": item["cone_length_m"],
                "net_m": bucket["net"],
                "weighed_m": bucket["weighed"],
                "per_garment_m": per_garment,
                "per_garment_yd": sm.meters_to_yards(per_garment),
                "per_garment_g": grams_garment,
                "per_garment_lb": sm.pounds_from_grams(grams_garment),
                "per_order_m": per_order,
                "per_order_yd": sm.meters_to_yards(per_order),
                "per_order_g": grams_order,
                "per_order_lb": sm.pounds_from_grams(grams_order),
                "cones_exact": exact,
                "cones_to_buy": whole,
                "source": item.get("source", "entered"),
            }
            if item.get("cone_price") is not None:
                per_m = sm.cost_per_meter(item["cone_price"], item["cone_length_m"])
                line["cost"] = {"cone_price": item["cone_price"], "per_m": per_m,
                                "per_garment": per_m * per_garment, "per_order": per_m * per_order,
                                "cones_to_buy": item["cone_price"] * whole}
            items_out.append(line)
        if problems:
            raise RunError(problems)

        net_total = sum(op.net_m for op in ops)
        per_garment_total = sum(line["per_garment_m"] for line in items_out)
        # Each warning keeps its code and parameters beside its English sentence, so a later reader writes it in their
        # own language (words.py); the sentence stays for the hand-off file, which is English by design.
        warnings = [{"row": op.row, "name": op.name, "flag": flag, **(flag_code(flag) or {})}
                    for op in ops for flag in op.flags]
        return {
            "order": {"name": order_name.strip(), **about, "quantity": quantity,
                      "quantity_source": "default" if quantity_raw is None else "entered", "unit": "garments"},
            "operations": [
                {"row": op.row, "name": op.name, "kind": op.kind, "stitch_class": op.stitch_class, "path": op.path,
                 "ratio": op.ratio, "net_m": op.net_m, "positions": op.positions, "items": op.items,
                 "weighed": op.weighed, "values": op.values, "flags": op.flags,
                 "flag_codes": [flag_code(flag) for flag in op.flags], "trace": op.trace,
                 "basis": op.basis}
                for op in ops
            ],
            "positions_total_m": {p: sum(op.positions[p] for op in ops) for p in POSITIONS},
            "net_per_garment_m": net_total,
            "per_garment_m": per_garment_total,
            "items": items_out,
            "warnings": warnings,
        }


def calculate(inputs: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    return Calculator(settings).run(inputs)


COST_KEYS = ("cone_price",)


# Words, not values: a reworded note or a renamed entry changes no figure, so it is never listed as a difference.
LABEL_KEYS = ("note", "name")


def differences(default: Any, used: Any, path: str = "") -> list[dict[str, Any]]:
    """Every single value in the settings used that differs from the defaults the store started from, by dot path
    (list items by id). Notes and names are words, not values, and are left out."""
    found: list[dict[str, Any]] = []
    if isinstance(default, dict) and isinstance(used, dict):
        for key in sorted(set(default) | set(used), key=str):
            if key in LABEL_KEYS:
                continue
            found += differences(default.get(key), used.get(key), f"{path}.{key}" if path else str(key))
    elif isinstance(default, list) and isinstance(used, list) and all(
            isinstance(x, dict) and "id" in x for x in default + used):
        old = {x["id"]: x for x in default}
        new = {x["id"]: x for x in used}
        for key in list(old) + [k for k in new if k not in old]:
            if key not in new:
                found.append({"path": f"{path}.{key}", "default": "present", "used": "removed"})
            elif key not in old:
                found.append({"path": f"{path}.{key}", "default": "absent", "used": "added"})
            else:
                found += differences(old[key], new[key], f"{path}.{key}")
    elif default != used:
        if isinstance(default, (dict, list)) or isinstance(used, (dict, list)):
            found.append({"path": path, "default": "changed", "used": "changed"})
        else:
            found.append({"path": path, "default": default, "used": used})
    return found


def made_differences(stored: list[dict[str, Any]], first: dict[str, Any], version: dict[str, Any] | None,
                     changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A saved result's "settings that differ", as read today: only the stored entries someone made, the values the
    settings version it used differs in from the store's first settings (both read the way today's code reads them)
    or a change for this run alone. An earlier version compared with the seed file it shipped, so a result it saved on
    an older store lists changes nobody made (a value the seed later filled in, a reworded note, a seed entry that
    store never had); those are left out on display, and the stored result is never changed. A kept entry that is not
    a change for this run alone reads from the store's first value (as differences gives it), not the old seed's: a
    cone price the seed held at 10 and the store left blank reads "blank → 12", not "10 → 12"."""
    if version is None:
        return stored
    fresh = {d["path"]: d for d in differences(first, version)}
    one_run = {str(c.get("path", "")) for c in changes}
    return [d if d.get("path") in one_run else {**d, "default": fresh[d["path"]]["default"]}
            for d in stored if d.get("path") in fresh or d.get("path") in one_run]


def strip_costs(results: dict[str, Any]) -> dict[str, Any]:
    """The results an everyday user may see: every cost removed, including a changed cost setting."""
    clean = copy.deepcopy(results)
    for line in clean.get("items", []):
        line.pop("cost", None)
    if "settings_differences" in clean:
        clean["settings_differences"] = [d for d in clean["settings_differences"]
                                         if not any(key in d["path"] for key in COST_KEYS)]
    if "one_run_changes" in clean:
        clean["one_run_changes"] = strip_cost_changes(clean["one_run_changes"])
    if "one_run_defaults" in clean:
        clean["one_run_defaults"] = {p: v for p, v in clean["one_run_defaults"].items()
                                     if not any(key in p for key in COST_KEYS)}
    return clean


def strip_cost_changes(changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One-run changes an everyday user may see: a change to a cost setting is left out."""
    return [c for c in changes if not any(key in str(c.get("path", "")) for key in COST_KEYS)]
