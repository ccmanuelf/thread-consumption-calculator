"""Exports of a saved result: CSV, XLSX, PDF and the JSON hand-off file (conventions note 1.1, section 3).

An export is a copy of a saved result, never a new calculation. Rates and costs appear only for PowerUser and Admin,
and the hand-off file never carries them, whoever exports it.
"""

import csv
import io
from datetime import datetime
from typing import Any

from fpdf import FPDF
from openpyxl import Workbook

from app import shared_thread_math as sm
from app.consumption import COST_KEYS

CALCULATOR = "thread-consumption-calculator"
APP_VERSION = "0.1.0"
CONVENTIONS_VERSION = "1.1"
PURPOSES = ("bom", "crp")
UNITS = ("us", "metric")
LANGS = ("en", "es")

LABELS = {
    "en": {
        "title": "Thread consumption", "result": "Saved result", "order": "Order", "quantity": "Quantity",
        "settings": "Settings version", "by": "Saved by", "at": "Saved at", "purpose": "Purpose",
        "bom": "BOM usage, per garment", "crp": "Capacity planning, per order",
        "item": "Thread item", "length": "Length", "weight": "Weight", "waste": "Waste %", "cones": "Cones (exact)",
        "cones_buy": "Cones to buy", "source": "Source", "cost": "Cost", "operations": "Operations", "row": "Row",
        "operation": "Operation", "class": "Stitch class", "path": "Ratio path", "ratio": "Ratio",
        "net": "Net thread", "warnings": "Warnings", "changes": "One-run changes", "none": "None",
        "differences": "Settings that differ from the defaults",
        "pieces": "garments",
    },
    "es": {
        "title": "Consumo de hilo", "result": "Resultado guardado", "order": "Orden", "quantity": "Cantidad",
        "settings": "Versión de ajustes", "by": "Guardado por", "at": "Guardado el", "purpose": "Propósito",
        "bom": "Uso en BOM, por prenda", "crp": "Planeación de capacidad, por orden",
        "item": "Hilo", "length": "Largo", "weight": "Peso", "waste": "Desperdicio %", "cones": "Conos (exacto)",
        "cones_buy": "Conos a comprar", "source": "Fuente", "cost": "Costo", "operations": "Operaciones",
        "row": "Fila", "operation": "Operación", "class": "Clase de puntada", "path": "Método de razón",
        "ratio": "Razón", "net": "Hilo neto", "warnings": "Advertencias", "changes": "Cambios de una corrida",
        "differences": "Ajustes distintos de los valores por defecto",
        "none": "Ninguno", "pieces": "prendas",
    },
}


# A text cell that starts with one of these is read as a formula by spreadsheet programs. Names come from users, so
# CSV text cells get a leading apostrophe (the OWASP advice for CSV) and XLSX text cells are stored as text.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(FORMULA_STARTS):
        return "'" + value
    return value


def _append_as_text(sheet: Any, values: list[Any]) -> None:
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str) and cell.value.startswith("="):
            cell.data_type = "s"


def _length(meters: float, units: str) -> tuple[float, str]:
    return (sm.meters_to_yards(meters), "yd") if units == "us" else (meters, "m")


def _weight(grams: float, units: str) -> tuple[float, str]:
    return (sm.pounds_from_grams(grams), "lb") if units == "us" else (grams, "g")


def item_rows(saved: dict[str, Any], purpose: str, units: str, with_costs: bool) -> list[dict[str, Any]]:
    rows = []
    scope = "per_garment" if purpose == "bom" else "per_order"
    for line in saved["results"]["items"]:
        length, length_unit = _length(line[f"{scope}_m"], units)
        weight, weight_unit = _weight(line[f"{scope}_g"], units)
        row: dict[str, Any] = {"item": line["name"], "length": length, "length_unit": length_unit,
                               "weight": weight, "weight_unit": weight_unit, "waste_percent": line["waste_percent"],
                               "source": line["source"]}
        if purpose == "crp":
            row["cones_exact"] = line["cones_exact"]
            row["cones_to_buy"] = line["cones_to_buy"]
        if with_costs and "cost" in line:
            row["cost"] = line["cost"]["per_garment" if purpose == "bom" else "per_order"]
        rows.append(row)
    return rows


def warnings(saved: dict[str, Any]) -> list[str]:
    return [f"Row {w['row']} ({w['name']}): {w['flag']}" for w in saved["results"]["warnings"]]


def _shown(path: str, with_costs: bool) -> bool:
    return with_costs or not any(key in path for key in COST_KEYS)


def header(saved: dict[str, Any], purpose: str, lang: str, with_costs: bool) -> list[tuple[str, str]]:
    """The lines above the table. A changed cost setting is listed only for PowerUser and Admin."""
    t = LABELS[lang]
    order = saved["results"]["order"]
    changes = "; ".join(f"{c['path']} = {c['value']}" for c in saved["one_run_changes"]
                        if _shown(str(c.get("path", "")), with_costs)) or t["none"]
    differ = "; ".join(f"{d['path']}: {d['default']} -> {d['used']}"
                       for d in saved["results"].get("settings_differences", [])
                       if _shown(d["path"], with_costs)) or t["none"]
    return [(t["result"], str(saved["id"])), (t["order"], order["name"]),
            (t["quantity"], f"{order['quantity']:g} {t['pieces']}"), (t["purpose"], t[purpose]),
            (t["settings"], str(saved["settings_version"])), (t["changes"], changes), (t["differences"], differ),
            (t["by"], saved["created_by"]), (t["at"], saved["created_at"])]


