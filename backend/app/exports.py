"""Exports of a saved result: the PDF report, the workbook, CSV and the JSON hand-off file (conventions note 1.3,
section 6).

An export is a copy of a saved result, never a new calculation. Every export shows every section: the thread per
garment (what a BOM carries), the cones to buy for the order and, for PowerUser and Admin, the cost. Rates and costs
appear only for PowerUser and Admin, and the hand-off file never carries them, whoever exports it.

The PDF uses report_kit: a cover with one line per answer and the bill of materials, sections that each stand alone,
the math behind every number, then the full tables. The workbook has the same summary and sections, each section's
sheet carrying its own math, live: every formula is the page's math view as a spreadsheet formula on named cells, so a
changed input on the Inputs sheet recalculates every section.
"""

from __future__ import annotations

import csv
import io
import math
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Font

from app import display, mathview, report_kit, words
from app import shared_thread_math as sm
from app.consumption import COST_KEYS, strip_costs

CALCULATOR = "thread-consumption-calculator"
APP_VERSION = "0.2.0"
CONVENTIONS_VERSION = "1.3"
FORMAT_VERSION = 1
PURPOSES = ("bom", "crp")
UNITS = ("us", "metric")
LANGS = ("en", "es")

WORDS = {
    "en": {
        "app": "Thread consumption calculator", "report": "Report", "summary": "Summary",
        "answers": "What this report answers", "section_of": "Section {n} of {total}", "go_to": "Section {n}, page {page}",
        "conditions": "Conditions", "condition": "Condition", "value": "Value", "marks": "Marks", "answer": "Answer",
        "math": "The math behind it",
        "math_lead": "Each formula names every value and brackets every group, then repeats with this run's numbers.",
        "math_xlsx_lead": "Live formulas on named cells: change a value on the Inputs sheet and every section follows.",
        "appendix": "Appendix: full tables", "appendix_lead": "Every number the sections used, in one place.",
        "defaults": "Filled with defaults", "defaults_lead": "Left blank, so the calculation used these values.",
        "no_defaults": "Every value was typed; no default was used.",
        "standalone": "Each section stands alone: its question, the conditions it used and its answer. The math behind "
                      "every number follows the sections, in the order the calculation works it out.",
        "math_all": "The math behind every number",
        "math_all_lead": "Every step, in the order the calculation works it out. Each formula names every value and "
                         "brackets every group, then repeats with this run's numbers.",
        "bom_table": "Bill of materials: thread per garment", "color": "Color", "size": "Thread size (tex)",
        "product_line": "Product: {product}", "no_product": "Product: not named in the order",
        "product": "Product", "description": "Description", "not_named": "not named in the order",
        "footer": "Made by Manuel Campos for the manufacturing industry · Page {n}",
        "meta": "{result} · Saved by {by}, {at} · Settings version {version} · {units}",
        "units_us": "Yards and pounds", "units_metric": "Meters and grams",
        "default": "default", "estimate": "estimate",
        "garment": "Thread per garment (BOM)",
        "q_garment": "How much sewing thread, by weight, does one garment use, counting every seam and event and each "
                     "thread item's waste?",
        "garment_label": "Thread per garment by weight, all items",
        "garment_line": "Net {net} {u}; with waste {total} {u}.",
        "item_line": "{name}: {value} {u}",
        "tile_detail": "{length} {u} · waste {waste} %",
        "chart_rows": "Net thread per garment, by row", "chart_rows_caption":
            "Before waste. Waste is added once per thread item, so the rows add up to the net line above.",
        "row_axis": "Row", "length_axis": "Thread ({u})",
        "c_row": "Row {row}: {name}", "c_waste": "Waste, {name}",
        "seam_value": "{cls}, {length} {lu} × {count}, {density} {du}, {thickness} {tu}",
        "event_value": "{count} per garment",
        "cones": "Cones to buy",
        "q_cones": "How many cones of each thread item does the order of {quantity} need?",
        "cones_label": "Cones to buy, all items", "cones_unit": "cones", "cone_unit": "cone",
        "cones_line": "{name}: {up} (exact {exact})",
        "order_line": "Thread for the order: {length} {u}, {weight} {wu}.",
        "c_quantity": "Order quantity", "c_cone": "Cone length, {name}", "pieces": "{v} garments", "piece": "{v} garment",
        "chart_cones": "Cones per thread item", "chart_cones_caption":
            "Exact cones the order uses; each is rounded up to whole cones to buy.",
        "item_axis": "Thread item", "cones_axis": "Cones",
        "cost": "Thread cost", "q_cost": "What does the thread cost, for one garment and for the cones the order buys?",
        "cost_label": "Cost of the cones to buy", "cost_line": "Thread the order uses: {used}; per garment {per}.",
        "c_price": "Cone price, {name}",
        "chart_cost": "Cones bought, by what the order uses", "chart_cost_caption":
            "What the order uses, and what stays on the last cones.",
        "thread_used": "Thread the order uses", "left_on_cones": "Left on the cones",
        "cover_garment": "{items}", "cover_cost": "Per garment {per}",
        "items_table": "Thread per item", "ops_table": "Operations", "settings_table": "What this run changed",
        "warnings_table": "Warnings", "item": "Thread item", "per_garment": "Per garment", "per_order": "Per order",
        "weight_order": "Weight per order", "cones_exact": "Cones (exact)", "cones_up": "Cones to buy",
        "waste": "Waste %", "row": "Row", "operation": "Operation", "class": "Class", "path": "Ratio from",
        "ratio": "Ratio", "net_garment": "Net per garment", "setting": "Setting", "default_value": "Default",
        "used": "Used", "one_run": "{value} (this run only)", "message": "Message", "none": "None",
        "inputs_sheet": "Inputs", "inputs_lead": "The named cells every formula starts from.",
        "step": "Step", "name": "Name", "code": "Code", "unit": "Unit", "from": "From", "formula": "Formula",
        "numbers": "With this run's numbers", "detail": "Detail", "go_to_sheet": "Go to", "section_n": "Section {n}: {sheet}",
        "standalone_xlsx": "Each sheet stands alone: its question, conditions, answer, chart and live math.",
        "source_input": "Typed in the order", "source_setting": "Setting", "source_list": "Thread catalog",
        "source_table": "Published table", "source_other": "Calculation",
        "row_value": "Row {row}, {name}",
        "value_names": {"stitch class": "stitch class", "count per garment": "count per garment",
                        "stitch density": "stitch density", "material thickness": "material thickness",
                        "ratio path": "ratio from", "ratio": "ratio"},
        "setting_names": {"stitch_class": "Stitch class", "density": "Stitch density",
                          "thickness": "Material thickness", "ratio_path": "Ratio from", "ratio_table": "Ratio table",
                          "count": "Count per garment", "order_quantity": "Order quantity",
                          "waste_percent": "Waste on a new thread item",
                          "cone_length_m": "Cone length, new thread item"},
        "setting_steps": {"A": "A", "B": "B", "T": "T (thickness part of B)", "T_from": "thickness part taken from class", "seam_width_mm": "seam width (mm)", "active": "active", "amann": "Amann", "at4": "at 4 st/cm", "at6": "at 6 st/cm", "basis_st_per_cm": "basis (st/cm)", "bobbin": "bobbin", "coats": "Coats", "color": "color", "cone_length_m": "cone length (m)", "cone_price": "cone price", "count": "count", "cover": "cover", "density": "density", "density_max_st_per_cm": "highest density (st/cm)", "density_min_st_per_cm": "lowest density (st/cm)", "factor": "factor", "kind": "kind", "looper": "looper", "name": "name", "needle": "needle", "note": "note", "order_quantity": "order quantity", "parts": "parts", "ratio": "ratio", "ratio_path": "ratio from", "ratio_table": "ratio table", "rows": "rows", "source": "source", "stitch_class": "stitch class", "tables": "tables", "tex": "tex", "thickness": "thickness", "thickness_mm": "thickness (mm)", "unit": "unit", "value": "value", "value_m": "thread per event (m)", "waste_percent": "waste %"},
        "setting_roots": {"format": "Format", "note": "Note", "defaults": "Defaults", "calibration": "Calibration", "coefficients": "Ratio coefficients", "shares": "Thread shares", "tables": "Thread maker's tables", "safety": "Safety-stitch factors", "machines": "Special machines", "events": "Events", "catalog": "Thread catalog", "measured_library": "Measured ratios"},
        "item_fields": {"waste_percent": "waste %", "cone_length_m": "cone length (m)",
                        "tex": "tex (grams per 1,000 m)", "cone_price": "cone price",
                        "value_m": "thread per event (m)"},
        "path_names": {"parametric": "calculated from the stitch", "table": "thread maker's table",
                       "measured": "measured", "event": "event library"},
        "source_names": {"entered": "entered", "default": "default", "table": "published data",
                         "derived": "derived", "measured": "measured", "mapped": "mapped to the nearest class",
                         "estimated": "estimated"},
        "result": "Saved result", "order": "Order", "quantity": "Quantity", "settings": "Settings version",
        "by": "Saved by", "at": "Saved at", "source": "Source", "cost_col": "Cost", "garments": "garments",
        "cones_to": "{exact} to {up}", "warning_row": "Row {row}, {name}",
        "math_missing": "The math behind every number was not recorded for this result: it was saved before the app "
                        "wrote it out. Its figures are shown as they were saved.",
        "not_recorded": "not recorded",
    },
    "es": {
        "app": "Calculadora de consumo de hilo", "report": "Reporte", "summary": "Resumen",
        "answers": "Lo que responde este reporte", "section_of": "Sección {n} de {total}",
        "go_to": "Sección {n}, página {page}", "conditions": "Condiciones", "condition": "Condición", "value": "Valor",
        "marks": "Marcas", "answer": "Respuesta", "math": "El cálculo detrás",
        "math_lead": "Cada fórmula nombra cada valor y encierra cada grupo, y luego se repite con los números de este "
                     "cálculo.",
        "math_xlsx_lead": "Fórmulas vivas sobre celdas con nombre: cambie un valor en la hoja Entradas y cada sección "
                          "lo sigue.",
        "appendix": "Apéndice: tablas completas", "appendix_lead": "Cada número que usaron las secciones, en un solo lugar.",
        "defaults": "Llenado con valores por defecto",
        "defaults_lead": "Quedaron en blanco, así que el cálculo usó estos valores.",
        "no_defaults": "Cada valor se escribió; no se usó ningún valor por defecto.",
        "standalone": "Cada sección se sostiene sola: su pregunta, las condiciones que usó y su respuesta. El cálculo "
                      "detrás de cada número sigue a las secciones, en el orden en que se resuelve.",
        "math_all": "El cálculo detrás de cada número",
        "math_all_lead": "Cada paso, en el orden en que se resuelve el cálculo. Cada fórmula nombra cada valor y "
                         "encierra cada grupo, y luego se repite con los números de este cálculo.",
        "bom_table": "Lista de materiales: hilo por prenda", "color": "Color", "size": "Calibre del hilo (tex)",
        "product_line": "Producto: {product}", "no_product": "Producto: no se nombró en la orden",
        "product": "Producto", "description": "Descripción", "not_named": "no se nombró en la orden",
        "footer": "Hecho por Manuel Campos para la industria manufacturera · Página {n}",
        "meta": "{result} · Guardado por {by}, {at} · Versión de ajustes {version} · {units}",
        "units_us": "Yardas y libras", "units_metric": "Metros y gramos",
        "default": "por defecto", "estimate": "estimado",
        "garment": "Hilo por prenda (BOM)",
        "q_garment": "¿Cuánto hilo de costura, en peso, usa una prenda, contando cada costura y evento y el "
                     "desperdicio de cada hilo?",
        "garment_label": "Hilo por prenda en peso, todos los hilos",
        "garment_line": "Neto {net} {u}; con desperdicio {total} {u}.",
        "item_line": "{name}: {value} {u}",
        "tile_detail": "{length} {u} · desperdicio {waste} %",
        "chart_rows": "Hilo neto por prenda, por fila", "chart_rows_caption":
            "Antes del desperdicio. El desperdicio se suma una vez por hilo, así que las filas suman la línea neta de "
            "arriba.",
        "row_axis": "Fila", "length_axis": "Hilo ({u})",
        "c_row": "Fila {row}: {name}", "c_waste": "Desperdicio, {name}",
        "seam_value": "{cls}, {length} {lu} × {count}, {density} {du}, {thickness} {tu}",
        "event_value": "{count} por prenda",
        "cones": "Conos a comprar",
        "q_cones": "¿Cuántos conos de cada hilo necesita la orden de {quantity}?",
        "cones_label": "Conos a comprar, todos los hilos", "cones_unit": "conos", "cone_unit": "cono",
        "cones_line": "{name}: {up} (exacto {exact})",
        "order_line": "Hilo para la orden: {length} {u}, {weight} {wu}.",
        "c_quantity": "Cantidad de la orden", "c_cone": "Largo del cono, {name}", "pieces": "{v} prendas", "piece": "{v} prenda",
        "chart_cones": "Conos por hilo", "chart_cones_caption":
            "Conos exactos que usa la orden; cada uno se redondea hacia arriba a conos enteros por comprar.",
        "item_axis": "Artículo", "cones_axis": "Conos",
        "cost": "Costo de hilo",
        "q_cost": "¿Cuánto cuesta el hilo, para una prenda y para los conos que compra la orden?",
        "cost_label": "Costo de los conos a comprar", "cost_line": "Hilo que usa la orden: {used}; por prenda {per}.",
        "c_price": "Precio del cono, {name}",
        "chart_cost": "Conos comprados, según lo que usa la orden", "chart_cost_caption":
            "Lo que usa la orden y lo que queda en los últimos conos.",
        "thread_used": "Hilo que usa la orden", "left_on_cones": "Queda en los conos",
        "cover_garment": "{items}", "cover_cost": "Por prenda {per}",
        "items_table": "Hilo por artículo", "ops_table": "Operaciones", "settings_table": "Lo que cambió este cálculo",
        "warnings_table": "Advertencias", "item": "Artículo", "per_garment": "Por prenda", "per_order": "Por orden",
        "weight_order": "Peso por orden", "cones_exact": "Conos exactos", "cones_up": "Conos a comprar",
        "waste": "Desperdicio %", "row": "Fila", "operation": "Operación", "class": "Clase",
        "path": "Razón desde", "ratio": "Razón", "net_garment": "Neto por prenda", "setting": "Ajuste",
        "default_value": "Por defecto", "used": "Usado", "one_run": "{value} (solo este cálculo)",
        "message": "Mensaje", "none": "Ninguno",
        "inputs_sheet": "Entradas", "inputs_lead": "Las celdas con nombre de las que parte cada fórmula.",
        "step": "Paso", "name": "Nombre", "code": "Código", "unit": "Unidad", "from": "De", "formula": "Fórmula",
        "numbers": "Con los números de este cálculo", "detail": "Detalle", "go_to_sheet": "Ir a",
        "section_n": "Sección {n}: {sheet}",
        "standalone_xlsx": "Cada hoja se sostiene sola: su pregunta, condiciones, respuesta, gráfica y cálculo vivo.",
        "source_input": "Escrito en la orden", "source_setting": "Ajuste", "source_list": "Catálogo de hilos",
        "source_table": "Tabla publicada", "source_other": "Cálculo",
        "row_value": "Fila {row}, {name}",
        "value_names": {"stitch class": "clase de puntada", "count per garment": "veces por prenda",
                        "stitch density": "densidad de puntada", "material thickness": "grosor del material",
                        "ratio path": "razón desde", "ratio": "razón"},
        "setting_names": {"stitch_class": "Clase de puntada", "density": "Densidad de puntada",
                          "thickness": "Grosor del material", "ratio_path": "Razón desde",
                          "ratio_table": "Tabla de razones", "count": "Veces por prenda",
                          "order_quantity": "Cantidad de la orden", "waste_percent": "Desperdicio de un hilo nuevo",
                          "cone_length_m": "Largo del cono de un hilo nuevo"},
        "setting_steps": {"A": "A", "B": "B", "T": "T (parte de B que sigue el grosor)", "T_from": "parte de B que sigue el grosor, tomada de la clase", "seam_width_mm": "ancho de costura (mm)", "active": "activo", "amann": "Amann", "at4": "a 4 st/cm", "at6": "a 6 st/cm", "basis_st_per_cm": "base (st/cm)", "bobbin": "bobina", "coats": "Coats", "color": "color", "cone_length_m": "largo del cono (m)", "cone_price": "precio del cono", "count": "veces", "cover": "cubierta", "density": "densidad", "density_max_st_per_cm": "densidad más alta (st/cm)", "density_min_st_per_cm": "densidad más baja (st/cm)", "factor": "factor", "kind": "tipo", "looper": "looper", "name": "nombre", "needle": "aguja", "note": "nota", "order_quantity": "cantidad de la orden", "parts": "partes", "ratio": "razón", "ratio_path": "razón desde", "ratio_table": "tabla de razones", "rows": "filas", "source": "fuente", "stitch_class": "clase de puntada", "tables": "tablas", "tex": "tex", "thickness": "grosor", "thickness_mm": "grosor (mm)", "unit": "unidad", "value": "valor", "value_m": "hilo por evento (m)", "waste_percent": "% de desperdicio"},
        "setting_roots": {"format": "Formato", "note": "Nota", "defaults": "Valores por defecto", "calibration": "Calibración", "coefficients": "Coeficientes de razón", "shares": "Reparto del hilo", "tables": "Tablas del fabricante de hilo", "safety": "Factores de puntada de seguridad", "machines": "Máquinas especiales", "events": "Eventos", "catalog": "Catálogo de hilos", "measured_library": "Razones medidas"},
        "item_fields": {"waste_percent": "% de desperdicio", "cone_length_m": "largo del cono (m)",
                        "tex": "tex (gramos por 1,000 m)", "cone_price": "precio del cono",
                        "value_m": "hilo por evento (m)"},
        "path_names": {"parametric": "calculada de la puntada", "table": "tabla del fabricante de hilo",
                       "measured": "medida", "event": "biblioteca de eventos"},
        "source_names": {"entered": "ingresado", "default": "por defecto", "table": "datos publicados",
                         "derived": "derivado", "measured": "medido", "mapped": "asignado a la clase más cercana",
                         "estimated": "estimado"},
        "result": "Resultado guardado", "order": "Orden", "quantity": "Cantidad", "settings": "Versión de ajustes",
        "by": "Guardado por", "at": "Guardado el", "source": "Fuente", "cost_col": "Costo",
        "garments": "prendas",
        "cones_to": "{exact} a {up}", "warning_row": "Fila {row}, {name}",
        "math_missing": "El cálculo detrás de cada número no quedó registrado para este resultado: se guardó antes de "
                        "que la app lo escribiera. Sus cifras se muestran como se guardaron.",
        "not_recorded": "no registrado",
    },
}

