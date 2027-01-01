"""The words the backend shows that do not come from a fixed label: how a number is rounded for display, the problems
a refused request names, and the text a result or a settings version stores, read in the reader's language.

Rounding: every shown number rounds half-up on its decimal value read to 15 significant digits, the way the page (its
`shown`, lib/units.ts) and a spreadsheet round, so 22.985 shows 22.99 on every surface. No figure is rounded inside
the calculation's chain: only the cone count to buy rounds up, and only what is shown rounds half-up.

Stored text: a result keeps each warning as a code and its parameters (`flag_codes`), and a settings version keeps a
shipped note as a code; both are written in the reader's language when read. A result or a version saved before the
codes holds English sentences: one that matches a wording this app shipped reads as that code, so it translates too;
text a person typed stays as typed. A shipped name inside the settings (an event, the example thread items, a color,
a table) reads in Spanish on the Spanish page and reports when the stored name is the shipped English name; the name
stored is never changed (shipped_es.json, the same map as frontend/src/locales/shipped.es.json).
"""

from __future__ import annotations

import json
import math
import re
import string
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

# ----------------------------------------------------------------------------------------------- rounding


def rounded(value: float, decimals: int) -> float:
    """Rounded the way the page and a spreadsheet round: the value read to 15 significant digits, then halves away
    from zero (22.985 -> 22.99, 0.125 -> 0.13, 1.005 -> 1.01)."""
    if value is None or not math.isfinite(value):
        return value
    exact = Decimal(f"{value:.15g}")
    return float(exact.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP))


def fixed(value: float, decimals: int, grouping: bool = False) -> str:
    """A number at exactly `decimals` places, rounded half-up as above; with grouping, thousands carry a comma."""
    if value is None or not math.isfinite(value):
        return "—"
    exact = Decimal(f"{value:.15g}").quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    if exact == 0:
        exact = abs(exact)  # never "-0.00"
    return f"{exact:,.{decimals}f}" if grouping else f"{exact:.{decimals}f}"


def shown_parts(total: float, parts: list[float], places: int) -> list[float]:
    """Parts of a total, shown so they add up to the total as shown: each part is rounded, and the units in the last
    place that the rounded parts miss go one each to the parts whose rounding moved them furthest the other way
    (largest remainder; ties go to the earlier part). Only what is shown changes, never a figure."""
    step = 10 ** -places
    shown = [rounded(p, places) for p in parts]
    missing = round((rounded(total, places) - sum(shown)) / step)
    order = sorted(range(len(parts)), key=lambda k: (parts[k] - shown[k]) * (1 if missing > 0 else -1), reverse=True)
    for k in order[:abs(missing)]:
        shown[k] = round(shown[k] + step * (1 if missing > 0 else -1), places)
    return shown


# ----------------------------------------------------------------------------------------------- shipped names

SHIPPED_ES: dict[str, str] = json.loads((Path(__file__).resolve().parent / "shipped_es.json").read_text())


_UNTITLED = re.compile(r"^Operation (\d+)$")


def shipped(text: Any, lang: str) -> Any:
    """A shipped name or note in the reader's language when the stored text is the shipped English one; anything else
    (a name a person typed, a code, a number) as it is."""
    if lang != "es" or not isinstance(text, str):
        return text
    untitled = _UNTITLED.match(text)  # the name a run gives a row nobody named, kept by an approved measured ratio
    return f"Operación {untitled.group(1)}" if untitled else SHIPPED_ES.get(text, text)


# The shipped sample order's own words (frontend/src/locales/en.json and es.json › sample, held equal by a test): the
# page fills them in its language when the sample is loaded, so a result saved from the English page reads in Spanish
# on the Spanish page. Any other text a person typed stays as typed.
SAMPLE_ES: dict[str, str] = {
    "Denim test seams": "Costuras de prueba en mezclilla",
    "Denim jeans, sample style": "Pantalón de mezclilla, estilo de muestra",
    "Made-up sample: over-edge and safety stitches on denim":
        "Muestra inventada: sobrehilado y puntada de seguridad en mezclilla",
    "Over-edge, 2 threads": "Sobrehilado, 2 hilos",
    "Over-edge, 3 threads": "Sobrehilado, 3 hilos",
    "Over-edge, 4 threads": "Sobrehilado, 4 hilos",
    "Safety stitch, 5 threads": "Puntada de seguridad, 5 hilos",
}
# The sample's description as an earlier version shipped it (git history of en.json), read as today's.
SAMPLE_OLDER = {"Made-up product for the sample: over-edge and safety-stitch seams on denim": "description"}
SAMPLE_ES[next(iter(SAMPLE_OLDER))] = SAMPLE_ES["Made-up sample: over-edge and safety stitches on denim"]


