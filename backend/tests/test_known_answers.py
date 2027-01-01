"""Every known answer in SPEC.md section 5 and the worked example in section 4, run through the engine on every build.
Tolerances are stated per check: 0.0001 where the spec prints four decimals, 0.01 for the AMANN reproduction."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from app.consumption import RunError, amann_shares, calculate, event_estimate_m, parametric_ratio, check_split

SEED = json.loads((Path(__file__).resolve().parents[1] / "app" / "seed_settings.json").read_text())


def settings(**changes: Any) -> dict[str, Any]:
    s = copy.deepcopy(SEED)
    for path, value in changes.items():
        node = s
        parts = path.split("__")
        for part in parts[:-1]:
            node = node[part]
        node[parts[-1]] = value
    return s


def item(s: dict[str, Any], item_id: str, **fields: Any) -> None:
    for entry in s["catalog"]:
        if entry["id"] == item_id:
            entry.update(fields)
            return
    s["catalog"].append({"id": item_id, "name": item_id, "tex": 27, "waste_percent": 15, "cone_length_m": 5000,
                         "cone_price": None, "source": "entered", **fields})


def seam(stitch_class: str, value: float, unit: str, **extra: Any) -> dict[str, Any]:
    op = {"kind": "seam", "stitch_class": stitch_class, "length": {"value": value, "unit": unit},
          "needle_item": "needle-example", "looper_item": "looper-example"}
    op.update(extra)
    return op


def by_item(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {line["item"]: line for line in result["items"]}


T1MM = {"value": 1, "unit": "mm"}

# ---------- Section 4, the worked example ----------


def worked_example(needle_waste: float = 15, looper_waste: float = 15) -> dict[str, Any]:
    s = settings()
    item(s, "needle-example", waste_percent=needle_waste)
    item(s, "looper-example", waste_percent=looper_waste)
    density = {"value": 12, "unit": "SPI"}
    ops = [
        seam("514", 12, "cm", name="Shoulder join", count=2, density=density, thickness=T1MM),
        seam("514", 50, "cm", name="Side seam", count=2, density=density, thickness=T1MM),
        seam("602", 100, "cm", name="Bottom hem", density=density, thickness=T1MM),
        seam("301", 8, "cm", name="Label attach", density=density, thickness=T1MM),
    ]
    return calculate({"order": {"quantity": 1200}, "operations": ops}, s)


def test_worked_example_per_operation() -> None:
    r = worked_example()
    expected = [(21.4996, 5.1599, 0.8398, 4.3201, 0), (21.4996, 21.4996, 3.4992, 18.0004, 0),
                (17.2948, 17.2948, 3.5693, 8.8680, 4.8575), (2.7504, 0.2200, 0.1100, 0.1100, 0)]
    for op, (ratio, net, needle, looper, cover) in zip(r["operations"], expected):
        assert op["ratio"] == pytest.approx(ratio, abs=1e-4)
        assert op["net_m"] == pytest.approx(net, abs=1e-4)
        assert op["positions"]["needle"] == pytest.approx(needle, abs=1e-4)
        assert op["positions"]["looper"] == pytest.approx(looper, abs=1e-4)
        assert op["positions"]["cover"] == pytest.approx(cover, abs=1e-4)


def test_worked_example_per_garment() -> None:
    r = worked_example()
    assert r["net_per_garment_m"] == pytest.approx(44.1743, abs=1e-4)
    totals = r["positions_total_m"]
    assert (totals["needle"], totals["looper"], totals["cover"]) == (
        pytest.approx(8.0183, abs=1e-4), pytest.approx(31.2985, abs=1e-4), pytest.approx(4.8575, abs=1e-4))
    assert r["per_garment_m"] == pytest.approx(50.8005, abs=1e-4)
    assert r["net_per_garment_m"] / 0.9144 == pytest.approx(48.3097, abs=1e-4)
    assert r["per_garment_m"] / 0.9144 == pytest.approx(55.5561, abs=1e-4)


def test_worked_example_per_order_and_bom() -> None:
    lines = by_item(worked_example())
    needle, looper = lines["needle-example"], lines["looper-example"]
    assert needle["per_garment_m"] == pytest.approx(9.2210, abs=1e-4)
    assert needle["per_garment_yd"] == pytest.approx(10.0842, abs=1e-4)
    assert needle["per_garment_lb"] == pytest.approx(0.000549, abs=5e-7)
    assert looper["per_garment_m"] == pytest.approx(41.5795, abs=1e-4)
    assert looper["per_garment_yd"] == pytest.approx(45.4719, abs=1e-4)
    assert looper["per_garment_lb"] == pytest.approx(0.001650, abs=5e-7)
    assert needle["per_order_m"] == pytest.approx(11065.22, abs=0.01)
    assert needle["per_order_yd"] == pytest.approx(12101.07, abs=0.01)
    assert needle["per_order_lb"] == pytest.approx(0.6587, abs=5e-5)
    assert (round(needle["cones_exact"], 2), needle["cones_to_buy"]) == (2.21, 3)
    assert looper["per_order_m"] == pytest.approx(49895.38, abs=0.01)
    assert looper["per_order_yd"] == pytest.approx(54566.25, abs=0.01)
    assert looper["per_order_lb"] == pytest.approx(1.9800, abs=5e-5)
    assert (round(looper["cones_exact"], 2), looper["cones_to_buy"]) == (9.98, 10)


def test_ka_w_waste_per_item() -> None:
    lines = by_item(worked_example(needle_waste=10, looper_waste=20))
    assert lines["needle-example"]["per_garment_m"] == pytest.approx(8.8201, abs=1e-4)
    assert lines["looper-example"]["per_garment_m"] == pytest.approx(43.3873, abs=2e-4)


# ---------- Section 5, reference examples ----------


def test_reference_example_1() -> None:
    s = settings()
    item(s, "needle-example", waste_percent=10)
    item(s, "looper-example", waste_percent=10)
    r = calculate({"operations": [seam("301", 100, "in", density={"value": 10, "unit": "SPI"}, thickness=T1MM)]}, s)
    assert r["operations"][0]["ratio"] == pytest.approx(2.6087, abs=1e-4)
    assert r["per_garment_m"] == pytest.approx(7.2886, abs=2e-4)
    assert r["per_garment_m"] / 0.9144 == pytest.approx(7.971, abs=5e-4)


def test_reference_example_2() -> None:
    # The reference page's 27.579 put all of B on the thickness; since Jan 2027 only T does (SPEC, *The thickness
    # term*): R = 3.39 + ((25.6 − 3.005) + (3.005 × 2)) / (25.4 / 12).
    s = settings()
    item(s, "needle-example", waste_percent=20)
    item(s, "looper-example", waste_percent=20)
    r = calculate({"operations": [seam("504", 50, "in", density={"value": 12, "unit": "SPI"},
                                       thickness={"value": 2, "unit": "mm"})]}, s)
    assert r["operations"][0]["ratio"] == pytest.approx(16.9042, abs=5e-5)
    assert r["per_garment_m"] == pytest.approx(25.7620, abs=5e-5)
    assert r["per_garment_m"] / 0.9144 == pytest.approx(28.1736, abs=5e-5)


def test_reference_example_3_order_and_cones() -> None:
    s = settings()
    for i in ("needle-example", "looper-example"):
        item(s, i, waste_percent=10)
    op = seam("301", 100, "in", density={"value": 10, "unit": "SPI"}, thickness=T1MM, looper_item="needle-example")
    line = calculate({"order": {"quantity": 1000}, "operations": [op]}, s)["items"][0]
    assert line["per_order_m"] == pytest.approx(7288.6, abs=0.1)
    assert line["cones_to_buy"] == 2


# ---------- AMANN reproduction, 1 mm, to 0.01 ----------

AMANN_TOTALS = {"301": (2.62, 2.98), "401": (5.14, 5.81), "406": (12.85, 16.28), "407": (16.94, 21.15),
                "503": (12.30, 17.31), "504": (13.63, 18.75), "512": (16.58, 22.61), "514": (18.87, 26.13),
                "602": (15.52, 20.42), "605": (21.52, 28.34), "607": (27.18, 35.64)}


@pytest.mark.parametrize(("stitch_class", "totals"), AMANN_TOTALS.items())
def test_amann_reproduction(stitch_class: str, totals: tuple[float, float]) -> None:
    for st_per_cm, total in zip((4, 6), totals):
        assert parametric_ratio(SEED["coefficients"], stitch_class, 10 / st_per_cm, 1) == pytest.approx(total, abs=0.01)


def test_amann_reproduction_103_at_its_own_densities() -> None:
    for st_per_cm, total in ((2, 4.57), (3, 4.85)):
        assert parametric_ratio(SEED["coefficients"], "103", 10 / st_per_cm, 1) == pytest.approx(total, abs=0.01)


def test_shares_interpolate_between_4_and_6_and_hold_outside() -> None:
    rows = SEED["shares"]["tables"]["amann"]["rows"]
    assert amann_shares(rows, "401", 5)["needle"] == pytest.approx(33)
    assert amann_shares(rows, "401", 3)["needle"] == pytest.approx(31)
    assert amann_shares(rows, "401", 8)["needle"] == pytest.approx(35)


def test_every_seed_share_row_adds_to_100() -> None:
    for row in SEED["shares"]["tables"]["amann"]["rows"].values():
        assert sum(row["at4"]) == 100 and sum(row["at6"]) == 100
    for row in SEED["shares"]["tables"]["coats"]["rows"].values():
        assert row["needle"] + row["looper"] + row["cover"] == 100


# ---------- KA-1 to KA-8 ----------


def test_ka1_measured_by_unraveling() -> None:
    s = settings()
    op = seam("401", 100, "cm", ratio_path="measured",
              measured={"method": "unravel", "sample": {"value": 15, "unit": "cm"},
                        "needle": {"value": 19.5, "unit": "cm"}, "looper": {"value": 62.0, "unit": "cm"}})
    r = calculate({"operations": [op]}, s)
    assert r["operations"][0]["net_m"] * 100 == pytest.approx(543.333, abs=1e-3)
    assert r["operations"][0]["positions"]["needle"] * 100 == pytest.approx(130.0, abs=1e-3)
    assert r["per_garment_m"] * 100 == pytest.approx(624.833, abs=1e-3)
    assert any("measured" in w["flag"] for w in r["warnings"])


def test_ka2_coats_table_401() -> None:
    r = calculate({"operations": [seam("401", 100, "cm", ratio_path="table")]}, settings())
    op = r["operations"][0]
    assert op["ratio"] == 5.5
    assert op["positions"]["needle"] * 100 == pytest.approx(137.5)
    assert op["positions"]["looper"] * 100 == pytest.approx(412.5)
    assert r["per_garment_m"] * 100 == pytest.approx(632.5)


def ka3() -> dict[str, Any]:
    ops = [seam("301", 4.0, "m", ratio_path="table", count=1), seam("504", 3.0, "m", ratio_path="table"),
           seam("401", 0.75, "m", ratio_path="table"), seam("503", 0.95, "m", ratio_path="table"),
           seam("101", 0.10, "m", ratio_path="table")]
    return calculate({"operations": ops}, settings())


def test_ka3_coats_t_shirt() -> None:
    r = ka3()
    assert r["net_per_garment_m"] == pytest.approx(67.925)
    assert r["positions_total_m"]["needle"] == pytest.approx(21.10125)
    assert r["positions_total_m"]["looper"] == pytest.approx(46.82375)
    lines = by_item(r)
    assert r["per_garment_m"] == pytest.approx(78.11375)
    assert lines["needle-example"]["per_garment_m"] == pytest.approx(24.266, abs=5e-4)
    assert lines["looper-example"]["per_garment_m"] == pytest.approx(53.847, abs=5e-4)


def test_ka3b_in_yards() -> None:
    assert ka3()["per_garment_m"] / 0.9144 == pytest.approx(85.426, abs=5e-4)


def test_ka4_coats_406_is_its_own_row() -> None:
    s = settings()
    for i in ("needle-example", "looper-example"):
        item(s, i, waste_percent=5)
    r = calculate({"operations": [seam("406", 10, "cm", ratio_path="table")]}, s)
    assert r["operations"][0]["ratio"] == 18.0
    assert r["per_garment_m"] * 100 == pytest.approx(189)


@pytest.mark.parametrize("stitch_class", ["315", "515", "103", "514", "607"])
def test_ka5_missing_coats_row_stops_with_class_and_source(stitch_class: str) -> None:
    with pytest.raises(RunError) as error:
        calculate({"operations": [seam(stitch_class, 10, "cm", ratio_path="table")]}, settings())
    message = str(error.value)
    assert stitch_class in message and "Coats" in message


def test_ka6_a_step_does_not_move_when_its_neighbor_changes() -> None:
    def run(second_length: float) -> float:
        first = seam("301", 150, "cm", ratio_path="measured", measured={"method": "ratio", "ratio": 20})
        second = seam("301", second_length, "cm")
        return calculate({"operations": [first, second]}, settings())["operations"][0]["net_m"]

    assert run(40) == pytest.approx(30.0)
    assert run(400) == pytest.approx(30.0)


def test_ka6b_a_split_that_does_not_add_to_100_is_rejected() -> None:
    problems: list[str] = []
    assert not check_split(problems, "Row 1", {"needle": 0.35, "looper": 0.50, "cover": 0})
    assert "not 100%" in problems[0]
    s = settings()
    s["shares"]["active"]["value"] = "coats"
    s["shares"]["tables"]["coats"]["rows"]["301"] = {"needle": 35, "looper": 50, "cover": 0}
    with pytest.raises(RunError, match="not 100%"):
        calculate({"operations": [seam("301", 10, "cm")]}, s)


def test_ka7_table_value_at_another_density_is_flagged() -> None:
    r = calculate({"operations": [seam("301", 10, "in", ratio_path="table",
                                       density={"value": 10, "unit": "SPI"})]}, settings())
    assert r["net_per_garment_m"] / 0.0254 == pytest.approx(25)
    assert r["net_per_garment_m"] / 0.9144 == pytest.approx(0.694, abs=5e-4)
    assert any("basis mismatch" in w["flag"] for w in r["warnings"])


def test_ka7_no_flag_at_the_published_basis() -> None:
    r = calculate({"operations": [seam("301", 10, "in", ratio_path="table",
                                       density={"value": 7, "unit": "st/cm"})]}, settings())
    assert not any("basis mismatch" in w["flag"] for w in r["warnings"])


# ---------- Safety stitches, events, thickness units ----------


def test_ka516() -> None:
    # A 516 is a 401 and a 504 sewn side by side with no thread shared: its thread is theirs added (AUTEX 2019,
    # doi 10.2478/aut-2019-0060, eq. 39; Coats 401 5.5 + 504 14.0 = 19.5 against its 516 20.0). At 4 st/cm and 1 mm
    # the parts are AMANN's printed totals, 5.14 and 13.63.
    op = calculate({"operations": [seam("516", 1, "m", density={"value": 4, "unit": "st/cm"}, thickness=T1MM)]},
                   settings())["operations"][0]
    assert op["ratio"] == pytest.approx(5.14 + 13.63, abs=1e-9)
    assert "R401 5.1400 + R504 13.6300 = 18.7700" in op["trace"][-2]
    assert op["flags"] == []
    ratio = next(v for v in op["values"] if v["name"] == "ratio")
    assert ratio["source"] == "table" and ratio["note"] == "sum of its parts, 401 + 504"
    op = calculate({"operations": [seam("516", 1, "m", density={"value": 7, "unit": "st/cm"}, thickness=T1MM)]},
                   settings())["operations"][0]
    assert op["ratio"] == pytest.approx(6.145 + 21.31, abs=1e-9)
    assert op["positions"]["needle"] / op["net_m"] == pytest.approx(0.1637, abs=5e-5)


def test_ka515() -> None:
    # The reference table's 515, 17.5, is Coats' 401 5.5 plus 503 12.0 exactly; the calculator adds its own parts.
    op = calculate({"operations": [seam("515", 1, "m", density={"value": 4, "unit": "st/cm"}, thickness=T1MM)]},
                   settings())["operations"][0]
    assert op["ratio"] == pytest.approx(5.14 + 12.30, abs=1e-9)
    assert "R401 5.1400 + R503 12.3000 = 17.4400" in op["trace"][-2]


def test_safety_stitch_never_below_its_parts() -> None:
    # The audit's case: at every density in the calibration range, a 516 is its two parts, never less.
    for density in (4, 5, 6):
        ops = [seam(c, 1, "m", density={"value": density, "unit": "st/cm"}, thickness=T1MM) for c in ("401", "504", "516")]
        r401, r504, r516 = (o["ratio"] for o in calculate({"operations": ops}, settings())["operations"])
        assert r516 == pytest.approx(r401 + r504, abs=1e-9)


def test_changed_safety_factor_is_flagged_as_derived() -> None:
    s = settings()
    s["safety"]["516"]["factor"] = 0.9
    op = calculate({"operations": [seam("516", 1, "m", density={"value": 4, "unit": "st/cm"}, thickness=T1MM)]},
                   s)["operations"][0]
    assert op["ratio"] == pytest.approx(18.77 * 0.9, abs=1e-9)
    assert any("derived" in f and "factor 0.9" in f for f in op["flags"])


# ---------- The thickness term (AUTEX 2019 doi 10.2478/aut-2019-0060; AUTEX 2020 doi 10.2478/aut-2020-0044) ----------


def test_thickness_split_leaves_one_mm_unchanged() -> None:
    # At the calibration thickness T drops out: every class reads A + B / s, as before the split.
    rows = settings()["coefficients"]["rows"]
    for cls, row in rows.items():
        for density in (4, 6):
            s_mm = 10 / density
            op = calculate({"operations": [seam(cls, 1, "m", density={"value": density, "unit": "st/cm"},
                                                thickness=T1MM)]}, settings())["operations"][0]
            assert op["ratio"] == pytest.approx(row["A"] + row["B"] / s_mm, abs=1e-9), cls


@pytest.mark.parametrize("cls, study_rise", [("503", 6.63), ("504", 7.27), ("514", 9.01)])
def test_thickness_rise_follows_the_study(cls: str, study_rise: float) -> None:
    # The study measured these rises from 1.5 to 2.4 mm; the split is sized to its fitted slopes, so the app lands
    # within one percentage point at 4 st/cm (it was 49 to 52% before the split).
    def ratio(t: float) -> float:
        return calculate({"operations": [seam(cls, 1, "m", density={"value": 4, "unit": "st/cm"},
                                              thickness={"value": t, "unit": "mm"})]}, settings())["operations"][0]["ratio"]
    rise = (ratio(2.4) / ratio(1.5) - 1) * 100
    assert rise == pytest.approx(study_rise, abs=1.0)


def test_thickness_part_trace_and_seam_width() -> None:
    op = calculate({"operations": [seam("504", 1, "m", density={"value": 4, "unit": "st/cm"},
                                        thickness={"value": 2, "unit": "mm"})]}, settings())["operations"][0]
    assert op["ratio"] == pytest.approx(3.39 + ((25.6 - 3.005) + (3.005 * 2)) / 2.5, abs=1e-9)
    assert op["trace"][-2].startswith("R = A + ((B − T) + (T × t)) / s = 3.39 + ((25.6 − 3.005) + (3.005 × 2")
    width = next(v for v in op["values"] if v["name"] == "seam width")
    assert (width["value"], width["unit"]) == (5, "mm")
    # A row kept without T puts all of B on the thickness, so it names no seam width.
    s = settings()
    del s["coefficients"]["rows"]["504"]["T"]
    op = calculate({"operations": [seam("504", 1, "m", density={"value": 4, "unit": "st/cm"}, thickness=T1MM)]},
                   s)["operations"][0]
    assert not any(v["name"] == "seam width" for v in op["values"])
    assert not any("thickness part follows" in f for f in op["flags"])


def test_borrowed_thickness_part_is_flagged_only_off_calibration() -> None:
    def flags(t: float) -> list[str]:
        return calculate({"operations": [seam("512", 1, "m", density={"value": 4, "unit": "st/cm"},
                                              thickness={"value": t, "unit": "mm"})]}, settings())["operations"][0]["flags"]
    assert not any("thickness part follows" in f for f in flags(1))
    assert any("class 512: the thickness part follows class 514's published study" in f for f in flags(2))
    # The default, 0.0394 in (1.00076 mm), is the calibration thickness as the page shows it: no flag, as KA-U.
    def flags_in(t: float) -> list[str]:
        return calculate({"operations": [seam("512", 1, "m", density={"value": 4, "unit": "st/cm"},
                                              thickness={"value": t, "unit": "in"})]}, settings())["operations"][0]["flags"]
    assert not any("thickness part follows" in f for f in flags_in(0.0394))
    assert any("thickness part follows" in f for f in flags_in(0.04))


def test_lockstitch_keeps_all_of_b_on_thickness() -> None:
    op = calculate({"operations": [seam("301", 1, "m", density={"value": 4, "unit": "st/cm"},
                                        thickness={"value": 2, "unit": "mm"})]}, settings())["operations"][0]
    assert op["ratio"] == pytest.approx(1.9 + 1.8 * 2 / 2.5, abs=1e-9)


def test_ka_e1_belt_loop_bartacks() -> None:
    op = {"kind": "event", "event": "belt_loop_bartack", "count": 6, "needle_item": "needle-example",
          "looper_item": "looper-example"}
    r = calculate({"operations": [op]}, settings())
    assert r["net_per_garment_m"] == pytest.approx(2.88)
    assert r["positions_total_m"]["needle"] == pytest.approx(1.44)
    assert r["per_garment_m"] == pytest.approx(3.312)
    assert any("estimated" in w["flag"] for w in r["warnings"])


def test_ka_e2_straight_bartack_estimate() -> None:
    a, b = SEED["coefficients"]["rows"]["301"]["A"], SEED["coefficients"]["rows"]["301"]["B"]
    assert event_estimate_m(a, b, 100, 2, 42) == pytest.approx(0.3412)


def test_ka_u_thickness_in_inches() -> None:
    def ratio(thickness: dict[str, Any]) -> tuple[float, list[str]]:
        op = calculate({"operations": [seam("514", 1, "m", density={"value": 12, "unit": "SPI"},
                                            thickness=thickness)]}, settings())["operations"][0]
        return op["ratio"], [f for f in op["flags"] if "thickness" in f]

    r, flags = ratio({"value": 0.0394, "unit": "in"})
    assert r == pytest.approx(21.5013, abs=1e-4) and flags == []
    r, flags = ratio({"value": 0.04, "unit": "in"})
    assert r == pytest.approx(21.5358, abs=1e-4) and len(flags) == 1
    r, flags = ratio(T1MM)
    assert r == pytest.approx(21.4996, abs=1e-4) and flags == []


def test_default_thickness_is_inches_and_unflagged() -> None:
    op = calculate({"operations": [seam("301", 1, "m")]}, settings())["operations"][0]
    assert {"name": "material thickness", "value": 0.0394, "unit": "in", "source": "default"} in op["values"]
    assert op["flags"] == []


def test_density_outside_calibration_is_flagged() -> None:
    op = calculate({"operations": [seam("301", 1, "m", density={"value": 18, "unit": "SPI"})]},
                   settings())["operations"][0]
    assert any("outside the calibration range 10.16–15.24 SPI" in f for f in op["flags"])


# ---------- Measured by weighing and the missing-input rules ----------


def test_measured_by_weighing_adds_no_waste() -> None:
    s = settings()
    op = seam("301", 10, "m", ratio_path="measured", looper_item="needle-example",
              measured={"method": "weighing", "sewn": {"value": 10, "unit": "m"}, "needle_grams": 0.81})
    r = calculate({"operations": [op]}, s)
    assert r["operations"][0]["ratio"] == pytest.approx(3.0)
    assert r["per_garment_m"] == pytest.approx(30.0)
    assert any("by weighing" in w["flag"] for w in r["warnings"])


def test_missing_required_input_names_the_row_and_input() -> None:
    op = seam("301", 10, "cm")
    del op["length"]
    with pytest.raises(RunError, match="Row 1: seam length is missing"):
        calculate({"operations": [op]}, settings())


def test_missing_tex_stops_the_run() -> None:
    s = settings()
    item(s, "needle-example", tex=None)
    with pytest.raises(RunError, match="tex missing"):
        calculate({"operations": [seam("301", 10, "cm")]}, s)


def test_class_without_coefficients_is_not_borrowed() -> None:
    with pytest.raises(RunError, match="class 304 has no coefficients"):
        calculate({"operations": [seam("304", 10, "cm")]}, settings())


def test_no_operations_stops_the_run() -> None:
    with pytest.raises(RunError, match="no operations"):
        calculate({"operations": []}, settings())


def test_cost_appears_only_when_a_price_is_given() -> None:
    s = settings()
    item(s, "needle-example", cone_price=None)
    assert "cost" not in calculate({"operations": [seam("301", 10, "cm")]}, s)["items"][0]
    item(s, "needle-example", cone_price=10)
    line = by_item(calculate({"operations": [seam("301", 10, "cm")]}, s))["needle-example"]
    assert line["cost"]["per_m"] == pytest.approx(0.002)


def test_ka6b_a_split_given_as_fractions_is_rejected_too() -> None:
    problems: list[str] = []
    assert not check_split(problems, "Row 1", {"needle": 0.35, "looper": 0.65, "cover": 0})
    assert "not 100%" in problems[0]


# ----- special machines (SPEC Method › Special machines; AC5: mapped values are flagged) -----

def with_machine() -> dict[str, Any]:
    s = settings()
    s["machines"] = [{"id": "example-machine", "name": "Example special machine", "maps_to": "401"}]
    return s


def test_a_special_machine_runs_as_its_mapped_class_and_is_flagged() -> None:
    s = with_machine()
    density = {"density": {"value": 5, "unit": "st/cm"}, "thickness": {"value": 1, "unit": "mm"}}
    mapped = calculate({"operations": [seam("", 100, "cm", machine="example-machine", **density)]}, s)
    plain = calculate({"operations": [seam("401", 100, "cm", **density)]}, s)
    op = mapped["operations"][0]
    assert op["stitch_class"] == "401"
    assert op["ratio"] == pytest.approx(plain["operations"][0]["ratio"])
    assert op["net_m"] == pytest.approx(plain["operations"][0]["net_m"])
    stitch = next(v for v in op["values"] if v["name"] == "stitch class")
    assert (stitch["value"], stitch["source"]) == ("401", "mapped")
    assert any("mapped to class 401" in w["flag"] for w in mapped["warnings"])
    assert not any("mapped" in w["flag"] for w in plain["warnings"])


def test_a_machine_that_is_not_in_the_list_stops_the_run() -> None:
    with pytest.raises(RunError, match="special machine 'other' is not in the machine list"):
        calculate({"operations": [seam("", 100, "cm", machine="other")]}, with_machine())


# ----- thread items: a missing looper or bobbin item is never borrowed from the needle item -----

def test_a_missing_bobbin_item_stops_a_lockstitch_run() -> None:
    op = seam("301", 100, "cm")
    del op["looper_item"]
    with pytest.raises(RunError, match="looper or bobbin thread item is missing"):
        calculate({"operations": [op]}, settings())


def test_a_needle_only_event_needs_no_bobbin_item() -> None:
    r = calculate({"operations": [{"kind": "event", "event": "button", "count": 4, "needle_item": "needle-example"}]},
                  settings())
    assert r["positions_total_m"]["needle"] == pytest.approx(0.22 * 4)
    assert [line["item"] for line in r["items"]] == ["needle-example"]