GARMENT_KEYS = ("seam", "event")
ORDER_CODES = ("order_m", "order_yd", "order_g", "order_lb", "item_tex", "cone_m", "cones_exact", "cones_up",
               "total_cones")
ANSWER_CODE = {"garment": "total_garment_weight", "cones": "total_cones", "cost": "total_cost_cones"}
NUMBER_FORMAT = {"garment": "#,##0.000", "cones": "#,##0", "cost": "#,##0.00"}
# A garment takes a few thousandths of a pound, so pounds read in five decimals and grams in three, as on the page.
WEIGHT_PLACES = {"us": 5, "metric": 3}


def number_format(key: str, units: str) -> str:
    return "#,##0.00000" if key == "garment" and units == "us" else NUMBER_FORMAT[key]
_SUFFIX = re.compile(r"_[ri]\d+$")
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


# ----------------------------------------------------------------------------------------------- shared helpers
# The places each figure shows at, the same on the page, in the math and in every export (the answer's places): the
# weight per garment as the answer shows it, lengths per garment to 4 and per order to 2, weights per order to 4, an
# exact cone count to 3 (as the Thread to buy panel), costs to 4 per garment and 2 per order.
CONES_EXACT_PLACES = 3


def _num(value: float | None, places: int, lang: str = "en") -> str:
    """A number at its usual places, rounded half-up on its decimal value (words.fixed), with a thousands comma; one
    too small to show there reads in three significant figures instead, so a figure that is not zero never reads as
    zero (0.00000441 lb, not 0.0000 lb). A figure an older result did not record reads so."""
    if value is None:
        return words.NOT_RECORDED[lang]
    if value and words.rounded(value, places) == 0:
        places = 2 - math.floor(math.log10(abs(value)))
    return words.fixed(value, places, grouping=True)


