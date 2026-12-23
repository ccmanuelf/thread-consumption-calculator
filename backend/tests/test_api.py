"""The API through the real wiring: a real server on a real port, the real database file, HTTP the way the page sends it."""

import copy
import csv
import http.client
import io
import json
from typing import Any

import pytest
from openpyxl import load_workbook
from pdftext import pdf_text


class Client:
    def __init__(self, server: tuple[str, int]):
        self.host, self.port = server
        self.cookie: str | None = None

    def call(self, method: str, path: str, body: Any = None, headers: dict[str, str] | None = None
             ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        sent = {"Host": f"{self.host}:{self.port}", **(headers or {})}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            sent["Content-Type"] = "application/json"
        if self.cookie:
            sent["Cookie"] = self.cookie
        try:
            connection.request(method, path, body=data, headers=sent)
            response = connection.getresponse()
            got = {k.lower(): v for k, v in response.getheaders()}
            if "set-cookie" in got:
                value = got["set-cookie"].split(";", 1)[0]
                self.cookie = None if value.endswith("=") or '=""' in value else value
            return response.status, got, response.read()
        finally:
            connection.close()

    def json(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        status, _, raw = self.call(method, path, body)
        return status, json.loads(raw) if raw else None


def seam_run(cone_price: float | None = None) -> dict[str, Any]:
    return {"inputs": {"order": {"name": "Example order 1", "quantity": 100}, "operations": [
        {"kind": "seam", "name": "Side seam", "stitch_class": "301", "length": {"value": 100, "unit": "cm"},
         "count": 1, "density": {"value": 5, "unit": "st/cm"}, "thickness": {"value": 1, "unit": "mm"},
         "ratio_path": "parametric", "needle_item": "needle-example",
         "looper_item": "needle-example"}]}}


# ----- solo mode -----

def test_solo_mode_is_admin_without_sign_in(server: tuple[str, int]) -> None:
    status, me = Client(server).json("GET", "/api/me")
    assert status == 200
    assert me == {"mode": "solo", "user": "Solo user", "role": "admin", "needs_admin": False}


def test_a_run_is_calculated_saved_and_read_back(server: tuple[str, int]) -> None:
    client = Client(server)
    status, saved = client.json("POST", "/api/runs", seam_run())
    assert status == 200
    # 301 at 5 st/cm, 1 mm: R = A + B×t/s from the seeded coefficients; the known answers pin the number itself.
    op = saved["results"]["operations"][0]
    assert op["path"] == "parametric"
    assert saved["results"]["order"]["quantity"] == 100
    status, again = client.json("GET", f"/api/runs/{saved['id']}")
    assert status == 200
    assert again == saved
    status, listed = client.json("GET", "/api/runs")
    assert listed[0]["id"] == saved["id"]
    assert listed[0]["order"]["name"] == "Example order 1"
    status, last = client.json("GET", "/api/last-inputs")
    assert last["inputs"] == seam_run()["inputs"]


def test_a_missing_input_stops_the_run_and_names_it(server: tuple[str, int]) -> None:
    run = seam_run()
    del run["inputs"]["operations"][0]["length"]
    status, body = Client(server).json("POST", "/api/runs", run)
    assert status == 422
    assert any("length" in problem for problem in body["detail"])


def test_saved_results_are_add_only(server: tuple[str, int]) -> None:
    client = Client(server)
    _, saved = client.json("POST", "/api/runs", seam_run())
    for method in ("PUT", "PATCH", "DELETE"):
        status, _, _ = client.call(method, f"/api/runs/{saved['id']}", {})
        assert status == 405


def test_a_settings_change_makes_a_new_version_and_results_record_it(server: tuple[str, int]) -> None:
    client = Client(server)
    _, current = client.json("GET", "/api/settings")
    settings = current["settings"]
    settings["defaults"]["waste_percent"]["value"] = 20
    status, made = client.json("PUT", "/api/settings", {"settings": settings, "note": "waste 20",
                                                              "base_version": current["version"]})
    assert status == 200
    assert made["version"] == current["version"] + 1
    _, saved = client.json("POST", "/api/runs", seam_run())
    assert saved["settings_version"] == made["version"]
    _, after = client.json("GET", "/api/settings")
    assert after["history"][0]["note"] == "waste 20"


def test_settings_that_do_not_check_out_are_refused(server: tuple[str, int]) -> None:
    client = Client(server)
    _, current = client.json("GET", "/api/settings")
    settings = current["settings"]
    settings["shares"]["tables"]["coats"]["rows"]["301"] = {"needle": 60, "looper": 30, "cover": 0}
    status, body = client.json("PUT", "/api/settings", {"settings": settings, "base_version": current["version"]})
    assert status == 422
    assert any("not 100%" in problem for problem in body["detail"])


def test_a_one_run_change_is_used_for_that_run_and_marked(server: tuple[str, int]) -> None:
    client = Client(server)
    _, plain = client.json("POST", "/api/runs", seam_run())
    run = seam_run()
    run["one_run_changes"] = [{"path": "catalog.needle-example.waste_percent", "value": 0}]
    status, changed = client.json("POST", "/api/runs", run)
    assert status == 200
    assert changed["one_run_changes"] == run["one_run_changes"]
    assert changed["results"]["one_run_changes"] == run["one_run_changes"]
    assert {"path": "catalog.needle-example.waste_percent", "default": 15, "used": 0} in \
        changed["results"]["settings_differences"]
    item_plain = plain["results"]["items"][0]
    item_changed = changed["results"]["items"][0]
    assert item_changed["per_garment_m"] < item_plain["per_garment_m"]
    _, settings = client.json("GET", "/api/settings")
    assert settings["settings"]["catalog"][0]["waste_percent"] != 0


def test_a_measured_ratio_is_approved_into_the_library(server: tuple[str, int]) -> None:
    client = Client(server)
    status, made = client.json("POST", "/api/measured", {"name": "Measured 301", "stitch_class": "301", "ratio": 2.6,
                                                          "shares": {"needle": 50, "looper": 50}})
    assert status == 200
    _, settings = client.json("GET", "/api/settings")
    library = settings["settings"]["measured_library"]
    assert library[-1]["id"] == made["id"]
    assert library[-1]["source"] == "measured"


def test_a_settings_change_from_an_old_version_is_refused_and_saves_nothing(server: tuple[str, int]) -> None:
    client = Client(server)
    _, current = client.json("GET", "/api/settings")
    first = copy.deepcopy(current["settings"])
    first["defaults"]["waste_percent"]["value"] = 18
    status, made = client.json("PUT", "/api/settings", {"settings": first, "base_version": current["version"]})
    assert status == 200
    stale = copy.deepcopy(current["settings"])
    stale["defaults"]["waste_percent"]["value"] = 12
    status, body = client.json("PUT", "/api/settings", {"settings": stale, "base_version": current["version"]})
    assert status == 409
    assert f"version {made['version']} is now the latest" in body["detail"]
    _, after = client.json("GET", "/api/settings")
    assert after["version"] == made["version"]
    assert after["settings"]["defaults"]["waste_percent"]["value"] == 18


def test_the_same_measured_ratio_is_not_approved_twice(server: tuple[str, int]) -> None:
    client = Client(server)
    entry = {"name": "Measured 301 twice", "stitch_class": "301", "ratio": 2.71, "shares": {"needle": 45, "looper": 55}}
    status, _ = client.json("POST", "/api/measured", entry)
    assert status == 200
    status, body = client.json("POST", "/api/measured", {**entry, "name": "Measured 301 again"})
    assert status == 409
    assert "already in the library" in body["detail"]


def measured_seam(stitch_class: str, library_id: str) -> dict[str, Any]:
    run = seam_run()
    op = run["inputs"]["operations"][0]
    op.update({"stitch_class": stitch_class, "ratio_path": "measured",
               "measured": {"method": "library", "id": library_id}})
    return run


def test_an_approved_measured_ratio_is_used_from_the_library(server: tuple[str, int]) -> None:
    client = Client(server)
    _, made = client.json("POST", "/api/measured", {"name": "Library 301", "stitch_class": "301", "ratio": 2.83,
                                                     "shares": {"needle": 40, "looper": 60}})
    status, saved = client.json("POST", "/api/runs", measured_seam("301", made["id"]))
    assert status == 200
    op = saved["results"]["operations"][0]
    assert op["ratio"] == pytest.approx(2.83)
    assert op["net_m"] == pytest.approx(1.0 * 2.83)
    assert op["positions"]["needle"] == pytest.approx(2.83 * 0.40)
    assert next(v for v in op["values"] if v["name"] == "ratio")["source"] == "measured"
    # Not weighed: the item's waste % is added once.
    waste = saved["results"]["items"][0]["waste_percent"]
    assert saved["results"]["items"][0]["per_garment_m"] == pytest.approx(2.83 * (1 + waste / 100))


def test_a_library_ratio_for_another_class_stops_the_run(server: tuple[str, int]) -> None:
    client = Client(server)
    _, made = client.json("POST", "/api/measured", {"name": "Library 301 only", "stitch_class": "301", "ratio": 2.91,
                                                     "shares": {"needle": 50, "looper": 50}})
    status, body = client.json("POST", "/api/runs", measured_seam("401", made["id"]))
    assert status == 422
    assert any("is for class 301, not 401" in problem for problem in body["detail"])


def test_a_weighed_library_ratio_gets_no_waste(server: tuple[str, int]) -> None:
    client = Client(server)
    _, made = client.json("POST", "/api/measured", {"name": "Weighed 301", "stitch_class": "301", "ratio": 3.07,
                                                     "shares": {"needle": 50, "looper": 50}, "weighed": True})
    status, saved = client.json("POST", "/api/runs", measured_seam("301", made["id"]))
    assert status == 200
    item = saved["results"]["items"][0]
    assert item["per_garment_m"] == pytest.approx(3.07)
    assert any("waste is included" in w["flag"] for w in saved["results"]["warnings"])


def test_a_blank_order_name_stays_blank(server: tuple[str, int]) -> None:
    run = seam_run()
    del run["inputs"]["order"]["name"]
    status, saved = Client(server).json("POST", "/api/runs", run)
    assert status == 200
    assert saved["results"]["order"]["name"] == ""


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf", "json"])
def test_every_export_is_a_copy_of_a_saved_result(server: tuple[str, int], fmt: str) -> None:
    client = Client(server)
    _, saved = client.json("POST", "/api/runs", seam_run())
    status, headers, raw = client.call("GET", f"/api/runs/{saved['id']}/export?format={fmt}&purpose=crp")
    assert status == 200
    # Only the hand-off file has a purpose; every other export shows every section.
    name = f"thread-result-{saved['id']}-crp.json" if fmt == "json" else f"thread-result-{saved['id']}.{fmt}"
    assert name in headers["content-disposition"]
    if fmt == "csv":
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        assert any("Example needle thread" in row for row in rows)
    elif fmt == "xlsx":
        book = load_workbook(io.BytesIO(raw))
        assert any("Example needle thread" in cell.value for sheet in book.worksheets for row in sheet.iter_rows()
                   for cell in row if isinstance(cell.value, str))
    elif fmt == "pdf":
        assert raw.startswith(b"%PDF")
        assert "Example needle thread" in pdf_text(raw)
    else:
        handoff = json.loads(raw)
        assert handoff["conventions_version"] == "1.3"
        assert handoff["format_version"] == 1
        assert handoff["purpose"] == "crp"
        assert handoff["order"]["quantity"] == 100
        assert handoff["material_lines"][0]["item"] == "Example needle thread"


def test_the_handoff_file_never_carries_costs_even_for_an_admin(server: tuple[str, int]) -> None:
    client = Client(server)
    _, current = client.json("GET", "/api/settings")
    settings = current["settings"]
    settings["catalog"][0]["cone_price"] = 10
    client.json("PUT", "/api/settings", {"settings": settings, "base_version": current["version"]})
    _, saved = client.json("POST", "/api/runs", seam_run())
    assert "cost" in saved["results"]["items"][0]
    _, _, raw = client.call("GET", f"/api/runs/{saved['id']}/export?format=json")
    assert "cost" not in raw.decode().lower()
    assert "price" not in raw.decode().lower()


@pytest.mark.parametrize("purpose, scope", [("bom", "per_garment"), ("crp", "per_order")])
def test_handoff_pounds_are_the_results_pounds(server: tuple[str, int], purpose: str, scope: str) -> None:
    client = Client(server)
    _, saved = client.json("POST", "/api/runs", seam_run())
    _, _, raw = client.call("GET", f"/api/runs/{saved['id']}/export?format=json&purpose={purpose}")
    lines = json.loads(raw)["material_lines"]
    items = saved["results"]["items"]
    assert [line["item"] for line in lines] == [item["name"] for item in items]
    for line, item in zip(lines, items):
        assert line["pounds"] == item[f"{scope}_lb"]
        assert line["quantity"] == item[f"{scope}_m"] / 0.9144


def test_an_unknown_result_is_a_404(server: tuple[str, int]) -> None:
    status, _ = Client(server).json("GET", "/api/runs/99999")
    assert status == 404


def test_api_answers_carry_the_security_headers(server: tuple[str, int]) -> None:
    _, headers, _ = Client(server).call("GET", "/api/health")
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"


def test_a_cross_site_write_is_refused(server: tuple[str, int]) -> None:
    status, _, _ = Client(server).call("POST", "/api/runs", seam_run(), {"Origin": "https://elsewhere.example"})
    assert status == 403


def test_a_too_large_body_is_refused(server: tuple[str, int]) -> None:
    client = Client(server)
    big = {"inputs": {"order": {"quantity": 1}, "operations": [], "padding": "x" * 300_000}}
    status, _, _ = client.call("POST", "/api/runs", big)
    assert status == 413


def test_too_many_operations_are_refused(server: tuple[str, int]) -> None:
    run = seam_run()
    run["inputs"]["operations"] = run["inputs"]["operations"] * 201
    status, body = Client(server).json("POST", "/api/runs", run)
    assert status == 422
    assert "at most 200" in body["detail"][0]


def test_accounts_are_off_in_solo_mode(server: tuple[str, int]) -> None:
    status, _ = Client(server).json("GET", "/api/users")
    assert status == 404


# ----- team mode -----

def signed_in(team_server: tuple[str, int], role: str) -> Client:
    client = Client(team_server)
    status, body = client.json("POST", "/api/session", {"username": f"{role}-person", "password": f"{role}-password-1"})
    assert status == 200, body
    assert client.cookie and client.cookie.startswith("thread_session=")
    return client


def test_team_mode_needs_sign_in(team_server: tuple[str, int]) -> None:
    client = Client(team_server)
    status, me = client.json("GET", "/api/me")
    assert me == {"mode": "team", "user": None, "role": None, "needs_admin": False}
    for path in ("/api/settings", "/api/runs", "/api/last-inputs"):
        status, _ = client.json("GET", path)
        assert status == 401


def test_the_session_cookie_is_http_only_and_strict(team_server: tuple[str, int]) -> None:
    client = Client(team_server)
    _, headers, _ = client.call("POST", "/api/session", {"username": "reader-person", "password": "reader-password-1"})
    cookie = headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


def test_a_wrong_password_is_refused_and_repeated_failures_wait(team_server: tuple[str, int]) -> None:
    client = Client(team_server)
    for _ in range(5):
        status, _ = client.json("POST", "/api/session", {"username": "creator-person", "password": "wrong-password"})
        assert status == 401
    status, _ = client.json("POST", "/api/session", {"username": "creator-person", "password": "creator-password-1"})
    assert status == 429


def test_a_reader_sees_results_but_cannot_run(team_server: tuple[str, int]) -> None:
    reader = signed_in(team_server, "reader")
    status, _ = reader.json("POST", "/api/runs", seam_run())
    assert status == 403
    status, settings = reader.json("GET", "/api/settings")
    assert status == 200
    assert settings["editable"] is False


def test_a_creator_runs_but_cannot_change_settings_or_make_one_run_changes(team_server: tuple[str, int]) -> None:
    # A fresh creator account: the wait test above may have locked creator-person out for 15 minutes.
    admin = signed_in(team_server, "admin")
    admin.json("POST", "/api/users", {"username": "creator-two", "password": "creator-password-2", "role": "creator"})
    creator = Client(team_server)
    creator.json("POST", "/api/session", {"username": "creator-two", "password": "creator-password-2"})
    status, _ = creator.json("POST", "/api/runs", seam_run())
    assert status == 200
    run = seam_run()
    run["one_run_changes"] = [{"path": "defaults.waste_percent.value", "value": 0}]
    status, _ = creator.json("POST", "/api/runs", run)
    assert status == 403
    _, current = creator.json("GET", "/api/settings")
    status, _ = creator.json("PUT", "/api/settings", {"settings": current["settings"],
                                                         "base_version": current["version"]})
    assert status == 403
    status, _ = creator.json("POST", "/api/measured", {"name": "x", "stitch_class": "301", "ratio": 2,
                                                        "shares": {"needle": 100}})
    assert status == 403


def test_everyday_roles_never_see_rates_or_costs(team_server: tuple[str, int]) -> None:
    admin = signed_in(team_server, "admin")
    _, current = admin.json("GET", "/api/settings")
    settings = current["settings"]
    settings["catalog"][0]["cone_price"] = 12
    status, _ = admin.json("PUT", "/api/settings", {"settings": settings, "base_version": current["version"]})
    assert status == 200
    run = seam_run()
    run["one_run_changes"] = [{"path": "catalog.needle-example.cone_price", "value": 14}]
    _, saved = admin.json("POST", "/api/runs", run)
    assert "cost" in saved["results"]["items"][0]

    reader = signed_in(team_server, "reader")
    _, seen = reader.json("GET", f"/api/runs/{saved['id']}")
    assert "cost" not in json.dumps(seen["results"]).lower()
    assert "cone_price" not in json.dumps(seen)
    assert any("cone_price" in d["path"] for d in saved["results"]["settings_differences"])
    assert all("cone_price" not in d["path"] for d in seen["results"]["settings_differences"])
    _, settings_seen = reader.json("GET", "/api/settings")
    assert "cone_price" not in json.dumps(settings_seen["settings"])
    for fmt in ("csv", "xlsx", "pdf", "json"):
        status, _, raw = reader.call("GET", f"/api/runs/{saved['id']}/export?format={fmt}")
        assert status == 200
        if fmt in ("csv", "json"):
            text = raw.decode("utf-8-sig").lower()
            assert "cost" not in text
            assert "cone_price" not in text
        if fmt == "xlsx":
            book = load_workbook(io.BytesIO(raw))
            text = " ".join(str(c.value) for sheet in book.worksheets for row in sheet.iter_rows() for c in row)
            text += " " + " ".join(book.defined_names)
            assert "cost" not in text.lower()
            assert "cone_price" not in text
        if fmt == "pdf":
            text = pdf_text(raw)
            assert "Example needle thread" in text
            assert "cost" not in text.lower()
            assert "cone_price" not in text


def test_a_poweruser_changes_settings_but_not_accounts(team_server: tuple[str, int]) -> None:
    power = signed_in(team_server, "poweruser")
    _, current = power.json("GET", "/api/settings")
    assert current["editable"] is True
    status, _ = power.json("PUT", "/api/settings", {"settings": current["settings"], "note": "no change",
                                                   "base_version": current["version"]})
    assert status == 200
    status, _ = power.json("GET", "/api/users")
    assert status == 403


def test_the_last_admin_cannot_be_demoted(team_server: tuple[str, int]) -> None:
    admin = signed_in(team_server, "admin")
    _, users = admin.json("GET", "/api/users")
    me = next(u for u in users if u["username"] == "admin-person")
    status, body = admin.json("PATCH", f"/api/users/{me['id']}", {"role": "reader"})
    assert status == 422
    assert "last active Admin" in body["detail"][0]


def test_changing_a_password_ends_that_persons_sessions(team_server: tuple[str, int]) -> None:
    admin = signed_in(team_server, "admin")
    admin.json("POST", "/api/users", {"username": "reader-two", "password": "reader-password-2", "role": "reader"})
    reader = Client(team_server)
    reader.json("POST", "/api/session", {"username": "reader-two", "password": "reader-password-2"})
    status, _ = reader.json("GET", "/api/runs")
    assert status == 200
    _, users = admin.json("GET", "/api/users")
    target = next(u for u in users if u["username"] == "reader-two")
    status, _ = admin.json("PATCH", f"/api/users/{target['id']}", {"password": "reader-password-3"})
    assert status == 200
    status, _ = reader.json("GET", "/api/runs")
    assert status == 401


def test_signing_out_ends_the_session(team_server: tuple[str, int]) -> None:
    reader = signed_in(team_server, "reader")
    kept = reader.cookie
    status, _ = reader.json("DELETE", "/api/session")
    assert status == 200
    reader.cookie = kept
    status, _ = reader.json("GET", "/api/runs")
    assert status == 401


def test_an_account_named_like_the_solo_user_reads_as_named_in_team_mode(team_server: tuple[str, int]) -> None:
    """Only the app's own solo user, in solo mode, reads by the app's Spanish words ("Usuario del modo solo"); in team
    mode an account a person named "Solo user" reads as named on the Spanish exports."""
    admin = signed_in(team_server, "admin")
    status, _ = admin.json("POST", "/api/users", {"username": "Solo user", "password": "solo-password-1",
                                                  "role": "creator"})
    assert status == 200
    named = Client(team_server)
    named.json("POST", "/api/session", {"username": "Solo user", "password": "solo-password-1"})
    status, saved = named.json("POST", "/api/runs", seam_run())
    assert status == 200 and saved["created_by"] == "Solo user"
    _, _, body = named.call("GET", f"/api/runs/{saved['id']}/export?format=csv&lang=es")
    _, _, pdf = named.call("GET", f"/api/runs/{saved['id']}/export?format=pdf&lang=es")
    for text in (body.decode("utf-8-sig"), pdf_text(pdf)):
        assert "Solo user" in text and "Usuario del modo solo" not in text


def test_the_solo_user_reads_in_spanish_in_solo_mode(server: tuple[str, int]) -> None:
    client = Client(server)
    _, saved = client.json("POST", "/api/runs", seam_run())
    _, _, body = client.call("GET", f"/api/runs/{saved['id']}/export?format=csv&lang=es")
    _, _, pdf = client.call("GET", f"/api/runs/{saved['id']}/export?format=pdf&lang=es")
    for text in (body.decode("utf-8-sig"), pdf_text(pdf)):
        assert "Usuario del modo solo" in text and "Solo user" not in text
    _, _, handoff = client.call("GET", f"/api/runs/{saved['id']}/export?format=json&lang=es")
    assert "Usuario del modo solo" not in handoff.decode()
