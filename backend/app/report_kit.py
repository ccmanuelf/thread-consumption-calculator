"""The PDF report's layout kit: a cover with one line per answer, sections that each stand alone, charts and an
appendix of tables, drawn in the visual standard's light theme.

Nothing here knows about embroidery. A calculator builds a `Report` (plain data) and calls `render`; another
calculator copies this file and builds its own `Report`. The pieces follow the web starter's calculator look: Archivo
for headings and answers, Source Sans 3 for text, Tabler icons beside words, the answer card on its calm surface,
material tiles, and cobalt only on links, the picked bar of a chart and the answer card's filled ticks.
"""

from __future__ import annotations

import io
import json
import re
import string
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from fpdf import FPDF

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
ICONS = json.loads((HERE / "icons" / "tabler.json").read_text(encoding="utf-8"))["icons"]

# The visual standard's light theme (frontend/src/design-system/tokens.css).
INK = "151A24"
MUTED = "3F4655"
SUBTLE = "4F5767"
ANSWER = "EEF2F8"
BORDER = "E2E4E8"
BORDER_STRONG = "C8CCD4"
BAND = "F4F5F2"
PRIMARY = "1F47C8"
PRIMARY_SOFT = "E7ECFC"
WARN = "9A4A00"
WARN_SOFT = "FFF0E0"
WARN_LINE = "F0A65C"
CHART_1 = "7A8396"
CHART_2 = "C3C8D2"
CHART_GRID = "E8EBEF"
TICK = "C6CCD6"


def rgb(hex_: str) -> tuple[int, int, int]:
    return int(hex_[0:2], 16), int(hex_[2:4], 16), int(hex_[4:6], 16)


# ----------------------------------------------------------------------------------------------- the report's data
@dataclass
class Live:
    """The same words as a spreadsheet formula, so a workbook's sentences follow its inputs. Each part is a format
    template and its values: a value is plain text, or (spreadsheet expression, decimals or None). The PDF ignores
    this; the XLSX writes it as ="text"&FIXED(expression,decimals)&..., so the separators follow the reader's locale
    the way the spreadsheet program shows any number; with None the value is joined as it stands."""
    parts: list[tuple[str, dict]]


def live(template: str, **values) -> Live:
    return Live([(template, values)])


_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_QUOTED = re.compile(r'"(?:[^"]|"")*"')


def _names_in(expr: str) -> list[str]:
    """The cell names an expression reads: quoted text and function names (an identifier followed by "(") are not."""
    bare = _QUOTED.sub('""', expr)
    return [m.group(0) for m in _IDENT.finditer(bare) if not bare[m.end():].lstrip().startswith("(")]


def live_formula(item: Live | None, names: set[str]) -> str | None:
    """The formula for `item`, or None when an expression names a cell the workbook does not have."""
    if item is None:
        return None
    pieces: list[str] = []
    for template, values in item.parts:
        for literal, name, _spec, _conv in string.Formatter().parse(template):
            if literal:
                pieces.append('"' + literal.replace('"', '""') + '"')
            if name is None:
                continue
            value = values[name]
            if isinstance(value, tuple):
                expr, fmt = value  # fmt: decimals, or None
                if any(ident not in names for ident in _names_in(expr)):
                    return None
                pieces.append(f"FIXED({expr},{fmt})" if fmt is not None else f"({expr})")
            else:
                pieces.append('"' + str(value).replace('"', '""') + '"')
    return "=" + "&".join(pieces) if pieces else None


@dataclass
class Condition:
    label: str
    value: str
    tags: list[str] = field(default_factory=list)   # short words in chips, such as "default" or "estimate"
    warn: bool = False                               # an estimate: the chip takes the warning colors
    live: Live | None = None


@dataclass
class Tile:
    icon: str
    label: str
    value: str
    detail: str = ""


@dataclass
class Answer:
    label: str
    value: str
    unit: str
    lines: list[str] = field(default_factory=list)
    ticks: tuple[float, float] | None = None         # (used, available): the tick bar under the number
    live_lines: list[Live | None] = field(default_factory=list)


@dataclass
class BarChart:
    title: str
    caption: str
    categories: list[str]
    values: list[float]
    value_text: list[str]
    picked: int | None = None                        # index of the bar the answer comes from, drawn in cobalt
    x_label: str = ""
    y_label: str = ""
    label_all: bool = False                          # write every bar's value, not only the picked (or last) one


@dataclass
class Split:
    """One bar cut into parts, such as a machine cycle into sewing and stops, with a legend under it."""
    title: str
    caption: str
    parts: list[tuple[str, float, str, str]]         # (label, value, value text, color)
    breakdown: list[tuple[str, str]] = field(default_factory=list)  # (label, value text) under the legend


