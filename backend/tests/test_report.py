"""The PDF and XLSX reports: a cover with one line per answer, sections that each stand alone with their own math,
then the full tables; the XLSX math is live and lands on the same numbers as the page."""
import io
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from pdftext import pdf_text
from test_api import Client


def guide_run() -> dict[str, Any]:
    """The User Guide's first worked example (known answer 1): four seams, 1,200 garments."""
    def seam(cls: str, cm: float, count: int) -> dict[str, Any]:
        return {"kind": "seam", "name": f"Seam {cls}", "stitch_class": cls, "length": {"value": cm, "unit": "cm"},
                "count": count, "density": {"value": 12, "unit": "SPI"}, "thickness": {"value": 1, "unit": "mm"},
                "needle_item": "needle-example", "looper_item": "looper-example"}
    return {"inputs": {"order": {"name": "Example order 1", "quantity": 1200},
                       "operations": [seam("514", 12, 2), seam("514", 50, 2), seam("602", 100, 1), seam("301", 8, 1)]}}


@pytest.fixture
def saved(server: tuple[str, int]) -> tuple[Client, dict[str, Any]]:
    client = Client(server)
    status, result = client.json("POST", "/api/runs", guide_run())
    assert status == 200
    return client, result


def export(client: Client, result_id: int, fmt: str, lang: str = "en", units: str = "metric") -> bytes:
    status, _, raw = client.call("GET", f"/api/runs/{result_id}/export?format={fmt}&lang={lang}&units={units}")
    assert status == 200
    return raw


def test_the_pdf_opens_on_a_cover_of_one_line_per_answer_each_linking_to_its_section(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    cover = lines[:lines.index("Filled with defaults")]
    # Seed catalog: placeholder price 10 per cone; 3 + 10 cones to buy.
    for label, value, n in (("Thread per garment", "50.80", 1), ("Cones to buy", "13", 2), ("Thread cost", "130.00", 3)):
        assert cover[cover.index(label) + 1] == value, label
        assert any(line.startswith(f"Section {n}, page ") for line in cover)
    assert any("Example needle thread: 3 (exact 2.21)" in line for line in cover)


def test_every_section_stands_alone_with_its_question_conditions_answer_chart_and_math(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    for question in ("How much sewing thread does one garment use, counting every seam and event and each thread "
                     "item's waste?", "How many cones of each thread item does the order of 1,200 garments need?",
                     "What does the thread cost, for one garment and for the cones the order buys?"):
        assert any(question.startswith(line) or line.startswith(question[:40]) for line in lines), question
    assert lines.count("Conditions") >= 3 and lines.count("The math behind it") >= 3
    assert "Net thread per garment, by row" in lines and "Cones per thread item" in lines
    assert lines.index("Appendix: full tables") > lines.index("Cones per thread item")
    assert "Row 1: Seam 514" in lines


def test_an_everyday_user_gets_no_cost_section(team_server: tuple[str, int]) -> None:
    from test_api import signed_in
    creator = signed_in(team_server, "creator")
    _, result = creator.json("POST", "/api/runs", guide_run())
    text = pdf_text(export(creator, result["id"], "pdf"))
    assert "Thread cost" not in text and "cost" not in text.lower()
    book = load_workbook(io.BytesIO(export(creator, result["id"], "xlsx")))
    assert book.sheetnames[:4] == ["Summary", "Thread per garment", "Cones to buy", "Inputs"]


def test_the_pdf_speaks_spanish(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf", lang="es")).splitlines()
    assert "Hilo por prenda" in lines and "Conos a comprar" in lines and "El cálculo detrás" in lines


def test_the_xlsx_has_a_sheet_per_section_with_live_formulas_on_named_cells(saved) -> None:
    client, result = saved
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    assert book.sheetnames[:5] == ["Summary", "Thread per garment", "Cones to buy", "Thread cost", "Inputs"]
    summary = book["Summary"]
    assert [summary.cell(r, 2).value for r in range(7, 10)] == ["=total_garment", "=total_cones", "=total_cost_cones"]
    assert summary.cell(7, 5).hyperlink.location == "'Thread per garment'!A1"
    for code in ("quantity", "s_mm_r1", "garment_m_i1", "total_garment", "cones_up_i2", "total_cost_cones"):
        assert code in book.defined_names, code
    formulas = {}
    for ws in book.worksheets:
        for row in ws.iter_rows(min_row=1):
            if len(row) > 5 and isinstance(row[2].value, str) and row[1].value and isinstance(row[3].value, str):
                formulas[row[2].value] = row[3].value
    assert formulas["cones_up_i1"] == "=ROUND(ROUNDUP(ROUND((cones_exact_i1),9),0),0)"
    assert formulas["order_m_i1"] == "=ROUND(((garment_m_i1)*(quantity)),4)"
    assert book["Thread per garment"]._charts and book["Cones to buy"]._charts and book["Thread cost"]._charts


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed here")
@pytest.mark.parametrize("units", ["metric", "us"])
def test_a_spreadsheet_program_lands_on_the_same_numbers_as_the_page(saved, tmp_path: Path, units: str) -> None:
    client, result = saved
    source = tmp_path / "result.xlsx"
    source.write_bytes(export(client, result["id"], "xlsx", units=units))
    out = tmp_path / "out"
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(out), str(source)],
                   check=True, capture_output=True, timeout=180)
    book = load_workbook(out / "result.xlsx", data_only=True)
    checked = 0
    for ws in book.worksheets:
        for row in ws.iter_rows(min_row=1, values_only=True):
            if len(row) > 6 and row[2] and isinstance(row[6], str) and row[6].startswith("= "):
                shown = float(row[6].rsplit("= ", 1)[-1].split()[0].replace(",", ""))
                assert row[3] == pytest.approx(shown, abs=1e-9), (ws.title, row[1])
                checked += 1
    assert checked > 40

    # The sentences are formulas too, and recalculated they read word for word as the typed version.
    from app import exports
    _, view = client.json("GET", f"/api/runs/{result['id']}")
    layout = exports.pdf_report(view, "en", units, True)
    typed = {c.value for s in layout.sections for c in s.conditions}
    typed |= {line for s in layout.sections for line in s.answer.lines} | {c.detail for c in layout.cover}
    original = load_workbook(source)
    sentences = 0
    for ws in original.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("=") and ('"' in cell.value or "FIXED(" in cell.value):
                    assert book[ws.title][cell.coordinate].value in typed, (ws.title, cell.coordinate)
                    sentences += 1
    assert sentences > 20
    total = sum(item["per_garment_m"] for item in result["results"]["items"])
    expected = total if units == "metric" else total / 0.9144
    assert book["Summary"]["B7"].value == pytest.approx(expected, abs=0.006)
    assert book["Summary"]["B8"].value == 13
