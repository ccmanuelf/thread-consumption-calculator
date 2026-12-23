"""The worked examples in the User Guide pass as tests, read from the guide text in both languages.

Each ```example block is parsed, run through the engine with the seed settings, and every "Expect" line is compared
to the result to the decimals the guide shows (tolerance: half a unit in the last decimal shown).

The quick check's example also names the screen's own inputs (the garment, the garments in the order, the fabric
thickness, the thread on hand) beside the operations they become; frontend/tests/unit/guide.test.ts checks that the
quick check sends exactly those operations, and the browser test types the inputs into the screen."""

import copy
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app import shared_thread_math as sm
from app.consumption import calculate

ROOT = Path(__file__).resolve().parents[2]
GUIDES = {lang: ROOT / "frontend" / "src" / "guide" / f"{lang}.md" for lang in ("en", "es")}
SEED = json.loads((ROOT / "backend" / "app" / "seed_settings.json").read_text())

# The words each guide uses for its keys, mapped to one internal name.
# A longer key comes before a shorter one it starts with ("Thread on hand" before "Thread").
KEYS = {
    "en": {"Order quantity": "quantity", "Garments in the order": "quantity", "Waste": "waste",
           "Operation": "operation", "Event": "event", "Expect": "expect", "Garment": "screen",
           "Fabric thickness": "screen", "Thread on hand": "on_hand", "Thread": "thread"},
    "es": {"Cantidad de la orden": "quantity", "Prendas en la orden": "quantity", "Desperdicio": "waste",
           "Operación": "operation", "Evento": "event", "Esperado": "expect", "Prenda": "screen",
           "Grosor de la tela": "screen", "Hilo en existencia": "on_hand", "Hilo": "thread"},
}
EXPECT = {
    "en": {"ratio": "ratio", "net per garment": "net", "per garment with waste": "with_waste",
           "needle thread per garment": "needle_garment", "looper thread per garment": "looper_garment",
           "needle thread per order": "needle_order", "looper thread per order": "looper_order",
           "needle cones to buy": "needle_cones", "looper cones to buy": "looper_cones",
           "weight per garment": "weight_garment", "needle weight per garment": "needle_weight",
           "looper weight per garment": "looper_weight",
           "thread per garment by weight": "quick_garment", "thread for the order by weight": "quick_order",
           "thread to get": "quick_get"},
    "es": {"razón": "ratio", "neto por prenda": "net", "por prenda con desperdicio": "with_waste",
           "hilo de aguja por prenda": "needle_garment", "hilo de looper por prenda": "looper_garment",
           "hilo de aguja por orden": "needle_order", "hilo de looper por orden": "looper_order",
           "conos de aguja a comprar": "needle_cones", "conos de looper a comprar": "looper_cones",
           "peso por prenda": "weight_garment", "peso de aguja por prenda": "needle_weight",
           "peso de looper por prenda": "looper_weight",
           "hilo por prenda en peso": "quick_garment", "hilo para la orden en peso": "quick_order",
           "hilo a conseguir": "quick_get"},
}
WORDS = {"en": {"table": "table", "unravel": "unravel", "needle": "needle", "looper": "looper"},
         "es": {"table": "tabla", "unravel": "desenhebrado", "needle": "aguja", "looper": "looper"}}
UNIT = {"cm": "cm", "in": "in", "mm": "mm", "m": "m", "yd": "yd", "SPI": "SPI", "st/cm": "st/cm"}


def blocks(text: str) -> list[str]:
    return re.findall(r"^```example\n(.*?)^```$", text, flags=re.S | re.M)


def measure(text: str) -> dict[str, Any]:
    value, unit = text.split()
    return {"value": float(value), "unit": UNIT[unit]}


def parse_operation(text: str, lang: str) -> dict[str, Any]:
    parts = [p.strip() for p in text.split(";")]
    name, stitch_class, length, density, thickness = parts[:5]
    length_text, count = length.split("×")
    op: dict[str, Any] = {"kind": "seam", "name": name, "stitch_class": stitch_class,
                          "length": measure(length_text.strip()), "count": float(count),
                          "density": measure(density), "thickness": measure(thickness),
                          "needle_item": "needle-example", "looper_item": "looper-example"}
    words = WORDS[lang]
    for extra in parts[5:]:
        if extra == words["table"]:
            op["ratio_path"] = "table"
        elif extra.startswith(words["unravel"]):
            sample, threads = extra[len(words["unravel"]):].split(":")
            measured: dict[str, Any] = {"method": "unravel", "sample": measure(sample.strip())}
            for thread in threads.split(","):
                position, value, unit = thread.split()
                key = "needle" if position == words["needle"] else "looper"
                measured[key] = {"value": float(value), "unit": unit}
            op["ratio_path"] = "measured"
            op["measured"] = measured
        else:
            raise ValueError(f"unknown operation option {extra!r}")
    return op


