"""The math behind every number (visual standard rule 16; conventions note v1.3, section 8).

Every result of a run is written as a named formula whose groups are all wrapped in parentheses (the outer and the
redundant ones too, every name and number in its own), so a reader never has to remember operator order. Each formula
is shown three ways from the same tree:

- on screen and in the PDF: plain-word names, then a line with this run's numbers in it and the result;
- in the XLSX: a live formula on code-style names, rounded the way the screen shows it;
- as plain text, for tests.

A result is worked out from the numbers as they are shown (rounded to their decimals), and the next formula uses that
shown result, so anyone can redo the chain by hand, line by line, and land on the same numbers. Each formula carries
the exact value the calculation produced, and the tests check that the two agree at the decimals shown.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app import shared_thread_math as sm
from app.words import rounded, shown_parts


# ---------------------------------------------------------------- the tree

@dataclass
class Q:
    """A named quantity: an input, a setting, a constant or an earlier result."""
    code: str
    label: str
    value: float
    decimals: int | None = None
    src: str = ""  # where an input comes from: "input:<name>", "setting:<name>" or "list"


@dataclass
class Term:
    kind: str  # "q", "group", "fn"
    op: str = ""
    terms: list = field(default_factory=list)
    q: Q | None = None
    places: int = 0  # for "toPlaces": the decimals a figure is shown at


def _leaf(x) -> Term:
    if isinstance(x, Term):
        return x
    if isinstance(x, Q):
        return Term("q", q=x)
    raise TypeError(x)


def _group(op: str, terms) -> Term:
    if len(terms) < 2:
        raise ValueError(f"A {op} group needs two terms or more")
    return Term("group", op=op, terms=[_leaf(t) for t in terms])


def add(*t): return _group("+", t)
def sub(a, b): return _group("−", (a, b))
def mul(*t): return _group("×", t)
def div(a, b): return _group("÷", (a, b))
def round_up(t): return Term("fn", op="roundUp", terms=[_leaf(t)])
def larger(*t): return Term("fn", op="larger", terms=[_leaf(x) for x in t])
def to_places(t, places): return Term("fn", op="toPlaces", terms=[_leaf(t)], places=places)


def shown(value: float, decimals: int | None) -> float:
    """A figure at its shown decimals, rounded half-up as every surface rounds (words.rounded)."""
    return value if decimals is None else rounded(value, decimals)


def show_number(value: float, decimals: int | None = None) -> str:
    """As the page's showNumber: rounded to its decimals, no thousands separator, no trailing zeros."""
    if not math.isfinite(value):
        return "—"
    v = shown(value, decimals)
    if float(v).is_integer():
        return str(int(v))
    text = f"{v:.{decimals if decimals is not None else 10}f}".rstrip("0").rstrip(".")
    return text


def evaluate(term: Term) -> float:
    """The term at full precision: each quantity's own value, never its rounded display, so a chain of formulas lands
    on exactly what the calculation produced and every surface (page, table, PDF, workbook) shows the same digits."""
    if term.kind == "q":
        return term.q.value
    values = [evaluate(t) for t in term.terms]
    if term.kind == "fn":
        if term.op == "roundUp":
            return float(math.ceil(values[0] - 1e-9))
        if term.op == "toPlaces":
            return rounded(values[0], term.places)
        return max(values) if term.op == "larger" else min(values)
    if term.op == "+":
        return sum(values)
    if term.op == "−":
        return values[0] - sum(values[1:])
    if term.op == "×":
        out = 1.0
        for v in values:
            out *= v
        return out
    out = values[0]
    for v in values[1:]:
        out /= v
    return out


FN_WORDS = {
    "en": {"roundUp": "round up of", "larger": "larger of", "toPlaces": "rounded to {n} decimals of"},
    "es": {"roundUp": "redondeo hacia arriba de", "larger": "el mayor de", "toPlaces": "redondeo a {n} decimales de"},
}


def _render(term: Term, lang: str, numbers: bool) -> list[dict]:
    if term.kind == "q":
        q = term.q
        return [{"type": "text", "text": "("},
                {"type": "number", "text": show_number(q.value, q.decimals)} if numbers else {"type": "name", "text": q.label},
                {"type": "text", "text": ")"}]
    inner = [_render(t, lang, numbers) for t in term.terms]
    joiner = {"type": "text", "text": f" {term.op} " if term.kind == "group" else ", "}
    fn = FN_WORDS[lang][term.op].format(n=term.places) if term.kind == "fn" else ""
    parts: list[dict] = [{"type": "text", "text": f"{fn} (" if term.kind == "fn" else "("}]
    for i, p in enumerate(inner):
        if i:
            parts.append(dict(joiner))
        parts.extend(p)
    parts.append({"type": "text", "text": ")"})
    return parts