def _plain(value: float | None, places: int, lang: str = "en") -> str:
    """As _num, with no thousands comma: the CSV's numbers."""
    if value is None:
        return words.NOT_RECORDED[lang]
    if value and words.rounded(value, places) == 0:
        places = 2 - math.floor(math.log10(abs(value)))
    return words.fixed(value, places)


def _reads_as_zero(value: float | None, places: int) -> bool:
    return bool(value) and words.rounded(value, places) == 0


def _three_figures(value: float) -> int:
    """The decimal places that show a value too small for its usual places in three significant figures."""
    return 2 - math.floor(math.log10(abs(value)))


def _cell_format(value: Any, places: int, grouping: bool = True) -> str:
    """A workbook cell's number format at its usual places; a value that is not zero but would read as zero there
    shows in three significant figures (0.000316 cones, not 0.000), as every export shows it (_num)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and _reads_as_zero(value, places):
        places = _three_figures(value)
    return ("#,##0" if grouping else "0") + ("." + "0" * places if places else "")


def _part(shown: float, exact: float, places: int = 2) -> str:
    """A part of a total as shown (words.shown_parts); a part that is not zero but would read as zero reads in three
    significant figures instead, as every figure does (_num)."""
    return _num(exact if shown == 0 and exact else shown, places)


def _exact(value: float | None, lang: str = "en") -> str:
    """An exact cone count, at the places the page shows it."""
    return _num(value, CONES_EXACT_PLACES, lang)


def _g(value: Any) -> str:
    return f"{value:g}" if isinstance(value, (int, float)) and not isinstance(value, bool) else str(value)


def _units(units: str) -> tuple[str, str]:
    return ("yd", "lb") if units == "us" else ("m", "g")


def _length(meters: float | None, units: str) -> float | None:
    if meters is None:
        return None
    return sm.meters_to_yards(meters) if units == "us" else meters


def _weight(grams: float | None, units: str) -> float | None:
    if grams is None:
        return None
    return sm.pounds_from_grams(grams) if units == "us" else grams


def _shown(path: str, with_costs: bool) -> bool:
    return with_costs or not any(key in path for key in COST_KEYS)


def _visible(saved: dict[str, Any], with_costs: bool, lang: str = "en") -> dict[str, Any]:
    """The results this person may see, every cost removed for everyone but PowerUser and Admin, with their stored text
    in the reader's language (display.py): the same words the page shows."""
    results = saved["results"] if with_costs else strip_costs(saved["results"])
    return display.localized(results, saved.get("inputs"), lang)


def local_time(stamp: str, tz: str | None) -> str:
    """A saved time as the reader's clock shows it, with its zone, e.g. 2026-12-19 17:03 CST. The page sends the
    reader's time zone; without one (or with one this machine does not know) the machine's own zone is used."""
    moment = datetime.fromisoformat(stamp)
    try:
        zone = ZoneInfo(tz) if tz else None
    except (KeyError, ValueError, OSError):
        zone = None
    local = moment.astimezone(zone) if zone else moment.astimezone()
    return local.strftime("%Y-%m-%d %H:%M %Z").strip()


def _base(code: str) -> str:
    return _SUFFIX.sub("", code)


def _cell(value: Any) -> Any:
    """Text a user typed (an order or item name) is never read as a formula: CSV and workbook text that starts like
    one gets a leading apostrophe (the OWASP advice)."""
    return ("'" + value) if isinstance(value, str) and value.startswith(FORMULA_STARTS) else value


def warnings(saved: dict[str, Any]) -> list[str]:
    """The warnings as the hand-off file carries them: English by design, the engine's own sentences."""
    return [f"Row {w['row']} ({w['name']}): {w['flag']}" for w in saved["results"].get("warnings", [])]


def defaults_used(results: dict[str, Any], lang: str) -> list[tuple[str, str]]:
    """Every input that took a default, with the value it took (the same list the page shows)."""
    x = WORDS[lang]
    out: list[tuple[str, str]] = []
    if results["order"].get("quantity_source") == "default":
        out.append((x["c_quantity"], _num(results["order"]["quantity"], 0)))
    for op in results["operations"]:
        for v in op["values"]:
            if v["source"] != "default" or v["name"] in ("event", "shares"):
                continue
            unit = "" if v["unit"] in ("ISO 4915", "per garment") else v["unit"]
            name = x["value_names"].get(v["name"], v["name"])
            value = f"{_g(v['value'])} {unit}".strip()
            if v["name"] == "ratio path":
                value = x["path_names"].get(str(v["value"]), value)
            out.append((x["row_value"].format(row=op["row"], name=name), value))
    return out


# ----------------------------------------------------------------------------------------------- tables
def _total(values: list[float | None]) -> float | None:
    """A sum of figures, or None when an older result did not record one of them (never a partial sum)."""
    return None if any(v is None for v in values) else sum(values)


def _with(value: str, unit: str, lang: str) -> str:
    return value if value == words.NOT_RECORDED[lang] else f"{value} {unit}"


def item_table(results: dict[str, Any], units: str, lang: str = "en") -> list[list[str]]:
    lu, wu = _units(units)
    return [[line["name"], _with(_num(_length(line.get("per_garment_m"), units), 4, lang), lu, lang),
             _with(_num(_length(line.get("per_order_m"), units), 2, lang), lu, lang),
             _with(_num(_weight(line.get("per_order_g"), units), 4, lang), wu, lang), _exact(line.get("cones_exact"), lang),
             _num(line.get("cones_to_buy"), 0, lang), _g(line.get("waste_percent", words.NOT_RECORDED[lang]))]
            for line in results["items"]]


def operation_table(results: dict[str, Any], units: str, lang: str = "en") -> list[list[str]]:
    lu, _ = _units(units)
    names = WORDS[lang]["path_names"]
    return [[str(op["row"]), op["name"], op.get("stitch_class") or "", names.get(op["path"], op["path"]),
             _num(op["ratio"], 4, lang) if op.get("ratio") else "",
             _with(_num(_length(op.get("net_m"), units), 4, lang), lu, lang)]
            for op in results["operations"]]


def setting_label(path: str, results: dict[str, Any], lang: str) -> str:
    """A changed setting in the words the screen's one-run list uses: a default by its name, a thread item's or
    event's field by that item's or event's name. A path with no known name shows as it is."""
    x = WORDS[lang]
    names = results.get("setting_names") or {}
    parts = path.split(".")
    if len(parts) == 3 and parts[0] == "defaults" and parts[2] == "value" and parts[1] in x["setting_names"]:
        return x["setting_names"][parts[1]]
    if len(parts) == 3 and parts[0] in ("catalog", "events") and parts[2] in x["item_fields"]:
        return f'{names.get(parts[1], parts[1])}: {x["item_fields"][parts[2]]}'
    # Any other path, such as one typed under "Another setting": its section by name, then each step in words.
    if parts[0] in x["setting_roots"]:
        steps = [names.get(part) or x["setting_steps"].get(part) or part.replace("_", " ") for part in parts[1:]]
        return " › ".join([x["setting_roots"][parts[0]], *steps])
    return path


