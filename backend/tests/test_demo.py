"""The public demo (THREAD_DEMO=1) through the real wiring: a real server, real cookies, the real database file."""

import copy
import io
import os
import re
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import serve
from pdftext import pdf_text
from test_api import Client, seam_run

from app import auth
from app.main import create_app
from app.store import Store

DEMO_HOST = "thread-demo.example"


@pytest.fixture(scope="module")
def demo_server(site: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, int]]:
    """The demo, started as team mode on purpose: the demo forces solo whatever the stored mode says."""
    store = Store(f"sqlite:///{tmp_path_factory.mktemp('demo') / 'thread.sqlite'}")
    before = os.environ.get("THREAD_ALLOWED_HOSTS")
    os.environ["THREAD_ALLOWED_HOSTS"] = DEMO_HOST
    try:
        app = create_app(site, store, "team", demo=True)
    finally:
        if before is None:
            os.environ.pop("THREAD_ALLOWED_HOSTS")
        else:
            os.environ["THREAD_ALLOWED_HOSTS"] = before
    yield from serve(app)


def visitor(server: tuple[str, int]) -> Client:
    """A new browser: its first answer gives it its own visitor cookie."""
    client = Client(server)
    status, _ = client.json("GET", "/api/me")
    assert status == 200 and client.cookie is not None and client.cookie.startswith(f"{auth.VISITOR_COOKIE}=")
    return client


def without_stamps(saved: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in saved.items() if k not in ("id", "created_at")}


def readable(fmt: str, raw: bytes) -> bytes:
    """Every byte an export carries, unpacked: the XLSX's zipped parts, and the PDF's raw bytes, its unzipped streams
    and the text it draws (its fonts write glyph codes, not letters)."""
    if fmt == "xlsx":
        with zipfile.ZipFile(io.BytesIO(raw)) as book:
            return b"".join(book.read(name) for name in book.namelist())
    if fmt == "pdf":
        streams = []
        for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
            try:
                streams.append(zlib.decompress(m.group(1).rstrip(b"\r\n")))
            except zlib.error:
                streams.append(m.group(1))
        return b"".join([raw, *streams, pdf_text(raw).encode()])
    return raw


def test_the_demo_is_solo_with_a_poweruser_visitor_and_says_so(demo_server: tuple[str, int]) -> None:
    status, me = Client(demo_server).json("GET", "/api/me")
    assert status == 200
    assert me == {"mode": "solo", "user": "Solo user", "role": "poweruser", "needs_admin": False, "demo": True}


def test_the_visitor_cookie_is_http_only_lax_and_always_secure(demo_server: tuple[str, int]) -> None:
    # Secure whether or not the proxy says HTTPS: the demo is reached over HTTPS only (test_limits.py, HSTS).
    for sent in ({}, {"X-Forwarded-Proto": "https"}):
        _, headers, _ = Client(demo_server).call("GET", "/api/me", headers=sent)
        cookie = headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie
    # A browser that already has an id keeps it: no new cookie is sent.
    client = visitor(demo_server)
    _, headers, _ = client.call("GET", "/api/me")
    assert "set-cookie" not in headers
    # A forged value is not an id: it gets a new one.
    client.cookie = f"{auth.VISITOR_COOKIE}=../../x"
    _, headers, _ = client.call("GET", "/api/me")
    assert headers["set-cookie"].startswith(f"{auth.VISITOR_COOKIE}=") and "../../x" not in headers["set-cookie"]


def test_each_visitor_sees_only_their_own_results_and_last_inputs(demo_server: tuple[str, int]) -> None:
    a, b = visitor(demo_server), visitor(demo_server)
    assert a.cookie != b.cookie
    status, saved = a.json("POST", "/api/runs", seam_run())
    assert status == 200
    assert saved["created_by"] == "Solo user"
    rid = saved["id"]

    status, listed = b.json("GET", "/api/runs")
    assert status == 200 and rid not in [r["id"] for r in listed]
    status, _ = b.json("GET", f"/api/runs/{rid}")
    assert status == 404
    for fmt in ("csv", "xlsx", "pdf", "json"):
        status, _, _ = b.call("GET", f"/api/runs/{rid}/export?format={fmt}")
        assert status == 404, fmt
    status, last = b.json("GET", "/api/last-inputs")
    assert status == 200 and last == {"inputs": None}

    status, listed = a.json("GET", "/api/runs")
    assert [r["id"] for r in listed] == [rid] and listed[0]["created_by"] == "Solo user"
    status, again = a.json("GET", f"/api/runs/{rid}")
    assert status == 200 and again["created_by"] == "Solo user"
    status, last = a.json("GET", "/api/last-inputs")
    assert last == {"inputs": seam_run()["inputs"]}
    # The visitor id is not shown on screen or in an export: not in the result or the list the page reads, nor in the
    # CSV, XLSX, PDF or JSON export (each unpacked), in either language.
    secret = str(a.cookie).split("=", 1)[1]
    for path, fmt in ((f"/api/runs/{rid}", "json"), ("/api/runs", "json"),
                      *((f"/api/runs/{rid}/export?format={f}&lang={lang}", f)
                        for f in ("csv", "xlsx", "pdf", "json") for lang in ("en", "es"))):
        status, _, raw = a.call("GET", path)
        assert status == 200, path
        body = readable(fmt, raw)
        assert secret.encode() not in body and b"visitor:" not in body, path
    # The unpacking reads what the exports really hold: the person's name is there.
    for fmt in ("xlsx", "pdf"):
        _, _, raw = a.call("GET", f"/api/runs/{rid}/export?format={fmt}")
        assert b"Solo user" in readable(fmt, raw), fmt