def sample_text(text: Any, lang: str) -> Any:
    return SAMPLE_ES.get(text, text) if lang == "es" and isinstance(text, str) else text


# The one person of solo mode (auth.SOLO_USER), as a saved result or settings version names them.
SOLO_USER = "Solo user"
PEOPLE_ES = {SOLO_USER: "Usuario del modo solo"}


def person(name: Any, lang: str, solo: bool) -> Any:
    """Who saved something, in the reader's language: in solo mode the app's own solo user by the app's own words; a
    person by their name, as typed (in team mode an account may be named "Solo user", and reads as named)."""
    return PEOPLE_ES.get(name, name) if solo and lang == "es" and isinstance(name, str) else name


# The roles, as the page names them in Spanish (frontend/src/locales/es.json › calc.role).
ROLES_ES = {"reader": "Lector", "creator": "Creador", "poweruser": "Usuario avanzado", "admin": "Administrador"}

# A request field a refusal names, in the page's Spanish (main.py's request shapes).
REQUEST_FIELDS_ES = {"username": "usuario", "password": "contraseña", "role": "rol", "active": "activa",
                     "inputs": "datos del cálculo", "one_run_changes": "cambios para este cálculo",
                     "settings": "ajustes", "base_version": "versión de base", "note": "nota", "name": "nombre",
                     "stitch_class": "clase de puntada", "ratio": "razón", "shares": "reparto",
                     "needle": "aguja", "looper": "looper", "cover": "cubierta", "weighed": "pesada",
                     "from_result": "resultado de origen", "from_row": "fila de origen"}


def request_field(loc: list[Any]) -> str:
    """A refused request field's place in the page's Spanish: each known field by its word, a list index as is."""
    return ".".join(REQUEST_FIELDS_ES.get(str(p), str(p)) for p in loc) or "petición"


NOT_RECORDED = {"en": "not recorded", "es": "no registrado"}


# ----------------------------------------------------------------------------------------------- templates

class _Lenient(string.Formatter):
    """str.format that applies a number's format spec only to a number, so a parameter read back from an old English
    sentence (text) renders as it was written."""

    def format_field(self, value: Any, format_spec: str) -> str:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return super().format_field(value, format_spec)
        return str(value)

    def convert_field(self, value: Any, conversion: str | None) -> Any:
        if conversion == "r" and not isinstance(value, str):
            return repr(value)
        if conversion == "r":
            return value if value.startswith(("'", '"')) else repr(value)
        return super().convert_field(value, conversion)


_FORMAT = _Lenient()
_FIELD = re.compile(r"\{(\w+)(![rs])?(:[^}]*)?\}")


def _pattern(template: str) -> re.Pattern[str]:
    out, at, seen = [], 0, set()
    for m in _FIELD.finditer(template):
        out.append(re.escape(template[at:m.start()]))
        out.append(f"(?P={m.group(1)})" if m.group(1) in seen else f"(?P<{m.group(1)}>.+?)")
        seen.add(m.group(1))
        at = m.end()
    out.append(re.escape(template[at:]))
    return re.compile("^" + "".join(out) + "$", re.S)


def _es_fields(template: str) -> str:
    """The Spanish side takes the captured text as it is: no format specs or conversions."""
    return _FIELD.sub(lambda m: "{" + m.group(1) + "}", template)