def settings_table(saved: dict[str, Any], results: dict[str, Any], lang: str, with_costs: bool) -> list[list[str]]:
    x = WORDS[lang]
    # A one-run change is listed once, on its own line with the default it replaced, not again among the differences.
    one_run = {str(c.get("path", "")) for c in saved.get("one_run_changes", [])}
    defaults = {**{d["path"]: d["default"] for d in results.get("settings_differences", [])},
                **{p: v for p, v in (results.get("one_run_defaults") or {}).items() if v is not None}}
    value = display.setting_value
    rows = [[setting_label(d["path"], results, lang), value(d["default"], lang, d["path"]),
             value(d["used"], lang, d["path"])]
            for d in results.get("settings_differences", []) if _shown(d["path"], with_costs) and d["path"] not in one_run]
    rows += [[setting_label(str(c.get("path", "")), results, lang),
              value(defaults[str(c.get("path", ""))], lang, str(c.get("path", "")))
              if str(c.get("path", "")) in defaults else "",
              x["one_run"].format(value=value(c.get("value"), lang, str(c.get("path", ""))))]
             for c in saved.get("one_run_changes", []) if _shown(str(c.get("path", "")), with_costs)]
    return rows


def warning_table(results: dict[str, Any], lang: str = "en") -> list[list[str]]:
    """The warnings in the reader's language: the row, by its name, and the warning."""
    x = WORDS[lang]
    return [[x["warning_row"].format(row=w["row"], name=w["name"]), w["flag"]] for w in results.get("warnings", [])]


# ----------------------------------------------------------------------------------------------- CSV
def subject_line(order: dict[str, Any], lang: str) -> str:
    """What the numbers are for, as typed: "Product: <product> · <description>", or a plain note that the order names
    none (a result saved before the product fields reads the same)."""
    x = WORDS[lang]
    product, description = (order.get("product") or "").strip(), (order.get("description") or "").strip()
    if not product and not description:
        return x["no_product"]
    return x["product_line"].format(product=" · ".join(part for part in (product, description) if part))


def header(saved: dict[str, Any], lang: str, with_costs: bool, tz: str | None = None) -> list[tuple[str, str]]:
    """The lines above the tables: what the result is and who saved it. What the run changed closes the file, after
    the warnings, as the report's tables end (settings_table)."""
    x = WORDS[lang]
    order = display.order_text(saved["results"]["order"], lang)
    product, description = (order.get("product") or "").strip(), (order.get("description") or "").strip()
    return [(x["result"], str(saved["id"])), (x["order"], order.get("name", "")),
            (x["product"], product or ("" if description else x["not_named"])), (x["description"], description),
            (x["quantity"], f"{_g(order['quantity'])} {x['garments']}" if "quantity" in order else x["not_recorded"]),
            (x["settings"], str(saved["settings_version"])),
            (x["by"], saved["created_by"]), (x["at"], local_time(saved["created_at"], tz))]


def to_csv(saved: dict[str, Any], units: str, lang: str, with_costs: bool, tz: str | None = None) -> bytes:
    x = WORDS[lang]
    results = _visible(saved, with_costs, lang)
    lu, wu = _units(units)
    places = WEIGHT_PLACES[units]
    has_cost = any("cost" in line for line in results["items"])
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    def write(values: list[Any]) -> None:
        writer.writerow([_cell(v) for v in values])

    for label, value in header(saved, lang, with_costs, tz):
        write([label, value])
    write([])
    columns = [x["item"], f'{x["per_garment"]} ({lu})', f'{x["per_garment"]} ({wu})', f'{x["per_order"]} ({lu})',
               f'{x["per_order"]} ({wu})', x["waste"], x["cones_exact"], x["cones_up"]]
    if has_cost:
        columns += [f'{x["cost_col"]}, {x["per_garment"].lower()}', f'{x["cost_col"]}, {x["cones_up"].lower()}']
    write(columns + [x["source"]])
    # The sections in the report's order: the thread items (per garment, per order, cones, cost), the rows, the
    # warnings, then what the run changed.
    for line in results["items"]:
        row = [line["name"], _plain(_length(line.get("per_garment_m"), units), 4, lang),
               _plain(_weight(line.get("per_garment_g"), units), places, lang),
               _plain(_length(line.get("per_order_m"), units), 2, lang),
               _plain(_weight(line.get("per_order_g"), units), 4, lang),
               _g(line.get("waste_percent", x["not_recorded"])),
               _plain(line.get("cones_exact"), CONES_EXACT_PLACES, lang), line.get("cones_to_buy", x["not_recorded"])]
        if has_cost:
            cost = line.get("cost") or {}
            row += [_plain(cost["per_garment"], 4) if cost else "", _plain(cost["cones_to_buy"], 2) if cost else ""]
        write(row + [x["source_names"].get(line.get("source"), line.get("source", ""))])
    write([])
    write([x["ops_table"]])
    write([x["row"], x["operation"], x["class"], x["path"], x["ratio"], f'{x["net_garment"]} ({lu})'])
    for op in results["operations"]:
        write([op["row"], op["name"], op.get("stitch_class") or "", x["path_names"].get(op["path"], op["path"]),
               _plain(op["ratio"], 4) if op.get("ratio") else "", _plain(_length(op.get("net_m"), units), 4, lang)])
    write([])
    write([x["warnings_table"]])
    for row_name, flag in warning_table(results, lang) or [[x["none"], ""]]:
        write([f"{row_name}: {flag}" if flag else row_name])
    write([])
    write([x["settings_table"]])
    write([x["setting"], x["default_value"], x["used"]])
    for values in settings_table(saved, results, lang, with_costs) or [[x["none"], "", ""]]:
        write(values)
    return buffer.getvalue().encode("utf-8-sig")


# ----------------------------------------------------------------------------------------------- the report
def _row_conditions(results: dict[str, Any], lang: str) -> list[report_kit.Condition]:
    K, x = report_kit, WORDS[lang]
    rows = []
    for op in results["operations"]:
        b = op.get("basis") or {}
        cs = f'_r{op["row"]}'
        defaulted = [v for v in op["values"] if v["source"] == "default" and v["name"] not in ("event", "shares")]
        live = None
        if op["kind"] == "seam":
            words = dict(cls=op.get("stitch_class") or "", lu=b.get("length_unit", ""), du=b.get("density_unit", ""),
                         tu=b.get("thickness_unit", ""))
            value = x["seam_value"].format(length=_g(b.get("length_value", "")), count=_g(b.get("count", "")),
                                           density=_g(b.get("density", "")), thickness=_g(b.get("thickness", "")),
                                           **words)
            # The same words in the workbook, on its named input cells, so an edited input rewrites them.
            live = K.live(x["seam_value"], **words,
                          length=("length_m" + cs if b.get("length_unit") == "m" else "length_typed" + cs + "_typed", None),
                          count=("count" + cs, None),
                          density=(("spi" if b.get("density_unit") == "SPI" else "spc") + cs, None),
                          thickness=(("t_typed" if b.get("thickness_unit") == "in" else "t_mm") + cs, None))
        else:
            value = x["event_value"].format(count=_g(b.get("count", "")))
            live = K.live(x["event_value"], count=("events" + cs, None))
        estimated = bool(op.get("flags"))
        # The tag names what took a default, so typed values beside it never read as defaults.
        names = [x["value_names"].get(v["name"], v["name"]) for v in defaulted]
        tags = ([f'{x["default"]}: {", ".join(names)}'] if names else []) + ([x["estimate"]] if estimated else [])
        rows.append(K.Condition(x["c_row"].format(row=op["row"], name=op["name"]), value, tags, warn=estimated,
                                live=live))
    for k, line in enumerate(results["items"], start=1):
        rows.append(K.Condition(x["c_waste"].format(name=line["name"]), f'{line["waste_percent"]:g} %',
                                live=K.live("{v} %", v=(f"waste_i{k}", None))))
    return rows


def _split_step(step: dict) -> dict[str, list]:
    """Which section each formula of a math step belongs to: a row's math and an item's per-garment lines go with
    the thread per garment; an item's per-order lines and cones go with the cones to buy; the cost step with the cost."""
    if step["key"] in GARMENT_KEYS:
        return {"garment": list(step["formulas"])}
    if step["key"] == "cost":
        return {"cost": list(step["formulas"])}
    out: dict[str, list] = {"garment": [], "cones": []}
    for f in step["formulas"]:
        out["cones" if _base(f.code) in ORDER_CODES else "garment"].append(f)
    return out


