"""Shared thread math, owned by the thread consumption calculator.

This module is the one home of the math the calculators share (Calculator conventions note v1.1, section 8): unit
conversions, weight from tex, waste applied once and the cone count rule. The embroidery calculator keeps an exact copy
of this file, marked with SHARED_MATH_VERSION, and runs the same known-answer tests
(backend/tests/test_shared_thread_math.py). It is a copy, never an import.

Nothing here rounds. Rounding is for display only (conventions note, section 8).
"""

import math

SHARED_MATH_VERSION = "1.0.0"

# The international yard and the avoirdupois pound, both exact by definition (International Yard and Pound Agreement,
# 1959): 1 yd = 0.9144 m, 1 lb = 453.59237 g, 1 in = 25.4 mm.
METERS_PER_YARD = 0.9144
GRAMS_PER_POUND = 453.59237
MM_PER_INCH = 25.4

# Length units an input may use, as meters per unit.
METERS_PER_UNIT = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "in": MM_PER_INCH / 1000,
    "yd": METERS_PER_YARD,
}


class MathInputError(ValueError):
    """An input the shared math cannot use: it names the input and why, so it is never read as 0."""


def _positive(name: str, value: float) -> float:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise MathInputError(f"{name} is missing or not a number")
    if value <= 0:
        raise MathInputError(f"{name} must be greater than 0, not {value}")
    return float(value)


def _not_negative(name: str, value: float) -> float:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise MathInputError(f"{name} is missing or not a number")
    if value < 0:
        raise MathInputError(f"{name} cannot be negative, not {value}")
    return float(value)


def to_meters(value: float, unit: str) -> float:
    """A length in any supported unit, in meters."""
    if unit not in METERS_PER_UNIT:
        raise MathInputError(f"unknown length unit {unit!r}; use one of {', '.join(METERS_PER_UNIT)}")
    return _not_negative("length", value) * METERS_PER_UNIT[unit]


def from_meters(meters: float, unit: str) -> float:
    """A length in meters, in the unit asked for."""
    if unit not in METERS_PER_UNIT:
        raise MathInputError(f"unknown length unit {unit!r}; use one of {', '.join(METERS_PER_UNIT)}")
    return meters / METERS_PER_UNIT[unit]


def meters_to_yards(meters: float) -> float:
    return meters / METERS_PER_YARD


def inches_to_mm(inches: float) -> float:
    return inches * MM_PER_INCH


def mm_to_inches(mm: float) -> float:
    return mm / MM_PER_INCH


def grams_from_tex(meters: float, tex: float) -> float:
    """Tex is grams per 1,000 m of thread, so grams = m × tex / 1000."""
    return _not_negative("thread length", meters) * _positive("tex", tex) / 1000


def pounds_from_grams(grams: float) -> float:
    return grams / GRAMS_PER_POUND


def meters_from_grams(grams: float, tex: float) -> float:
    """The inverse of grams_from_tex: m = grams × 1000 / tex."""
    return _not_negative("grams", grams) * 1000 / _positive("tex", tex)


def with_waste(net: float, waste_percent: float) -> float:
    """Waste applied once: net × (1 + waste % / 100). Call it once per thread item, never on a figure that has it."""
    return net * (1 + _not_negative("waste %", waste_percent) / 100)


def cones(length_m: float, cone_length_m: float) -> tuple[float, int]:
    """Cones for a length: the exact figure, and whole cones rounded up for buying.

    The exact figure is rounded to 9 decimals before rounding up, so a float such as 2.0000000000000004 buys 2 cones,
    not 3. Below a billionth of a cone the difference is float noise, not thread.
    """
    exact = _not_negative("thread length", length_m) / _positive("cone length", cone_length_m)
    return exact, math.ceil(round(exact, 9))


def cost_per_meter(cone_price: float, cone_length_m: float) -> float:
    return _not_negative("cone price", cone_price) / _positive("cone length", cone_length_m)
