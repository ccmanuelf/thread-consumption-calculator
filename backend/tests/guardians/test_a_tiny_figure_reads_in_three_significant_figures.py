"""Guardian: a figure that is not zero reads in three significant figures where its usual places would show zero.

The bug (sweep, Dec 23): an exact cone count of 0.000316 read 0.000 on the page and in the workbook, because its cell
and its tile were formatted at fixed places (the workbook's literal "#,##0.000", the page's `shown`). The helpers that
keep the rule are exports._cell_format (a workbook cell's number format) and units.figure (the page). This scan fails
when a figure is formatted at fixed places again: a literal fixed-decimal number format with a thousands comma in the
backend's code, or `shown(` in the thread components and screens. Each exception below says why it keeps fixed places.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

# A workbook number format at fixed decimals with a thousands comma ("#,##0.0000"), written as a literal.
FIXED_FORMAT = re.compile(r'"#,##0\.0+"')
# The page's fixed-places formatter (frontend/src/lib/units.ts shown), called by name.
FIXED_SHOWN = re.compile(r"(?<![\w.])shown\(")

INSTEAD = {"py": "exports._cell_format(value, places)", "vue": "figure(value, places, lang) from @/lib/units"}

# (file, a piece of the line): why that line keeps fixed places.
ALLOWED = {
    ("backend/app/exports.py", 'NUMBER_FORMAT = {"garment": "#,##0.000"'):
        "the answer's big cells read at the answer's places, as the page's big number and the math view's last line",
    ("backend/app/exports.py", 'return "#,##0.00000" if key == "garment"'):
        "the answer's big cell in pounds, at the answer's places (as above)",
    ("backend/app/exports.py", 'c.font, c.number_format = strong, "#,##0.00"'):
        "money: the cost of the thread used and left on the cones reads to the cent",
    ("frontend/src/components/thread/ThreadAnswer.vue", "return shown(total, places.value"):
        "the answer's big number reads at the answer's places, as the math view's last line ends on it",
    ("frontend/src/components/thread/ThreadAnswer.vue", ": shown(parts[k]!, places.value"):
        "a line as shownParts gives it, so the lines add to the total; a line that reads zero goes to figure() first",
    ("frontend/src/components/thread/ThreadAnswer.vue", "weight: shown(weight, orderPlaces(weight)"):
        "orderPlaces already picks three significant figures for the order's weight",
    ("frontend/src/components/thread/ThreadAnswer.vue", "{ n: shown(r.value.order.quantity, 0"):
        "a count of garments, a whole number",
    ("frontend/src/screens/SavedScreen.vue", "shown(row.order.quantity, 0, language)"):
        "a count of garments, a whole number",
}


def sources() -> list[Path]:
    return sorted((ROOT / "backend" / "app").glob("*.py")) + \
        sorted((ROOT / "frontend" / "src" / "components" / "thread").glob("*.vue")) + \
        sorted((ROOT / "frontend" / "src" / "screens").glob("*.vue"))


def hits(path: Path) -> list[tuple[str, int, str]]:
    """Each line that formats a figure at fixed places, as (file, line number, what to use instead), less the
    allowed exceptions."""
    kind = "py" if path.suffix == ".py" else "vue"
    pattern = FIXED_FORMAT if kind == "py" else FIXED_SHOWN
    name = path.relative_to(ROOT).as_posix()
    found = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if pattern.search(line) and not any(name == f and piece in line for f, piece in ALLOWED):
            found.append((name, number, f"use {INSTEAD[kind]}"))
    return found


def test_every_figure_is_formatted_by_the_helper_that_keeps_three_significant_figures():
    found = [hit for path in sources() for hit in hits(path)]
    assert found == [], "\n".join(f"{f}:{n}: {why}" for f, n, why in found)


def test_every_allowed_exception_still_names_a_line_that_exists():
    lines = {path.relative_to(ROOT).as_posix(): path.read_text() for path in sources()}
    assert [(f, piece) for f, piece in ALLOWED if piece not in lines.get(f, "")] == []


def test_the_guardian_flags_its_fixture():
    flagged = hits(FIXTURES / "tiny_figure_fixed_format.py") + hits(FIXTURES / "TinyFigureShown.vue")
    assert [(f, n) for f, n, _ in flagged] == [
        ("backend/tests/fixtures/tiny_figure_fixed_format.py", 5), ("backend/tests/fixtures/TinyFigureShown.vue", 6)]
