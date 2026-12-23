"""Through the real server: a refusal names its problem in the page's language, stored notes and warnings read in the
reader's language, a run compares its settings with the ones the store started from, and every report follows one
order (docs/SETTLED.md, Dec 23): thread per item, operations, warnings, then what this run changed."""

import io
import json

from openpyxl import load_workbook
from pdftext import pdf_text

from test_api import Client, seam_run, signed_in


def es(client: Client, method: str, path: str, body=None):
    status, _, raw = client.call(method, path, body, {"Accept-Language": "es-MX,es;q=0.9"})
    return status, json.loads(raw) if raw else None


def test_a_refused_run_names_its_problem_in_the_page_language(server):
    client = Client(server)
    run = seam_run()
    del run["inputs"]["operations"][0]["length"]
    status, answer = es(client, "POST", "/api/preview", run)
    assert status == 422
    assert answer["detail"] == ["Fila 1: falta el largo de costura"]
    status, answer = client.json("POST", "/api/preview", run)
    assert answer["detail"] == ["Row 1: seam length is missing"]


def test_a_stale_save_and_a_repeated_approval_are_refused_in_spanish(server):
    client = Client(server)
    _, settings = client.json("GET", "/api/settings")
    stale = settings["version"] - 1 if settings["version"] > 1 else 0
    status, answer = es(client, "PUT", "/api/settings", {"settings": settings["settings"], "base_version": stale})
    assert status == 409 and answer["detail"].startswith("Los ajustes cambiaron desde la versión")
    entry = {"name": "Hem test", "stitch_class": "301", "ratio": 2.61, "shares": {"needle": 50, "looper": 50},
             "weighed": False, "from_result": 1, "from_row": 1}
    assert client.json("POST", "/api/measured", entry)[0] == 200
    status, answer = es(client, "POST", "/api/measured", entry)
    assert status == 409 and answer["detail"] == "Esta razón medida ya está en la biblioteca como 'Hem test'"


def test_a_ratio_approved_from_the_spanish_page_keeps_the_stored_name_of_an_unnamed_row(server):
    """The page shows an unnamed row as "Operación 1" in Spanish and sends that name with the approval; the library
    and the version note keep the name the result stores, so each reader reads it in their own language."""
    client = Client(server)
    op = {"kind": "seam", "stitch_class": "301", "length": {"value": 50, "unit": "cm"}, "ratio_path": "measured",
          "measured": {"method": "ratio", "ratio": 3.37}, "needle_item": "needle-example",
          "looper_item": "needle-example"}
    status, saved = client.json("POST", "/api/runs", {"inputs": {"order": {"quantity": 10}, "operations": [op]}})
    assert status == 200
    status, view = es(client, "GET", f"/api/runs/{saved['id']}?lang=es")
    shown = view["results"]["operations"][0]
    assert shown["name"] == "Operación 1"
    entry = {"name": shown["name"], "stitch_class": shown["stitch_class"], "ratio": shown["ratio"],
             "shares": {"needle": 50, "looper": 50}, "weighed": False, "from_result": saved["id"], "from_row": 1}
    status, made = es(client, "POST", "/api/measured", entry)
    assert status == 200
    _, after = client.json("GET", "/api/settings")
    library = next(m for m in after["settings"]["measured_library"] if m["id"] == made["id"])
    assert library["name"] == "Operation 1"
    assert after["history"][0]["note_shown"] == {"en": "Measured ratio approved: Operation 1",
                                                 "es": "Razón medida aprobada: Operación 1"}