def test_shared_settings_are_read_only_and_say_why_in_the_page_language(demo_server: tuple[str, int]) -> None:
    client = visitor(demo_server)
    status, answer = client.json("GET", "/api/settings")
    assert status == 200 and answer["editable"] is False
    # A PowerUser sees every setting, prices included.
    assert all("cone_price" in item for item in answer["settings"]["catalog"])
    status, body = client.json("PUT", "/api/settings",
                               {"settings": answer["settings"], "base_version": answer["version"]})
    assert status == 403
    assert body["detail"] == ("The public demo keeps the shared settings as they are; change a value for one run "
                              "only")
    status, _, raw = client.call("PUT", "/api/settings", {"settings": answer["settings"],
                                                          "base_version": answer["version"]},
                                 headers={"Accept-Language": "es"})
    assert status == 403 and "La demostración pública deja los ajustes compartidos como están" in raw.decode()
    status, body = client.json("POST", "/api/measured", {"name": "x", "stitch_class": "301", "ratio": 2.5,
                                                         "shares": {"needle": 0.5, "looper": 0.5}})
    assert status == 403
    status, after = client.json("GET", "/api/settings")
    assert after["version"] == answer["version"]


def test_sign_in_and_accounts_are_refused(demo_server: tuple[str, int]) -> None:
    client = visitor(demo_server)
    for method, path, body in (("POST", "/api/session", {"username": "a", "password": "b"}),
                               ("DELETE", "/api/session", None), ("GET", "/api/users", None),
                               ("POST", "/api/users", {"username": "a", "password": "a-password-1", "role": "admin"}),
                               ("PATCH", "/api/users/1", {"role": "admin"})):
        status, answer = client.json(method, path, body)
        assert status == 403, (method, path)
        assert answer["detail"] == "The public demo has no sign-in and no accounts"
    status, _, raw = client.call("GET", "/api/users", headers={"Accept-Language": "es"})
    assert status == 403 and "La demostración pública no tiene inicio de sesión ni cuentas" in raw.decode()


def test_the_demo_answers_its_listed_host_and_refuses_others(demo_server: tuple[str, int]) -> None:
    status, _, _ = Client(demo_server).call("GET", "/api/me", headers={"Host": DEMO_HOST})
    assert status == 200
    status, _, _ = Client(demo_server).call("GET", "/api/me", headers={"Host": "other.example"})
    assert status == 400


def test_a_one_run_change_works_and_its_figures_equal_the_app_without_the_demo(
        demo_server: tuple[str, int], server: tuple[str, int]) -> None:
    run = copy.deepcopy(seam_run())
    run["one_run_changes"] = [{"path": "catalog.needle-example.waste_percent", "value": 0},
                              {"path": "catalog.needle-example.cone_price", "value": 14}]
    status, in_demo = visitor(demo_server).json("POST", "/api/runs", run)
    assert status == 200
    status, plain = Client(server).json("POST", "/api/runs", run)
    assert status == 200
    assert in_demo["results"]["one_run_changes"] == run["one_run_changes"]
    assert without_stamps(in_demo) == without_stamps(plain)


def test_the_demo_switch_reads_one_or_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("THREAD_DEMO", raising=False)
    assert auth.demo() is False
    monkeypatch.setenv("THREAD_DEMO", "0")
    assert auth.demo() is False
    monkeypatch.setenv("THREAD_DEMO", "1")
    assert auth.demo() is True
    monkeypatch.setenv("THREAD_DEMO", "yes")
    with pytest.raises(RuntimeError):
        auth.demo()