# The warnings a run raises (consumption.py), by code: English exactly as the engine writes it, and Spanish.
FLAGS: dict[str, tuple[str, str]] = {
    "density_range": ("stitch density {value:g} {unit} is outside the calibration range {lo:g}–{hi:g} {unit}; the ratio "
                      "is extrapolated",
                      "la densidad de puntada {value} {unit} está fuera del rango de calibración {lo}–{hi} {unit}; la "
                      "razón se extrapola"),
    "thickness_calibration": ("material thickness {value:g} {unit} differs from the calibration value {limit:g} {unit}; "
                              "the ratio is extrapolated",
                              "el grosor del material {value} {unit} difiere del valor de calibración {limit} {unit}; "
                              "la razón se extrapola"),
    "machine_mapped": ("{machine} is mapped to class {cls}; the result is an approximation",
                       "{machine} se asigna a la clase {cls}; el resultado es una aproximación"),
    "safety_derived": ("class {cls} ratio is derived from {parts} × factor {factor:g}; flagged until verified",
                       "la razón de la clase {cls} se deriva de {parts} × factor {factor}; marcada hasta verificarse"),
    "thickness_borrowed": ("class {cls}: the thickness part follows class {source}'s published study; estimated until "
                           "verified",
                           "clase {cls}: la parte de B que sigue el grosor viene del estudio publicado de la clase {source}; "
                           "estimada hasta verificarse"),
    "basis_mismatch": ("basis mismatch: the {table} ratio is published at {basis:g} {unit}, used here at {value:g} {unit}",
                       "base distinta: la razón de {table} se publica a {basis} {unit} y aquí se usa a {value} {unit}"),
    "measured_this_run": ("measured ratio, used for this run only until a PowerUser or Admin approves it",
                          "razón medida, usada solo en este cálculo hasta que el Usuario avanzado o el Administrador la apruebe"),
    "weighed_no_waste": ("measured by weighing: waste is included, so no waste % is added to it",
                         "medida pesando: el desperdicio ya va incluido, así que no se le suma % de desperdicio"),
    "event_estimated": ("{event}: thread per event is estimated until verified by an unravel test or a maker figure",
                        "{event}: el hilo por evento es estimado hasta verificarse desenhebrando una muestra o con una "
                        "cifra del fabricante"),
}
_FLAG_PATTERNS = [(code, _pattern(en)) for code, (en, _) in FLAGS.items()]
# The parameters that hold a shipped name, read in Spanish when they are one.
_NAMED = {"machine", "event", "table", "name", "entry", "item"}


def flag_code(text: str) -> dict[str, Any] | None:
    """A warning's code and parameters, read from the sentence the engine wrote (or a result saved before the codes
    stored); None for a sentence this app never shipped."""
    for code, pattern in _FLAG_PATTERNS:
        m = pattern.match(text)
        if m:
            return {"code": code, "params": m.groupdict()}
    return None


def flag_text(flag: str | dict[str, Any], lang: str) -> str:
    """A warning in the reader's language: from its code when the result stored one, else from the sentence when it
    is a shipped wording; a sentence this app never wrote stays as it is."""
    coded = flag if isinstance(flag, dict) else flag_code(flag)
    if not coded or coded.get("code") not in FLAGS:
        return flag if isinstance(flag, str) else str(flag.get("text", ""))
    params = {k: (shipped(v, lang) if k in _NAMED else v) for k, v in (coded.get("params") or {}).items()}
    if lang == "es":
        return _FORMAT.format(_es_fields(FLAGS[coded["code"]][1]), **params)
    return _FORMAT.format(FLAGS[coded["code"]][0], **params)


# Notes a run writes beside a value it used (consumption.py), and the notes a settings version or an approved ratio
# carries. English exactly as written, then Spanish.
NOTES: dict[str, tuple[str, str]] = {
    "mapped": ("{machine} mapped to its nearest stitch class", "{machine} asignada a su clase de puntada más cercana"),
    "safety": ("sum of parts × safety-stitch factor {factor:g}; derived until verified",
               "suma de las partes × factor de puntada de seguridad {factor}; derivada hasta verificarse"),
    "safety_sum": ("sum of its parts, {parts}", "suma de sus partes, {parts}"),
    "published": ("published at {basis:g} st/cm", "publicada a {basis} st/cm"),
    "this_run": ("entered for this run only", "escrita solo para este cálculo"),
    "unravel": ("unraveled thread ÷ sample length, this run only",
                "hilo desenhebrado ÷ largo de la muestra, solo este cálculo"),
    "weighing": ("by weighing; waste included, no waste % added",
                 "pesando; desperdicio incluido, sin % de desperdicio"),
    "by_weighing": ("by weighing", "pesando"),
    "measured": ("measured", "medida"),
    "approved_from": ("approved from result {result}, row {row}", "aprobada desde el resultado {result}, fila {row}"),
    # Settings versions
    "seed": ("Seed file", "Archivo inicial"),
    "changed": ("Settings changed", "Ajustes cambiados"),
    "measured_approved": ("Measured ratio approved: {name}", "Razón medida aprobada: {name}"),
    "shipped_update": ("Shipped update: a safety stitch is the sum of its parts, and the thickness part of over-edge "
                       "and cover stitches follows published studies",
                       "Actualización incluida: una puntada de seguridad es la suma de sus partes, y la parte del "
                       "grosor del sobrehilado y el recubrimiento sigue estudios publicados"),
    "shipped_update_none": ("Shipped update checked: every value it moves had been changed here, so nothing moved",
                            "Actualización incluida revisada: cada valor que mueve ya se había cambiado aquí, así que "
                            "nada cambió"),
}
# Wordings an earlier version wrote for the same notes: the page sent the approval note in the approver's language.
NOTE_ALIASES: list[tuple[str, str]] = [("approved_from", "aprobada desde el resultado {result}, fila {row}")]
_NOTE_PATTERNS = [(code, _pattern(en)) for code, (en, _) in NOTES.items()] + \
    [(code, _pattern(alias)) for code, alias in NOTE_ALIASES]


