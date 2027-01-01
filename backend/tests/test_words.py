"""The words the backend shows that a fixed label does not: one rounding rule for every shown number, a refused
request's problems in the page's language, and stored text (warnings, notes, shipped names) read in the reader's
language, from its code or from a wording this app shipped."""

import ast
import copy
import re
import json
from pathlib import Path

import pytest

from app import display, exports, mathview, words
from app.consumption import RunError, calculate
from app.settings_check import check_settings
from app.store import upgraded

ROOT = Path(__file__).resolve().parents[2]
SEED = json.loads((ROOT / "backend" / "app" / "seed_settings.json").read_text())


# ----- rounding -----

@pytest.mark.parametrize("value, places, text", [(22.985, 2, "22.99"), (0.125, 2, "0.13"), (1.005, 2, "1.01"),
                                                 (2.675, 2, "2.68"), (0.10349999999999998, 3, "0.104"),
                                                 (-0.0001, 2, "0.00"), (12101.065, 2, "12101.07")])
def test_every_shown_number_rounds_half_up_on_its_decimal_value(value, places, text):
    """As the page (Intl on the value read to 15 digits) and a spreadsheet round; Python's round() gives 22.98."""
    assert words.fixed(value, places) == text
    assert mathview.show_number(value, places) == text.rstrip("0").rstrip(".") if "." in text else text
    assert words.rounded(value, places) == float(text)


def test_the_math_and_the_reports_round_as_the_answer():
    assert exports._num(22.985, 2) == "22.99" and exports._num(1234.565, 2) == "1,234.57"
    assert exports._plain(0.125, 2) == "0.13"
    assert mathview.shown(0.1035, 3) == 0.104


@pytest.mark.parametrize("parts, places", [([0.249449, 0.747551], 3), ([0.0156, 0.0156, 0.0158], 2),
                                           ([1.004, 2.004, 3.004], 2), ([5.555, 4.445], 2), ([0.0000041], 5)])
def test_shown_parts_add_up_to_the_total_as_shown(parts, places):
    total = sum(parts)
    shown = words.shown_parts(total, parts, places)
    assert round(sum(shown), places) == words.rounded(total, places)
    assert all(abs(s - p) < 10 ** -places for s, p in zip(shown, parts))


# ----- problems in the page's language -----

def bad_runs():
    """Runs and settings that each stop with a problem, one per wording the engine and the settings check write."""
    seam = {"kind": "seam", "stitch_class": "301", "length": {"value": 10, "unit": "cm"}, "needle_item": "needle-example",
            "looper_item": "looper-example"}
    ops = [
        dict(seam, length=None), dict(seam, length={"value": "x", "unit": "cm"}), dict(seam, length={"value": 1, "unit": "ft"}),
        dict(seam, length={"value": -1, "unit": "cm"}), dict(seam, length={"value": 1e12, "unit": "cm"}),
        dict(seam, count=-1), dict(seam, density={"value": 12, "unit": "spi"}), dict(seam, thickness={"value": 1, "unit": "cm"}),
        dict(seam, stitch_class="999"), dict(seam, needle_item=""), dict(seam, needle_item="nope"),
        dict(seam, needle_item=7), dict(seam, looper_item=""), dict(seam, ratio_path="guess"),
        dict(seam, length={"value": 0, "unit": "cm"}), dict(seam, ratio_path="table", stitch_class="103"),
        dict(seam, ratio_path="table", table="nope"), dict(seam, ratio_path="table", table=3),
        dict(seam, ratio_path="measured"), dict(seam, ratio_path="measured", measured={"method": "ratio"}),
        dict(seam, ratio_path="measured", measured={"method": "library", "id": "nope"}),
        dict(seam, ratio_path="measured", measured={"method": "unravel", "sample": {"value": 1, "unit": "cm"}}),
        dict(seam, ratio_path="measured", measured={"method": "unravel", "sample": {"value": 0, "unit": "cm"},
                                                   "needle": {"value": 1, "unit": "cm"}}),
        dict(seam, ratio_path="measured", measured={"method": "unravel", "sample": {"value": 1, "unit": "cm"},
                                                   "needle": {"value": 0, "unit": "cm"}}),
        dict(seam, ratio_path="measured", measured={"method": "weighing", "sewn": {"value": 1, "unit": "m"}}),
        dict(seam, ratio_path="measured", measured={"method": "weighing", "sewn": {"value": 0, "unit": "m"},
                                                   "needle_grams": 1}),
        dict(seam, ratio_path="measured", looper_item=None,
             measured={"method": "weighing", "sewn": {"value": 1, "unit": "m"}, "looper_grams": 1}),
        dict(seam, ratio_path="measured", measured={"method": "guess"}), dict(seam, machine="nope"),
        {"kind": "event", "event": "nope", "needle_item": "needle-example"}, {"kind": "loop"}, "not an operation",
    ]
    out = []
    for op in ops:
        out.append(({"order": {"quantity": 1}, "operations": [op]}, SEED))
    out.append(({"order": {"quantity": 1, "name": "x" * 200, "product": 3, "description": "y" * 300},
                 "operations": [seam]}, SEED))
    out.append(({"order": "nope", "operations": [seam]}, SEED))
    out.append(({"order": {"quantity": 1}, "operations": []}, SEED))
    no_tex = copy.deepcopy(SEED)
    no_tex["catalog"][0]["tex"] = None
    out.append(({"order": {"quantity": 1}, "operations": [seam]}, no_tex))
    no_shares = copy.deepcopy(SEED)
    del no_shares["shares"]["tables"]["amann"]["rows"]["301"]
    out.append(({"order": {"quantity": 1}, "operations": [seam]}, no_shares))
    return out