def _merge(parts: list[dict]) -> list[dict]:
    out: list[dict] = []
    for p in parts:
        if out and out[-1]["type"] == "text" and p["type"] == "text":
            out[-1] = {"type": "text", "text": out[-1]["text"] + p["text"]}
        else:
            out.append(dict(p))
    return out


XL_OPS = {"+": "+", "−": "-", "×": "*", "÷": "/"}


def excel(term: Term, names: dict[str, str]) -> str:
    """The same tree as a spreadsheet formula. A quantity with a code in `names` is a reference to that named cell;
    any other quantity is a constant written as its number."""
    if term.kind == "q":
        q = term.q
        return f"({names[q.code]})" if q.code in names else f"({show_number(q.value, q.decimals)})"
    inner = [excel(t, names) for t in term.terms]
    if term.kind == "fn":
        if term.op == "roundUp":
            return f"ROUNDUP(ROUND({inner[0]},9),0)"
        if term.op == "toPlaces":
            return f"ROUND({inner[0]},{term.places})"
        return f"MAX({','.join(inner)})"
    return "(" + XL_OPS[term.op].join(inner) + ")"


@dataclass
class Formula:
    code: str
    label: str
    term: Term
    decimals: int | None
    unit: str
    exact: float  # what the calculation itself produced, before any rounding
    value: float = 0.0
    computed: float = 0.0  # the formula worked out at full precision; tests hold it equal to `exact`

    def __post_init__(self):
        # The value carried on is the calculation's own, at full precision; decimals are for display only.
        self.computed = evaluate(self.term)
        self.value = self.exact if self.exact is not None and math.isfinite(self.exact) else self.computed

    @property
    def result(self) -> Q:
        return Q(self.code, self.label, self.value, self.decimals)

    def parts(self, lang: str) -> dict:
        return {
            "code": self.code,
            "formula": _merge([{"type": "name", "text": self.label}, {"type": "text", "text": " = "},
                               *_render(self.term, lang, False)]),
            "values": _merge([{"type": "text", "text": "= "}, *_render(self.term, lang, True),
                              {"type": "text", "text": " = "},
                              {"type": "number", "text": show_number(self.value, self.decimals)}]),
            "unit": self.unit,
            "value": self.value,
            "decimals": self.decimals,
            "exact": self.exact,
        }


def as_text(parts: list[dict]) -> str:
    return "".join(p["text"] for p in parts)



def coefficient_term(b: Builder, row: dict, cls: str, t_q: Term, s_q: Term, sfx: str, cs: str) -> Term:
    """A class's thread per seam length from its coefficients. With a thickness part T (SPEC, *The thickness term*):
    A + (((B − T) + (T × t)) ÷ s); without one, all of B follows the thickness: A + (B × (t ÷ s))."""
    a = b.q("coef_a", row["A"], None, sfx, cs, src="table:coefficients", cls=cls)
    coef_b = b.q("coef_b", row["B"], None, sfx, cs, src="table:coefficients", cls=cls)
    if "T" not in row:
        return add(a, mul(coef_b, div(t_q, s_q)))
    coef_t = b.q("coef_t", row["T"], None, sfx, cs, src="table:coefficients", cls=cls)
    return add(a, div(add(sub(coef_b, coef_t), mul(coef_t, t_q)), s_q))


def leaf(q: Q) -> Term:
    """One quantity on its own, for a result that is a single looked-up or typed value."""
    return _leaf(q)


# ---------------------------------------------------------------- the words