def pdf_report(saved: dict[str, Any], lang: str, units: str, with_costs: bool,
               tz: str | None = None) -> report_kit.Report:
    """The report's content: a cover with one line per answer and the bill of materials, then a section for each
    answer that stands alone (thread per garment by weight, cones to buy, and the cost for PowerUser and Admin), then
    the math behind every number, then the full tables."""
    K, x = report_kit, WORDS[lang]
    results = _visible(saved, with_costs, lang)

    def _n(value: float | None, places: int) -> str:
        return _num(value, places, lang)

    lu, wu = _units(units)
    order, items = results["order"], results["items"]
    quantity = (x["piece"] if order["quantity"] == 1 else x["pieces"]).format(v=_n(order["quantity"], 0))
    L, ks = K.live, range(1, len(items) + 1)
    us = units == "us"
    garment_code, order_code, weight_code = ("garment_yd", "order_yd", "order_lb") if us else ("garment_m", "order_m",
                                                                                              "order_g")
    garment_w_code = "garment_lb" if us else "garment_g"
    places = WEIGHT_PLACES[units]
    # Every number in a sentence is the number the math shows (mathview), so the page, the PDF and the workbook agree
    # to the last decimal; a code the math lacks (a result saved before the math view) falls back to the result.
    built = mathview.build(results, lang, units, with_costs)
    shown = {f.code: f.value for step in built.steps for f in step["formulas"]}

    def v(code: str, fallback: float) -> float:
        return shown.get(code, fallback)

    per_garment = [v(f"{garment_code}_i{k}", _length(line.get("per_garment_m"), units)) for k, line in zip(ks, items)]
    weights = [v(f"{garment_w_code}_i{k}", _weight(line.get("per_garment_g"), units)) for k, line in zip(ks, items)]
    total_weight = v("total_garment_weight", _total(weights))
    # Each item's weight as the answer shows it, so the lines add up to the total as shown (words.shown_parts, the
    # math's last step, the page's answer card).
    # A total too small for its places reads in three significant figures (_num), and its lines at the same places.
    if total_weight and words.rounded(total_weight, places) == 0:
        places = 2 - math.floor(math.log10(abs(total_weight)))
    exact_weights = list(weights)
    if total_weight is not None:
        weights = words.shown_parts(total_weight, weights, places)
    nets = [shown.get(f"net_m_i{k}") for k in ks]
    net_garment = (_length(sum(nets), units) if all(n is not None for n in nets)
                   else _length(results["net_per_garment_m"], units))
    exacts = [v(f"cones_exact_i{k}", line["cones_exact"]) for k, line in zip(ks, items)]
    total_cones = sum(line["cones_to_buy"] for line in items)
    quantity_tags = [x["default"]] if order.get("quantity_source") == "default" else []
    quantity_live = K.live(x["piece"] if order["quantity"] == 1 else x["pieces"], v=("quantity", 0))
    def item_weight(w: float | None, e: float | None) -> str:
        """An item's weight as the answer shows it; one under half a unit in the last place reads in three
        significant figures, never as zero (_part)."""
        return _part(w, e, places) if w is not None and e is not None else _n(w, places)

    per_item = [x["item_line"].format(name=line["name"], value=item_weight(w, e), u=wu)
                for line, w, e in zip(items, weights, exact_weights)]
    cone_lines = [x["cones_line"].format(name=line["name"], up=f'{line["cones_to_buy"]:,}', exact=_exact(e, lang))
                  for line, e in zip(items, exacts)]

    # The workbook writes each sentence below as a formula on its named cells (report_kit.Live), so a changed input
    # changes the words too; a sentence that names a cell the workbook lacks falls back to the typed words.
    def total(code: str) -> str:
        return "+".join(f"{code}_i{k}" for k in ks)

    net_expr = f'({total("net_m")})' + ("/0.9144" if us else "")
    item_code = "weight_shown" if len(items) > 1 and "weight_shown_i1" in shown else garment_w_code
    def item_value(k: int, w: float | None, e: float | None) -> tuple[str, int]:
        """An item's weight in the workbook's sentence: as the answer shows it, or, for an item the answer shows as
        zero, its own weight in three significant figures (as the PDF line)."""
        if w == 0 and e:
            return f"{garment_w_code}_i{k}", _three_figures(e)
        return f"{item_code}_i{k}", places

    live_item = [L(x["item_line"], name=line["name"], u=wu, value=item_value(k, w, e))
                 for k, line, w, e in zip(ks, items, weights, exact_weights)]
    live_cones = [L(x["cones_line"], name=line["name"], up=(f"cones_up_i{k}", 0),
                    exact=(f"cones_exact_i{k}", CONES_EXACT_PLACES)) for k, line in zip(ks, items)]
    live_garment = L(x["garment_line"], u=lu, net=(net_expr, 4), total=(total(garment_code), 4))
    live_order = L(x["order_line"], u=lu, wu=wu, length=(total(order_code), 2), weight=(total(weight_code), 4))

    def joined(lines: list) -> report_kit.Live:
        parts = []
        for k, item in enumerate(lines):
            parts += ([("; ", {})] if k else []) + item.parts
        return K.Live(parts)

    def order_line(length: float, weight: float) -> str:
        return x["order_line"].format(length=_n(length, 2), u=lu, weight=_n(weight, 4), wu=wu)

    order_lengths = [v(f"{order_code}_i{k}", _length(line.get("per_order_m"), units)) for k, line in zip(ks, items)]
    order_weights = [v(f"{weight_code}_i{k}", _weight(line.get("per_order_g"), units)) for k, line in zip(ks, items)]

    ops = results["operations"]
    sections = [
        K.Section(
            "garment", "needle_thread", x["garment"], x["q_garment"], _row_conditions(results, lang),
            answer=K.Answer(x["garment_label"], _n(total_weight, places), wu,
                            per_item + [x["garment_line"].format(net=_n(net_garment, 4), total=_n(_total(per_garment), 4),
                                                                 u=lu)],
                            live_lines=live_item + [live_garment]),
            tiles=[K.Tile("needle_thread", line["name"], f'{item_weight(w, e)} {wu}',
                          x["tile_detail"].format(length=_n(g, 4), u=lu, waste=f'{line["waste_percent"]:g}'))
                   for line, w, e, g in zip(items, weights, exact_weights, per_garment)],
            visuals=[K.BarChart(x["chart_rows"], x["chart_rows_caption"], [f'{x["row_axis"]} {op["row"]}' for op in ops],
                                [_length(op["net_m"], units) for op in ops],
                                [_n(_length(op["net_m"], units), 2) for op in ops], None,
                                x["row_axis"], x["length_axis"].format(u=lu), label_all=len(ops) <= 12)],
        ),
        K.Section(
            "cones", "package", x["cones"], x["q_cones"].format(quantity=quantity),
            [K.Condition(x["c_quantity"], quantity, quantity_tags, live=quantity_live)]
            + [K.Condition(x["c_cone"].format(name=line["name"]), f'{line["cone_length_m"]:g} m',
                           live=L("{v} m", v=(f"cone_m_i{k}", None))) for k, line in zip(ks, items)],
            answer=K.Answer(x["cones_label"], f"{total_cones:,}", x["cone_unit"] if total_cones == 1 else x["cones_unit"],
                            cone_lines + [order_line(_total(order_lengths), _total(order_weights))],
                            live_lines=live_cones + [live_order]),
            tiles=[K.Tile("package", line["name"],
                          f'{line["cones_to_buy"]:,} {x["cone_unit"] if line["cones_to_buy"] == 1 else x["cones_unit"]}',
                          order_line(length, weight).rstrip("."))
                   for line, length, weight in zip(items, order_lengths, order_weights)],
            visuals=[K.BarChart(x["chart_cones"], x["chart_cones_caption"], [line["name"] for line in items],
                                exacts, [x["cones_to"].format(exact=_exact(e, lang), up=f'{line["cones_to_buy"]:,}')
                                         for line, e in zip(items, exacts)], None,
                                x["item_axis"], x["cones_axis"], label_all=True)],
        ),
    ]
    cover = [
        K.CoverLine("needle_thread", x["garment"], _n(total_weight, places), wu,
                    x["cover_garment"].format(items="; ".join(per_item)), "garment",
                    live_detail=joined(live_item)),
        K.CoverLine("package", x["cones"], f"{total_cones:,}", x["cone_unit"] if total_cones == 1 else x["cones_unit"],
                    "; ".join(cone_lines), "cones", live_detail=joined(live_cones)),
    ]

    # The cost, for PowerUser and Admin only, and only when a price is set.
    priced = [line for line in items if line.get("cost")]
    if with_costs and priced:
        bought = v("total_cost_cones", sum(line["cost"]["cones_to_buy"] for line in priced))
        used = sum(v(f"cost_order_i{k}", line["cost"]["per_order"]) for k, line in zip(ks, items) if line.get("cost"))
        per = v("total_cost_garment", sum(line["cost"]["per_garment"] for line in priced))
        used_expr = "+".join(f"cost_order_i{k}" for k, line in zip(ks, items) if line.get("cost"))
        split = words.shown_parts(bought, [used, bought - used], 2)
        sections.append(K.Section(
            "cost", "coin", x["cost"], x["q_cost"],
            [K.Condition(x["c_price"].format(name=line["name"]), _n(line["cost"]["cone_price"], 2),
                         live=L("{v}", v=(f"cone_price_i{k}", 2))) for k, line in zip(ks, items) if line.get("cost")]
            + [K.Condition(x["c_quantity"], quantity, quantity_tags, live=quantity_live)],
            answer=K.Answer(x["cost_label"], _n(bought, 2), "",
                            [x["cost_line"].format(used=_n(used, 2), per=_n(per, 4))],
                            live_lines=[L(x["cost_line"], used=(used_expr, 2), per=("total_cost_garment", 4))]),
            # The two parts shown so they add up to the cost of the cones as shown.
            visuals=[K.Split(x["chart_cost"], x["chart_cost_caption"],
                             [(x["thread_used"], used, _part(split[0], used), K.CHART_1),
                              (x["left_on_cones"], bought - used, _part(split[1], bought - used), K.CHART_2)])],
        ))
        cover.append(K.CoverLine("coin", x["cost"], _n(bought, 2), "", x["cover_cost"].format(per=_n(per, 4)),
                                 "cost", live_detail=L(x["cover_cost"], per=("total_cost_garment", 4))))

    # The math behind every number, after the sections, from the same tree the page shows, in the order the
    # calculation works it out.
    math_steps = []
    for step in built.steps:
        result = step["result"]
        shown_value = f'{mathview.show_number(result.value, result.decimals)} {result.unit}'.strip()
        math_steps.append(K.MathStep(step["title"], shown_value, [f.parts(lang) for f in step["formulas"]]))

    # The bill of materials on the cover: one line per thread item, by weight and by length per garment.
    bom = K.Table(x["bom_table"], [x["item"], x["color"], x["size"], f'{x["per_garment"]} ({wu})',
                                   f'{x["per_garment"]} ({lu})'],
                  [[line["name"], line.get("color") or "", _g(line.get("tex", x["not_recorded"])),
                    item_weight(w, e), _n(g, 4)]
                   for line, w, e, g in zip(items, weights, exact_weights, per_garment)],
                  [52, 26, 26, 34, 34], {2, 3, 4})

    at = local_time(saved["created_at"], tz)
    meta = x["meta"].format(result=order["name"], by=saved["created_by"], at=at, version=saved["settings_version"],
                            units=x["units_metric"] if units == "metric" else x["units_us"])
    if not order["name"]:
        meta = meta.removeprefix(" · ")  # a blank order name leaves no stray separator
    kit_words = K.Words(
        report=x["report"], answers=x["answers"], section_of=x["section_of"], go_to=x["go_to"],
        conditions=x["conditions"], answer=x["answer"], math=x["math"], math_lead=x["math_lead"],
        appendix=x["appendix"], appendix_lead=x["appendix_lead"], defaults=x["defaults"],
        defaults_lead=x["defaults_lead"], no_defaults=x["no_defaults"], standalone=x["standalone"], footer=x["footer"],
    )
    # The full tables in the report's order (docs/SETTLED.md, Dec 23): the thread items (the BOM lines, then their
    # order and cones), the rows they come from, the warnings, then what the run changed.
    appendix = [
        K.Table(x["items_table"], [x["item"], x["per_garment"], x["per_order"], x["weight_order"], x["cones_exact"],
                                   x["cones_up"], x["waste"]], item_table(results, units, lang),
                [34, 24, 26, 26, 18, 20, 22], {1, 2, 3, 4, 5, 6}),
        K.Table(x["ops_table"], [x["row"], x["operation"], x["class"], x["path"], x["ratio"], x["net_garment"]],
                operation_table(results, units, lang), [12, 50, 16, 34, 24, 34], {0, 4, 5}),
        K.Table(x["warnings_table"], [x["row"], x["message"]], warning_table(results, lang) or [[x["none"], ""]],
                [40, 130]),
        K.Table(x["settings_table"], [x["setting"], x["default_value"], x["used"]],
                settings_table(saved, results, lang, with_costs) or [[x["none"], "", ""]], [80, 45, 45]),
    ]
    return K.Report(x["app"], order["name"], meta, kit_words, cover, defaults_used(results, lang), sections, appendix,
                    subject=subject_line(order, lang), product=(order.get("product") or "").strip(),
                    cover_table=bom, math=math_steps, math_title=x["math_all"], math_lead=x["math_all_lead"],
                    math_missing="" if mathview.recorded(results) else x["math_missing"])