def bad_settings():
    s = copy.deepcopy(SEED)
    s["defaults"]["density"]["value"] = "x"
    s["defaults"]["thickness"]["unit"] = "cm"
    s["defaults"]["ratio_path"]["value"] = "guess"
    s["defaults"]["ratio_table"]["value"] = "nope"
    s["defaults"]["count"] = {}
    s["calibration"]["thickness_mm"]["value"] = -1
    s["coefficients"]["rows"]["301"]["A"] = "x"
    s["shares"]["active"]["value"] = "nope"
    s["shares"]["tables"]["amann"]["rows"]["301"]["at4"] = [50, 40, 0]
    s["shares"]["tables"]["amann"]["rows"]["401"]["at6"] = [50, 50]
    s["shares"]["tables"]["coats"]["kind"] = "odd"
    s["tables"]["coats"]["rows"]["301"]["ratio"] = 0
    s["safety"]["515"]["parts"] = ["999"]
    s["safety"]["516"]["parts"] = []
    s["machines"] = [{"id": "m", "name": "", "maps_to": "999", "source": "guess"}]
    s["events"] = s["events"][:1] * 2
    s["catalog"][0]["waste_percent"] = -1
    s["catalog"][1]["id"] = s["catalog"][0]["id"]
    s["catalog"][2]["color"] = ""
    s["measured_library"] = [{"id": "x", "name": "x", "stitch_class": "999", "ratio": 1, "shares": {"needle": 90}}]
    s["extra"] = 1
    missing = copy.deepcopy(SEED)
    del missing["events"]
    return [s, missing, [], {"defaults": []}]


def all_problems():
    found = []
    for inputs, settings in bad_runs():
        try:
            calculate(copy.deepcopy(inputs), copy.deepcopy(settings))
        except RunError as error:
            found += error.problems
    for body in bad_settings():
        found += check_settings(body)
    return found


def test_every_problem_the_app_writes_reads_in_spanish():
    problems = all_problems()
    assert len(problems) > 60
    untranslated = [p for p in problems if not words.translate_problem(p, "es")[1]]
    assert untranslated == []
    # English stays the engine's own words.
    assert all(words.problem(p, "en") == p for p in problems)
    assert words.problem("Row 3: seam length is missing", "es") == "Fila 3: falta el largo de costura"
    assert words.problem("Row 1: the needle thread item must be an item id", "es") == \
        "Fila 1: el hilo de aguja debe ser el id de un artículo"
    assert words.problem("Row 2: class 999 has no thread item shares; no neighboring class is used", "es") == \
        "Fila 2: la clase 999 no tiene reparto del hilo; no se usa una clase vecina"