def test_notes_the_app_writes_are_stored_as_codes_and_read_in_both_languages(server):
    client = Client(server)
    _, settings = client.json("GET", "/api/settings")
    status, _ = client.json("PUT", "/api/settings", {"settings": settings["settings"],
                                                     "base_version": settings["version"]})
    assert status == 200
    entry = {"name": "Hem by weighing", "stitch_class": "301", "ratio": 2.93, "shares": {"needle": 40, "looper": 60},
             "weighed": True, "from_result": 7, "from_row": 2}
    status, made = client.json("POST", "/api/measured", entry)
    assert status == 200
    _, after = client.json("GET", "/api/settings")
    notes = [h["note_shown"] for h in after["history"][:2]]
    assert notes == [{"en": "Measured ratio approved: Hem by weighing", "es": "Razón medida aprobada: Hem by weighing"},
                     {"en": "Settings changed", "es": "Ajustes cambiados"}]
    assert after["history"][-1]["note_shown"] == {"en": "Seed file", "es": "Archivo inicial"}
    assert after["measured_notes"][made["id"]] == {"en": "approved from result 7, row 2",
                                                   "es": "aprobada desde el resultado 7, fila 2"}
    # A typed note stays as typed, in both languages.
    status, _ = client.json("PUT", "/api/settings", {"settings": after["settings"], "base_version": after["version"],
                                                     "note": "Our own words"})
    _, last = client.json("GET", "/api/settings")
    assert last["history"][0]["note_shown"] == {"en": "Our own words", "es": "Our own words"}


def test_a_typed_note_that_starts_like_a_code_reads_back_whole_at_the_longest_length_allowed(server):
    client = Client(server)
    typed = '{"code": "seed"} ' + "x" * 282 + '"'  # 300 characters, with a quote the wrapper escapes
    assert len(typed) == 300
    _, settings = client.json("GET", "/api/settings")
    status, _ = client.json("PUT", "/api/settings", {"settings": settings["settings"],
                                                     "base_version": settings["version"], "note": typed})
    assert status == 200
    _, after = client.json("GET", "/api/settings")
    assert after["history"][0]["note_shown"] == {"en": typed, "es": typed}


def test_a_reworded_note_alone_is_not_a_setting_that_differs(server):
    client = Client(server)
    _, settings = client.json("GET", "/api/settings")
    body = settings["settings"]
    body["events"][0]["note"] = "Our own wording for the button"
    body["catalog"][0]["name"] = "Our needle thread"
    assert client.json("PUT", "/api/settings", {"settings": body, "base_version": settings["version"]})[0] == 200
    status, view = client.json("POST", "/api/preview", seam_run())
    assert status == 200
    paths = [d["path"] for d in view["results"]["settings_differences"]]
    assert not any(p.endswith((".note", ".name")) for p in paths)


def test_a_one_run_change_shows_the_value_the_saved_settings_hold(server):
    client = Client(server)
    _, settings = client.json("GET", "/api/settings")
    body = settings["settings"]
    next(i for i in body["catalog"] if i["id"] == "needle-example")["waste_percent"] = 11
    assert client.json("PUT", "/api/settings", {"settings": body, "base_version": settings["version"]})[0] == 200
    run = seam_run()
    run["one_run_changes"] = [{"path": "catalog.needle-example.waste_percent", "value": 5}]
    status, view = client.json("POST", "/api/preview", run)
    assert status == 200
    assert view["results"]["one_run_defaults"] == {"catalog.needle-example.waste_percent": 11}