# Plain-word names (English, Spanish). Code-style names are the keys.
N = {
    # constants
    "mm_per_in": ("mm per in", "mm por in"),
    "mm_per_cm": ("mm per cm", "mm por cm"),
    "m_per_unit": ("m per {u}", "m por {u}"),
    "pct": ("Percent", "Por ciento"),
    "one": ("One", "Uno"),
    "m_per_yd": ("m per yd", "m por yd"),
    # tex is grams per 1,000 m, so grams = metres × tex ÷ 1,000 m
    "m_per_tex_g": ("Length tex is weighed over (m)", "Largo sobre el que se pesa el tex (m)"),
    "g_per_lb": ("g per lb", "g por lb"),
    # a seam
    "length_typed": ("Seam length ({u})", "Largo de la costura ({u})"),
    "length_m": ("Seam length (m)", "Largo de la costura (m)"),
    "count": ("Count per garment", "Veces por prenda"),
    "spi": ("Stitches per inch", "Puntadas por pulgada"),
    "spc": ("Stitches per cm", "Puntadas por cm"),
    "s_mm": ("Stitch length (mm)", "Largo de puntada (mm)"),
    "t_typed": ("Material thickness (in)", "Grosor del material (in)"),
    "t_mm": ("Material thickness (mm)", "Grosor del material (mm)"),
    "coef_a": ("Coefficient A, class {cls}", "Coeficiente A, clase {cls}"),
    "coef_b": ("Coefficient B, class {cls}", "Coeficiente B, clase {cls}"),
    "coef_t": ("Thickness part of B, class {cls}", "Parte de B que sigue el grosor, clase {cls}"),
    "ratio_part": ("Thread per seam length, class {cls}", "Hilo por largo de costura, clase {cls}"),
    "factor": ("Safety-stitch factor", "Factor de puntada de seguridad"),
    "ratio": ("Thread per seam length", "Hilo por largo de costura"),
    "ratio_table": ("Thread per seam length, from the {table} table", "Hilo por largo de costura, de la tabla {table}"),
    "ratio_measured": ("Thread per seam length, measured", "Hilo por largo de costura, medido"),
    "ratio_library": ("Thread per seam length, approved measurement", "Hilo por largo de costura, medición aprobada"),
    "sample_m": ("Sample seam length (m)", "Largo de la muestra (m)"),
    "unravel_m": ("Unraveled {pos} thread (m)", "Hilo de {pos} desenhebrado (m)"),
    "sewn_m": ("Seam length sewn (m)", "Largo cosido (m)"),
    "grams": ("{pos} thread used (g)", "Hilo de {pos} usado (g)"),
    "tex": ("{pos} thread tex", "Tex del hilo de {pos}"),
    "weighed_m": ("{pos} thread, weighed (m)", "Hilo de {pos}, pesado (m)"),
    "seam_m": ("Thread for this seam (m)", "Hilo de esta costura (m)"),
    "share_needle": ("Needle share (%)", "Parte de aguja (%)"),
    "share_looper": ("Looper share (%)", "Parte de looper (%)"),
    "share_cover": ("Looper and cover share (%)", "Parte de looper y cubierta (%)"),
    "share_bobbin": ("Bobbin share (%)", "Parte de bobina (%)"),
    "share_part": ("{pos} share, class {cls} (%)", "Parte de {pos}, clase {cls} (%)"),
    "needle_m": ("Needle thread (m)", "Hilo de aguja (m)"),
    "looper_m": ("Looper thread (m)", "Hilo de looper (m)"),
    "cover_m": ("Looper and cover thread (m)", "Hilo de looper y cubierta (m)"),
    "bobbin_m": ("Bobbin thread (m)", "Hilo de bobina (m)"),
    # an event
    "event_m": ("Thread per event (m)", "Hilo por evento (m)"),
    "events": ("Events per garment", "Eventos por prenda"),
    "events_m": ("Thread for these events (m)", "Hilo de estos eventos (m)"),
    # a thread item
    "net_m": ("Net thread per garment (m)", "Hilo neto por prenda (m)"),
    "weighed_total_m": ("Weighed thread per garment (m)", "Hilo pesado por prenda (m)"),
    "waste": ("Waste (%)", "Desperdicio (%)"),
    "garment_m": ("Thread per garment (m)", "Hilo por prenda (m)"),
    "garment_yd": ("Thread per garment (yd)", "Hilo por prenda (yd)"),
    "garment_g": ("Thread per garment by weight (g)", "Hilo por prenda en peso (g)"),
    "garment_lb": ("Thread per garment by weight (lb)", "Hilo por prenda en peso (lb)"),
    "quantity": ("Order quantity (garments)", "Cantidad de la orden (prendas)"),
    "order_m": ("Thread per order (m)", "Hilo por orden (m)"),
    "order_yd": ("Thread per order (yd)", "Hilo por orden (yd)"),
    "item_tex": ("Thread tex", "Tex del hilo"),
    "order_g": ("Thread per order (g)", "Hilo por orden (g)"),
    "order_lb": ("Thread per order (lb)", "Hilo por orden (lb)"),
    "cone_m": ("Cone length (m)", "Largo del cono (m)"),
    "cones_exact": ("Cones, exact", "Conos, exacto"),
    "cones_up": ("Cones to buy", "Conos a comprar"),
    # the whole garment
    "total_garment": ("Thread per garment, all items ({u})", "Hilo por prenda, todos los hilos ({u})"),
    "total_garment_weight": ("Thread per garment by weight, all items ({u})",
                             "Hilo por prenda en peso, todos los hilos ({u})"),
    "total_cones": ("Cones to buy, all items", "Conos a comprar, todos los hilos"),
    "weight_shown": ("Thread per garment by weight, as the answer shows it ({u})",
                     "Hilo por prenda en peso, como lo muestra la respuesta ({u})"),
    "total_weight_shown": ("Thread per garment by weight, all items, from the items as shown ({u})",
                           "Hilo por prenda en peso, todos los hilos, de los hilos como se muestran ({u})"),
    "place_step": ("One unit in the last decimal shown", "Una unidad en el último decimal mostrado"),
    # cost
    "cone_price": ("Cone price", "Precio del cono"),
    "cost_m": ("Cost per m", "Costo por m"),
    "cost_garment": ("Thread cost per garment", "Costo de hilo por prenda"),
    "cost_order": ("Thread cost per order", "Costo de hilo por orden"),
    "cost_cones": ("Cost of the cones to buy", "Costo de los conos a comprar"),
    "total_cost_garment": ("Thread cost per garment, all items", "Costo de hilo por prenda, todos los hilos"),
    "total_cost_cones": ("Cost of the cones to buy, all items", "Costo de los conos a comprar, todos los hilos"),
}

