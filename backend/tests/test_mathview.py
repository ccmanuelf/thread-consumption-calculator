"""The math behind every number: each formula, worked from the numbers as they are shown, lands on the number the
calculation produced, at the decimals it is shown with (visual standard rule 16; conventions note v1.3, section 8)."""

import copy
import json
from pathlib import Path

import pytest

from app import mathview
from app.consumption import calculate

SEED = json.loads((Path(__file__).resolve().parents[1] / "app" / "seed_settings.json").read_text())


def settings(priced: bool = True) -> dict:
    s = copy.deepcopy(SEED)
    for k, item in enumerate(s["catalog"], start=1):
        item["cone_price"] = 10.0 * k if priced else None
    return s


def seam(cls="301", length=(150, "cm"), count=20, density=(12, "SPI"), thickness=(0.0394, "in"), **extra):
    op = {"kind": "seam", "name": f"Seam {cls}", "stitch_class": cls, "length": {"value": length[0], "unit": length[1]},
          "count": count, "density": {"value": density[0], "unit": density[1]},
          "thickness": {"value": thickness[0], "unit": thickness[1]}, "needle_item": "needle-example",
          "looper_item": "looper-example"}
    op.update(extra)
    return op


def event(event_id, count=4):
    return {"kind": "event", "event": event_id, "count": count, "needle_item": "needle-example",
            "looper_item": "looper-example"}


EVENTS = [e["id"] for e in SEED["events"]]
CLASSES = sorted(set(SEED["coefficients"]["rows"]) | set(SEED["safety"]))

CASES = {
    "worked example": [seam()],
    "every class": [seam(c, length=(37.25, "in"), count=1) for c in CLASSES],
    "metric inputs": [seam("504", length=(0.83, "m"), density=(4, "st/cm"), thickness=(1.5, "mm"))],
    "yards and mm": [seam("401", length=(1.7, "yd"), density=(5.5, "st/cm"), thickness=(2, "mm"))],
    "table path": [seam(c, ratio_path="table") for c in ("301", "401", "504", "516", "602", "605")],
    "measured ratio": [seam("602", ratio_path="measured", measured={"method": "ratio", "ratio": 11.76})],
    "unravel": [seam("401", ratio_path="measured",
                     measured={"method": "unravel", "sample": {"value": 10, "unit": "cm"},
                               "needle": {"value": 25.1, "unit": "cm"}, "looper": {"value": 33.4, "unit": "cm"}})],
    "weighing": [seam("301", ratio_path="measured",
                      measured={"method": "weighing", "sewn": {"value": 50, "unit": "m"},
                                "needle_grams": 3.1, "looper_grams": 2.2})],
    "every event": [event(e, 3) for e in EVENTS],
    "seams and events": [seam(), seam("516", length=(84, "cm"), count=2), event(EVENTS[0], 6)],
    "one item for both": [dict(seam("401"), looper_item="needle-example")],
}
QUANTITIES = (1, 1200, 99999)


def run(ops, quantity, priced=True):
    s = settings(priced)
    return calculate({"order": {"name": "Test", "quantity": quantity}, "operations": ops}, s), s


@pytest.mark.parametrize("units", ["us", "metric"])
@pytest.mark.parametrize("quantity", QUANTITIES)
@pytest.mark.parametrize("case", list(CASES))
def test_every_formula_lands_on_the_calculated_number(case, quantity, units):
    results, s = run(CASES[case], quantity)
    b = mathview.build(results, "en", units, shows_costs=True)
    checked = 0
    for step in b.steps:
        for f in step["formulas"]:
            # Worked at full precision, each formula gives the engine's own figure, and that figure is what every
            # surface shows, so the math view, the tables and the exports never differ in the last digit.
            assert f.computed == pytest.approx(f.exact, rel=1e-9, abs=1e-9), f"{case}: {f.label}"
            assert f.value == f.exact
            checked += 1
    assert checked >= 8


def test_the_order_figures_match_the_table_to_the_cent():
    """The guide's first example: 49,895.38 m of looper thread, in the table and in the math alike."""
    results, s = run([seam("514", (12, "cm"), 2, thickness=(1, "mm")), seam("514", (50, "cm"), 2, thickness=(1, "mm")),
                      seam("602", (100, "cm"), 1, thickness=(1, "mm")), seam("301", (8, "cm"), 1, thickness=(1, "mm"))],
                     1200)
    by_code = {f.code: f for st in mathview.build(results, "en", "metric", True).steps for f in st["formulas"]}
    for k, item in enumerate(results["items"], start=1):
        assert f"{by_code[f'order_m_i{k}'].value:,.2f}" == f"{item['per_order_m']:,.2f}"
    assert f"{results['items'][1]['per_order_m']:,.2f}" == "49,895.38"