def columns(rows: list[dict[str, Any]], purpose: str, lang: str, with_costs: bool) -> list[str]:
    t = LABELS[lang]
    names = [t["item"], t["length"], t["weight"], t["waste"]]
    if purpose == "crp":
        names += [t["cones"], t["cones_buy"]]
    if with_costs and any("cost" in r for r in rows):
        names.append(t["cost"])
    return names + [t["source"]]


def cells(row: dict[str, Any], purpose: str, with_costs: bool, has_cost: bool) -> list[Any]:
    out: list[Any] = [row["item"], f"{row['length']:.4f} {row['length_unit']}",
                      f"{row['weight']:.6f} {row['weight_unit']}", f"{row['waste_percent']:g} %"]
    if purpose == "crp":
        out += [f"{row['cones_exact']:.2f}", row["cones_to_buy"]]
    if with_costs and has_cost:
        out.append("" if "cost" not in row else f"{row['cost']:.4f}")
    return out + [row["source"]]


def to_csv(saved: dict[str, Any], purpose: str, units: str, lang: str, with_costs: bool) -> bytes:
    rows = item_rows(saved, purpose, units, with_costs)
    has_cost = any("cost" in r for r in rows)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    def write(values: list[Any]) -> None:
        writer.writerow([_csv_safe(v) for v in values])

    for label, value in header(saved, purpose, lang, with_costs):
        write([label, value])
    write([])
    write(columns(rows, purpose, lang, with_costs))
    for row in rows:
        write(cells(row, purpose, with_costs, has_cost))
    write([])
    write([LABELS[lang]["warnings"]])
    for w in warnings(saved) or [LABELS[lang]["none"]]:
        write([w])
    return buffer.getvalue().encode("utf-8-sig")


def to_xlsx(saved: dict[str, Any], purpose: str, units: str, lang: str, with_costs: bool) -> bytes:
    rows = item_rows(saved, purpose, units, with_costs)
    has_cost = any("cost" in r for r in rows)
    t = LABELS[lang]
    book = Workbook()
    sheet = book.active
    sheet.title = t["title"][:31]
    for label, value in header(saved, purpose, lang, with_costs):
        _append_as_text(sheet, [label, value])
    sheet.append([])
    names = columns(rows, purpose, lang, with_costs)
    # Numbers stay numbers in the workbook, with the unit in the column name.
    first = rows[0] if rows else {"length_unit": "", "weight_unit": ""}
    names[1] = f"{names[1]} ({first['length_unit']})"
    names[2] = f"{names[2]} ({first['weight_unit']})"
    sheet.append(names)
    for row in rows:
        values: list[Any] = [row["item"], row["length"], row["weight"], row["waste_percent"]]
        if purpose == "crp":
            values += [row["cones_exact"], row["cones_to_buy"]]
        if with_costs and has_cost:
            values.append(row.get("cost"))
        _append_as_text(sheet, values + [row["source"]])
    sheet.append([])
    sheet.append([t["warnings"]])
    for w in warnings(saved) or [t["none"]]:
        _append_as_text(sheet, [w])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


_PDF_REPLACE = {"–": "-", "—": "-", "≈": "~", "’": "'", "“": '"', "”": '"', "…": "..."}


def _latin(text: str) -> str:
    for a, b in _PDF_REPLACE.items():
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def to_pdf(saved: dict[str, Any], purpose: str, units: str, lang: str, with_costs: bool) -> bytes:
    rows = item_rows(saved, purpose, units, with_costs)
    has_cost = any("cost" in r for r in rows)
    t = LABELS[lang]
    pdf = FPDF(orientation="landscape", format="Letter")
    pdf.set_auto_page_break(True, margin=12)
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, _latin(t["title"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 9)
    for label, value in header(saved, purpose, lang, with_costs):
        pdf.cell(0, 5, _latin(f"{label}: {value}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    with pdf.table(text_align="LEFT") as table:
        table.row([_latin(c) for c in columns(rows, purpose, lang, with_costs)])
        for row in rows:
            table.row([_latin(str(c)) for c in cells(row, purpose, with_costs, has_cost)])
    pdf.ln(3)
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(0, 6, _latin(t["warnings"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 9)
    for w in warnings(saved) or [t["none"]]:
        pdf.multi_cell(0, 5, _latin(w), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def to_handoff(saved: dict[str, Any], purpose: str, units: str) -> dict[str, Any]:
    """The hand-off file. Quantities only: never a rate or a cost, whoever exports it. For purpose bom each
    material line is per piece; for crp it is for the whole order."""
    order = saved["results"]["order"]
    lines = []
    for row in item_rows(saved, purpose, units, with_costs=False):
        lines.append({"item": row["item"], "unit": row["length_unit"], "quantity": row["length"],
                      "pounds" if units == "us" else "grams": row["weight"],
                      "waste_percent": row["waste_percent"], "source": row["source"]})
    created = datetime.fromisoformat(saved["created_at"]).astimezone().isoformat(timespec="seconds")
    return {
        "format_version": 1,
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