# English words a problem's own wording uses. In the Spanish, only a code may still hold one: a quoted id, a settings
# path, a list of codes ("parametric, table o measured", "no es una de ...", "Faltan ajustes: ...").
ENGLISH_WORDS = {"the", "is", "are", "must", "missing", "needle", "thread", "item", "row", "seam", "length", "larger",
                 "greater", "than", "cannot", "number", "unknown", "unit", "share", "shares", "table", "sample",
                 "event", "cover", "catalog", "machine", "measured", "ratio", "needs", "needed", "weigh", "add", "of",
                 "and", "or", "be", "not", "has", "have", "list", "setting", "settings", "group", "value", "text",
                 "characters", "path", "class", "order", "quantity", "count", "per", "garment", "used", "grams",
                 "cone", "bobbin"}
CODES = re.compile(r"'[^']*'|\S*[._]\S*|no es una de .*|Faltan ajustes: .*|\b(?:[a-z]+, )+[a-z]+(?: o [a-z]+)?\b")


# A role by its code (the page names them Lector, Creador, Usuario avanzado, Administrador), also inside a list of codes.
ROLE_CODES = re.compile(r"\b(?:reader|creator|poweruser|admin)\b")


def english_left(spanish: str) -> list[str]:
    return ROLE_CODES.findall(spanish) + [w for w in re.findall(r"[A-Za-z]+", CODES.sub(" ", spanish))
                                          if w.lower() in ENGLISH_WORDS]


def test_no_problem_keeps_an_english_word_in_its_spanish():
    """Every problem reads whole in Spanish (above), and none carries an English word inside it, such as a thread
    position passed through as "el hilo de needle"."""
    left = {p: english_left(words.problem(p, "es")) for p in all_problems()}
    assert {p: w for p, w in left.items() if w} == {}
    assert english_left("Fila 1: el hilo de needle debe ser el id de un artículo") == ["needle"]
    assert english_left("El rol debe ser uno de reader, creator, poweruser, admin") == \
        ["reader", "creator", "poweruser", "admin"]


def test_an_unknown_wording_is_reported_as_untranslated_so_the_test_above_can_catch_it():
    assert words.translate_problem("Something new went wrong", "es") == ("Something new went wrong", False)


def test_the_page_language_header_picks_the_language():
    assert words.language("es-MX,es;q=0.9") == "es" and words.language("es") == "es"
    assert words.language("en-US") == "en" and words.language(None) == "en"


# ----- stored text: warnings, notes, shipped names -----

def test_a_new_result_stores_each_warning_as_a_code_that_reads_in_either_language():
    ops = [{"kind": "event", "event": "button", "count": 2, "needle_item": "needle-example"},
           {"kind": "seam", "stitch_class": "602", "ratio_path": "table", "length": {"value": 10, "unit": "cm"},
            "needle_item": "needle-example", "looper_item": "looper-example"}]
    r = calculate({"order": {"quantity": 1}, "operations": ops}, SEED)
    assert all(w.get("code") for w in r["warnings"])
    assert all(all(c for c in op["flag_codes"]) for op in r["operations"] if op["flags"])
    es = display.localized(r, {"operations": ops}, "es")
    assert es["warnings"][0]["flag"] == ("Botón: el hilo por evento es estimado hasta verificarse desenhebrando una "
                                         "muestra o con una cifra del fabricante")
    assert es["warnings"][0]["name"] == "Botón"
    en = display.localized(r, {"operations": ops}, "en")
    assert [w["flag"] for w in en["warnings"]] == [w["flag"] for w in r["warnings"]]