@pytest.mark.parametrize("case", list(CASES))
def test_the_answer_matches_the_results_at_its_decimals(case):
    results, s = run(CASES[case], 1200)
    by_code = {f.code: f.value for st in mathview.build(results, "en", "us", True).steps for f in st["formulas"]}
    assert round(by_code["total_garment"], 2) == round(sum(i["per_garment_yd"] for i in results["items"]), 2)
    assert by_code["total_cones"] == sum(i["cones_to_buy"] for i in results["items"])
    assert round(by_code["total_cost_cones"], 2) == round(sum(i["cost"]["cones_to_buy"] for i in results["items"]), 2)


@pytest.mark.parametrize("units, key, places", [("us", "per_garment_lb", 5), ("metric", "per_garment_g", 3)])
def test_the_weight_per_garment_the_answer_leads_with_is_in_the_math(units, key, places):
    """The guide's first example (its "weight per garment" line): 0.997 g, 0.00220 lb, per garment, all items together,
    the page's BOM figure, worked out in the math from each item's length and tex, and the step that totals the items
    leads with it."""
    results, s = run([seam("514", (12, "cm"), 2, thickness=(1, "mm")), seam("514", (50, "cm"), 2, thickness=(1, "mm")),
                      seam("602", (100, "cm"), 1, thickness=(1, "mm")), seam("301", (8, "cm"), 1, thickness=(1, "mm"))],
                     1200)
    steps = mathview.build(results, "en", units, True).steps
    by_code = {f.code: f.value for st in steps for f in st["formulas"]}
    weight = sum(i[key] for i in results["items"])
    assert round(by_code["total_garment_weight"], places) == round(weight, places)
    assert f"{weight:.{places}f}" == ("0.00220" if units == "us" else "0.997")
    for k, item in enumerate(results["items"], start=1):
        assert by_code[f"garment_g_i{k}"] == pytest.approx(item["per_garment_g"], rel=1e-12)
    total = next(st for st in steps if st["key"] == "total")
    assert total["result"].code == "total_garment_weight"


def test_every_group_and_name_sits_in_parentheses():
    results, s = run(CASES["worked example"], 1)
    ratio = next(f for st in mathview.build(results, "en", "us", True).steps for f in st["formulas"]
                 if f.code == "ratio_r1")
    p = ratio.parts("en")
    assert mathview.as_text(p["formula"]) == (
        "Thread per seam length, row 1 = ((Coefficient A, class 301, row 1) + ((Coefficient B, class 301, row 1) × "
        "((Material thickness, row 1 (mm)) ÷ (Stitch length, row 1 (mm)))))")
    assert mathview.as_text(p["values"]) == "= ((1.9) + ((1.8) × ((1.00076) ÷ (2.116667)))) = 2.75104"


def test_costs_stay_out_for_everyday_users():
    results, s = run(CASES["worked example"], 100)
    keys = [st["key"] for st in mathview.build(results, "en", "us", shows_costs=False).steps]
    assert "cost" not in keys
    codes = [f.code for st in mathview.build(results, "en", "us", False).steps for f in st["formulas"]]
    assert not any(c.startswith(("cost", "cone_price", "total_cost")) for c in codes)


def test_no_price_means_no_cost_step():
    results, s = run(CASES["worked example"], 100, priced=False)
    assert "cost" not in [st["key"] for st in mathview.build(results, "en", "us", True).steps]


def test_spanish_words():
    results, s = run(CASES["worked example"], 1)
    titles = [st["title"] for st in mathview.steps(results, "es", "metric", True)]
    assert titles[0] == "Fila 1: Seam 301, clase 301"
    assert "Todos los hilos juntos" in titles


def test_excel_formula_uses_names_and_keeps_parentheses():
    results, s = run(CASES["worked example"], 1)
    f = next(f for st in mathview.build(results, "en", "us", True).steps for f in st["formulas"]
             if f.code == "ratio_r1")
    names = {q: q for q in ("coef_a_r1", "coef_b_r1", "t_mm_r1", "s_mm_r1")}
    assert mathview.excel(f.term, names) == "((coef_a_r1)+((coef_b_r1)*((t_mm_r1)/(s_mm_r1))))"
