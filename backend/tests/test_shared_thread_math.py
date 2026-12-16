"""Known answers for the shared thread math (SPEC KA-8, KA-LB and the unit rules). The embroidery calculator keeps a
marked copy of this module; these tests are what keeps the two the same."""

import math

import pytest

from app import shared_thread_math as sm


def test_version_is_stated() -> None:
    assert sm.SHARED_MATH_VERSION == "1.0.0"


def test_ka8_meters_to_grams_pounds_and_yards() -> None:
    grams = sm.grams_from_tex(100, 40)
    assert grams == pytest.approx(4.0, abs=1e-12)
    assert sm.pounds_from_grams(grams) == pytest.approx(0.008818, abs=5e-7)
    assert sm.meters_to_yards(100) == pytest.approx(109.361, abs=5e-4)


def test_ka_lb_worked_example_needle_item() -> None:
    grams = sm.grams_from_tex(11065.22, 27)
    assert grams == pytest.approx(298.7609, abs=5e-5)
    assert sm.pounds_from_grams(grams) == pytest.approx(0.6587, abs=5e-5)


def test_meters_from_grams_inverts_tex() -> None:
    assert sm.meters_from_grams(4, 40) == pytest.approx(100)


@pytest.mark.parametrize(("value", "unit", "meters"), [(1, "in", 0.0254), (1, "yd", 0.9144), (100, "cm", 1.0),
                                                       (1000, "mm", 1.0), (2, "m", 2.0)])
def test_lengths_convert_to_meters_and_back(value: float, unit: str, meters: float) -> None:
    assert sm.to_meters(value, unit) == pytest.approx(meters)
    assert sm.from_meters(meters, unit) == pytest.approx(value)


def test_thickness_converts_between_inches_and_mm() -> None:
    assert sm.inches_to_mm(0.0394) == pytest.approx(1.00076)
    assert round(sm.mm_to_inches(1), 4) == 0.0394


def test_waste_is_added_once() -> None:
    assert sm.with_waste(100, 15) == pytest.approx(115)
    assert sm.with_waste(100, 0) == 100


def test_cones_exact_and_whole() -> None:
    assert sm.cones(7288.6, 5000) == (pytest.approx(1.45772), 2)
    assert sm.cones(10000, 5000) == (2.0, 2)
    assert sm.cones(49895.38, 5000)[1] == 10


def test_cost_per_meter() -> None:
    assert sm.cost_per_meter(10, 5000) == pytest.approx(0.002)


@pytest.mark.parametrize("bad", [None, True, float("nan"), float("inf"), -1, "3"])
def test_bad_numbers_are_refused_not_read_as_zero(bad: object) -> None:
    with pytest.raises(sm.MathInputError):
        sm.grams_from_tex(bad, 27)  # type: ignore[arg-type]


def test_unknown_unit_is_refused() -> None:
    with pytest.raises(sm.MathInputError):
        sm.to_meters(1, "ft")


def test_zero_length_is_allowed_where_it_means_nothing_used() -> None:
    assert sm.grams_from_tex(0, 27) == 0
    assert not math.isnan(sm.meters_to_yards(0))