POS = {"needle": ("Needle", "aguja"), "looper": ("Looper", "looper")}
POS_LOWER = {"needle": ("needle", "aguja"), "looper": ("looper", "looper")}

UNITS = {
    "m": ("m", "m"), "yd": ("yd", "yd"), "g": ("g", "g"), "lb": ("lb", "lb"), "mm": ("mm", "mm"),
    "cones": ("cones", "conos"), "ratio": ("m per m of seam", "m por m de costura"), "%": ("%", "%"), "": ("", ""),
}

STEPS = {
    "seam": ("Row {row}: {name}, class {cls}", "Fila {row}: {name}, clase {cls}"),
    "event": ("Row {row}: {name}", "Fila {row}: {name}"),
    "item": ("Thread item: {name}", "Hilo: {name}"),
    "total": ("All thread items together", "Todos los hilos juntos"),
    "shown": ("The thread items as the answer shows them", "Los hilos como los muestra la respuesta"),
    "cost": ("Thread cost", "Costo de hilo"),
}


class Builder:
    """Collects the steps of one run. Each quantity gets a code-style name; `cs` keeps one row's or one item's
    names apart from the next."""

    def __init__(self, lang: str):
        self.lang = lang
        self.i = 0 if lang == "en" else 1
        self.steps: list[dict] = []
        self.inputs: dict[str, Q] = {}

    def name(self, key: str, suffix: str = "", **fill) -> str:
        base = N[key][self.i].format(**fill) if fill else N[key][self.i]
        if not suffix:
            return base
        # "Thread per garment (m)" + "Item 2" -> "Thread per garment, Item 2 (m)"
        if base.endswith(")") and " (" in base:
            head, tail = base.rsplit(" (", 1)
            return f"{head}, {suffix} ({tail}"
        return f"{base}, {suffix}"

    def q(self, key: str, value: float, decimals: int | None = None, suffix: str = "", cs: str = "",
          constant: bool = False, src: str = "", **fill) -> Q:
        quantity = Q(key + cs, self.name(key, suffix, **fill), float(value), decimals, src)
        if not constant:
            self.inputs.setdefault(quantity.code, quantity)
        return quantity

    def f(self, key: str, term: Term, decimals: int | None, unit: str, exact: float, suffix: str = "",
          cs: str = "", **fill) -> Formula:
        return Formula(key + cs, self.name(key, suffix, **fill), term, decimals, UNITS[unit][self.i], exact)

    def step(self, key: str, title: str, formulas: list[Formula], result: Formula, ref: str = ""):
        self.steps.append({"key": key, "title": title, "formulas": formulas, "result": result, "ref": ref})


