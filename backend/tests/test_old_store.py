"""A store an older version made, opened through today's real server: version 1's own database (commit cd9e255, Dec
16), its seed and two results as that commit's server saved them (old_data/dec16_store.json). The settings read as
today's without a change nobody made, every saved result opens on screen and in every export, in both languages and
units, and what it did not record says so; nothing stored is changed."""

import csv
import http.client
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from openpyxl import load_workbook
from pdftext import pdf_text

from app.main import create_app
from app.store import SavedResult, SettingsVersion, Store
from conftest import serve

OLD = json.loads((Path(__file__).resolve().parent / "old_data" / "dec16_store.json").read_text())


@pytest.fixture(scope="module")
def old(site, tmp_path_factory):
    path = tmp_path_factory.mktemp("old") / "thread.sqlite"
    store = Store(f"sqlite:///{path}")
    with store.session() as s:
        s.query(SettingsVersion).delete()  # the new file's own seed goes: the old store's rows take its place
        moment = datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc)
        for v in OLD["settings_versions"]:
            s.add(SettingsVersion(created_at=moment, created_by=v["created_by"], note=v["note"],
                                  body=json.dumps(v["body"])))
        s.flush()
        rows = [SavedResult(created_at=moment, created_by=r["created_by"], settings_version=1,
                            inputs=json.dumps(r["inputs"]), one_run_changes=json.dumps(r["one_run_changes"]),
                            results=json.dumps(r["results"])) for r in OLD["saved_results"]]
        s.add_all(rows)
        s.commit()
        # The old store's own results, by id: a later test adds one of its own, so none counts what the store holds.
        ids = [row.id for row in rows]
    for address in serve(create_app(site, store, "solo")):
        yield address, store, ids


def call(server, method, path, body=None, lang="en"):
    host, port = server
    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        headers = {"Host": f"{host}:{port}", "Accept-Language": lang}
        data = None if body is None else json.dumps(body).encode()
        if data:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, data, headers)
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        conn.close()


def test_the_settings_read_as_today_and_a_run_lists_no_change_nobody_made(old):
    server, store, _ = old
    status, _, raw = call(server, "GET", "/api/settings")
    assert status == 200
    answer = json.loads(raw)
    # Its seed note, a shipped wording, reads in either language; its old catalog note reads in today's wording.
    assert answer["history"][0]["note_shown"] == {"en": "Seed file", "es": "Archivo inicial"}
    assert answer["history"][0]["by_seed"] is True
    needle = next(i for i in answer["settings"]["catalog"] if i["id"] == "needle-example")
    assert needle["note"] == "example item with a flat placeholder price; replace with your own"
    # The list a configurator edits is not added to: today's sample thread item is not put in this catalog.
    assert [i["id"] for i in answer["settings"]["catalog"]] == ["needle-example", "looper-example"]
    run = {"inputs": {"order": {"quantity": 2}, "operations": [
        {"kind": "seam", "stitch_class": "301", "length": {"value": 10, "unit": "cm"}, "needle_item": "needle-example",
         "looper_item": "looper-example"}]}}
    status, _, raw = call(server, "POST", "/api/preview?lang=es", run)
    assert status == 200
    assert json.loads(raw)["results"]["settings_differences"] == []
    # Nothing stored was changed by reading it.
    with store.session() as s:
        assert json.loads(s.get(SettingsVersion, 1).body) == OLD["settings_versions"][0]["body"]
        assert s.get(SettingsVersion, 1).note == "Seed file"


@pytest.mark.parametrize("lang", ["en", "es"])
@pytest.mark.parametrize("units", ["us", "metric"])
def test_every_old_result_opens_and_exports_and_says_what_it_did_not_record(old, lang, units):
    server, store, ids = old
    status, _, raw = call(server, "GET", "/api/runs")
    assert set(ids) <= {r["id"] for r in json.loads(raw)} and len(ids) == 2
    missing = {"en": "was not recorded for this result", "es": "no quedó registrado para este resultado"}[lang]
    for result_id in ids:
        status, _, raw = call(server, "GET", f"/api/runs/{result_id}?lang={lang}&units={units}", lang=lang)
        assert status == 200, raw[:300]
        view = json.loads(raw)
        assert view["math"] == []  # saved before the math view: no math rather than a partial one
        for fmt in ("csv", "xlsx", "pdf", "json"):
            status, headers, body = call(server, "GET",
                                         f"/api/runs/{result_id}/export?format={fmt}&lang={lang}&units={units}")
            assert status == 200, (result_id, fmt, body[:300])
            if fmt == "pdf":
                assert missing in pdf_text(body).replace("\n", " ")
            if fmt == "xlsx":
                load_workbook(io.BytesIO(body))
            if fmt == "csv":
                list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
    # The figures are the stored ones: the first result's per-garment weights, unchanged.
    status, _, raw = call(server, "GET", f"/api/runs/{ids[0]}?lang={lang}&units={units}")
    stored = OLD["saved_results"][0]["results"]["items"]
    assert [i["per_garment_g"] for i in json.loads(raw)["results"]["items"]] == [i["per_garment_g"] for i in stored]