def note_code(text: Any) -> dict[str, Any] | None:
    """A note's code and parameters when it is a wording this app shipped; None for a note a person wrote."""
    if not isinstance(text, str):
        return None
    for code, pattern in _NOTE_PATTERNS:
        m = pattern.match(text)
        if m:
            return {"code": code, "params": m.groupdict()}
    return None


def note_text(note: Any, lang: str, coded: dict[str, Any] | None = None) -> str:
    """A note in the reader's language: a shipped note (by its code, or by its shipped wording) translated, a shipped
    name or note from the seed in Spanish, and a note a person wrote as written."""
    coded = coded or note_code(note)
    if coded and coded.get("code") in NOTES:
        params = {k: (shipped(v, lang) if k in _NAMED else v) for k, v in (coded.get("params") or {}).items()}
        template = NOTES[coded["code"]][1 if lang == "es" else 0]
        return _FORMAT.format(_es_fields(template) if lang == "es" else template, **params)
    return shipped(note, lang) if isinstance(note, str) else ("" if note is None else str(note))


def note_english(code: str, **params: Any) -> str:
    return _FORMAT.format(NOTES[code][0], **params)


# A settings version's note column holds plain text; a shipped note is kept there as its code, in this form, so a later
# reader can write it in any language. A note a person typed that happens to start the same way is kept wrapped.
CODE_PREFIX = '{"code":'


def stored_note(code: str | None = None, typed: str = "", **params: Any) -> str:
    if code is not None:
        return json.dumps({"code": code, "params": params}, ensure_ascii=False)
    if typed.startswith("{"):
        return json.dumps({"text": typed}, ensure_ascii=False)
    return typed


def read_note(stored: str) -> tuple[str, dict[str, Any] | None]:
    """A stored version note as (its English text, its code or None): a coded note, a wrapped typed note, or plain text
    (an old shipped wording reads as its code)."""
    if stored.startswith("{"):
        try:
            data = json.loads(stored)
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("code"), str) and data["code"] in NOTES:
            coded = {"code": data["code"], "params": data.get("params") or {}}
            return note_text("", "en", coded), coded
        if isinstance(data, dict) and isinstance(data.get("text"), str) and set(data) == {"text"}:
            return data["text"], None
    return stored, note_code(stored)


# ----------------------------------------------------------------------------------------------- problems

