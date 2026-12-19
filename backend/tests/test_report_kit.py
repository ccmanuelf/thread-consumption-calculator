"""The layout kit knows nothing about thread: any calculator can hand it a Report and get a PDF."""
from pdftext import pdf_text

from app import report_kit as K


def test_the_kit_draws_a_report_from_plain_data():
    words = K.Words("Report", "What this report answers", "Section {n} of {total}", "Section {n}, page {page}",
                    "Conditions", "Answer", "The math behind it", "Lead.", "Appendix", "Every table.", "Defaults",
                    "Left empty.", "None.", "Each section stands alone.", "Example app · Page {n}")
    section = K.Section(
        "one", "gauge", "Output", "How much comes out?", [K.Condition("Input", "3 units", ["default"])],
        answer=K.Answer("Output", "12.0", "units", ["Line one"], ticks=(2, 4)),
        tiles=[K.Tile("stack", "Sheets", "4", "Exact 3.5")],
        visuals=[K.BarChart("Chart", "Caption.", ["1", "2"], [1.0, 2.0], ["1", "2"], picked=1),
                 K.Split("Split", "Caption.", [("A", 1.0, "1", K.CHART_1), ("B", 3.0, "3", K.CHART_2)])],
        math=[K.MathStep("Step", "12 units", [{"formula": [{"type": "name", "text": "Output"},
                                                           {"type": "text", "text": " = (4) × (3)"}],
                                                "values": [{"type": "text", "text": "= (4) × (3) = "},
                                                           {"type": "number", "text": "12"}], "unit": "units"}])],
    )
    report = K.Report("Example app", "Order 1", "Run by someone", words,
                      [K.CoverLine("gauge", "Output", "12.0", "units", "detail", "one")], [("Input", "3")],
                      [section], [K.Table("Rows", ["A", "B"], [["a", "1"]], [1, 1], {1})])
    lines = pdf_text(K.render(report)).splitlines()
    assert "Section 1, page 2" in lines
    assert "Section 1 of 1 · Example app · Order 1" in lines
    assert lines.index("Appendix") > lines.index("Step") > lines.index("How much comes out?")
