"""The PDF and XLSX reports: a cover with one line per answer and the bill of materials, sections that each stand
alone, the math behind every number, then the full tables; the XLSX math is live and lands on the same numbers as the
page."""
import io
import re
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
    # The BOM figure leads: 9.2210 m × 27 tex + 41.5795 m × 18 tex, ÷ 1000 = 0.997 g. Seed catalog: placeholder price
    # 10 per cone; 3 + 10 cones to buy.
    for label, value, n in (("Thread per garment (BOM)", "0.997", 1), ("Cones to buy", "13", 2),
                            ("Thread cost", "130.00", 3)):
        assert cover[cover.index(label) + 1] == value, label
        assert any(line.startswith(f"Section {n}, page ") for line in cover)
    assert cover.index("Thread per garment (BOM)") < cover.index("Cones to buy") < cover.index("Thread cost")
    assert "Example needle thread: 0.249 g; Example looper thread: 0.748 g" in cover
    assert any("Example needle thread: 3 (exact 2.213)" in line for line in cover)
    # A default ratio path reads in words, as on the page
    defaults = lines[lines.index("Filled with defaults"):lines.index("Filled with defaults") + 12]
    assert "calculated from the stitch" in defaults and "parametric" not in defaults
    # Page 1 carries the bill of materials: each item's color, size, and thread per garment by weight and by length.
    bom = cover[cover.index("Bill of materials: thread per garment"):]
    assert bom[bom.index("Example needle thread"):][:5] == ["Example needle thread", "White", "27", "0.249", "9.2210"]
    assert bom[bom.index("Example looper thread"):][:5] == ["Example looper thread", "White", "18", "0.748", "41.5795"]