def test_every_report_follows_one_order_and_reads_in_spanish(server):
    client = Client(server)
    run = seam_run()
    run["inputs"]["operations"].append({"kind": "event", "event": "button", "count": 2, "needle_item": "needle-example",
                                        "looper_item": "needle-example"})
    status, saved = client.json("POST", "/api/runs", run)
    assert status == 200
    rid = saved["id"]

    def export(fmt, lang="es"):
        status, headers, body = client.call("GET", f"/api/runs/{rid}/export?format={fmt}&lang={lang}")
        assert status == 200
        return headers, body

    headers, pdf = export("pdf")
    assert f'resultado-hilo-{rid}.pdf' in headers["content-disposition"]
    lines = pdf_text(pdf).splitlines()
    appendix = lines[lines.index("Apéndice: tablas completas"):]
    order = ["Hilo por artículo", "Operaciones", "Advertencias", "Lo que cambió este cálculo"]
    assert [appendix.index(t) for t in order] == sorted(appendix.index(t) for t in order)
    text = " ".join(lines)
    assert "Botón: el hilo por evento es estimado" in text and " to " not in text
    _, book = export("xlsx")
    names = load_workbook(io.BytesIO(book)).sheetnames
    assert [names.index(t) for t in order] == sorted(names.index(t) for t in order)
    _, csv_bytes = export("csv")
    csv_text = csv_bytes.decode("utf-8-sig")
    at = [csv_text.index(t) for t in ("Operaciones", "Advertencias", "Lo que cambió este cálculo")]
    assert at == sorted(at) and "Botón" in csv_text
    # The English hand-off file keeps the engine's English warnings, by design.
    _, handoff = export("json")
    assert any("is estimated" in f for f in json.loads(handoff)["flags"])


def test_a_result_reads_in_the_language_asked_for(server):
    client = Client(server)
    run = seam_run()
    run["inputs"]["operations"].append({"kind": "event", "event": "button", "needle_item": "needle-example"})
    status, saved = client.json("POST", "/api/runs", run)
    status, view = client.json("GET", f"/api/runs/{saved['id']}?lang=es")
    results = view["results"]
    assert results["operations"][1]["name"] == "Botón"
    assert results["operations"][1]["path"] == "event"
    assert next(i for i in results["items"] if i["item"] == "needle-example")["color"] == "Blanco"
    assert any("Botón:" in w["flag"] for w in results["warnings"])
    # The stored result keeps its own words.
    status, view = client.json("GET", f"/api/runs/{saved['id']}?lang=en")
    assert view["results"]["operations"][1]["name"] == "Button"


def test_a_request_of_the_wrong_shape_names_its_field_in_spanish(server):
    client = Client(server)
    status, answer = es(client, "POST", "/api/measured", {"name": "x", "stitch_class": "301", "ratio": -1,
                                                          "shares": {"needle": 100}})
    # The field by the page's Spanish word, not its English code (sweep, Dec 23).
    assert status == 422 and answer["detail"][0]["msg"] == "razón: valor no válido"
    status, answer = client.json("POST", "/api/measured", {"name": "x", "stitch_class": "301", "ratio": -1,
                                                           "shares": {"needle": 100}})
    assert status == 422 and "greater than 0" in answer["detail"][0]["msg"]


def test_an_account_refusal_reads_in_spanish_with_the_pages_role_names(team_server):
    """Sweep, Dec 23: the short-password refusal read in English on the Spanish page, and a role by its code."""
    admin = signed_in(team_server, "admin")
    status, answer = es(admin, "POST", "/api/users", {"username": "new-one", "password": "short", "role": "reader"})
    assert status == 422 and answer["detail"] == ["La contraseña necesita al menos 10 caracteres"]
    reader = signed_in(team_server, "reader")
    status, answer = es(reader, "POST", "/api/runs", seam_run())
    assert status == 403 and answer["detail"] == "Esto necesita el rol Creador o uno mayor"


def test_the_exports_name_the_full_tables_with_the_page_words():
    """The four full tables carry the page's own headings in every export, in both languages (one word per thing)."""
    from pathlib import Path

    from app.exports import WORDS
    locales = Path(__file__).resolve().parents[2] / "frontend" / "src" / "locales"
    for lang in ("en", "es"):
        page = json.loads((locales / f"{lang}.json").read_text())["result"]
        x = WORDS[lang]
        assert [x["items_table"], x["ops_table"], x["warnings_table"], x["settings_table"]] == \
            [page["items"], page["operations"], page["warnings"], page["settingsUsed"]]
    assert not any("corrida" in str(v) for v in WORDS["es"].values())