@dataclass
class MathStep:
    title: str
    result: str
    formulas: list[dict]                             # mathview parts: formula and values, each a list of typed runs


@dataclass
class Section:
    key: str
    icon: str
    title: str
    question: str
    conditions: list[Condition]
    answer: Answer | None = None
    tiles: list[Tile] = field(default_factory=list)
    visuals: list[BarChart | Split] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    math: list[MathStep] = field(default_factory=list)


@dataclass
class CoverLine:
    icon: str
    label: str
    value: str
    unit: str
    detail: str
    section: str                                     # key of the section it links to
    live_detail: Live | None = None


@dataclass
class Table:
    title: str
    columns: list[str]
    rows: list[list[str]]
    widths: list[float]
    numeric: set[int] = field(default_factory=set)


@dataclass
class Words:
    report: str            # "Report"
    answers: str           # "What this report answers"
    section_of: str        # "Section {n} of {total}"
    go_to: str             # "Section {n}, page {page}"
    conditions: str        # "Conditions"
    answer: str            # "Answer"
    math: str              # "The math behind it"
    math_lead: str
    appendix: str          # "Appendix: full tables"
    appendix_lead: str
    defaults: str          # "Filled with defaults"
    defaults_lead: str
    no_defaults: str
    standalone: str        # one line: each section stands alone
    footer: str            # "{app} · By ... · Page {n}"


@dataclass
class Report:
    app: str
    title: str             # the result's name
    meta: str              # run by, run at, settings version, units
    words: Words
    cover: list[CoverLine]
    defaults: list[tuple[str, str]]
    sections: list[Section]
    appendix: list[Table]
    # What the numbers are for: a line under the title on the cover ("Product: ..."), and the product's short name,
    # which every section's footer repeats after the result's name, so a printed page still says what it is about.
    subject: str = ""
    product: str = ""
    # A table on the cover, under the answers (a bill of materials, say), so the cover carries it.
    cover_table: Table | None = None
    # The math behind every number, after the sections and before the full tables (the caller leaves each section's
    # math empty when it fills this).
    math: list[MathStep] = field(default_factory=list)
    math_title: str = ""
    math_lead: str = ""
    # Said in place of the math when a result does not hold what its math is written from (saved before it).
    math_missing: str = ""


# ----------------------------------------------------------------------------------------------- drawing
def word_size(pdf: FPDF, text: str, width: float, style: str, size: float, floor: float = 6.0) -> float:
    """The font size at which the text's longest word fits the width, from the given size down to a floor, so a line
    breaks between words and never inside one."""
    words = str(text).split() or [""]
    while size > floor:
        pdf.set_font("Sans", style, size)
        if max(pdf.get_string_width(w) for w in words) <= width:
            break
        size = round(size - 0.25, 2)
    return size


def bar_shape(height: float, width: float) -> tuple[float, float]:
    """A bar's drawn height and corner radius (mm). A radius larger than half the height turns a short bar into spikes,
    so the radius never passes half the height, and a bar under 1 mm draws square, at least 0.4 mm tall so a small
    value still shows; a zero stays empty."""
    if height <= 0:
        return 0.0, 0.0
    if height < 1:
        return max(height, 0.4), 0.0
    return height, min(1.0, width / 3, height / 2)


class _Pdf(FPDF):
    def __init__(self, footer: str):
        super().__init__(orientation="P", unit="mm", format="Letter")
        self.footer_text = footer
        self.section_label = ""
        for family, style, file in (("Sans", "", "SourceSans3-Regular.ttf"), ("Sans", "B", "SourceSans3-SemiBold.ttf"),
                                    ("Display", "", "Archivo-Bold.ttf"), ("Display", "B", "Archivo-ExtraBold.ttf")):
            self.add_font(family, style, str(FONTS / file))
        self.set_auto_page_break(True, margin=16)
        self.set_margins(18, 16, 18)
        self.set_line_width(0.25)

    def footer(self):
        self.set_draw_color(*rgb(BORDER))
        self.line(self.l_margin, self.h - 13, self.w - self.r_margin, self.h - 13)
        self.set_y(-12)
        self.set_font("Sans", "", 8)
        self.set_text_color(*rgb(SUBTLE))
        right = self.footer_text.format(n=self.page_no())
        room = self.epw - self.get_string_width(right) - 6
        self.cell(room, 5, self.fit(self.section_label, room))
        self.cell(self.epw - room, 5, right, align="R")

    def fit(self, text: str, width: float) -> str:
        """The text in the current font, cut with an ellipsis where it would run past the width, so a long name never
        runs into the page number beside it."""
        if self.get_string_width(text) <= width:
            return text
        while text and self.get_string_width(text + "…") > width:
            text = text[:-1]
        return text.rstrip(" ·") + "…"