def to_pdf(saved: dict[str, Any], units: str, lang: str, with_costs: bool, tz: str | None = None) -> bytes:
    """The report: a cover with one line per answer and the bill of materials, a section for each that stands alone,
    the math behind every number, then the full tables."""
    return report_kit.render(pdf_report(saved, lang, units, with_costs, tz))


# ----------------------------------------------------------------------------------------------- the workbook
def _source(q: mathview.Q, lang: str) -> str:
    x = WORDS[lang]
    kind = q.src.split(":", 1)[0]
    return {"input": x["source_input"], "setting": x["source_setting"], "list": x["source_list"],
            "table": x["source_table"]}.get(kind, x["source_other"])


def to_xlsx(saved: dict[str, Any], units: str, lang: str, with_costs: bool, tz: str | None = None) -> bytes:
    """The report as a workbook: a summary with one line per answer, each linking to its sheet, and the bill of
    materials; a sheet per section in the PDF's order (question, conditions, answer, chart, then its own math as live
    formulas on named cells, where the PDF gathers the math after the sections); the inputs those formulas start from;
    then the full tables."""
    from openpyxl.chart import BarChart, Reference
    from openpyxl.chart.series import SeriesLabel
    from openpyxl.styles import Alignment, Border, PatternFill, Side
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.hyperlink import Hyperlink

    K, x = report_kit, WORDS[lang]
    results = _visible(saved, with_costs, lang)
    layout = pdf_report(saved, lang, units, with_costs, tz)
    math = mathview.build(results, lang, units, with_costs)
    lu, _ = _units(units)
    wb = Workbook()
    sans, display, mono = "Source Sans 3", "Archivo", "Consolas"
    band = PatternFill("solid", fgColor=K.BAND)
    answer_fill = PatternFill("solid", fgColor=K.ANSWER)
    warn_fill = PatternFill("solid", fgColor=K.WARN_SOFT)
    line = Side(style="thin", color=K.BORDER)
    boxed = Border(top=line, bottom=line, left=line, right=line)
    head = Font(name=sans, bold=True, color=K.INK, size=11)
    body = Font(name=sans, color=K.INK, size=11)
    strong = Font(name=sans, bold=True, color=K.INK, size=11)
    muted = Font(name=sans, color=K.MUTED, size=10)
    heading = Font(name=display, bold=True, color=K.INK, size=13)
    title_font = Font(name=display, bold=True, color=K.INK, size=18)
    code_font = Font(name=mono, color=K.SUBTLE, size=10)
    wrap = Alignment(wrap_text=True, vertical="top")
    widths = {"A": 6, "B": 44, "C": 22, "D": 16, "E": 14, "F": 66, "G": 58}

    def header_row(ws, row: int, values: list, start: int = 1):
        for k, v in enumerate(values, start=start):
            cell = ws.cell(row, k, v)
            cell.font, cell.fill, cell.border = head, band, boxed

    def typed(ws, row: int, col: int, value: Any):
        """A cell holding text a person typed (an order or item name): stored as text even when it starts with "=",
        so a spreadsheet never runs it as a formula."""
        cell = ws.cell(row, col, value)
        if isinstance(value, str) and value.startswith("="):
            cell.data_type = "s"
        return cell

    names: dict[str, str] = {}

    def define(code: str, ws, row: int):
        if code in wb.defined_names:
            return
        names[code] = code
        wb.defined_names[code] = DefinedName(code, attr_text=f"'{ws.title}'!$D${row}")

    summary = wb.active
    summary.title = x["summary"][:31]
    sheets = {s.key: wb.create_sheet(s.title[:31]) for s in layout.sections}
    inputs = wb.create_sheet(x["inputs_sheet"][:31])

    # Inputs: the named cells every formula starts from.
    inputs.cell(1, 1, x["inputs_sheet"]).font = title_font
    inputs.cell(2, 1, x["inputs_lead"]).font = muted
    header_row(inputs, 4, [x["step"], x["name"], x["code"], x["value"], x["unit"], x["from"]])
    row = 5
    for code, q in math.inputs.items():
        typed(inputs, row, 2, (q.label)).font = body
        inputs.cell(row, 3, code).font = code_font
        cell = inputs.cell(row, 4, q.value)
        cell.font = strong
        if q.decimals is not None:
            cell.number_format = "0" + ("." + "0" * q.decimals if q.decimals else "")
        inputs.cell(row, 6, _source(q, lang)).font = muted
        define(code, inputs, row)
        row += 1
    for col, width in widths.items():
        inputs.column_dimensions[col].width = width

    # Every formula gets a name before any sheet is written, since a section can use a result from another sheet.
    codes = {f.code for step in math.steps for f in step["formulas"]}
    names.update({code: code for code in codes})

    known = set(names)  # the cells a sentence's formula may read

    def sentence(ws, row: int, col: int, words: Any, fallback: str):
        """A sentence as a formula on the named cells when it can be one, else the typed words, kept as text."""
        formula = K.live_formula(words, known)
        return ws.cell(row, col, formula) if formula else typed(ws, row, col, fallback)

    def row_net(op: dict) -> Any:
        """A row's net thread per garment, live from its math (seam or events), in the report's length unit."""
        code = next((c for c in (f'seam_m_r{op["row"]}', f'events_m_r{op["row"]}') if c in codes), None)
        if code is None:
            return round(_length(op["net_m"], units), 6)
        return f"={code}/{sm.METERS_PER_YARD}" if units == "us" else f"={code}"

    def live(code: str, fallback: float) -> Any:
        return f"={code}" if code in codes else fallback

    math_values = {f.code: f.value for step in math.steps for f in step["formulas"]}

    def weight_cell(ws, row: int, col: int, k: int, fallback: float | None):
        """An item's weight per garment as the answer shows it (the math's shown step, live) where the math has one,
        so the items add up to the total as shown; else the item's own weight. An item the answer shows as zero
        holds its own weight, in three significant figures, as in the PDF (never a zero for thread that is used).
        The shown step is ROUND of the live weight, plus or minus the one unit the largest-remainder rule gave it
        when the workbook was written: that unit is fixed, so a changed input can leave the items one unit off
        their total until the result is calculated again."""
        own = f'{"garment_lb" if units == "us" else "garment_g"}_i{k}'
        code, fmt = f"weight_shown_i{k}", number_format("garment", units)
        exact = math_values.get(own, fallback)
        if code in codes and not (math_values.get(code) == 0 and exact):
            value: Any = f"={code}"
        else:
            value = live(own, fallback)
            if _reads_as_zero(exact, WEIGHT_PLACES[units]):
                fmt = "0." + "0" * _three_figures(exact)
        cell = ws.cell(row, col, value)
        cell.font, cell.number_format = strong, fmt
        return cell

    total = len(layout.sections)
    answer_at: dict[str, int] = {}
    for n, section in enumerate(layout.sections, start=1):
        ws = sheets[section.key]
        for col, width in widths.items():
            ws.column_dimensions[col].width = width
        top_line = [x["section_of"].format(n=n, total=total), x["app"], layout.product, layout.title]
        typed(ws, 1, 1, " · ".join(part for part in top_line if part)).font = muted
        ws.cell(2, 1, section.title).font = title_font
        # The cones question names the order's quantity, so it follows the Inputs sheet too.
        asks = None
        if section.key == "cones":
            count = x["piece"] if results["order"]["quantity"] == 1 else x["pieces"]
            asks = K.live(x["q_cones"].replace("{quantity}", count), v=("quantity", 0))
        q = sentence(ws, 3, 1, asks, section.question)
        q.font, q.alignment = Font(name=sans, size=12, color=K.INK), wrap
        ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=6)
        ws.row_dimensions[3].height = 32
        row = 5
        ws.cell(row, 1, x["conditions"]).font = heading
        row += 1
        header_row(ws, row, [x["condition"], x["value"], "", x["marks"]], start=2)
        for cond in section.conditions:
            row += 1
            typed(ws, row, 2, (cond.label)).font = body
            sentence(ws, row, 3, cond.live, cond.value).font = strong
            tag = ws.cell(row, 5, ", ".join(cond.tags))
            tag.font = Font(name=sans, size=10, color=K.WARN if cond.warn else K.MUTED)
            if cond.warn:
                tag.fill = warn_fill
        row += 2
        ws.cell(row, 1, x["answer"]).font = heading
        row += 1
        answer_at[section.key] = row
        a = section.answer
        for cc in range(2, 7):
            for rr in range(row, row + 2 + len(a.lines)):
                ws.cell(rr, cc).fill = answer_fill
        ws.cell(row, 2, a.label).font = Font(name=sans, bold=True, size=11, color=K.MUTED)
        big = ws.cell(row + 1, 2, live(ANSWER_CODE[section.key], _answer_value(a.value)))
        big.font = Font(name=display, bold=True, size=24, color=K.INK)
        big.number_format = number_format(section.key, units)
        big.alignment = Alignment(horizontal="left", vertical="center")
        ws.cell(row + 1, 3, a.unit).font = Font(name=display, bold=True, size=12, color=K.MUTED)
        ws.row_dimensions[row + 1].height = 30
        for k, text in enumerate(a.lines):
            words = a.live_lines[k] if k < len(a.live_lines) else None
            sentence(ws, row + 2 + k, 2, words, text).font = Font(
                name=sans, bold=k == 0, size=10.5, color=K.MUTED)
        row += 3 + len(a.lines)

        # Each thread item's line, live, then the cells the chart is drawn from.
        chart = None
        if section.key == "garment":
            per = "garment_yd" if units == "us" else "garment_m"
            per_w, wu_ = ("garment_lb", "lb") if units == "us" else ("garment_g", "g")
            header_row(ws, row, ["", x["per_garment"], x["unit"], x["per_garment"], x["unit"]], start=2)
            for k, item in enumerate(results["items"], start=1):
                row += 1
                typed(ws, row, 2, (item["name"])).font = body
                weight_cell(ws, row, 3, k, _weight(item.get("per_garment_g"), units))
                ws.cell(row, 4, wu_).font = muted
                length = _length(item.get("per_garment_m"), units)
                c = ws.cell(row, 5, live(f"{per}_i{k}", length))
                c.font, c.number_format = body, _cell_format(length, 4)
                ws.cell(row, 6, lu).font = muted
            row += 2
            header_row(ws, row, [x["row_axis"], "", x["length_axis"].format(u=lu)], start=2)
            first = row + 1
            for op in results["operations"]:
                row += 1
                ws.cell(row, 2, f'{x["row_axis"]} {op["row"]}').font = body
                c = ws.cell(row, 4, row_net(op))
                c.font, c.number_format = body, _cell_format(_length(op.get("net_m"), units), 4)
            chart = BarChart()
            chart.add_data(Reference(ws, min_col=4, min_row=first - 1, max_row=row), titles_from_data=True)
            chart.set_categories(Reference(ws, min_col=2, min_row=first, max_row=row))
            chart.title, chart.x_axis.title, chart.y_axis.title = (x["chart_rows"], x["row_axis"],
                                                                   x["length_axis"].format(u=lu))
            chart.legend = None
        elif section.key == "cones":
            header_row(ws, row, ["", x["cones_up"], "", x["cones_exact"], x["detail"]], start=2)
            first = row + 1
            for k, item in enumerate(results["items"], start=1):
                row += 1
                typed(ws, row, 2, (item["name"])).font = body
                up = ws.cell(row, 3, live(f"cones_up_i{k}", item["cones_to_buy"]))
                up.font, up.number_format = strong, "#,##0"
                ex = ws.cell(row, 5, live(f"cones_exact_i{k}", item["cones_exact"]))
                ex.font, ex.number_format = body, _cell_format(item["cones_exact"], CONES_EXACT_PLACES)
                sentence(ws, row, 6, K.live("{v} " + lu, v=(f'{"order_yd" if units == "us" else "order_m"}_i{k}', 2)),
                         f'{_num(_length(item.get("per_order_m"), units), 2)} {lu}').font = muted
            chart = BarChart()
            chart.add_data(Reference(ws, min_col=5, min_row=first - 1, max_row=row), titles_from_data=True)
            chart.set_categories(Reference(ws, min_col=2, min_row=first, max_row=row))
            chart.title, chart.x_axis.title, chart.y_axis.title = x["chart_cones"], x["item_axis"], x["cones_axis"]
            chart.legend = None
        elif section.key == "cost":
            used = "+".join(code for code in (f"cost_order_i{k}" for k in range(1, len(results["items"]) + 1))
                            if code in codes) or "0"
            parts = [(x["thread_used"], f"={used}"), (x["left_on_cones"], f"=total_cost_cones-({used})")]
            header_row(ws, row, ["", "", x["value"]], start=2)
            first = row + 1
            for label, formula in parts:
                row += 1
                ws.cell(row, 2, label).font = body
                c = ws.cell(row, 4, formula)
                c.font, c.number_format = strong, "#,##0.00"
            chart = BarChart()
            chart.type, chart.grouping, chart.overlap = "bar", "stacked", 100
            for k in range(first, row + 1):
                chart.add_data(Reference(ws, min_col=4, min_row=k, max_row=k), titles_from_data=False)
            for k, s_ in enumerate(chart.series):
                s_.tx = SeriesLabel(v=parts[k][0])
            chart.title = x["chart_cost"]
        if chart is not None:
            colors = [K.CHART_1, K.CHART_2]
            for k, s_ in enumerate(chart.series):
                s_.graphicalProperties.solidFill = colors[k % 2]
                s_.graphicalProperties.line.solidFill = colors[k % 2]
            chart.height, chart.width = 7.5, 16
            ws.add_chart(chart, f"H{answer_at[section.key]}")
            row += 2

        # The math behind it: the same formulas as the PDF, live.
        ws.cell(row, 1, x["math"]).font = heading
        row += 1
        ws.cell(row, 1, x["math_xlsx_lead"]).font = muted
        row += 1
        for i, step in enumerate(math.steps, start=1):
            formulas = _split_step(step).get(section.key) or []
            if not formulas:
                continue
            row += 1
            typed(ws, row, 1, (step["title"])).font = Font(name=display, bold=True, size=11.5, color=K.INK)
            row += 1
            header_row(ws, row, [x["step"], x["name"], x["code"], x["value"], x["unit"], x["formula"], x["numbers"]])
            row += 1
            for f in formulas:
                parts_ = f.parts(lang)
                ws.cell(row, 1, i).font = muted
                typed(ws, row, 2, (f.label)).font = body
                ws.cell(row, 3, f.code).font = code_font
                expr = mathview.excel(f.term, names)
                # Full precision in the cell, decimals only in its format: the chain carries every digit, as the
                # page does, so the workbook lands on the same figures as the tables.
                cell = ws.cell(row, 4, f"={expr}")
                cell.font = strong
                if f.decimals is not None:
                    cell.number_format = "0" + ("." + "0" * f.decimals if f.decimals else "")
                ws.cell(row, 5, f.unit).font = muted
                typed(ws, row, 6, (mathview.as_text(parts_["formula"]))).font = body
                numbers = ws.cell(row, 7, mathview.as_text(parts_["values"]))
                numbers.data_type = "s"  # it starts with "=", and it is text to read, not a formula
                numbers.font = muted
                for col in (6, 7):
                    ws.cell(row, col).alignment = wrap
                define(f.code, ws, row)
                row += 1

    # Summary: one line per answer, each linking to its sheet, then the defaults the run used.
    ws = summary
    ws.cell(1, 1, x["app"]).font = Font(name=display, bold=True, size=20, color=K.INK)
    typed(ws, 2, 1, (layout.title)).font = Font(name=display, bold=True, size=14, color=K.INK)
    typed(ws, 3, 1, (layout.meta)).font = muted
    typed(ws, 4, 1, layout.subject).font = Font(name=sans, bold=True, size=12, color=K.INK)
    ws.cell(5, 1, x["answers"]).font = heading
    header_row(ws, 6, [x["answer"], x["value"], x["unit"], x["detail"], x["go_to_sheet"]])
    keys = [s.key for s in layout.sections]
    row = 6
    for cover in layout.cover:
        row += 1
        for cc in range(1, 6):
            ws.cell(row, cc).fill = answer_fill
        ws.cell(row, 1, cover.label).font = Font(name=sans, bold=True, size=11, color=K.MUTED)
        value = ws.cell(row, 2, live(ANSWER_CODE[cover.section], _answer_value(cover.value)))
        value.font = Font(name=display, bold=True, size=16, color=K.INK)
        value.number_format = number_format(cover.section, units)
        ws.cell(row, 3, cover.unit).font = muted
        sentence(ws, row, 4, cover.live_detail, cover.detail).font = muted
        target = sheets[cover.section]
        link = ws.cell(row, 5, x["section_n"].format(n=keys.index(cover.section) + 1, sheet=target.title))
        link.hyperlink = Hyperlink(ref=link.coordinate, location=f"'{target.title}'!A1")
        link.font = Font(name=sans, bold=True, color=K.PRIMARY, underline="single")
        ws.row_dimensions[row].height = 26
    # The bill of materials, as on the PDF's cover: live on the same named cells as the sections.
    row += 2
    ws.cell(row, 1, x["bom_table"]).font = heading
    row += 1
    wu_s = "lb" if units == "us" else "g"
    header_row(ws, row, [x["item"], x["color"], x["size"], f'{x["per_garment"]} ({wu_s})',
                         f'{x["per_garment"]} ({lu})'])
    for k, item in enumerate(results["items"], start=1):
        row += 1
        typed(ws, row, 1, item["name"]).font = body
        typed(ws, row, 2, item.get("color") or "").font = body
        tex = ws.cell(row, 3, f"=item_tex_i{k}" if f"item_tex_i{k}" in names else item.get("tex"))
        tex.font, tex.number_format = body, "General"
        weight_cell(ws, row, 4, k, _weight(item.get("per_garment_g"), units))
        length = _length(item.get("per_garment_m"), units)
        g = ws.cell(row, 5, live(f'{"garment_yd" if units == "us" else "garment_m"}_i{k}', length))
        g.font, g.number_format = body, _cell_format(length, 4)
    row += 2
    ws.cell(row, 1, x["defaults"]).font = heading
    row += 1
    ws.cell(row, 1, x["defaults_lead"] if layout.defaults else x["no_defaults"]).font = muted
    if layout.defaults:
        row += 1
        header_row(ws, row, [x["name"], x["value"]])
        for label, value in layout.defaults:
            row += 1
            typed(ws, row, 1, (label)).font = body
            cell = typed(ws, row, 2, (value))
            cell.font = strong
            if isinstance(value, str) and _NUMBER_TEXT.match(value):
                # A bare number (a default count or quantity) is stored as a number, like every table in the workbook.
                places = len(value.split(".")[1]) if "." in value else 0
                cell.value = float(value.replace(",", ""))
                cell.number_format = ("#,##0" if "," in value else "0") + ("." + "0" * places if places else "")
    row += 2
    ws.cell(row, 1, x["standalone_xlsx"]).font = muted
    for col, width in zip("ABCDE", (34, 18, 18, 60, 28), strict=True):
        ws.column_dimensions[col].width = width

    # Appendix: the full tables, as the PDF ends. The thread items and rows are live on the named cells and hold
    # numbers, units in their headings; the settings and warnings are what the run recorded.
    wu = "lb" if units == "us" else "g"
    order_l, order_w = ("order_yd", "order_lb") if units == "us" else ("order_m", "order_g")
    garment_l = "garment_yd" if units == "us" else "garment_m"
    for table in layout.appendix:
        sheet = wb.create_sheet(table.title[:31])
        if table.title == x["items_table"]:
            header_row(sheet, 1, [x["item"], f'{x["per_garment"]} ({lu})', f'{x["per_order"]} ({lu})',
                                  f'{x["weight_order"]} ({wu})', x["cones_exact"], x["cones_up"], x["waste"]])
            for k, item in enumerate(results["items"], start=1):
                r_ = k + 1
                typed(sheet, r_, 1, item["name"])
                for col, (code, fallback, fmt) in enumerate((
                        (f"{garment_l}_i{k}", _length(item.get("per_garment_m"), units), None),
                        (f"{order_l}_i{k}", _length(item.get("per_order_m"), units), None),
                        (f"{order_w}_i{k}", _weight(item.get("per_order_g"), units), None),
                        (f"cones_exact_i{k}", item["cones_exact"], None),
                        (f"cones_up_i{k}", item["cones_to_buy"], "#,##0"),
                        (f"waste_i{k}", item["waste_percent"], "0.##")), start=2):
                    fmt = fmt or _cell_format(fallback, {2: 4, 3: 2, 4: 4, 5: CONES_EXACT_PLACES}[col])
                    cell = sheet.cell(r_, col, live(code, fallback) if code in codes else
                                      (f"={code}" if code in names else fallback))
                    cell.number_format = fmt
        elif table.title == x["ops_table"]:
            header_row(sheet, 1, [x["row"], x["operation"], x["class"], x["path"], x["ratio"],
                                  f'{x["net_garment"]} ({lu})'])
            for k, op in enumerate(results["operations"], start=2):
                sheet.cell(k, 1, op["row"])
                typed(sheet, k, 2, op["name"])
                sheet.cell(k, 3, op.get("stitch_class") or "")
                sheet.cell(k, 4, x["path_names"].get(op["path"], op["path"]))
                ratio = sheet.cell(k, 5, live(f'ratio_r{op["row"]}', op["ratio"]) if op.get("ratio") else None)
                ratio.number_format = "0.0000"
                sheet.cell(k, 6, row_net(op)).number_format = _cell_format(_length(op.get("net_m"), units), 4)
        else:
            header_row(sheet, 1, table.columns)
            for values in table.rows:
                _append_numbers(sheet, values)
        for col in sheet.columns:
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 70)
            for c in col[1:]:
                c.font = body
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