@pytest.mark.parametrize("code", list(words.FLAGS))
def test_every_warning_wording_reads_back_as_its_code(code):
    """An older result stores only the English sentence: each shipped wording reads back as its code, so it
    translates; the Spanish keeps every parameter."""
    en, es = words.FLAGS[code]
    params = {"value": 3.5, "unit": "SPI", "lo": 10.16, "hi": 15.24, "limit": 0.0394, "machine": "Machine A",
              "cls": "516", "parts": "401 + 504", "factor": 0.7285, "table": "Coats", "basis": 17.78, "event": "Button", "source": "514"}
    text = words._FORMAT.format(en, **params)
    assert words.flag_code(text)["code"] == code
    spanish = words.flag_text(text, "es")
    assert spanish != text and "{" not in spanish


def test_a_note_someone_wrote_stays_as_written_and_a_shipped_one_translates():
    assert words.note_text("Our own note", "es") == "Our own note"
    assert words.note_text("by weighing", "es") == "pesando"
    assert words.note_text("approved from result 4, row 2", "es") == "aprobada desde el resultado 4, fila 2"
    # The page used to send this note in the approver's language: it reads as the same code.
    assert words.note_text("aprobada desde el resultado 4, fila 2", "en") == "approved from result 4, row 2"
    assert words.note_text("16 stitches, 3 mm, four-hole button, single-thread chain", "es").startswith("16 puntadas")
    stored = words.stored_note("measured_approved", name="Hem 2")
    assert words.read_note(stored) == ("Measured ratio approved: Hem 2",
                                       {"code": "measured_approved", "params": {"name": "Hem 2"}})
    typed = words.stored_note(typed='{"code": "seed"} is what I typed')
    assert words.read_note(typed) == ('{"code": "seed"} is what I typed', None)
    assert words.read_note("Settings changed")[1] == {"code": "changed", "params": {}}


def test_the_shipped_names_map_is_the_same_on_the_page():
    page = json.loads((ROOT / "frontend" / "src" / "locales" / "shipped.es.json").read_text())
    assert page == words.SHIPPED_ES
    shipped = {e["name"] for e in SEED["events"]} | {c["name"] for c in SEED["catalog"]} | \
        {e["note"] for e in SEED["events"]} | {"White"}
    assert shipped <= set(words.SHIPPED_ES)


def test_a_row_name_someone_typed_stays_and_one_the_run_gave_translates():
    ops = [{"kind": "event", "event": "button", "needle_item": "needle-example"},
           {"kind": "event", "event": "button", "name": "Button", "needle_item": "needle-example"},
           {"kind": "seam", "stitch_class": "301", "length": {"value": 1, "unit": "cm"}, "needle_item": "needle-example",
            "looper_item": "looper-example"}]
    r = calculate({"order": {"quantity": 1}, "operations": ops}, SEED)
    es = display.localized(r, {"operations": ops}, "es")
    assert [op["name"] for op in es["operations"]] == ["Botón", "Button", "Operación 3"]
    # Only what is shown changed: the stored result keeps its own words and every figure.
    assert [op["name"] for op in r["operations"]] == ["Button", "Button", "Operation 3"]
    assert [op["net_m"] for op in es["operations"]] == [op["net_m"] for op in r["operations"]]


# ----- older settings -----

def test_an_older_settings_version_gets_missing_keys_and_no_changed_value():
    old = copy.deepcopy(SEED)
    del old["defaults"]["count"]
    del old["catalog"][0]["source"]
    old["catalog"][0]["note"] = "example item; replace with your own"
    old["catalog"][0]["waste_percent"] = 20
    old["catalog"] = old["catalog"][:2]
    del old["coefficients"]["rows"]["607"]
    read = upgraded(old, SEED)
    assert read["defaults"]["count"] == SEED["defaults"]["count"]
    assert read["catalog"][0]["source"] == "entered" and read["catalog"][0]["waste_percent"] == 20
    assert read["catalog"][0]["note"] == SEED["catalog"][0]["note"]
    # A list or table a configurator edits keeps its own entries: nothing added back.
    assert [c["id"] for c in read["catalog"]] == ["needle-example", "looper-example"]
    assert "607" not in read["coefficients"]["rows"]
    assert check_settings(read) == []
    mine = copy.deepcopy(SEED)
    mine["catalog"][0]["note"] = "Our own note"
    assert upgraded(mine, SEED)["catalog"][0]["note"] == "Our own note"