# What a refused request names, by its English wording (the engine's, the settings check's and the API's), and the
# Spanish. A problem is translated when the response goes out, by the page's language header; the English stays the
# engine's own words. {where} is a place ("Row 3: seam length"), {sub} another problem.
PROBLEMS: list[tuple[str, str]] = [
    # the engine (consumption.py)
    ("{where} is larger than {max}", "{where} es mayor que {max}"),
    ("{where} is missing or not a number", "{where} falta o no es un número"),
    # A place inside a row ("Row 1: seam length") reads "Fila 1: falta el largo de costura"; every such place is masculine.
    ("{where}: {where_item} is missing", "{where}: falta el {where_item}"),
    ("{where} is missing", "falta {where}"),
    ("{where} must be greater than 0, not {value}", "{where} debe ser mayor que 0, no {value}"),
    ("{where} cannot be negative, not {value}", "{where} no puede ser negativo, no {value}"),
    ("{where} has unknown unit {unit}; use one of {units}", "{where} tiene la unidad desconocida {unit}; use una de {units}"),
    ("class {cls} has no coefficients in the {table} table; no neighboring class is used",
     "la clase {cls} no tiene coeficientes en la tabla {table}; no se usa una clase vecina"),
    ("class {cls} has no thread item shares; no neighboring class is used",
     "la clase {cls} no tiene reparto del hilo; no se usa una clase vecina"),
    ("{where} shares add to {total}, not 100%; the split is rejected",
     "el reparto de {where} suma {total}, no 100%; se rechaza"),
    ("a one-run change must name a setting path and a value", "un cambio de un cálculo debe nombrar la ruta de un ajuste y un valor"),
    ("one-run change {path} names no setting", "el cambio de un cálculo {path} no nombra ningún ajuste"),
    ("one-run change {path} names a group, not one value", "el cambio de un cálculo {path} nombra un grupo, no un valor"),
    ("one-run change {path} needs a number no larger than {max}",
     "el cambio de un cálculo {path} necesita un número no mayor que {max}"),
    ("one-run change {path} needs a single value", "el cambio de un cálculo {path} necesita un solo valor"),
    ("one-run change {path} cannot be changed for one run", "el cambio de un cálculo {path} no se puede cambiar para un solo cálculo"),
    ("{where}: stitch density unit {unit} is not SPI or st/cm", "{where}: la unidad de densidad de puntada {unit} no es SPI ni st/cm"),
    ("{where}: material thickness unit {unit} is not in or mm", "{where}: la unidad del grosor del material {unit} no es in ni mm"),
    ("{where}: special machine {machine} is not in the machine list",
     "{where}: la máquina especial {machine} no está en la lista de máquinas"),
    ("{where}: needle thread item is missing", "{where}: falta el hilo de aguja"),
    ("{where}: the {label} thread item must be an item id", "{where}: el hilo de {label} debe ser el id de un artículo"),
    ("{where}: thread item {item} is not in the sewing-thread catalog",
     "{where}: el hilo {item} no está en el catálogo de hilos de coser"),
    ("{where}: looper or bobbin thread item is missing, needed to weigh it",
     "{where}: falta el hilo de looper o de bobina, necesario para pesarlo"),
    ("{where}: looper or bobbin thread item is missing", "{where}: falta el hilo de looper o de bobina"),
    ("share table {table} is not defined", "la tabla de reparto {table} no está definida"),
    ("class {cls} has no row in the {table} share table; no neighboring class is used",
     "la clase {cls} no tiene fila en la tabla de reparto {table}; no se usa una clase vecina"),
    ("{where}: ratio path {path} is not parametric, table or measured",
     "{where}: la razón desde {path} no es calculada, de tabla ni medida"),
    ("{where}: seam length must be greater than 0", "{where}: el largo de costura debe ser mayor que 0"),
    ("the ratio table must be given by name", "la tabla de razones debe darse por su nombre"),
    ("ratio table {table} is not defined", "la tabla de razones {table} no está definida"),
    ("class {cls} has no row in the {table} table; no number is given and no neighboring class is used",
     "la clase {cls} no tiene fila en la tabla {table}; no se da ningún número ni se usa una clase vecina"),
    ("{where}: the measured path needs a measured ratio", "{where}: la razón medida necesita una medición"),
    ("{where}: measured ratio {entry} is not in the library", "{where}: la razón medida {entry} no está en la biblioteca"),
    ("{where}: measured ratio {entry} is for class {cls}, not {other}",
     "{where}: la razón medida {entry} es de la clase {cls}, no de {other}"),
    ("{where}: unraveled thread lengths are missing", "{where}: faltan los largos de hilo desenhebrado"),
    ("{where}: sample length must be greater than 0", "{where}: el largo de la muestra debe ser mayor que 0"),
    ("{where}: unraveled thread lengths add to 0", "{where}: los largos de hilo desenhebrado suman 0"),
    ("{where}: cone grams used are missing", "{where}: faltan los gramos usados de los conos"),
    ("{where}: seam length sewn must be greater than 0", "{where}: el largo cosido debe ser mayor que 0"),
    ("{where}: thread item {item} has no tex, needed to weigh it", "{where}: el hilo {item} no tiene tex, necesario para pesarlo"),
    ("{where}: measured method {method} is not ratio, unravel, weighing or library",
     "{where}: el método de medición {method} no es razón, desenhebrado, pesado ni biblioteca"),
    ("{where}: event type {event} is not in the event library", "{where}: el evento {event} no está en la biblioteca de eventos"),
    ("The order must be a group with a quantity", "La orden debe ser un grupo con una cantidad"),
    ("Order name must be text of at most {limit} characters", "El nombre de la orden debe ser texto de hasta {limit} caracteres"),
    ("{where}: operation name must be text of at most {limit} characters",
     "{where}: el nombre de la operación debe ser texto de hasta {limit} caracteres"),
    ("Product or style must be text of at most {limit} characters",
     "El producto o estilo debe ser texto de hasta {limit} caracteres"),
    ("Product description must be text of at most {limit} characters",
     "La descripción del producto debe ser texto de hasta {limit} caracteres"),
    ("The run has no operations; add at least one", "El cálculo no tiene operaciones; agregue al menos una"),
    ("{where}: not an operation", "{where}: no es una operación"),
    ("{where}: kind {kind} is not seam or event", "{where}: el tipo {kind} no es costura ni evento"),
    ("Thread item {item}: {fields} missing in the catalog", "Hilo {item}: falta {fields} en el catálogo"),
    # the settings check (settings_check.py)
    ("{where} must be a number", "{where} debe ser un número"),
    ("{where} must be a finite number no larger than {max}", "{where} debe ser un número finito no mayor que {max}"),
    ("{where} must be greater than {min}", "{where} debe ser mayor que {min}"),
    ("{where} must be at least {min}", "{where} debe ser al menos {min}"),
    ("{where} must be text of 1 to {limit} characters", "{where} debe ser texto de 1 a {limit} caracteres"),
    ("{where}: source tag {tag} is not one of {tags}", "{where}: la fuente {tag} no es una de {tags}"),
    ("{where}: shares add to {total}, not 100%", "{where}: el reparto suma {total}, no 100%"),
    ("Settings must be a group of settings", "Los ajustes deben ser un grupo de ajustes"),
    ("{where} must be a group of settings", "{where} debe ser un grupo de ajustes"),
    ("{where} must be a list", "{where} debe ser una lista"),
    ("Settings are not in the expected shape: a group, list or value is where another kind belongs",
     "Los ajustes no tienen la forma esperada: un grupo, una lista o un valor está donde va otro tipo"),
    ("Settings must be a group of settings", "Los ajustes deben ser un grupo de ajustes"),
    ("Settings are larger than {max} bytes", "Los ajustes pasan de {max} bytes"),
    ("Unknown settings: {names}", "Ajustes desconocidos: {names}"),
    ("Missing settings: {names}", "Faltan ajustes: {names}"),
    ("{where} has no value", "{where} no tiene valor"),
    ("defaults.density unit must be SPI or st/cm", "la unidad de defaults.density debe ser SPI o st/cm"),
    ("defaults.thickness unit must be in or mm", "la unidad de defaults.thickness debe ser in o mm"),
    ("defaults.ratio_path must be parametric, table or measured", "defaults.ratio_path debe ser parametric, table o measured"),
    ("defaults.ratio_table names no table: {table}", "defaults.ratio_table no nombra ninguna tabla: {table}"),
    ("shares.active names no share table: {table}", "shares.active no nombra ninguna tabla de reparto: {table}"),
    ("share table {table}: kind must be interpolated or fixed", "tabla de reparto {table}: el tipo debe ser interpolated o fixed"),
    ("{where} needs needle, looper and cover", "{where} necesita aguja, looper y cubierta"),
    ("safety {cls} needs at least one part", "la puntada de seguridad {cls} necesita al menos una parte"),
    ("safety {cls} part {part} has no coefficients", "la parte {part} de la puntada de seguridad {cls} no tiene coeficientes"),
    ("machine {n} maps to {cls}, which has no coefficients", "la máquina {n} se asigna a {cls}, que no tiene coeficientes"),
    ("coefficients {cls} T must be no larger than B", "en los coeficientes de la clase {cls}, T no debe ser mayor que B"),
    ("coefficients {cls} T_from names no class with coefficients: {name}",
     "en los coeficientes de la clase {cls}, T_from no nombra ninguna clase con coeficientes: {name}"),
    ("event id {id} is used twice", "el id de evento {id} se usa dos veces"),
    ("catalog id {id} is used twice", "el id de catálogo {id} se usa dos veces"),
    ("measured ratio {n}: stitch class {cls} is unknown", "razón medida {n}: la clase de puntada {cls} es desconocida"),
    # the API (main.py, auth.py)
    ("A run takes at most {max} operations", "Un cálculo admite hasta {max} operaciones"),
    ("Only a PowerUser or Admin may change a setting for one run",
     "Solo el Usuario avanzado y el Administrador pueden cambiar un ajuste para un cálculo"),
    ("The settings changed since version {base}; version {latest} is now the latest. Reload them and make your change "
     "again.", "Los ajustes cambiaron desde la versión {base}; la versión {latest} es ahora la más reciente. Vuelva a "
     "cargarlos y haga su cambio de nuevo."),
    ("This measured ratio is already in the library as {name}", "Esta razón medida ya está en la biblioteca como {name}"),
    ("No saved result with that number", "No hay un resultado guardado con ese número"),
    ("Sign in first", "Inicie sesión primero"),
    ("This needs the {role} role or above", "Esto necesita el rol {role} o uno mayor"),
    ("Too many requests; wait a minute and try again", "Demasiadas solicitudes; espere un minuto e inténtelo de nuevo"),
    ("Unknown host; see THREAD_ALLOWED_HOSTS in the README",
     "Nombre de servidor desconocido; vea THREAD_ALLOWED_HOSTS en el README"),
    ("The request is too large", "La solicitud es demasiado grande"),
    ("Send the request with a Content-Length", "Envíe la solicitud con su longitud declarada"),
    ("Cross-site requests are refused", "Se rechazan las solicitudes desde otro sitio"),
    ("Too many failed sign-ins; wait 15 minutes and try again",
     "Demasiados intentos fallidos; espere 15 minutos e inténtelo de nuevo"),
    ("The user name or password is wrong", "El usuario o la contraseña son incorrectos"),
    ("The last active Admin cannot be removed or demoted", "La última cuenta de Administrador activa no se puede quitar ni bajar de rol"),
    ("No account with that number", "No hay una cuenta con ese número"),
    ("Accounts are only used in team mode", "Las cuentas solo se usan en modo equipo"),
    ("Sign-in is only used in team mode", "El inicio de sesión solo se usa en modo equipo"),
    ("The public demo keeps the shared settings as they are; change a value for one run only",
     "La demostración pública deja los ajustes compartidos como están; cambie un valor solo para un cálculo"),
    ("The public demo has no sign-in and no accounts", "La demostración pública no tiene inicio de sesión ni cuentas"),
    ("The password needs at least {n} characters", "La contraseña necesita al menos {n} caracteres"),
    ("The user name needs 1 to 80 characters, with no space at either end",
     "El usuario necesita de 1 a 80 caracteres, sin espacios al principio ni al final"),
    ("That user name is taken", "Ese usuario ya existe"),
    ("Role must be one of {roles}", "El rol debe ser uno de {roles}"),
    # a place inside a problem, and the generic row form, last, so the specific wordings win
    ("{where}: {sub}", "{where}: {sub}"),
]
_PROBLEM_PATTERNS = [(_pattern(en), _es_fields(es)) for en, es in PROBLEMS]