def _sum(terms: list) -> Term:
    return add(*terms) if len(terms) > 1 else _leaf(terms[0])


ITEM_KEYS = ("item", "name", "net_m", "weighed_m", "waste_percent", "per_garment_m", "per_garment_yd", "tex",
             "per_garment_g", "per_garment_lb", "per_order_m", "per_order_yd", "per_order_g", "per_order_lb",
             "cone_length_m", "cones_exact", "cones_to_buy")


def recorded(results: dict) -> bool:
    """Whether a result holds every figure its math is written from: each row's basis (a result saved before Dec 19
    has none) and each thread item's figures."""
    ops, items = results.get("operations") or [], results.get("items") or []
    return bool(ops) and bool(items) and all(op.get("basis") for op in ops) and \
        all(all(k in line for k in ITEM_KEYS) for line in items) and "order" in results and \
        "quantity" in results["order"]


def build(results: dict, lang: str, units: str, shows_costs: bool) -> Builder:
    """Every result of one run as named formulas, in the order the calculation works them out: each row, each thread
    item, all items together, then the cost (PowerUser and Admin only)."""
    us = units != "metric"
    b = Builder(lang)
    i = b.i
    if not recorded(results):
        # A result saved before the math view, or one that lacks a figure the math needs: no math is written rather
        # than one that is partial or worked out again (the page and the reports say it was not recorded).
        return b

    def C(key: str, v: float, **fill) -> Q:  # a constant, written as its number
        return b.q(key, v, constant=True, **fill)

    PCT, ONE = C("pct", 100), C("one", 1)

    # Each position of each row lands on a thread item; these collect, per item, the parts that feed it.
    parts: dict[str, list[Q]] = {}
    weighed: dict[str, list[Q]] = {}
    exact_parts: dict[str, float] = {}

    for op in results["operations"]:
        basis = op.get("basis") or {}
        if not basis:
            continue  # a result saved before the math view: nothing to write out
        r = op["row"]
        cs = f"_r{r}"
        sfx = {"en": f"row {r}", "es": f"fila {r}"}[lang]
        fs: list[Formula] = []
        if op["kind"] == "event":
            per = b.q("event_m", basis["value_m"], None, sfx, cs, src=f"list:event:{r}")
            count = b.q("events", basis["count"], None, sfx, cs, src=f"input:count:{r}")
            total = b.f("events_m", mul(per, count), 4, "m", op["net_m"], sfx, cs)
            fs.append(total)
            shares = {"needle": op["positions"]["needle"], "looper": op["positions"]["looper"]}
            split = [("needle", "share_needle", "needle_m"), ("looper", "share_bobbin", "bobbin_m")]
            share_values = {p: (op["positions"][p] / op["net_m"] * 100 if op["net_m"] else 0) for p in shares}
            src_total = total
        else:
            # Stitch length and thickness in mm
            if basis["density_unit"] == "SPI":
                dens = b.q("spi", basis["density"], None, sfx, cs, src=f"input:density:{r}")
                s_mm = b.f("s_mm", div(C("mm_per_in", sm.MM_PER_INCH), dens), 6, "mm", basis["s_mm"], sfx, cs)
            else:
                dens = b.q("spc", basis["density"], None, sfx, cs, src=f"input:density:{r}")
                s_mm = b.f("s_mm", div(C("mm_per_cm", 10), dens), 6, "mm", basis["s_mm"], sfx, cs)
            if basis["thickness_unit"] == "in":
                t_in = b.q("t_typed", basis["thickness"], None, sfx, cs, src=f"input:thickness:{r}")
                t_mm = b.f("t_mm", mul(t_in, C("mm_per_in", sm.MM_PER_INCH)), 6, "mm", basis["t_mm"], sfx, cs)
                t_q = t_mm.result
                fs += [s_mm, t_mm]
            else:
                t_q = b.q("t_mm", basis["thickness"], None, sfx, cs, src=f"input:thickness:{r}")
                fs.append(s_mm)
            kind = basis.get("ratio_kind")
            if kind == "parametric":
                cls = op["stitch_class"]
                ratio = b.f("ratio", coefficient_term(b, basis, cls, t_q, s_mm.result, sfx, cs),
                            4, "ratio", op["ratio"], sfx, cs)
                fs.append(ratio)
            elif kind == "safety":
                part_rs = []
                for p in basis["parts"]:
                    pc = f"{cs}_{p['class']}"
                    pr = b.f("ratio_part", coefficient_term(b, p, p["class"], t_q, s_mm.result, sfx, pc),
                             6, "ratio", p["ratio"], sfx, pc, cls=p["class"])
                    fs.append(pr)
                    part_rs.append((p, pr))
                parts_sum = add(*[pr.result for _, pr in part_rs])
                # The published method adds the two parts; a factor shows only when a configurator set one.
                term = parts_sum if basis["factor"] == 1 else \
                    mul(parts_sum, b.q("factor", basis["factor"], None, sfx, cs, src="table:safety"))
                ratio = b.f("ratio", term, 4, "ratio", op["ratio"], sfx, cs)
                fs.append(ratio)
            elif kind == "table":
                ratio = b.f("ratio_table", leaf(b.q("ratio_table", op["ratio"], None, sfx, cs + "_t",
                                                    src="table:ratio", table=basis["table"])),
                            4, "ratio", op["ratio"], sfx, cs, table=basis["table"])
                fs.append(ratio)
            elif kind in ("measured_ratio", "library"):
                key = "ratio_measured" if kind == "measured_ratio" else "ratio_library"
                ratio = b.f(key, leaf(b.q(key, op["ratio"], None, sfx, cs + "_t", src=f"input:measured:{r}")),
                            4, "ratio", op["ratio"], sfx, cs)
                fs.append(ratio)
            elif kind == "unravel":
                lengths = [b.q("unravel_m", v, None, sfx, f"{cs}_{p}", src=f"input:measured:{r}", pos=POS_LOWER[p][i])
                           for p, v in basis["lengths_m"].items()]
                ratio = b.f("ratio_measured", div(_sum(lengths), b.q("sample_m", basis["sample_m"], None, sfx, cs,
                                                                     src=f"input:measured:{r}")),
                            4, "ratio", op["ratio"], sfx, cs)
                fs.append(ratio)
            elif kind == "weighing":
                metres = []
                for p, g in basis["grams"].items():
                    pc = f"{cs}_{p}"
                    m = b.f("weighed_m", div(mul(b.q("grams", g, None, sfx, pc, src=f"input:measured:{r}", pos=POS[p][i]),
                                                 C("m_per_tex_g", 1000)),
                                             b.q("tex", basis["tex"][p], None, sfx, pc, src="list:catalog", pos=POS[p][i])),
                            6, "m", basis["meters"][p], sfx, pc, pos=POS[p][i])
                    fs.append(m)
                    metres.append(m.result)
                ratio = b.f("ratio_measured", div(_sum(metres), b.q("sewn_m", basis["sewn_m"], None, sfx, cs,
                                                                    src=f"input:measured:{r}")),
                            4, "ratio", op["ratio"], sfx, cs)
                fs.append(ratio)
            else:
                continue
            # Seam length in m, then thread for the seam
            if basis["length_unit"] == "m":
                length = b.q("length_m", basis["length_value"], None, sfx, cs, src=f"input:length:{r}")
            else:
                typed = b.q("length_typed", basis["length_value"], None, sfx, cs + "_typed", src=f"input:length:{r}",
                            u=basis["length_unit"])
                lm = b.f("length_m", mul(typed, C("m_per_unit", sm.METERS_PER_UNIT[basis["length_unit"]],
                                                  u=basis["length_unit"])), 6, "m", basis["length_m"], sfx, cs)
                fs.append(lm)
                length = lm.result
            count = b.q("count", basis["count"], None, sfx, cs, src=f"input:count:{r}")
            seam = b.f("seam_m", mul(length, count, ratio.result), 4, "m", op["net_m"], sfx, cs)
            fs.append(seam)
            src_total = seam
            if op["positions"]["cover"]:
                second = ("looper", "share_cover", "cover_m")
            elif str(op["stitch_class"]).startswith("3"):
                second = ("looper", "share_bobbin", "bobbin_m")
            else:
                second = ("looper", "share_looper", "looper_m")
            split = [("needle", "share_needle", "needle_m"), second]
            share_values = {p: (op["positions"][p] + (op["positions"]["cover"] if p == "looper" else 0))
                            / op["net_m"] * 100 if op["net_m"] else 0 for p in ("needle", "looper")}
        # The parts of this row, by position, each feeding its thread item
        for pos, share_key, part_key in split:
            exact_part = op["positions"][pos] + (op["positions"]["cover"] if pos == "looper" else 0)
            if exact_part == 0:
                continue
            share = b.q(share_key, share_values[pos], 6, sfx, cs, src="table:shares")
            part = b.f(part_key, mul(src_total.result, div(share, PCT)), 4, "m", exact_part, sfx, cs)
            fs.append(part)
            item = op["items"]["needle" if pos == "needle" else "looper"]
            (weighed if op.get("weighed") else parts).setdefault(item, []).append(part.result)
            exact_parts[item] = exact_parts.get(item, 0) + exact_part
        title = STEPS["event" if op["kind"] == "event" else "seam"][i].format(row=r, name=op["name"],
                                                                                cls=op["stitch_class"] or "")
        b.step(op["kind"], title, fs, src_total, ref=f"row:{r}")

    # Each thread item: net, waste once, per garment and per order, weight and cones
    qty = b.q("quantity", results["order"]["quantity"], None, src="input:quantity")
    garment_terms, weight_terms, cone_results, cost_g_terms, cost_c_terms = [], [], [], [], []
    for k, line in enumerate(results["items"], start=1):
        cs = f"_i{k}"
        sfx = line["name"]
        fs = []
        item_id = line["item"]
        terms: list[Term | Q] = []
        if parts.get(item_id):
            net = b.f("net_m", _sum(parts[item_id]), 4, "m", line["net_m"], sfx, cs)
            fs.append(net)
            waste = b.q("waste", line["waste_percent"], None, sfx, cs, src=f"list:catalog:{item_id}")
            terms.append(mul(net.result, add(ONE, div(waste, PCT))))
        if weighed.get(item_id):
            wsum = b.f("weighed_total_m", _sum(weighed[item_id]), 6, "m", line["weighed_m"], sfx, cs)
            fs.append(wsum)
            terms.append(wsum.result)
        garment = b.f("garment_m", add(*terms) if len(terms) > 1 else _leaf(terms[0]), 4, "m", line["per_garment_m"],
                      sfx, cs)
        fs.append(garment)
        if us:
            gy = b.f("garment_yd", div(garment.result, C("m_per_yd", sm.METERS_PER_YARD)), 4, "yd",
                     line["per_garment_yd"], sfx, cs)
            fs.append(gy)
            garment_terms.append(gy.result)
        else:
            garment_terms.append(garment.result)
        # The BOM figure: the garment's thread by weight, from the item's tex (grams per 1,000 m).
        tex = b.q("item_tex", line["tex"], None, sfx, cs, src=f"list:catalog:{item_id}")
        garment_g = b.f("garment_g", div(mul(garment.result, tex), C("m_per_tex_g", 1000)), 3, "g",
                        line["per_garment_g"], sfx, cs)
        fs.append(garment_g)
        if us:
            garment_lb = b.f("garment_lb", div(garment_g.result, C("g_per_lb", sm.GRAMS_PER_POUND)), 5, "lb",
                             line["per_garment_lb"], sfx, cs)
            fs.append(garment_lb)
            weight_terms.append(garment_lb.result)
        else:
            weight_terms.append(garment_g.result)
        order = b.f("order_m", mul(garment.result, qty), 2, "m", line["per_order_m"], sfx, cs)
        fs.append(order)
        if us:
            fs.append(b.f("order_yd", div(order.result, C("m_per_yd", sm.METERS_PER_YARD)), 2, "yd",
                          line["per_order_yd"], sfx, cs))
        grams = b.f("order_g", div(mul(order.result, tex), C("m_per_tex_g", 1000)), 4, "g", line["per_order_g"], sfx,
                    cs)
        fs.append(grams)
        if us:
            fs.append(b.f("order_lb", div(grams.result, C("g_per_lb", sm.GRAMS_PER_POUND)), 4, "lb",
                          line["per_order_lb"], sfx, cs))
        cone_m = b.q("cone_m", line["cone_length_m"], None, sfx, cs, src=f"list:catalog:{item_id}")
        exact = b.f("cones_exact", div(order.result, cone_m), 6, "cones", line["cones_exact"], sfx, cs)
        up = b.f("cones_up", round_up(exact.result), 0, "cones", line["cones_to_buy"], sfx, cs)
        fs += [exact, up]
        cone_results.append(up.result)
        b.step("item", STEPS["item"][i].format(name=line["name"]), fs, gy if us else garment, ref=f"item:{item_id}")
        if shows_costs and line.get("cost"):
            price = b.q("cone_price", line["cost"]["cone_price"], None, sfx, cs, src=f"list:catalog:{item_id}")
            per_m = b.f("cost_m", div(price, cone_m), 6, "", line["cost"]["per_m"], sfx, cs)
            cg = b.f("cost_garment", mul(garment.result, per_m.result), 4, "", line["cost"]["per_garment"], sfx, cs)
            co = b.f("cost_order", mul(order.result, per_m.result), 2, "", line["cost"]["per_order"], sfx, cs)
            cc = b.f("cost_cones", mul(up.result, price), 2, "", line["cost"]["cones_to_buy"], sfx, cs)
            cost_g_terms.append(cg.result)
            cost_c_terms.append(cc.result)
            b.steps[-1].setdefault("cost", []).extend([per_m, cg, co, cc])

    # All items together: the answer the page leads with
    total_unit = "yd" if us else "m"
    total_exact = sum(line["per_garment_yd" if us else "per_garment_m"] for line in results["items"])
    weight_unit = "lb" if us else "g"
    weight_exact = sum(line["per_garment_lb" if us else "per_garment_g"] for line in results["items"])
    weight = b.f("total_garment_weight", _sum(weight_terms), 5 if us else 3, weight_unit, weight_exact, u=weight_unit)
    total = b.f("total_garment", _sum(garment_terms), 4, total_unit, total_exact, u=total_unit)
    cones = b.f("total_cones", _sum(cone_results), 0, "cones", sum(line["cones_to_buy"] for line in results["items"]))
    b.step("total", STEPS["total"][i], [weight, total, cones], weight)

    # The thread items as the answer shows them, so its lines add up to its total as shown (words.shown_parts): each
    # item's weight rounded, plus or minus one unit in the last decimal where the largest-remainder rule moves it.
    places = 5 if us else 3
    if len(weight_terms) > 1:
        cut = shown_parts(weight_exact, [w.value for w in weight_terms], places)
        unit_step = C("place_step", 10 ** -places)
        shown_fs = []
        for k, (w, value) in enumerate(zip(weight_terms, cut, strict=True), start=1):
            base = to_places(w, places)
            moved = round((value - rounded(w.value, places)) / 10 ** -places)
            term = add(base, unit_step) if moved > 0 else sub(base, unit_step) if moved < 0 else base
            shown_fs.append(b.f("weight_shown", term, places, weight_unit, value, results["items"][k - 1]["name"],
                                f"_i{k}", u=weight_unit))
        back = b.f("total_weight_shown", _sum([f.result for f in shown_fs]), places, weight_unit,
                   rounded(weight_exact, places), u=weight_unit)
        b.step("shown", STEPS["shown"][i], [*shown_fs, back], back)

    # The cost, from each item's lines, kept as its own step
    if shows_costs and cost_g_terms:
        fs = [f for s in b.steps if s.get("cost") for f in s["cost"]]
        tg = b.f("total_cost_garment", _sum(cost_g_terms), 4, "",
                 sum(line["cost"]["per_garment"] for line in results["items"] if line.get("cost")))
        tc = b.f("total_cost_cones", _sum(cost_c_terms), 2, "",
                 sum(line["cost"]["cones_to_buy"] for line in results["items"] if line.get("cost")))
        b.step("cost", STEPS["cost"][i], fs + [tg, tc], tc)
    for s in b.steps:
        s.pop("cost", None)
    return b


def steps(results: dict, lang: str, units: str, shows_costs: bool) -> list[dict]:
    """The steps as the page and the PDF show them."""
    b = build(results, lang, units, shows_costs)
    return [{
        "key": s["key"], "title": s["title"], "ref": s["ref"],
        "result": f'{show_number(s["result"].value, s["result"].decimals)} {s["result"].unit}'.strip(),
        "formulas": [f.parts(lang) for f in s["formulas"]],
    } for s in b.steps]