def test_an_old_result_reads_in_spanish_on_the_spanish_page(old):
    server, _, ids = old
    first = ids[0]
    status, _, raw = call(server, "GET", f"/api/runs/{first}?lang=es&units=metric", lang="es")
    results = json.loads(raw)["results"]
    # Its warnings, stored as English sentences, read in Spanish because they are shipped wordings.
    flags = [w["flag"] for w in results["warnings"]]
    assert flags and all("is estimated" not in f and "extrapolated" not in f for f in flags)
    assert any("se extrapola" in f or "estimado" in f for f in flags)
    # The example thread items and the event the run named read in Spanish; a row a person named stays as named.
    assert {i["name"] for i in results["items"]} == {"Hilo de aguja de ejemplo", "Hilo de looper de ejemplo"}
    event = next(op for op in results["operations"] if op["kind"] == "event")
    assert event["name"] == "Presilla en forma de ojillo"


def test_a_result_missing_an_item_figure_opens_and_says_not_recorded(old):
    """A result whose thread item lacks figures later versions write (here its tex and weights): it opens and exports,
    and each missing figure reads "not recorded"; none is worked out again."""
    server, store, _ = old
    record = json.loads(json.dumps(OLD["saved_results"][0]))
    for line in record["results"]["items"]:
        for key in ("tex", "per_garment_g", "per_garment_lb", "per_garment_yd", "per_order_lb", "per_order_g"):
            line.pop(key)
    with store.session() as s:
        row = SavedResult(created_at=datetime(2026, 12, 16, tzinfo=timezone.utc), created_by="someone",
                          settings_version=1, inputs=json.dumps(record["inputs"]),
                          one_run_changes=json.dumps(record["one_run_changes"]), results=json.dumps(record["results"]))
        s.add(row)
        s.commit()
        rid = row.id
    for lang, words_ in (("en", "not recorded"), ("es", "no registrado")):
        for units in ("us", "metric"):
            status, _, raw = call(server, "GET", f"/api/runs/{rid}?lang={lang}&units={units}")
            assert status == 200 and json.loads(raw)["math"] == []
            for fmt in ("csv", "xlsx", "pdf", "json"):
                status, _, body = call(server, "GET", f"/api/runs/{rid}/export?format={fmt}&lang={lang}&units={units}")
                assert status == 200, (fmt, lang, units, body[:300])
                if fmt == "csv":
                    assert words_ in body.decode("utf-8-sig")


# The tables and columns version 1 made (commit cd9e255, app/store.py). The store has no migrations: it creates what
# is missing and never alters a table, so a column added, removed or changed here would leave every older database
# without it. Such a change needs a migration first; this test fails until one is written.
VERSION_1_COLUMNS = {
    "settings_versions": ["id", "created_at", "created_by", "note", "body"],
    "users": ["id", "username", "password_hash", "role", "active", "created_at"],
    "login_sessions": ["token_hash", "user_id", "expires_at"],
    "saved_results": ["id", "created_at", "created_by", "settings_version", "inputs", "one_run_changes", "results"],
    "last_inputs": ["username", "inputs"],
}


def test_the_stored_tables_keep_the_columns_version_1_made():
    from app.store import Base
    assert {name: [c.name for c in table.columns] for name, table in Base.metadata.tables.items()} == \
        VERSION_1_COLUMNS


# ----- a store the previous version (commit f208382, Dec 22) wrote: its results list changes nobody made -----

DEC22 = json.loads((Path(__file__).resolve().parent / "old_data" / "dec22_store.json").read_text())


@pytest.fixture(scope="module")
def dec22(site, tmp_path_factory):
    path = tmp_path_factory.mktemp("dec22") / "thread.sqlite"
    store = Store(f"sqlite:///{path}")
    with store.session() as s:
        s.query(SettingsVersion).delete()
        moment = datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc)
        for v in DEC22["settings_versions"]:
            s.add(SettingsVersion(created_at=moment, created_by=v["created_by"], note=v["note"],
                                  body=json.dumps(v["body"])))
        s.flush()
        rows = [SavedResult(created_at=moment, created_by=r["created_by"], settings_version=r["settings_version"],
                            inputs=json.dumps(r["inputs"]), one_run_changes=json.dumps(r["one_run_changes"]),
                            results=json.dumps(r["results"])) for r in DEC22["saved_results"]]
        s.add_all(rows)
        s.commit()
        ids = [row.id for row in rows]
    for address in serve(create_app(site, store, "solo")):
        yield address, store, ids