# The places a problem names ({where}), and the settings check's places.
PLACES: list[tuple[str, str]] = [
    ("Row {row}", "Fila {row}"),
    ("Order quantity", "Cantidad de la orden"),
    ("stitch density", "densidad de puntada"), ("material thickness", "grosor del material"),
    ("seam length", "largo de costura"), ("count per garment", "veces por prenda"), ("event count", "número de eventos"),
    ("measured ratio", "razón medida"), ("sample length", "largo de la muestra"),
    ("unraveled {pos} thread", "hilo de {pos} desenhebrado"), ("seam length sewn", "largo cosido"),
    ("{pos} cone grams used", "gramos usados del cono de {pos}"),
    ("catalog item {n} {field}", "hilo {n} del catálogo, {field}"), ("catalog item {n}", "hilo {n} del catálogo"),
    ("machine {n} {field}", "máquina {n}, {field}"), ("machine {n}", "máquina {n}"),
    ("event {n} {field}", "evento {n}, {field}"), ("event {n}", "evento {n}"),
    ("measured ratio {n} {field}", "razón medida {n}, {field}"), ("measured ratio {n}", "razón medida {n}"),
    ("ratio table {table} {cls} {field}", "tabla de razones {table}, clase {cls}, {field}"),
    ("ratio table {table} {field}", "tabla de razones {table}, {field}"),
    ("ratio table {table}", "tabla de razones {table}"),
    ("share table {table} {cls} {key} share {n}", "tabla de reparto {table}, clase {cls}, {key}, parte {n}"),
    ("share table {table} {cls} share {n}", "tabla de reparto {table}, clase {cls}, parte {n}"),
    ("share table {table} {cls} {key}", "tabla de reparto {table}, clase {cls}, {key}"),
    ("share table {table} rows", "tabla de reparto {table}, filas"),
    ("share table {table}", "tabla de reparto {table}"),
    ("coefficients {cls} {field}", "coeficientes de la clase {cls}, {field}"),
    ("safety {cls} {field}", "puntada de seguridad {cls}, {field}"), ("safety {cls}", "puntada de seguridad {cls}"),
]
FIELDS_ES = {"id": "id", "name": "nombre", "tex": "tex", "color": "color", "waste %": "% de desperdicio",
             "cone length": "largo del cono", "cone price": "precio del cono", "thread per event": "hilo por evento",
             "ratio": "razón", "shares": "reparto", "parts": "partes", "factor": "factor", "basis": "base",
             "rows": "filas", "A": "A", "B": "B", "needle": "aguja", "looper": "looper", "cover": "cubierta",
             "share": "parte", "at4": "a 4 st/cm", "at6": "a 6 st/cm"}