# ----- the API's own refusals, the shipped sample and the solo user (sweep, Dec 23) -----

def _sample_text(node: ast.expr) -> str | None:
    """A string the code writes, with a made-up value for each field: a role by its code, a role list as the code
    writes it, a name quoted as !r quotes it, a number elsewhere. None for anything that is not a string."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if not isinstance(node, ast.JoinedStr):
        return None
    out = []
    for part in node.values:
        if isinstance(part, ast.Constant):
            out.append(str(part.value))
            continue
        source = ast.unparse(part.value)
        value = "reader, creator, poweruser, admin" if "ROLES" in source else "creator" if source == "role" else "7"
        out.append(repr(value) if part.conversion == ord("r") else value)
    return "".join(out)


def api_problems():
    """Every refusal the API and the accounts code write, read from their code (Python's own parser, so a sentence
    split over lines reads whole): each HTTPException's text or list of texts, and each sentence a function of theirs
    returns."""
    found = []
    for name in ("main.py", "auth.py"):
        for node in ast.walk(ast.parse((ROOT / "backend" / "app" / name).read_text())):
            # An HTTPException's text, or the text of a refusal the server's own guard makes (refused, in main.py).
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("HTTPException", "refused") \
                    and len(node.args) > 1:
                arg = node.args[-1]
                texts = [_sample_text(e) for e in arg.elts] if isinstance(arg, ast.List) else [_sample_text(arg)]
            elif isinstance(node, ast.Return) and node.value is not None:
                texts = [_sample_text(node.value)]
            else:
                continue
            # A hash and an empty answer are not problems.
            found += [t for t in texts if t and t[0].isupper() and not t.startswith("scrypt")]
    return found


def test_every_refusal_the_api_writes_reads_in_spanish():
    problems = api_problems()
    assert "The password needs at least 7 characters" in problems and len(problems) >= 14
    assert {"The request is too large", "Cross-site requests are refused"} <= set(problems)
    # A list refusal, a sentence split over lines and a quoted name are read too.
    assert {"A run takes at most 7 operations", "The last active Admin cannot be removed or demoted",
            "The settings changed since version 7; version 7 is now the latest. Reload them and make your change "
            "again.", "This measured ratio is already in the library as '7'"} <= set(problems)
    assert [p for p in problems if not words.translate_problem(p, "es")[1]] == []
    assert {p: english_left(words.problem(p, "es")) for p in problems if english_left(words.problem(p, "es"))} == {}
    assert words.problem("The password needs at least 10 characters", "es") == \
        "La contraseña necesita al menos 10 caracteres"
    # A role reads by the page's Spanish name for it, not its code.
    assert words.problem("This needs the creator role or above", "es") == "Esto necesita el rol Creador o uno mayor"
    assert words.problem("Role must be one of reader, creator, poweruser, admin", "es") == \
        "El rol debe ser uno de Lector, Creador, Usuario avanzado, Administrador"
    page = json.loads((ROOT / "frontend" / "src" / "locales" / "es.json").read_text())
    assert words.ROLES_ES == {k: page["calc"]["role"][k] for k in ("reader", "creator", "poweruser", "admin")}


def test_a_refused_request_field_reads_by_its_spanish_word():
    assert words.request_field(["password"]) == "contraseña"
    assert words.request_field(["shares", "needle"]) == "reparto.aguja"
    assert words.request_field(["inputs", 0]) == "datos del cálculo.0"
    assert words.request_field([]) == "petición"


def test_the_sample_words_and_the_solo_user_are_the_pages_own():
    """The backend's map of the shipped sample's words, and the solo user's Spanish name, are the page's (locales)."""
    en = json.loads((ROOT / "frontend" / "src" / "locales" / "en.json").read_text())
    es = json.loads((ROOT / "frontend" / "src" / "locales" / "es.json").read_text())
    pairs = {en["sample"][k]: es["sample"][k] for k in ("order", "product", "description")} | \
        {en["sample"]["rows"][c]: es["sample"]["rows"][c] for c in en["sample"]["rows"]}
    older = {text: es["sample"][key] for text, key in words.SAMPLE_OLDER.items()}
    assert words.SAMPLE_ES == pairs | older
    # The page's own copy of the older wordings (lib/shipped.ts, written out there) is the backend's.
    page_older = re.findall(r"\['([^']+)', esPage\.sample\.(\w+)\]", (ROOT / "frontend" / "src" / "lib" / "shipped.ts").read_text())
    assert dict(page_older) == words.SAMPLE_OLDER
    assert words.PEOPLE_ES == {en["app"]["soloUser"]: es["app"]["soloUser"]} and words.SOLO_USER == en["app"]["soloUser"]
    assert words.person("Solo user", "es", solo=True) == "Usuario del modo solo"
    assert words.person("Solo user", "en", solo=True) == "Solo user"
    assert words.person("ana", "es", solo=True) == "ana"
    # In team mode an account a person named "Solo user" reads as named.
    assert words.person("Solo user", "es", solo=False) == "Solo user"


def test_a_sample_row_and_order_read_in_spanish_and_other_typed_text_stays():
    ops = [{"kind": "seam", "name": "Over-edge, 2 threads", "stitch_class": "503", "length": {"value": 10, "unit": "cm"},
            "needle_item": "needle-example", "looper_item": "looper-example"},
           {"kind": "seam", "name": "Back seam", "stitch_class": "301", "length": {"value": 10, "unit": "cm"},
            "needle_item": "needle-example", "looper_item": "looper-example"}]
    order = {"name": "Denim test seams", "product": "Denim jeans, sample style",
             "description": "Made-up sample: over-edge and safety stitches on denim", "quantity": 1}
    r = calculate({"order": order, "operations": ops}, SEED)
    es = display.localized(r, {"operations": ops}, "es")
    assert [op["name"] for op in es["operations"]] == ["Sobrehilado, 2 hilos", "Back seam"]
    assert (es["order"]["name"], es["order"]["product"], es["order"]["description"]) == (
        "Costuras de prueba en mezclilla", "Pantalón de mezclilla, estilo de muestra",
        "Muestra inventada: sobrehilado y puntada de seguridad en mezclilla")
    assert display.localized(r, {"operations": ops}, "en")["order"]["name"] == "Denim test seams"
    assert r["order"]["name"] == "Denim test seams" and r["operations"][0]["name"] == "Over-edge, 2 threads"


def test_spanish_names_the_poweruser_and_admin_roles_as_the_embroidery_calculator_does():
    """The owner's Mac recheck (Dec 23): in Spanish the roles read Usuario avanzado and Administrador, never PowerUser
    or Admin, in a refusal, a flag on a result and the role list."""
    assert words.ROLES_ES["poweruser"] == "Usuario avanzado" and words.ROLES_ES["admin"] == "Administrador"
    assert words.problem("Only a PowerUser or Admin may change a setting for one run", "es") == \
        "Solo el Usuario avanzado y el Administrador pueden cambiar un ajuste para un cálculo"
    assert words.problem("The last active Admin cannot be removed or demoted", "es") == \
        "La última cuenta de Administrador activa no se puede quitar ni bajar de rol"
    flag = words.flag_text("measured ratio, used for this run only until a PowerUser or Admin approves it", "es")
    assert flag == "razón medida, usada solo en este cálculo hasta que el Usuario avanzado o el Administrador la apruebe"
    spanish = [es for _, es in [*words.FLAGS.values(), *words.NOTES.values(), *words.PROBLEMS, *words.PLACES]]
    spanish += [*words.SHIPPED_ES.values(), *words.ROLES_ES.values()]
    assert not [text for text in spanish if re.search(r"PowerUser|\bAdmin\b", text)]