def test_every_section_stands_alone_then_the_math_comes_before_the_full_tables(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    for question in ("How much sewing thread, by weight, does one garment use, counting every seam and event and "
                     "each thread item's waste?", "How many cones of each thread item does the order of 1,200 garments need?",
                     "What does the thread cost, for one garment and for the cones the order buys?"):
        assert any(question.startswith(line) or line.startswith(question[:40]) for line in lines), question
    assert lines.count("Conditions") >= 3
    assert "Net thread per garment, by row" in lines and "Cones per thread item" in lines
    # The math comes once, after the sections and before the full tables, every step in order.
    assert "The math behind it" not in lines
    math_at = lines.index("The math behind every number")
    assert lines.index("Cones per thread item") < math_at < lines.index("Appendix: full tables")
    assert "Thread per garment by weight, all items (g)" in lines[math_at:]
    assert "Row 1: Seam 514" in lines
    rows_table = lines[lines.index("Appendix: full tables"):]
    assert "calculated from the stitch" in rows_table and "parametric" not in rows_table


def test_an_everyday_user_gets_no_cost_section(team_server: tuple[str, int]) -> None:
    from test_api import signed_in
    creator = signed_in(team_server, "creator")
    _, result = creator.json("POST", "/api/runs", guide_run())
    text = pdf_text(export(creator, result["id"], "pdf"))
    assert "Thread cost" not in text and "cost" not in text.lower()
    book = load_workbook(io.BytesIO(export(creator, result["id"], "xlsx")))
    assert book.sheetnames[:4] == ["Summary", "Thread per garment (BOM)", "Cones to buy", "Inputs"]


def test_the_pdf_speaks_spanish(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf", lang="es")).splitlines()
    assert "Hilo por prenda (BOM)" in lines and "Conos a comprar" in lines
    assert "El cálculo detrás de cada número" in lines and "Lista de materiales: hilo por prenda" in lines


def test_the_xlsx_has_a_sheet_per_section_with_live_formulas_on_named_cells(saved) -> None:
    client, result = saved
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    assert book.sheetnames[:5] == ["Summary", "Thread per garment (BOM)", "Cones to buy", "Thread cost", "Inputs"]
    summary = book["Summary"]
    assert [summary.cell(r, 2).value for r in range(7, 10)] == ["=total_garment_weight", "=total_cones",
                                                               "=total_cost_cones"]
    assert summary.cell(7, 5).hyperlink.location == "'Thread per garment (BOM)'!A1"
    # The bill of materials under the answers, live on the same named cells as the sections
    bom = [row for row in summary.iter_rows(values_only=True) if row[0] in ("Example needle thread",
                                                                            "Example looper thread")]
    # Each item's weight is the answer's own (the math's shown step), so the lines add up to the total as shown.
    assert [row[2:5] for row in bom] == [("=item_tex_i1", "=weight_shown_i1", "=garment_m_i1"),
                                         ("=item_tex_i2", "=weight_shown_i2", "=garment_m_i2")]
    for code in ("quantity", "s_mm_r1", "garment_m_i1", "garment_g_i1", "total_garment_weight", "total_garment",
                 "cones_up_i2", "total_cost_cones"):
        assert code in book.defined_names, code
    formulas = {}
    for ws in book.worksheets:
        for row in ws.iter_rows(min_row=1):
            if len(row) > 5 and isinstance(row[2].value, str) and row[1].value and isinstance(row[3].value, str):
                formulas[row[2].value] = row[3].value
    assert formulas["cones_up_i1"] == "=ROUNDUP(ROUND((cones_exact_i1),9),0)"
    assert formulas["order_m_i1"] == "=((garment_m_i1)*(quantity))"
    assert book["Thread per garment (BOM)"]._charts and book["Cones to buy"]._charts and book["Thread cost"]._charts
    # The full tables and the chart data are live too, and numbers are numbers.
    items = book["Thread per item"]
    assert [items.cell(2, c).value for c in range(2, 8)] == ["=garment_m_i1", "=order_m_i1", "=order_g_i1",
                                                              "=cones_exact_i1", "=cones_up_i1", "=waste_i1"]
    assert book["Operations"].cell(2, 6).value == "=seam_m_r1" and book["Operations"].cell(2, 5).value == "=ratio_r1"
    assert book["Operations"].cell(2, 4).value == "calculated from the stitch"
    garment = book["Thread per garment (BOM)"]
    assert any(c.value == "=seam_m_r4" for row in garment.iter_rows() for c in row)
    cones = book["Cones to buy"]
    assert cones["A3"].value.startswith('="How many cones') and "FIXED(quantity,0)" in cones["A3"].value
    assert not any(isinstance(c.value, str) and c.value[:1].isdigit() and " m" in c.value
                   for ws in (items, book["Operations"]) for row in ws.iter_rows(min_row=2) for c in row)


def test_no_number_in_the_workbook_is_stored_as_text(saved) -> None:
    """A blank quantity and blank counts fill the defaults table with bare numbers; they land as numbers, like every
    other figure. Stitch classes (503, 514 ...) are codes and stay text."""
    client, _ = saved
    run = guide_run()
    run["inputs"]["order"]["quantity"] = None
    for op in run["inputs"]["operations"]:
        op.pop("count")
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    as_text = [(ws.title, c.coordinate) for ws in book.worksheets for row in ws.iter_rows() for c in row
               if isinstance(c.value, str) and re.fullmatch(r"-?[\d,]+(\.\d+)?", c.value)
               and not (ws.title == "Operations" and c.column == 3)]
    assert as_text == []
    summary = book["Summary"]
    assert any(isinstance(row[1], (int, float)) for row in summary.iter_rows(values_only=True) if row[0] == "Order quantity")


def test_the_reports_print_the_saved_time_on_the_readers_clock(saved) -> None:
    client, result = saved
    status, _, raw = client.call("GET", f"/api/runs/{result['id']}/export?format=pdf&lang=en&units=us"
                                        "&tz=America/Matamoros")
    assert status == 200
    meta = next(line for line in pdf_text(raw).splitlines() if "Saved by" in line)
    assert meta.rstrip().endswith("Yards and pounds") and (" CST " in meta or " CDT " in meta)
    status, _, raw = client.call("GET", f"/api/runs/{result['id']}/export?format=pdf&tz=../../etc/passwd")
    assert status == 200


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
                text = row[6].rsplit("= ", 1)[-1].split()[0].replace(",", "")
                places = len(text.split(".")[1]) if "." in text else 0
                # The cell carries full precision; shown at the math view's decimals, it reads the same.
                assert round(row[3], places) == pytest.approx(float(text), abs=1e-9), (ws.title, row[1])
                checked += 1
    assert checked > 40

    # The sentences are formulas too, and recalculated they read word for word as the typed version.
    from app import exports
    _, view = client.json("GET", f"/api/runs/{result['id']}")
    layout = exports.pdf_report(view, "en", units, True)
    typed = {c.value for s in layout.sections for c in s.conditions}
    typed |= {line for s in layout.sections for line in s.answer.lines} | {c.detail for c in layout.cover}
    typed |= {s.question for s in layout.sections}
    lu = "m" if units == "metric" else "yd"
    typed |= {f'{(i["per_order_m"] if units == "metric" else i["per_order_m"] / 0.9144):,.2f} {lu}'
              for i in view["results"]["items"]}
    original = load_workbook(source)
    sentences = 0
    for ws in original.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("=") and ('"' in cell.value or "FIXED(" in cell.value):
                    assert book[ws.title][cell.coordinate].value in typed, (ws.title, cell.coordinate)
                    sentences += 1
    assert sentences > 20
    # The BOM figure: grams per garment, or pounds under the US switch, at the page's three or five decimals.
    weight = sum(item["per_garment_g" if units == "metric" else "per_garment_lb"] for item in result["results"]["items"])
    assert book["Summary"]["B7"].value == pytest.approx(weight, abs=0.0005 if units == "metric" else 0.000005)
    assert book["Summary"]["B8"].value == 13
    items = book["Thread per item"]
    for k, item in enumerate(result["results"]["items"], start=2):
        meters = item["per_order_m"] if units == "metric" else item["per_order_m"] / 0.9144
        assert items.cell(k, 3).value == pytest.approx(meters, rel=1e-9)
        assert items.cell(k, 6).value == item["cones_to_buy"]


def named_run() -> dict[str, Any]:
    run = guide_run()
    run["inputs"]["order"].update({"product": "Example jeans, style 1001", "description": "Example fabric, sizes 28 to 40"})
    return run


def test_page_one_and_every_export_name_the_product_the_numbers_are_for(server: tuple[str, int]) -> None:
    client = Client(server)
    status, result = client.json("POST", "/api/runs", named_run())
    assert status == 200
    assert result["results"]["order"]["product"] == "Example jeans, style 1001"
    subject = "Product: Example jeans, style 1001 · Example fabric, sizes 28 to 40"
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    # The product line sits under the order's title, ahead of the first answer
    assert subject in lines
    assert lines.index(subject) < lines.index("Thread per garment (BOM)")
    # Each section's running footer names the product too, before the order's name, so a loose page still says what
    # it is about
    assert any("Example jeans, style 1001 · Example order 1" in line for line in lines[lines.index(subject) + 1:])
    spanish = pdf_text(export(client, result["id"], "pdf", lang="es")).splitlines()
    assert "Producto: Example jeans, style 1001 · Example fabric, sizes 28 to 40" in spanish
    csv = export(client, result["id"], "csv").decode("utf-8-sig")
    assert "Product,\"Example jeans, style 1001\"" in csv and "Description,\"Example fabric, sizes 28 to 40\"" in csv
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    summary = book.worksheets[0]
    assert summary.cell(4, 1).value == subject
    section_heads = [ws.cell(1, 1).value for ws in book.worksheets if str(ws.cell(1, 1).value).startswith("Section ")]
    assert section_heads and all(head.endswith("Example jeans, style 1001 · Example order 1") for head in section_heads)


def test_the_pdf_running_footer_says_who_made_it_in_both_languages(saved) -> None:
    # The owner's footer (Dec 23): who made it and for whom, then the page, as in the other three calculators
    client, result = saved
    english = pdf_text(export(client, result["id"], "pdf")).splitlines()
    assert "Made by Manuel Campos for the manufacturing industry · Page 1" in english
    spanish = pdf_text(export(client, result["id"], "pdf", lang="es")).splitlines()
    assert "Hecho por Manuel Campos para la industria manufacturera · Página 1" in spanish


def test_an_order_that_names_no_product_says_so_on_page_one(saved) -> None:
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    assert "Product: not named in the order" in lines
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    assert book.worksheets[0].cell(4, 1).value == "Product: not named in the order"
    assert "Product,not named in the order" in export(client, result["id"], "csv").decode("utf-8-sig")
    # The section sheets name only a product that was given
    heads = [ws.cell(1, 1).value for ws in book.worksheets if str(ws.cell(1, 1).value).startswith("Section ")]
    assert heads and all(head.endswith("Example order 1") for head in heads)


def test_a_long_section_label_is_cut_to_its_half_of_the_footer() -> None:
    from app.report_kit import _Pdf
    pdf = _Pdf("Thread consumption calculator · Page {n}")
    pdf.set_font("Sans", "", 8)
    width = pdf.epw / 2 - 2
    label = "Sección 1 de 3 · Hilo por prenda (BOM) · Costuras de prueba en mezclilla · " + "x" * 120
    cut = pdf.fit(label, width)
    assert cut.endswith("…") and pdf.get_string_width(cut) <= width
    assert pdf.fit("Section 1 of 3", width) == "Section 1 of 3"


def test_spaces_around_the_product_are_trimmed_before_its_limit(server: tuple[str, int]) -> None:
    run = named_run()
    run["inputs"]["order"]["product"] = "  " + "x" * 120 + "  "
    status, result = Client(server).json("POST", "/api/runs", run)
    assert status == 200
    assert result["results"]["order"]["product"] == "x" * 120


def test_a_product_name_past_its_limit_stops_the_run_and_names_it(server: tuple[str, int]) -> None:
    run = named_run()
    run["inputs"]["order"]["product"] = "x" * 121
    status, body = Client(server).json("POST", "/api/runs", run)
    assert status == 422
    assert any("Product or style" in problem for problem in body["detail"])


def test_a_tiny_bar_draws_square_and_never_as_spikes() -> None:
    from app.report_kit import bar_shape
    # 0.24 yd beside 23.51 on a 27 mm chart is about 0.2 mm tall: square, raised to a visible hairline
    assert bar_shape(0.2, 20) == (0.4, 0.0)
    height, radius = bar_shape(3, 20)
    assert height == 3 and radius <= height / 2
    assert bar_shape(1.2, 20) == (1.2, 0.6)
    assert bar_shape(0, 20) == (0.0, 0.0)


def test_a_blank_order_name_leaves_no_stray_separator(server: tuple[str, int]) -> None:
    client = Client(server)
    run = named_run()
    run["inputs"]["order"]["name"] = ""
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    assert any(line.startswith("Saved by ") for line in lines)
    assert not any(line.startswith("·") or "· ·" in line for line in lines)
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx")))
    assert not book.worksheets[0].cell(3, 1).value.startswith("·")
    heads = [ws.cell(1, 1).value for ws in book.worksheets if str(ws.cell(1, 1).value).startswith("Section ")]
    assert heads and all("· ·" not in head and head.endswith("Example jeans, style 1001") for head in heads)


def test_a_long_order_name_never_pushes_the_product_out_of_the_footer(server: tuple[str, int]) -> None:
    client = Client(server)
    run = named_run()
    run["inputs"]["order"]["name"] = "Example order with a very long name " * 3
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    footers = [line for line in lines if line.startswith("Section 1 of 3 · ")]
    assert footers and all("Example jeans, style 1001" in line and line.endswith("…") for line in footers)


def test_the_default_tag_names_only_what_took_a_default(saved, server: tuple[str, int]) -> None:
    client, result = saved
    # The guide's seams type their density and thickness; only the ratio path is left to its default
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    assert "default: ratio from" in lines and "default" not in lines
    run = guide_run()
    del run["inputs"]["operations"][3]["density"]
    status, blank = client.json("POST", "/api/runs", run)
    assert status == 200
    lines = pdf_text(export(client, blank["id"], "pdf", lang="es")).splitlines()
    assert "por defecto: densidad de puntada, razón desde" in lines


@pytest.mark.parametrize("lang", ["en", "es"])
def test_a_length_only_seam_exports_with_its_default_tag_cut_to_fit(server: tuple[str, int], lang: str) -> None:
    # A seam typed with only its name, length and threads: every other value takes its default, so the tag names
    # several of them.
    client = Client(server)
    run = {"inputs": {"order": {"name": "Example order 1", "quantity": 10},
                      "operations": [{"kind": "seam", "name": "Side seam", "length": {"value": 30, "unit": "cm"},
                                      "needle_item": "needle-example", "looper_item": "looper-example"}]}}
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    lines = pdf_text(export(client, result["id"], "pdf", lang=lang)).splitlines()
    tag = "default: " if lang == "en" else "por defecto: "
    assert any(line.startswith(tag) for line in lines)
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx", lang=lang)))
    assert book.worksheets


def test_text_that_cannot_fit_at_all_comes_back_as_an_ellipsis() -> None:
    from app.report_kit import _Pdf
    pdf = _Pdf("Page {n}")
    pdf.set_font("Sans", "B", 7)
    assert pdf.fit("default: stitch class, ratio path", 0) == "…"
    assert pdf.fit("default: stitch class, ratio path", -5) == "…"


@pytest.mark.parametrize("lang, label", [("en", "Spun polyester thread, 63.5 tex: waste %"),
                                         ("es", "Hilo de poliéster hilado, 63.5 tex: % de desperdicio")])
def test_a_changed_setting_reads_by_name_even_for_a_thread_the_run_did_not_use(server: tuple[str, int], lang: str,
                                                                               label: str) -> None:
    client = Client(server)
    run = guide_run()
    run["one_run_changes"] = [{"path": "catalog.spun-polyester-63.waste_percent", "value": 7}]
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    assert result["results"]["setting_names"] == {"spun-polyester-63": "Spun polyester thread, 63.5 tex"}
    text = pdf_text(export(client, result["id"], "pdf", lang=lang))
    assert label in text and "catalog." not in text
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx", lang=lang)))
    cells = [str(c.value) for ws in book.worksheets for r in ws.iter_rows() for c in r if c.value is not None]
    assert any(label in cell for cell in cells) and not any("catalog.spun" in cell for cell in cells)
    csv = export(client, result["id"], "csv", lang=lang).decode("utf-8-sig")
    assert label in csv and "catalog.spun" not in csv


def test_a_one_run_stitch_class_is_taken_as_text(server: tuple[str, int]) -> None:
    run = guide_run()
    run["inputs"]["operations"][3].pop("stitch_class")
    run["one_run_changes"] = [{"path": "defaults.stitch_class.value", "value": "401"}]
    status, result = Client(server).json("POST", "/api/runs", run)
    assert status == 200
    assert result["results"]["operations"][3]["stitch_class"] == "401"


def one_run_saved(client: Client) -> dict[str, Any]:
    run = guide_run()
    run["one_run_changes"] = [{"path": "catalog.needle-example.waste_percent", "value": 20},
                              {"path": "coefficients.rows.301.A", "value": 1.1}]
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200, result
    return result


@pytest.mark.parametrize("lang", ["en", "es"])
def test_each_one_run_change_is_listed_once_by_a_readable_name(server: tuple[str, int], lang: str) -> None:
    from app import exports
    client = Client(server)
    saved = one_run_saved(client)
    rows = exports.settings_table(saved, saved["results"], lang, True)
    labels = [row[0] for row in rows]
    assert len(labels) == len(set(labels)) == 2
    coefficient = "Ratio coefficients › rows › 301 › A" if lang == "en" else "Coeficientes de razón › filas › 301 › A"
    assert coefficient in labels and not any(label.startswith(("catalog.", "coefficients.")) for label in labels)
    # Each line keeps the default it replaced beside the value for this run
    needle = next(row for row in rows if row[0] != coefficient)
    assert needle[1] == "15" and needle[2].startswith("20")
    book = load_workbook(io.BytesIO(export(client, saved["id"], "xlsx", lang=lang)))
    cells = [str(c.value) for ws in book.worksheets for r in ws.iter_rows() for c in r if c.value is not None]
    assert sum(cell == coefficient for cell in cells) == 1
    text = pdf_text(export(client, saved["id"], "pdf", lang=lang))
    assert text.count(coefficient) == 1 and "coefficients.rows" not in text


@pytest.mark.parametrize("lang, units", [("en", "us"), ("es", "metric"), ("es", "us")])
def test_no_table_word_is_split_across_lines(server: tuple[str, int], lang: str, units: str) -> None:
    from app import exports, report_kit
    client = Client(server)
    saved = one_run_saved(client)
    report = exports.pdf_report(saved, lang, units, True)
    tokens = set(pdf_text(export(client, saved["id"], "pdf", lang=lang, units=units)).split())
    tables = [t for t in [report.cover_table, *report.appendix] if isinstance(t, report_kit.Table)]
    words = {w for t in tables for row in [t.columns, *t.rows] for cell in row for w in str(cell).split()}
    assert words and sorted(w for w in words if w not in tokens) == []


def test_a_long_word_is_set_smaller_rather_than_split() -> None:
    from app.report_kit import _Pdf, word_size
    pdf = _Pdf("Page {n}")
    size = word_size(pdf, "Desperdicio %", 12, "B", 8.3)
    pdf.set_font("Sans", "B", size)
    assert size < 8.3 and pdf.get_string_width("Desperdicio") <= 12
    assert word_size(pdf, "Waste %", 40, "B", 8.3) == 8.3


def test_a_one_run_change_equal_to_its_default_still_shows_the_default(server: tuple[str, int]) -> None:
    from app import exports
    client = Client(server)
    run = guide_run()
    run["one_run_changes"] = [{"path": "catalog.needle-example.waste_percent", "value": 15}]
    status, saved = client.json("POST", "/api/runs", run)
    assert status == 200
    [row] = exports.settings_table(saved, saved["results"], "en", True)
    assert row[1] == "15" and row[2].startswith("15")


def test_an_everyday_user_never_sees_a_price_default() -> None:
    from app.consumption import strip_costs
    clean = strip_costs({"items": [], "one_run_defaults": {"catalog.needle-example.cone_price": 10,
                                                           "catalog.needle-example.tex": 27}})
    assert clean["one_run_defaults"] == {"catalog.needle-example.tex": 27}


@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_table_sets_its_headings_at_one_size_and_full_size_where_they_fit(lang: str) -> None:
    from app import exports
    from app.report_kit import _Pdf, word_size
    pdf = _Pdf("Page {n}")
    x = exports.WORDS[lang]
    # The full tables' headings, at their column widths (in mm of the 180 mm text width).
    columns = [x["item"], x["per_garment"], x["per_order"], x["weight_order"], x["cones_exact"], x["cones_up"],
               x["waste"]]
    widths = [w * pdf.epw / 170 for w in [34, 24, 26, 26, 18, 20, 22]]
    sizes = [word_size(pdf, c, w - 2 - 2 * pdf.c_margin, "B", 8.3) for c, w in zip(columns, widths, strict=True)]
    assert sizes == [8.3] * len(sizes)


def test_the_report_names_the_ratio_path_as_the_screen_does(saved) -> None:
    # The screen heads the column "Ratio from"; the PDF's rows table and its default tag say the same.
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf")).splitlines()
    assert "Ratio from" in lines
    assert not any("ratio path" in line.lower() for line in lines)


def test_the_spanish_waste_heading_sets_on_one_line(saved) -> None:
    # The items table's waste column is wide enough for "Desperdicio %" whole, so the "%" never wraps alone.
    client, result = saved
    lines = pdf_text(export(client, result["id"], "pdf", lang="es")).splitlines()
    assert "Desperdicio %" in lines
    assert "%" not in lines


def test_a_weight_too_small_for_its_places_reads_in_three_significant_figures(server: tuple[str, int]) -> None:
    # One 2 cm lockstitch on one garment: every weight is far below 0.0001 lb, and none may read as zero.
    client = Client(server)
    run = guide_run()
    run["inputs"]["order"]["quantity"] = 1
    run["inputs"]["operations"] = [dict(run["inputs"]["operations"][3], length={"value": 2, "unit": "cm"})]
    status, result = client.json("POST", "/api/runs", run)
    assert status == 200
    text = pdf_text(export(client, result["id"], "pdf", units="us"))
    assert not re.search(r"(?<![\d.])0\.0+(?![\d])", text.replace(",", ""))


def test_the_number_helper_keeps_its_places_unless_they_would_hide_the_figure() -> None:
    from app.exports import _num
    assert _num(0.6587, 4) == "0.6587"
    assert _num(12101.07, 2) == "12,101.07"
    assert _num(0, 4) == "0.0000"
    assert _num(0.00000441, 4) == "0.00000441"
    assert _num(0.00004, 4) == "0.0000400"


def test_the_spanish_csv_names_paths_and_sources_in_spanish(saved) -> None:
    client, result = saved
    rows = export(client, result["id"], "csv", lang="es").decode("utf-8-sig").splitlines()
    items = rows[rows.index(next(r for r in rows if r.startswith("Artículo,"))) + 1]
    assert items.endswith(",ingresado")
    assert any(r.startswith("1,Seam 514,514,calculada de la puntada,") for r in rows)
    assert not any("parametric" in r or r.endswith(",entered") for r in rows)


def test_the_exports_name_each_source_as_the_page_does() -> None:
    # The CSV's words for where a value came from are the page's own words (case aside), in both languages.
    import json
    from app.exports import WORDS
    locales = Path(__file__).resolve().parents[2] / "frontend" / "src" / "locales"
    for lang in ("en", "es"):
        page = json.loads((locales / f"{lang}.json").read_text(encoding="utf-8"))["sources"]
        assert {k: v.lower() for k, v in page.items()} == WORDS[lang]["source_names"], lang


def tiny_item_run() -> dict[str, Any]:
    """A garment whose second thread item is used by one short stitch: under half a unit per garment at the answer's
    places, while the garment's total is not."""
    big, tiny = guide_run()["inputs"]["operations"][2:4]
    big = dict(big, needle_item="needle-example", looper_item="needle-example")
    tiny = dict(tiny, length={"value": 0.05, "unit": "cm"}, needle_item="looper-example", looper_item="looper-example")
    return {"inputs": {"order": {"name": "Tiny item", "quantity": 10}, "operations": [big, tiny]}}


@pytest.mark.parametrize("units", ["us", "metric"])
def test_an_item_under_half_a_unit_per_garment_never_reads_as_zero(server: tuple[str, int], units: str) -> None:
    """SETTLED Dec 22, 10: a weight too small for its places reads in three significant figures. The item's line and
    its bill-of-materials row keep that rule in the PDF and the workbook; the answer's total is unchanged."""
    client = Client(server)
    status, result = client.json("POST", "/api/runs", tiny_item_run())
    assert status == 200
    tiny = result["results"]["items"][1]
    exact = tiny["per_garment_lb"] if units == "us" else tiny["per_garment_g"]
    places = 5 if units == "us" else 3
    assert 0 < exact < 0.5 * 10 ** -places
    unit = "lb" if units == "us" else "g"
    text = pdf_text(export(client, result["id"], "pdf", units=units)).replace("\n", " ")
    m = re.search(rf"(?<![\d.])0\.0+ {unit}\b", text)
    assert not m, text[max(0, m.start() - 200):m.end() + 50]
    assert not re.search(r"(?<![\d.])0\.0{%d}(?![\d])" % places, text), "a bill-of-materials row reads as zero"
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx", units=units)))
    cells = [c for ws in book.worksheets for r in ws.iter_rows() for c in r
             if isinstance(c.value, str) and c.value == f"={'garment_lb' if units == 'us' else 'garment_g'}_i2"]
    assert cells and all(c.number_format.count("0") - 1 > places for c in cells)


@pytest.mark.parametrize("units", ["us", "metric"])
def test_an_exact_cone_count_too_small_for_its_places_never_reads_as_zero(server: tuple[str, int], units: str) -> None:
    """Sweep, Dec 23: an exact cone count of 0.000316 read as 0.000 in the workbook. Every cell that holds a figure too
    small for its places (cones, lengths, weights) shows it in three significant figures, as the PDF and CSV do."""
    client = Client(server)
    status, result = client.json("POST", "/api/runs", tiny_item_run())
    assert status == 200
    exact = result["results"]["items"][1]["cones_exact"]
    assert 0 < exact < 0.0005
    csv_text = export(client, result["id"], "csv", units=units).decode("utf-8-sig")
    from app.exports import _plain
    assert any(row.split(",")[6] == _plain(exact, 3) != "0.000" for row in csv_text.splitlines()
               if row.startswith("Example looper thread,"))
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx", units=units)))
    cells = [c for ws in book.worksheets for r in ws.iter_rows() for c in r
             if c.value == "=cones_exact_i2" or (isinstance(c.value, float) and c.value == exact)]
    assert cells
    for c in cells:
        places = len(c.number_format.split(".")[1]) if "." in c.number_format else 0
        assert round(exact * 10 ** places) >= 100, (c.coordinate, c.number_format)


def test_a_per_order_weight_too_small_for_its_places_never_reads_as_zero_in_the_workbook(server: tuple[str, int]) -> None:
    """The workbook's full thread-item table shows each item's per-order weight in its fourth column at four places;
    one too small for them (here the tiny item's pounds) shows in three significant figures, not 0.0000."""
    client = Client(server)
    status, result = client.json("POST", "/api/runs", tiny_item_run())
    assert status == 200
    exact = result["results"]["items"][1]["per_order_lb"]
    assert 0 < exact < 0.00005
    book = load_workbook(io.BytesIO(export(client, result["id"], "xlsx", units="us")))
    sheet = next(ws for ws in book.worksheets if ws.cell(1, 4).value == "Weight per order (lb)")
    cell = sheet.cell(3, 4)
    assert cell.value in ("=order_lb_i2", exact)
    places = len(cell.number_format.split(".")[1]) if "." in cell.number_format else 0
    assert round(exact * 10 ** places) >= 100, cell.number_format
    assert sheet.cell(2, 4).number_format == "#,##0.0000"  # a figure that reads at four places keeps them