class _Draw:
    def __init__(self, report: Report, pages: dict[str, int] | None = None):
        self.r = report
        self.pdf = _Pdf(report.words.footer)
        # Links are made once the pages are known (the second pass); the first pass draws without them.
        self.known = pages or {}
        self.links = {key: self.pdf.add_link(page=page) for key, page in self.known.items()}
        self.pages: dict[str, int] = {}

    # small helpers
    def ink(self, hex_: str):
        self.pdf.set_text_color(*rgb(hex_))

    def font(self, family: str, style: str, size: float, color: str = INK):
        self.pdf.set_font(family, style, size)
        self.ink(color)

    def room(self, height: float):
        if self.pdf.get_y() + height > self.pdf.h - self.pdf.b_margin:
            self.pdf.add_page()

    def icon(self, name: str, x: float, y: float, size: float, color: str = INK):
        paths = "".join(f'<path d="{p["d"]}"/>' for p in ICONS[name])
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
               f'stroke="#{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>')
        self.pdf.image(io.BytesIO(svg.encode()), x=x, y=y, w=size, h=size)

    def icon_tile(self, name: str, x: float, y: float, size: float, fill: str = ANSWER, color: str = INK):
        self.pdf.set_fill_color(*rgb(fill))
        self.pdf.set_draw_color(*rgb(fill))
        self.pdf.rect(x, y, size, size, style="F", round_corners=True, corner_radius=size * 0.28)
        inner = size * 0.58
        self.icon(name, x + (size - inner) / 2, y + (size - inner) / 2, inner, color)

    def heading(self, icon: str, text: str, size: float = 12.5):
        pdf = self.pdf
        self.room(14)
        pdf.ln(1.5)
        y = pdf.get_y()
        self.icon(icon, pdf.l_margin, y + 0.6, 5, MUTED)
        pdf.set_xy(pdf.l_margin + 7, y)
        self.font("Display", "", size)
        pdf.cell(0, 6.5, text, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    def tags_width(self, tags: list[str]) -> float:
        """The width the chips take beside a value, in the chip's own font."""
        self.pdf.set_font("Sans", "B", 7)
        return sum(self.pdf.get_string_width(t) + 3.2 + 1.2 for t in tags)

    def chip(self, x: float, y: float, text: str, warn: bool = False) -> float:
        pdf = self.pdf
        pdf.set_font("Sans", "B", 7)
        w = pdf.get_string_width(text) + 3.2
        pdf.set_fill_color(*rgb(WARN_SOFT if warn else BAND))
        pdf.set_draw_color(*rgb(WARN_LINE if warn else BORDER))
        pdf.rect(x, y, w, 4, style="DF", round_corners=True, corner_radius=1.2)
        self.ink(WARN if warn else MUTED)
        pdf.set_xy(x, y + 0.1)
        pdf.cell(w, 3.8, text, align="C")
        return w

    def runs(self, parts: list[dict], size: float, name_style: str, base: str, strong: str, line_h: float):
        """Write a formula line: names (or numbers) heavier, the rest lighter, wrapping inside the margins."""
        pdf = self.pdf
        for p in parts:
            heavy = p["type"] in ("name", "number")
            pdf.set_font("Sans", name_style if heavy else "", size)
            self.ink(strong if heavy else base)
            pdf.write(line_h, p["text"])
        pdf.ln(line_h)

    # the pieces
    def cover(self):
        pdf, r, w = self.pdf, self.r, self.r.words
        pdf.add_page()
        pdf.section_label = ""
        top = pdf.get_y()
        self.icon_tile("report", pdf.l_margin, top, 14)
        pdf.set_xy(pdf.l_margin + 18, top - 0.5)
        self.font("Sans", "B", 9.5, SUBTLE)
        pdf.cell(0, 5, w.report.upper(), new_x="LEFT", new_y="NEXT")
        self.font("Display", "B", 22)
        pdf.cell(0, 10, r.app, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        self.font("Display", "", 15)
        pdf.cell(0, 8, r.title, new_x="LMARGIN", new_y="NEXT")
        if r.subject:
            self.font("Sans", "B", 11, INK)
            pdf.multi_cell(0, 5.6, r.subject, new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.ln(0.5)
        self.font("Sans", "", 9.5, MUTED)
        pdf.multi_cell(0, 5, r.meta, new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.ln(6)

        self.font("Display", "", 13)
        pdf.cell(0, 7, w.answers, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        keys = [s.key for s in r.sections]
        for line in r.cover:
            n = keys.index(line.section) + 1
            y = pdf.get_y()
            h = 25
            pdf.set_fill_color(*rgb(ANSWER))
            pdf.set_draw_color(*rgb(BORDER))
            pdf.rect(pdf.l_margin, y, pdf.epw, h, style="DF", round_corners=True, corner_radius=3.5)
            self.icon_tile(line.icon, pdf.l_margin + 5, y + 5.5, 14, fill="FFFFFF")
            x = pdf.l_margin + 24
            pdf.set_xy(x, y + 3.5)
            self.font("Sans", "B", 9.5, MUTED)
            pdf.cell(90, 5, line.label)
            pdf.set_xy(x, y + 8.5)
            self.font("Display", "B", 20)
            vw = pdf.get_string_width(line.value)
            pdf.cell(vw + 2, 9, line.value)
            self.font("Display", "", 11, MUTED)
            pdf.cell(80, 10, line.unit)
            pdf.set_xy(x, y + 18)
            self.font("Sans", "", 9, MUTED)
            pdf.cell(pdf.epw - 70, 4.5, line.detail)
            # the link to its section, in cobalt (a link is one of the places the standard allows it)
            label = w.go_to.format(n=n, page=self.known.get(line.section, ""))
            self.font("Sans", "B", 9, PRIMARY)
            lw = pdf.get_string_width(label)
            lx = pdf.l_margin + pdf.epw - lw - 12
            pdf.set_xy(lx, y + 10)
            link = self.links.get(line.section, "")
            pdf.cell(lw, 5, label, link=link)
            self.icon("arrow", lx + lw + 1.5, y + 10.4, 4.2, PRIMARY)
            if link:
                pdf.link(pdf.l_margin, y, pdf.epw, h, link)
            pdf.set_y(y + h + 3)

        if r.cover_table:
            self.table(r.cover_table)
        pdf.ln(3)
        self.heading("defaults", w.defaults, 11.5)
        self.defaults_block()
        pdf.ln(4)
        self.font("Sans", "", 9, SUBTLE)
        pdf.multi_cell(0, 4.6, w.standalone, new_x="LMARGIN", new_y="NEXT", align="L")

    def defaults_block(self):
        pdf, r, w = self.pdf, self.r, self.r.words
        if not r.defaults:
            self.font("Sans", "", 9.5, MUTED)
            pdf.cell(0, 5, w.no_defaults, new_x="LMARGIN", new_y="NEXT")
            return
        self.font("Sans", "", 9, MUTED)
        pdf.multi_cell(0, 4.6, w.defaults_lead, new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.ln(1.5)
        x, y = pdf.l_margin, pdf.get_y()
        for label, value in r.defaults:
            pdf.set_font("Sans", "", 8.5)
            lw = pdf.get_string_width(label + ": ")
            pdf.set_font("Sans", "B", 8.5)
            cw = lw + pdf.get_string_width(value) + 5
            if x + cw > pdf.l_margin + pdf.epw:
                x, y = pdf.l_margin, y + 7
            pdf.set_fill_color(*rgb(BAND))
            pdf.set_draw_color(*rgb(BORDER))
            pdf.rect(x, y, cw, 5.6, style="DF", round_corners=True, corner_radius=1.8)
            pdf.set_xy(x + 2.5, y + 0.6)
            self.font("Sans", "", 8.5, MUTED)
            pdf.cell(lw, 4.4, label + ": ")
            self.font("Sans", "B", 8.5)
            pdf.cell(cw - lw - 5, 4.4, value)
            x += cw + 2
        pdf.set_y(y + 8)

    def section(self, n: int, s: Section):
        pdf, w = self.pdf, self.r.words
        pdf.add_page()
        self.pages[s.key] = pdf.page_no()
        # Which section, of which report, sits in the footer, so a printed section still says where it came from.
        # The product comes before the order's name, so where the line runs out it is the order's name that is cut; an
        # empty name or product leaves no stray separator.
        parts = [w.section_of.format(n=n, total=len(self.r.sections)), s.title, self.r.product, self.r.title]
        pdf.section_label = " · ".join(part for part in parts if part)
        y = pdf.get_y()
        self.icon_tile(s.icon, pdf.l_margin, y, 13)
        pdf.set_xy(pdf.l_margin + 17, y + 1.5)
        self.font("Display", "B", 19)
        pdf.cell(0, 10, s.title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(max(pdf.get_y(), y + 14))
        # the question, set apart by a light rule
        qy = pdf.get_y()
        pdf.set_x(pdf.l_margin + 4)
        self.font("Sans", "", 12, INK)
        pdf.multi_cell(pdf.epw - 4, 6, s.question, new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.set_draw_color(*rgb(BORDER_STRONG))
        pdf.set_line_width(0.8)
        pdf.line(pdf.l_margin + 0.4, qy + 0.5, pdf.l_margin + 0.4, pdf.get_y() - 0.5)
        pdf.set_line_width(0.25)

        self.heading("conditions", w.conditions, 11.5)
        self.conditions(s.conditions)
        if s.answer:
            pdf.ln(1)
            self.answer_card(s.answer)
        if s.tiles:
            if not s.answer:
                self.heading("info", w.answer, 11.5)
            self.tiles(s.tiles)
        for v in s.visuals:
            if isinstance(v, BarChart):
                self.bar_chart(v)
            else:
                self.split(v)
        for note in s.notes:
            self.font("Sans", "", 9, MUTED)
            pdf.multi_cell(0, 4.6, note, new_x="LMARGIN", new_y="NEXT", align="L")
        if s.math:
            self.room(26)
            self.heading("math", w.math, 11.5)
            self.font("Sans", "", 8.8, SUBTLE)
            pdf.multi_cell(0, 4.4, w.math_lead, new_x="LMARGIN", new_y="NEXT", align="L")
            for step in s.math:
                self.math_step(step)

    def conditions(self, rows: list[Condition]):
        """Two columns while every label and value fits whole; one wider column as soon as one would be cut, so a
        condition is never shortened out of sight."""
        pdf = self.pdf
        cols = 2
        half = (pdf.epw - 4) / 2
        for c in rows:
            self.font("Sans", "", 8.8)
            if pdf.get_string_width(c.label) > half * 0.42 - 2:
                cols = 1
            tags_w = self.tags_width(c.tags)
            self.font("Sans", "B", 9.2)
            if pdf.get_string_width(c.value) > half * 0.58 - 4 - tags_w:
                cols = 1
        col_w = half if cols == 2 else pdf.epw - 2
        label_w = col_w * (0.42 if cols == 2 else 0.36)
        row_h = 6.6
        lines = (len(rows) + cols - 1) // cols
        self.room(lines * row_h + 4)
        y0 = pdf.get_y()
        pdf.set_draw_color(*rgb(BORDER))
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(pdf.l_margin, y0, pdf.epw, lines * row_h + 3, style="D", round_corners=True, corner_radius=2.5)
        for i, c in enumerate(rows):
            col, line = i % cols, i // cols
            x = pdf.l_margin + 3 + col * (col_w + 2)
            y = y0 + 1.5 + line * row_h
            if line:
                pdf.set_draw_color(*rgb(CHART_GRID))
                pdf.line(x, y, x + col_w - 4, y)
            pdf.set_xy(x, y + 1.2)
            self.font("Sans", "", 8.8, MUTED)
            pdf.cell(label_w, 4.4, pdf.fit(c.label, label_w - 2))
            # The value keeps its room first; the tags beside it take what is left and are cut to fit, so a long tag
            # never pushes the typed values out of sight.
            self.font("Sans", "B", 9.2)
            value = pdf.fit(c.value, col_w - label_w - 4)
            vw = pdf.get_string_width(value)
            pdf.cell(vw + 1.5, 4.4, value)
            cx = x + label_w + vw + 2.5
            end = x + col_w - 4
            for tag in c.tags:
                pdf.set_font("Sans", "B", 7)
                text = pdf.fit(tag, end - cx - 3.2)
                if text == "…" or end - cx < 6:
                    break
                cx += self.chip(cx, y + 1.4, text, warn=c.warn and tag == c.tags[-1]) + 1.2
        pdf.set_y(y0 + lines * row_h + 3.5)

    def answer_card(self, a: Answer):
        pdf = self.pdf
        h = 24 + 5.2 * len(a.lines) + (5.5 if a.ticks else 0)
        self.room(h + 3)
        y = pdf.get_y()
        pdf.set_fill_color(*rgb(ANSWER))
        pdf.set_draw_color(*rgb(BORDER))
        pdf.rect(pdf.l_margin, y, pdf.epw, h, style="DF", round_corners=True, corner_radius=4)
        x = pdf.l_margin + 6
        pdf.set_xy(x, y + 3.5)
        self.font("Sans", "B", 10, MUTED)
        pdf.cell(0, 5, a.label)
        pdf.set_xy(x, y + 8.5)
        self.font("Display", "B", 30)
        vw = pdf.get_string_width(a.value)
        pdf.cell(vw + 3, 12, a.value)
        self.font("Display", "", 13, MUTED)
        pdf.cell(0, 13.5, a.unit)
        ly = y + 21.5
        if a.ticks:
            self.tick_bar(x, ly, pdf.epw - 12, *a.ticks)
            ly += 5.5
        for k, text in enumerate(a.lines):
            pdf.set_xy(x, ly + k * 5.2)
            self.font("Sans", "B" if k == 0 else "", 10 if k == 0 else 9.3, MUTED)
            pdf.cell(pdf.epw - 12, 5, text)
        pdf.set_y(y + h + 2.5)

    def tick_bar(self, x: float, y: float, width: float, used: float, available: float, ticks: int = 48):
        """The answer card's tick bar: how much of the available time the answer fills, amber past it."""
        pdf = self.pdf
        gap = 0.7
        tw = (width - gap * (ticks - 1)) / ticks
        share = used / available if available else 0
        filled = min(ticks, round(share * ticks))
        for k in range(ticks):
            color = PRIMARY if k < filled else TICK
            if share > 1 and k == ticks - 1:
                color = WARN_LINE
            pdf.set_fill_color(*rgb(color))
            pdf.rect(x + k * (tw + gap), y, tw, 3.4, style="F", round_corners=True, corner_radius=0.5)

    def tiles(self, items: list[Tile]):
        pdf = self.pdf
        per_row = 3 if len(items) != 4 else 2
        gap = 3
        tw = (pdf.epw - gap * (per_row - 1)) / per_row
        th = 26
        rows = (len(items) + per_row - 1) // per_row
        self.room(rows * (th + gap))
        y0 = pdf.get_y()
        for k, t in enumerate(items):
            x = pdf.l_margin + (k % per_row) * (tw + gap)
            y = y0 + (k // per_row) * (th + gap)
            pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(*rgb(BORDER))
            pdf.rect(x, y, tw, th, style="DF", round_corners=True, corner_radius=3)
            self.icon_tile(t.icon, x + 3.5, y + 3.5, 8.5)
            pdf.set_xy(x + 14, y + 3.4)
            self.font("Sans", "B", 8.8, MUTED)
            pdf.cell(tw - 16, 4.5, pdf.fit(t.label, tw - 17))
            pdf.set_xy(x + 14, y + 8)
            self.font("Display", "B", 17)
            pdf.cell(tw - 16, 8, t.value)
            pdf.set_xy(x + 3.5, y + 18)
            self.font("Sans", "", 8.2, MUTED)
            pdf.multi_cell(tw - 7, 3.8, t.detail, new_x="LMARGIN", new_y="NEXT", align="L")
        pdf.set_y(y0 + rows * (th + gap) + 1)

    def chart_title(self, title: str, caption: str):
        pdf = self.pdf
        self.heading("chart", title, 11.5)
        if caption:
            self.font("Sans", "", 8.8, SUBTLE)
            pdf.multi_cell(0, 4.4, caption, new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.ln(1)

    def bar_chart(self, c: BarChart):
        """Vertical bars on light gridlines; the picked bar in cobalt with its value written on it."""
        pdf = self.pdf
        height = 27
        self.room(height + 24)
        self.chart_title(c.title, c.caption)
        top = pdf.get_y() + (8 if c.y_label else 4)
        left = pdf.l_margin + 14
        width = pdf.epw - 16
        base = top + height
        peak = max(c.values) if c.values else 1
        step = _nice_step(peak / 4)
        ymax = step * max(1, -(-peak // step))
        pdf.set_font("Sans", "", 7.5)
        for k in range(int(ymax / step) + 1):
            v = k * step
            y = base - height * v / ymax
            pdf.set_draw_color(*rgb(CHART_GRID if k else BORDER_STRONG))
            pdf.line(left, y, left + width, y)
            self.ink(SUBTLE)
            text = _short(v)
            pdf.set_xy(pdf.l_margin, y - 2)
            pdf.cell(12.5, 4, text, align="R")
        n = len(c.values)
        slot = width / max(n, 1)
        bw = slot * 0.68
        for i, v in enumerate(c.values):
            x = left + i * slot + (slot - bw) / 2
            h = height * v / ymax
            picked = i == c.picked
            pdf.set_fill_color(*rgb(PRIMARY if picked else CHART_1))
            h, radius = bar_shape(h, bw)
            if radius:
                pdf.rect(x, base - h, bw, h, style="F", round_corners=True, corner_radius=radius)
            elif h:
                pdf.rect(x, base - h, bw, h, style="F")
            if picked or c.label_all or i == n - 1 and c.picked is None:
                self.font("Sans", "B", 8, PRIMARY if picked else INK)
                text = c.value_text[i]
                tw = pdf.get_string_width(text)
                pdf.set_xy(x + bw / 2 - tw / 2 - 1, base - h - 5)
                pdf.cell(tw + 2, 4, text, align="C")
            if n <= 12 or i % 2 == 0 or picked:
                self.font("Sans", "B" if picked else "", 7.5, INK if picked else SUBTLE)
                pdf.set_xy(x - 1, base + 1)
                pdf.cell(bw + 2, 4, c.categories[i], align="C")
        if c.x_label:
            self.font("Sans", "", 8, SUBTLE)
            pdf.set_xy(left, base + 5.5)
            pdf.cell(width, 4, c.x_label, align="C")
        if c.y_label:
            self.font("Sans", "", 8, SUBTLE)
            pdf.set_xy(pdf.l_margin, top - 5.5)
            pdf.cell(width, 4, c.y_label)
        pdf.set_y(base + (10 if c.x_label else 6))

    def split(self, s: Split):
        """One horizontal bar cut into its parts, labelled directly, with a legend and an optional breakdown."""
        pdf = self.pdf
        self.room(40 + 5 * len(s.breakdown))
        self.chart_title(s.title, s.caption)
        y = pdf.get_y() + 1
        total = sum(p[1] for p in s.parts) or 1
        x = pdf.l_margin
        bar_h = 10
        for k, (label, value, text, color) in enumerate(s.parts):
            w = pdf.epw * value / total
            if w <= 0:
                continue
            pdf.set_fill_color(*rgb(color))
            pdf.rect(x, y, w, bar_h, style="F")
            # Half-up on the decimal value, as every number the report shows (12.5 % reads 13 %).
            share = f"{Decimal(f'{value / total * 100:.15g}').quantize(Decimal(1), rounding=ROUND_HALF_UP)}%"
            self.font("Sans", "B", 8.5, "FFFFFF" if color in (CHART_1, PRIMARY) else INK)
            if pdf.get_string_width(share) + 3 < w:
                pdf.set_xy(x, y + 2.8)
                pdf.cell(w, 4.4, share, align="C")
            x += w
        pdf.set_draw_color(*rgb(BORDER_STRONG))
        pdf.rect(pdf.l_margin, y, pdf.epw, bar_h, style="D")
        pdf.set_y(y + bar_h + 3)
        lx = pdf.l_margin
        for label, value, text, color in s.parts:
            pdf.set_fill_color(*rgb(color))
            pdf.rect(lx, pdf.get_y() + 1, 3.2, 3.2, style="F")
            pdf.set_x(lx + 4.5)
            self.font("Sans", "", 9, MUTED)
            lw = pdf.get_string_width(label + " ")
            pdf.cell(lw, 5, label + " ")
            self.font("Sans", "B", 9)
            tw = pdf.get_string_width(text)
            pdf.cell(tw + 7, 5, text)
            lx += 4.5 + lw + tw + 9
        pdf.ln(6)
        if s.breakdown:
            pdf.set_x(pdf.l_margin)
            for k, (label, text) in enumerate(s.breakdown):
                self.font("Sans", "", 8.8, MUTED)
                pdf.write(4.6, ("  ·  " if k else "") + label + " ")
                self.font("Sans", "B", 8.8)
                pdf.write(4.6, text)
            pdf.ln(4.6)
        pdf.ln(2)

    def math_step(self, step: MathStep):
        pdf = self.pdf
        self.room(20)
        pdf.ln(1)
        y = pdf.get_y()
        pdf.set_fill_color(*rgb(BAND))
        pdf.set_draw_color(*rgb(BORDER))
        pdf.rect(pdf.l_margin, y, pdf.epw, 7, style="DF", round_corners=True, corner_radius=2)
        pdf.set_xy(pdf.l_margin + 3, y + 1.1)
        self.font("Sans", "B", 10)
        tw = pdf.get_string_width(step.title)
        pdf.cell(tw + 3, 4.8, step.title)
        self.font("Sans", "", 10, MUTED)
        pdf.cell(0, 4.8, f"=  {step.result}")
        pdf.set_y(y + 8.5)
        for f in step.formulas:
            self.room(10)
            pdf.set_x(pdf.l_margin + 3)
            fy = pdf.get_y()
            old = pdf.l_margin
            pdf.set_left_margin(old + 3)
            self.runs(f["formula"], 9, "B", MUTED, INK, 4.2)
            values = list(f["values"])
            if f.get("unit"):
                values = values + [{"type": "text", "text": f' {f["unit"]}'}]
            self.runs(values, 8.6, "B", SUBTLE, INK, 4.0)
            pdf.set_left_margin(old)
            pdf.set_draw_color(*rgb(CHART_GRID))
            pdf.set_line_width(0.6)
            pdf.line(old + 0.8, fy + 0.6, old + 0.8, pdf.get_y() - 0.6)
            pdf.set_line_width(0.25)
            pdf.ln(1.2)

    def math_pages(self):
        """Every step of the math on pages of its own, after the sections: a reader who wants to redo a number finds
        them all in one place, in the order the calculation works them out."""
        pdf, r = self.pdf, self.r
        if not r.math and not r.math_missing:
            return
        pdf.add_page()
        self.pages["math"] = pdf.page_no()
        pdf.section_label = r.math_title
        y = pdf.get_y()
        self.icon_tile("math", pdf.l_margin, y, 13)
        pdf.set_xy(pdf.l_margin + 17, y + 1.5)
        self.font("Display", "B", 20)
        pdf.cell(0, 10, r.math_title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(y + 15)
        self.font("Sans", "", 9.5, MUTED)
        pdf.multi_cell(0, 4.8, r.math_missing or r.math_lead, new_x="LMARGIN", new_y="NEXT", align="L")
        for step in r.math:
            self.math_step(step)

    def appendix(self):
        pdf, w = self.pdf, self.r.words
        pdf.add_page()
        self.pages["appendix"] = pdf.page_no()
        pdf.section_label = w.appendix
        y = pdf.get_y()
        self.icon_tile("table", pdf.l_margin, y, 13)
        pdf.set_xy(pdf.l_margin + 17, y + 1.5)
        self.font("Display", "B", 20)
        pdf.cell(0, 10, w.appendix, new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(y + 15)
        self.font("Sans", "", 9.5, MUTED)
        pdf.multi_cell(0, 4.8, w.appendix_lead, new_x="LMARGIN", new_y="NEXT", align="L")
        for t in self.r.appendix:
            self.table(t)

    def table(self, t: Table):
        """A table whose cells wrap instead of being cut, so no label is lost."""
        pdf = self.pdf
        self.heading("table", t.title, 11.5)
        widths = [x * pdf.epw / sum(t.widths) for x in t.widths]
        size, line_h, pad = 8.3, 3.9, 1.0

        def lines_of(text: str, width: float, style: str, cell_size: float) -> list[str]:
            pdf.set_font("Sans", style, cell_size)
            return pdf.multi_cell(width - 2 * pad, line_h, str(text), dry_run=True, output="LINES") or [""]

        def draw(row: list[str], header: bool, shade: bool):
            style = "B" if header else ""
            # A cell whose longest word is wider than its column (less the cell's own margins) is set a little smaller,
            # so it wraps between words, never inside one ("Desperdicio %", not "Desperd / icio %").
            sizes = [word_size(pdf, str(text), wd - 2 * pad - 2 * pdf.c_margin, style, size)
                     for text, wd in zip(row, widths, strict=True)]
            if header:  # the headings share one size, so none stands out smaller than its neighbours
                sizes = [min(sizes)] * len(sizes)
            wrapped = [lines_of(text, wd, style, s) for text, wd, s in zip(row, widths, sizes, strict=True)]
            h = max(len(x) for x in wrapped) * line_h + 2 * pad
            if pdf.get_y() + h > pdf.h - pdf.b_margin:
                pdf.add_page()
                if not header:
                    draw(t.columns, True, False)
            y = pdf.get_y()
            x = pdf.l_margin
            fill = BAND if header else ("FAFAF8" if shade else "FFFFFF")
            pdf.set_fill_color(*rgb(fill))
            pdf.set_draw_color(*rgb(BORDER))
            pdf.rect(x, y, sum(widths), h, style="DF")
            for k, (lines, wd) in enumerate(zip(wrapped, widths, strict=True)):
                self.font("Sans", style, sizes[k], INK)
                for j, text in enumerate(lines):
                    pdf.set_xy(x + pad, y + pad + j * line_h)
                    pdf.cell(wd - 2 * pad, line_h, text, align="R" if k in t.numeric else "L")
                x += wd
            pdf.set_y(y + h)

        self.room(16)
        draw(t.columns, True, False)
        for i, row in enumerate(t.rows):
            draw(row, False, i % 2 == 1)
        pdf.ln(2)


def _nice_step(raw: float) -> float:
    if raw <= 0:
        return 1
    import math
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _short(v: float) -> str:
    if v >= 1000:
        k = v / 1000
        return f"{k:g}k" if k == int(k) else f"{k:.1f}k"
    return f"{v:g}"


def render(report: Report) -> bytes:
    """Draw the report twice: the first pass learns the page of each section, so the cover can name it."""
    first = _Draw(report)
    first.cover()
    for n, s in enumerate(report.sections, start=1):
        first.section(n, s)
    first.math_pages()
    first.appendix()
    final = _Draw(report, first.pages)
    final.cover()
    for n, s in enumerate(report.sections, start=1):
        final.section(n, s)
    final.math_pages()
    final.appendix()
    return bytes(final.pdf.output())