_PLACE_PATTERNS = [(_pattern(en), _es_fields(es)) for en, es in PLACES]


def _place(text: str) -> tuple[str, bool]:
    """A place a problem names, in Spanish: "Row 3: seam length" -> "Fila 3: largo de costura"."""
    if ": " in text:
        head, _, rest = text.partition(": ")
        h, ok1 = _place(head)
        r, ok2 = _place(rest)
        return f"{h}: {r}", ok1 and ok2
    for pattern, es in _PLACE_PATTERNS:
        m = pattern.match(text)
        if m:
            params = {k: FIELDS_ES.get(v, POSITIONS_ES.get(v, v)) for k, v in m.groupdict().items()}
            return es.format(**params), True
    if re.fullmatch(r"[\w.]+", text):  # a settings path or a class code, written the same in both languages
        return text, True
    return text, False


POSITIONS_ES = {"needle": "aguja", "looper": "looper"}


def problem(text: str, lang: str) -> str:
    """A problem in the reader's language. English stays the engine's own words; a wording without a Spanish line here
    stays English, and the tests hold every wording the app writes to one."""
    return translate_problem(text, lang)[0]


def translate_problem(text: str, lang: str) -> tuple[str, bool]:
    if lang != "es" or not isinstance(text, str):
        return text, True
    # The first wording that reads whole wins; a wording whose place is not known is kept only as a last resort.
    fallback: tuple[str, bool] = (text, False)
    for pattern, es in _PROBLEM_PATTERNS:
        m = pattern.match(text)
        if not m:
            continue
        params, ok = {}, True
        for key, value in m.groupdict().items():
            if key in ("where", "where_item"):
                params[key], good = _place(value)
            elif key == "label":  # a thread position ("needle"), in the reader's words
                params[key], good = POSITIONS_ES.get(value, value), value in POSITIONS_ES
            elif key == "role":  # a role's code, by the page's name for it
                params[key], good = ROLES_ES.get(value, value), value in ROLES_ES
            elif key == "roles":  # a list of role codes, each by the page's name for it
                codes = value.split(", ")
                params[key], good = ", ".join(ROLES_ES.get(c, c) for c in codes), all(c in ROLES_ES for c in codes)
            elif key == "sub":
                params[key], good = translate_problem(value, lang)
            else:
                params[key], good = shipped(value, lang), True
            ok = ok and good
        if ok:
            return es.format(**params), True
        if fallback[0] == text and es != "{where}: {sub}":
            fallback = (es.format(**params), False)
    return fallback


def language(header: str | None) -> str:
    """The page's language from its Accept-Language header: Spanish when it asks for Spanish first, else English."""
    first = (header or "").split(",")[0].strip().lower()
    return "es" if first.startswith("es") else "en"