@pytest.mark.parametrize("lang", ["en", "es"])
def test_a_result_the_previous_version_saved_lists_only_the_changes_someone_made(dec22, lang):
    """The previous version compared a result's settings with the seed file it shipped, so on an older store it stored
    five changes nobody made (two cone prices the seed later filled in, two reworded notes, a seed thread item the
    store never had). Read today, on screen and in every export, a result lists only what someone changed (here the
    one-run waste %, on the second result); the stored list is not changed."""
    server, store, (plain_run, changed_run, _) = dec22
    assert [len(r["results"]["settings_differences"]) for r in DEC22["saved_results"]] == [5, 6, 5]
    _, _, raw = call(server, "GET", f"/api/runs/{plain_run}?lang={lang}&units=metric", lang=lang)
    assert json.loads(raw)["results"]["settings_differences"] == []
    _, _, raw = call(server, "GET", f"/api/runs/{changed_run}?lang={lang}&units=metric", lang=lang)
    results = json.loads(raw)["results"]
    assert [d["path"] for d in results["settings_differences"]] == ["catalog.needle-example.waste_percent"]
    for result_id in (plain_run, changed_run):
        for fmt in ("csv", "pdf", "xlsx"):
            status, _, body = call(server, "GET", f"/api/runs/{result_id}/export?format={fmt}&lang={lang}&units=us")
            assert status == 200
            if fmt == "csv":
                text = body.decode("utf-8-sig")
            elif fmt == "pdf":
                text = pdf_text(body)
            else:
                book = load_workbook(io.BytesIO(body))
                text = "\n".join(str(c.value) for ws in book for row in ws.iter_rows() for c in row if c.value)
            for nobody in ("spun-polyester-63", "placeholder price", "precio redondo", "cone price", "precio del cono"):
                assert nobody not in text, (result_id, fmt, nobody)
    # Nothing stored was changed by reading it.
    with store.session() as s:
        for row_id, record in zip((plain_run, changed_run), DEC22["saved_results"]):
            assert json.loads(s.get(SavedResult, row_id).results) == record["results"]


def test_a_result_the_previous_version_saved_reads_in_spanish(dec22):
    """Its unnamed rows, its event, its thread items and the solo user read in Spanish on the Spanish page and in the
    Spanish exports; the change list names the event by its Spanish name."""
    server, _, (_, changed_run, _) = dec22
    _, _, raw = call(server, "GET", f"/api/runs/{changed_run}?lang=es&units=metric", lang="es")
    results = json.loads(raw)["results"]
    assert [op["name"] for op in results["operations"]] == ["Operación 1", "Botón", "Operación 3"]
    event = next(op for op in results["operations"] if op["kind"] == "event")
    assert next(v for v in event["values"] if v["name"] == "event")["shown"] == "Botón"
    _, _, csv_body = call(server, "GET", f"/api/runs/{changed_run}/export?format=csv&lang=es&units=metric")
    _, _, pdf_body = call(server, "GET", f"/api/runs/{changed_run}/export?format=pdf&lang=es&units=metric")
    for text in (csv_body.decode("utf-8-sig"), pdf_text(pdf_body)):
        assert "Usuario del modo solo" in text and "Solo user" not in text
        assert "Operation" not in text and "Button" not in text


def _export_text(server, result_id, fmt, lang):
    _, _, body = call(server, "GET", f"/api/runs/{result_id}/export?format={fmt}&lang={lang}&units=us")
    if fmt == "csv":
        return body.decode("utf-8-sig")
    if fmt == "pdf":
        return pdf_text(body)
    book = load_workbook(io.BytesIO(body))
    return "\n".join(" | ".join(str(c.value) for c in row if c.value is not None) for ws in book
                     for row in ws.iter_rows())


@pytest.mark.parametrize("lang", ["en", "es"])
def test_a_real_change_on_a_later_settings_version_reads_from_the_store_first_value(dec22, lang):
    """The third result ran on settings version 2, where someone set the needle thread's cone price to 12; the store's
    first version left it blank. The previous version stored that change as from its seed's 10 ("10 -> 12"). Read today
    it is kept, and reads from the store's first value, blank, on screen and in CSV, PDF and XLSX; the stored result is
    not changed."""
    server, store, (_, _, on_version_2) = dec22
    record = DEC22["saved_results"][2]
    assert record["settings_version"] == 2
    stored = {d["path"]: d for d in record["results"]["settings_differences"]}
    assert (stored["catalog.needle-example.cone_price"]["default"], stored["catalog.needle-example.cone_price"]["used"]) \
        == (10, 12)
    _, _, raw = call(server, "GET", f"/api/runs/{on_version_2}?lang={lang}&units=us", lang=lang)
    results = json.loads(raw)["results"]
    assert results["settings_differences"] == [{"path": "catalog.needle-example.cone_price", "default": None,
                                                "used": 12}]
    blank = {"en": "blank", "es": "vacío"}[lang]
    assert results["shown"]["differences"] == [{"default": blank, "used": "12"}]
    label = {"en": "Example needle thread: cone price", "es": "Hilo de aguja de ejemplo: precio del cono"}[lang]
    for fmt in ("csv", "pdf", "xlsx"):
        # The change list's row: the setting, then its default and the value used (a CSV row, a PDF table's cells, a
        # sheet row), read as its cells in order.
        cells = [c.strip() for c in re.split(r"[\n,|]", _export_text(server, on_version_2, fmt, lang)) if c.strip()]
        rows = [cells[k + 1:k + 3] for k, c in enumerate(cells) if c == label]
        assert rows == [[blank, "12"]], (fmt, rows)
    with store.session() as s:
        assert json.loads(s.get(SavedResult, on_version_2).results) == record["results"]