def parse(block: str, lang: str) -> tuple[dict[str, Any], dict[str, Any], list[tuple[str, str, str]]]:
    settings = copy.deepcopy(SEED)
    inputs: dict[str, Any] = {"order": {"quantity": 1}, "operations": []}
    expects: list[tuple[str, str, str]] = []
    thread = None
    for line in block.strip().splitlines():
        label, value = (s.strip() for s in line.split(":", 1))
        head = next((k for k in KEYS[lang] if label == k or label.startswith(k + " ")), None)
        if head is None:
            raise ValueError(f"unknown line {line!r}")
        key = KEYS[lang][head]
        if key == "quantity":
            inputs["order"]["quantity"] = float(value)
        elif key == "waste":
            for entry in settings["catalog"]:
                entry["waste_percent"] = float(value.rstrip("%").strip())
        elif key == "operation":
            op = parse_operation(value, lang)
            if thread:
                op["needle_item"] = op["looper_item"] = thread
            inputs["operations"].append(op)
        elif key == "thread":
            thread = value
        elif key == "on_hand":
            number, unit = value.split()
            inputs["on_hand"] = {"value": float(number), "unit": unit}
        elif key == "screen":
            pass  # the quick check's own input; the operations below carry what it sends
        elif key == "event":
            event, count = (s.strip() for s in value.split("×"))
            inputs["operations"].append({"kind": "event", "event": event, "count": float(count),
                                         "needle_item": "needle-example", "looper_item": "looper-example"})
        else:
            what = EXPECT[lang][label[len(head):].strip()]
            number, _, unit = value.partition(" ")
            expects.append((what, number, unit.strip()))
    return inputs, settings, expects


def quick(result: dict[str, Any], what: str, unit: str, on_hand: dict[str, Any] | None) -> float:
    """The quick check's figures, all thread items together, in the example's unit; the thread to get is what the
    order needs less the thread on hand."""
    weight = "lb" if unit == "lb" else "g"
    garment = sum(line[f"per_garment_{weight}"] for line in result["items"])
    order = sum(line[f"per_order_{weight}"] for line in result["items"])
    if what == "quick_garment":
        return garment
    if what == "quick_order":
        return order
    assert on_hand is not None and on_hand["unit"] == unit
    return order - on_hand["value"]


def actual(result: dict[str, Any], what: str) -> float:
    items = {line["item"]: line for line in result["items"]}
    needle, looper = items["needle-example"], items["looper-example"]
    return {
        "ratio": lambda: result["operations"][0]["ratio"],
        "net": lambda: result["net_per_garment_m"],
        "with_waste": lambda: needle["per_garment_m"] + looper["per_garment_m"],
        "needle_garment": lambda: needle["per_garment_m"],
        "looper_garment": lambda: looper["per_garment_m"],
        "needle_order": lambda: needle["per_order_m"],
        "looper_order": lambda: looper["per_order_m"],
        "needle_cones": lambda: needle["cones_to_buy"],
        "looper_cones": lambda: looper["cones_to_buy"],
        "weight_garment": lambda: needle["per_garment_g"] + looper["per_garment_g"],
        "needle_weight": lambda: needle["per_garment_g"],
        "looper_weight": lambda: looper["per_garment_g"],
    }[what]()


def check(block: str, lang: str) -> None:
    inputs, settings, expects = parse(block, lang)
    assert expects, "an example needs at least one Expect line"
    on_hand = inputs.pop("on_hand", None)
    result = calculate(inputs, settings)
    for what, number, unit in expects:
        value = quick(result, what, unit, on_hand) if what.startswith("quick_") else actual(result, what)
        if unit == "yd":
            value = sm.meters_to_yards(value)
        exponent = Decimal(number).as_tuple().exponent
        tolerance = 0.5 * 10 ** exponent if isinstance(exponent, int) and exponent < 0 else 0
        assert value == pytest.approx(float(number), abs=tolerance), f"{lang}: {what} {value} vs {number} {unit}"


EXAMPLES = [(lang, i, b) for lang, path in GUIDES.items() for i, b in enumerate(blocks(path.read_text()))]


@pytest.mark.parametrize(("lang", "index", "block"), EXAMPLES, ids=[f"{lang}-{i + 1}" for lang, i, _ in EXAMPLES])
def test_guide_example_matches_the_engine(lang: str, index: int, block: str) -> None:
    check(block, lang)


def test_both_guides_carry_the_same_examples() -> None:
    en, es = (blocks(GUIDES[lang].read_text()) for lang in ("en", "es"))
    assert len(en) == len(es) == 6
    numbers = re.compile(r"\d+(?:\.\d+)?")
    for a, b in zip(en, es):
        assert numbers.findall(a) == numbers.findall(b)


def test_an_altered_example_fails() -> None:
    block = next(b for b in blocks(GUIDES["en"].read_text()) if "2.6087" in b).replace("2.6087", "2.6187")
    with pytest.raises(AssertionError):
        check(block, "en")


def test_an_altered_quick_check_example_fails() -> None:
    block = next(b for b in blocks(GUIDES["en"].read_text()) if b.startswith("Garment:"))
    check(block, "en")
    with pytest.raises(AssertionError):
        check(block.replace("1.13 lb", "1.14 lb"), "en")
    with pytest.raises(AssertionError):
        check(block.replace("Thread on hand: 1 lb", "Thread on hand: 2 lb"), "en")
