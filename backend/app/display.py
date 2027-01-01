"""A saved result as a reader sees it, in their language: the page, the PDF, the workbook and the CSV all read a result
through `localized`, so one thing has the same words on every surface.

Only what is shown changes: the stored result keeps its own text and every figure. A row's name the person typed, an
item or event name a configurator wrote and any other typed text stay as written; a shipped name (an event, an
example thread item, a color, a table) reads in Spanish when the stored name is the shipped English one; a warning
or a note reads from its code (words.py). A key an older result lacks is left as it is; nothing is recomputed.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from app import words

VALUE_NAMES = {
    "en": {"stitch class": "stitch class", "count per garment": "count per garment", "stitch density": "stitch density",
           "material thickness": "material thickness", "ratio path": "ratio from", "ratio": "ratio", "shares": "shares",
           "event": "event", "thread per event": "thread per event", "seam width": "seam width"},
    "es": {"stitch class": "clase de puntada", "count per garment": "veces por prenda",
           "stitch density": "densidad de puntada", "material thickness": "grosor del material",
           "ratio path": "razón desde", "ratio": "razón", "shares": "reparto", "event": "evento",
           "thread per event": "hilo por evento", "seam width": "ancho de costura"},
}
UNIT_WORDS = {"es": {"per garment": "por prenda", "garments": "prendas"}}
PATH_NAMES = {
    "en": {"parametric": "calculated from the stitch", "table": "thread maker's table", "measured": "measured",
           "event": "event library"},
    "es": {"parametric": "calculada de la puntada", "table": "tabla del fabricante de hilo", "measured": "medida",
           "event": "biblioteca de eventos"},
}
POSITION_WORDS = {"en": {"needle": "needle", "looper": "looper", "cover": "cover"},
                  "es": {"needle": "aguja", "looper": "looper", "cover": "cubierta"}}
# What a list entry's change reads as, where the run stores only a word for it.
CHANGE_WORDS = {"en": {"present": "in the list", "removed": "removed", "absent": "not in the list", "added": "added",
                       "changed": "changed", None: "blank", True: "yes", False: "no"},
                "es": {"present": "en la lista", "removed": "quitado", "absent": "no estaba en la lista",
                       "added": "agregado", "changed": "cambiado", None: "vacío", True: "sí", False: "no"}}
OPERATION = {"en": "Operation {row}", "es": "Operación {row}"}
_OPERATION = re.compile(r"^Operation (\d+)$")


def path_name(path: str, lang: str) -> str:
    return PATH_NAMES[lang].get(path, path)


def plain(value: Any) -> str:
    """A number as people read it: up to six decimals, trailing zeros dropped, no thousands separator."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    text = words.fixed(value, 6).rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def setting_value(value: Any, lang: str, path: str = "") -> str:
    """A setting's value as it reads in a list of changes: a number plainly, a shipped word or name in the reader's
    language, a ratio path in words, a group by how it changed; a name someone wrote as it is."""
    if isinstance(value, (bool, type(None))) or value in ("present", "removed", "absent", "added", "changed"):
        return CHANGE_WORDS[lang].get(value, str(value))
    if isinstance(value, (int, float)):
        return plain(value)
    if isinstance(value, str):
        if path.endswith("ratio_path.value") and value in PATH_NAMES[lang]:
            return PATH_NAMES[lang][value]
        return words.shipped(value, lang)
    return str(value)


def _typed_name(inputs: dict[str, Any] | None, row: int) -> bool:
    ops = (inputs or {}).get("operations")
    if not isinstance(ops, list) or not 0 < row <= len(ops) or not isinstance(ops[row - 1], dict):
        return True  # unknown: keep what was stored
    return bool(str(ops[row - 1].get("name") or "").strip())


def order_text(order: dict[str, Any], lang: str) -> dict[str, Any]:
    """An order's name, product and description in the reader's language where they are the shipped sample's own
    words (the sample fills them in the page's language); what a person typed stays as typed."""
    out = dict(order)
    for key in ("name", "product", "description"):
        if isinstance(out.get(key), str):
            out[key] = words.sample_text(out[key], lang)
    return out


def op_name(op: dict[str, Any], inputs: dict[str, Any] | None, lang: str) -> str:
    """A row's name: as the person typed it (the shipped sample's row names, which the page fills in, in the reader's
    language), or, where they typed none, the name the run gave it (an event's shipped name, "Operation 3") in the
    reader's language."""
    name = str(op.get("name", ""))
    if _typed_name(inputs, int(op.get("row", 0))):
        return words.sample_text(name, lang)
    m = _OPERATION.match(name)
    if m:
        return OPERATION[lang].format(row=m.group(1))
    return words.shipped(name, lang)


def localized(results: dict[str, Any], inputs: dict[str, Any] | None, lang: str) -> dict[str, Any]:
    """A copy of a result with its stored text in the reader's language. Every figure, id and code stays as stored."""
    r = copy.deepcopy(results)
    if isinstance(r.get("order"), dict):
        r["order"] = order_text(r["order"], lang)
    names: dict[int, str] = {}
    for op in r.get("operations", []):
        op["name"] = names[op.get("row")] = op_name(op, inputs, lang)
        codes = op.get("flag_codes") or [None] * len(op.get("flags", []))
        op["flags"] = [words.flag_text(code or flag, lang) for flag, code in zip(op.get("flags", []), codes)]
        for v in op.get("values", []):
            v["label"] = VALUE_NAMES[lang].get(v.get("name"), v.get("name"))
            if v.get("name") == "ratio path" and isinstance(v.get("value"), str):
                v["shown"] = path_name(v["value"], lang)
            elif v.get("name") == "event":
                v["shown"] = words.shipped(v.get("value"), lang)
            elif isinstance(v.get("value"), dict):
                v["shown"] = ", ".join(f"{POSITION_WORDS[lang].get(k, k)} {plain(x)}" for k, x in v["value"].items())
            else:
                v["shown"] = plain(v.get("value"))
            v["unit_shown"] = UNIT_WORDS.get(lang, {}).get(v.get("unit"), v.get("unit"))
            if v.get("note"):
                v["note"] = words.note_text(v["note"], lang)
            if v.get("table"):
                v["table"] = words.shipped(v["table"], lang)
    for line in r.get("items", []):
        line["name"] = words.shipped(line.get("name"), lang)
        line["color"] = words.shipped(line.get("color"), lang)
    for w in r.get("warnings", []):
        w["name"] = names.get(w.get("row"), words.shipped(w.get("name"), lang))
        w["flag"] = words.flag_text({"code": w["code"], "params": w.get("params", {})} if w.get("code") else w["flag"],
                                    lang)
    if "setting_names" in r:
        r["setting_names"] = {k: words.shipped(v, lang) for k, v in (r["setting_names"] or {}).items()}
    # How each change reads, beside the stored lists (which keep their shape): a number plainly, a shipped word in
    # the reader's language, a list entry's change in words.
    r["shown"] = {
        "differences": [{"default": setting_value(d.get("default"), lang, d.get("path", "")),
                         "used": setting_value(d.get("used"), lang, d.get("path", ""))}
                        for d in r.get("settings_differences", [])],
        "one_run": [setting_value(c.get("value"), lang, str(c.get("path", ""))) for c in r.get("one_run_changes", [])],
        "one_run_defaults": {p: setting_value(v, lang, p) for p, v in (r.get("one_run_defaults") or {}).items()},
    }
    return r