_NUMBER_TEXT = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-?\d+(\.\d+)?$")


def _answer_value(text: str) -> Any:
    """An answer the math did not record, as the number the report shows."""
    return float(text.replace(",", "")) if isinstance(text, str) and _NUMBER_TEXT.match(text) else text


def _append_numbers(ws, row: list):
    """Append a table row with its numbers stored as numbers, keeping the decimals and thousands separator the page
    shows as the cell's number format; text stays text, and text a person typed that starts with "=" stays text."""
    ws.append(row)
    for cell in ws[ws.max_row]:
        text = cell.value
        if isinstance(text, str) and _NUMBER_TEXT.match(text):
            places = len(text.split(".")[1]) if "." in text else 0
            grouping = "#,##0" if "," in text else "0"
            cell.value = float(text.replace(",", ""))
            cell.number_format = grouping + ("." + "0" * places if places else "")
        elif isinstance(text, str) and text.startswith("="):
            cell.data_type = "s"


# ----------------------------------------------------------------------------------------------- the hand-off file
def to_handoff(saved: dict[str, Any], purpose: str, units: str) -> dict[str, Any]:
    """The hand-off file. Quantities only: never a rate or a cost, whoever exports it. For purpose bom each material
    line is per piece; for crp it is for the whole order."""
    order = saved["results"]["order"]
    scope = "per_garment" if purpose == "bom" else "per_order"
    lu, _ = _units(units)
    # A figure an older result did not record is null here (the hand-off file is numbers, so no words stand in).
    lines = [{"item": line["name"], "unit": lu, "quantity": _length(line.get(f"{scope}_m"), units),
              "pounds" if units == "us" else "grams": _weight(line.get(f"{scope}_g"), units),
              "waste_percent": line.get("waste_percent"), "source": line.get("source")}
             for line in saved["results"]["items"]]
    created = datetime.fromisoformat(saved["created_at"]).astimezone().isoformat(timespec="seconds")
    return {
        "format_version": FORMAT_VERSION,
        "conventions_version": CONVENTIONS_VERSION,
        "calculator": CALCULATOR,
        "app_version": APP_VERSION,
        "purpose": purpose,
        "created_at": created,
        "settings_version": saved["settings_version"],
        "order": {"name": order["name"], "quantity": order["quantity"], "unit": "pieces"},
        "work_lines": [],
        "material_lines": lines,
        "flags": warnings(saved),
    }
