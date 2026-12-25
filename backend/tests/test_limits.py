"""What keeps one visitor from taking the public demo down, through the real wiring (a real server, real requests, the
real database file): the storage caps, the request pace (the live preview on a budget of its own), one heavy export at
a time, the Secure cookie and HSTS. And what holds everywhere: the saved-results list comes in pages of 50 and says
whether older ones remain, an operation's name is at most 120 characters, as the order's name is, and the server's
own refusals before any route read in the page's language."""

import copy
import http.client
import json
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import serve
from sqlalchemy import event, inspect, select
from test_api import Client, seam_run

from app import auth, exports, main
from app.main import create_app
from app.store import LastInputs, SavedResult, Store

DEMO_HOST = "thread-demo.example"


def start(site: Path, folder: Path, demo: bool) -> Iterator[tuple[Store, tuple[str, int]]]:
    store = Store(f"sqlite:///{folder / 'thread.sqlite'}")
    with pytest.MonkeyPatch.context() as env:
        env.setenv("THREAD_ALLOWED_HOSTS", DEMO_HOST)
        app = create_app(site, store, "solo", demo=demo)
    for running in serve(app):
        yield store, running


@pytest.fixture
def small_demo(site: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Store, tuple[str, int]]]:
    """The demo with its caps made small, so a test reaches them in a few runs."""
    monkeypatch.setattr(main, "DEMO_KEEP_PER_VISITOR", 3, raising=False)
    monkeypatch.setattr(main, "DEMO_KEEP_TOTAL", 5, raising=False)
    monkeypatch.setattr(main, "DEMO_REQUESTS_PER_MINUTE", 1000, raising=False)
    monkeypatch.setattr(main, "DEMO_PREVIEWS_PER_MINUTE", 1000, raising=False)
    yield from start(site, tmp_path, demo=True)


@pytest.fixture
def plain(site: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Store, tuple[str, int]]]:
    """The app without the demo, with the same small caps set, to show they do not apply there."""
    monkeypatch.setattr(main, "DEMO_KEEP_PER_VISITOR", 3, raising=False)
    monkeypatch.setattr(main, "DEMO_KEEP_TOTAL", 5, raising=False)
    monkeypatch.setattr(main, "DEMO_REQUESTS_PER_MINUTE", 5, raising=False)
    monkeypatch.setattr(main, "DEMO_PREVIEWS_PER_MINUTE", 5, raising=False)
    monkeypatch.setattr(main, "DEMO_HEAVY_JOBS", 2, raising=False)
    yield from start(site, tmp_path, demo=False)


@pytest.fixture
def demo(site: Path, tmp_path: Path) -> Iterator[tuple[Store, tuple[str, int]]]:
    """The demo with the limits it ships with."""
    yield from start(site, tmp_path, demo=True)


def visitor(server: tuple[str, int]) -> Client:
    client = Client(server)
    status, _ = client.json("GET", "/api/me")
    assert status == 200 and client.cookie is not None
    return client


def saved_by(store: Store) -> dict[str, list[int]]:
    with store.session() as db:
        out: dict[str, list[int]] = {}
        for rid, who in db.execute(select(SavedResult.id, SavedResult.created_by).order_by(SavedResult.id)):
            out.setdefault(who, []).append(rid)
        return out


def last_inputs_of(store: Store) -> set[str]:
    with store.session() as db:
        return set(db.scalars(select(LastInputs.username)))


# ----- storage caps (demo only) -----

def test_the_demo_keeps_each_visitors_newest_runs_and_a_total_cap(small_demo: tuple[Store, tuple[str, int]]) -> None:
    store, server = small_demo
    a = visitor(server)
    ids = []
    for _ in range(5):
        status, saved = a.json("POST", "/api/runs", seam_run())
        assert status == 200
        ids.append(saved["id"])
    # A visitor keeps their newest 3 (the cap set above), and the list and the result read as before.
    assert list(saved_by(store).values()) == [ids[-3:]]
    status, listed = a.json("GET", "/api/runs")
    assert [r["id"] for r in listed] == ids[-3:][::-1]
    assert a.json("GET", f"/api/runs/{ids[0]}")[0] == 404
    assert a.json("GET", f"/api/runs/{ids[-1]}")[0] == 200

    # Every visitor counts toward the total of 5: the oldest go first, whoever saved them.
    b, c = visitor(server), visitor(server)
    for client in (b, b, c):
        assert client.json("POST", "/api/runs", seam_run())[0] == 200
    kept = saved_by(store)
    assert sum(len(v) for v in kept.values()) == 5
    assert sorted(r for v in kept.values() for r in v)[0] == ids[-2]
    assert len(kept) == 3


def test_the_demo_caps_last_inputs_and_drops_the_visitor_who_ran_longest_ago(
        small_demo: tuple[Store, tuple[str, int]]) -> None:
    store, server = small_demo
    visitors = [visitor(server) for _ in range(7)]
    for client in visitors:
        assert client.json("POST", "/api/runs", seam_run())[0] == 200
    owners = last_inputs_of(store)
    assert len(owners) == 5
    # The two who ran first are gone, with their results; the newest visitor keeps their last inputs.
    newest = visitors[-1]
    assert newest.json("GET", "/api/last-inputs")[1] == {"inputs": seam_run()["inputs"]}
    assert visitors[0].json("GET", "/api/last-inputs")[1] == {"inputs": None}
    assert visitors[1].json("GET", "/api/last-inputs")[1] == {"inputs": None}
    assert visitors[2].json("GET", "/api/last-inputs")[1] == {"inputs": seam_run()["inputs"]}
    assert owners == set(saved_by(store))


def test_the_caps_are_the_demo_only(plain: tuple[Store, tuple[str, int]]) -> None:
    store, server = plain
    client = Client(server)
    for _ in range(7):
        assert client.json("POST", "/api/runs", seam_run())[0] == 200
    assert sum(len(v) for v in saved_by(store).values()) == 7


def test_the_shipped_caps() -> None:
    assert (main.DEMO_KEEP_PER_VISITOR, main.DEMO_KEEP_TOTAL) == (50, 5000)
    assert main.DEMO_REQUESTS_PER_MINUTE == 60 and main.DEMO_HEAVY_JOBS == 2
    assert main.DEMO_PREVIEWS_PER_MINUTE == 300


def test_saved_results_are_indexed_by_who_saved_them_also_in_an_older_file(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    store = Store(f"sqlite:///{path}")
    names = {i["name"]: i["column_names"] for i in inspect(store.engine).get_indexes("saved_results")}
    assert ["created_by"] in names.values()
    # A file made before the index: opening it adds the index again.
    with store.engine.begin() as db:
        for name, columns in names.items():
            if columns == ["created_by"]:
                db.exec_driver_sql(f"DROP INDEX {name}")
    store.engine.dispose()
    again = Store(f"sqlite:///{path}")
    columns = [i["column_names"] for i in inspect(again.engine).get_indexes("saved_results")]
    assert ["created_by"] in columns


# ----- the saved-results list (everywhere) -----

def test_the_saved_list_comes_in_pages_of_50_newest_first(plain: tuple[Store, tuple[str, int]]) -> None:
    store, server = plain
    version, _ = store.latest_settings()
    client = Client(server)
    status, saved = client.json("POST", "/api/runs", seam_run())
    assert status == 200
    for _ in range(59):  # written straight to the store: a run through the API would be the same row, only slower
        store.save_result(auth.SOLO_USER, version, saved["inputs"], [], saved["results"])
    status, first = client.json("GET", "/api/runs")
    assert status == 200 and len(first) == 50
    ids = [r["id"] for r in first]
    assert ids == sorted(ids, reverse=True) and ids[0] == 60
    status, older = client.json("GET", f"/api/runs?before={ids[-1]}")
    assert status == 200 and [r["id"] for r in older] == list(range(10, 0, -1))
    # Each row is the list's own columns and the order, as before: never the stored inputs or results.
    assert set(first[0]) == {"id", "created_at", "created_by", "settings_version", "order"}
    assert first[0]["order"] == saved["results"]["order"]
    assert client.json("GET", "/api/runs?before=1")[1] == []
    assert client.json("GET", "/api/runs?before=0")[0] == 422


@pytest.mark.parametrize(("saved", "more"), [(49, "0"), (50, "0"), (51, "1")])
def test_the_saved_list_says_whether_older_results_remain(plain: tuple[Store, tuple[str, int]], saved: int,
                                                          more: str) -> None:
    """A page says whether another one follows, so a person with exactly 50 results is not offered an empty page."""
    store, server = plain
    version, _ = store.latest_settings()
    client = Client(server)
    status, first = client.json("POST", "/api/runs", seam_run())
    assert status == 200
    for _ in range(saved - 1):
        store.save_result(auth.SOLO_USER, version, first["inputs"], [], first["results"])
    status, headers, raw = client.call("GET", "/api/runs")
    assert status == 200 and len(json.loads(raw)) == min(saved, 50)
    assert headers["x-more-results"] == more
    if more == "1":
        status, headers, raw = client.call("GET", f"/api/runs?before={json.loads(raw)[-1]['id']}")
        assert status == 200 and len(json.loads(raw)) == saved - 50 and headers["x-more-results"] == "0"


def test_the_list_reads_only_its_columns_and_the_order(tmp_path: Path) -> None:
    """A stored result holds every operation's numbers and the inputs; the list asks the database for its own columns
    and the order alone, 50 at a time, so a long history or a large result costs the list nothing."""
    store = Store(f"sqlite:///{tmp_path / 'thread.sqlite'}")
    version, _ = store.latest_settings()
    store.save_result("someone", version, {"big": "x"}, [], {"order": {"name": "A", "quantity": 1}, "operations": []})
    asked: list[str] = []
    listen = lambda conn, cursor, statement, *rest: asked.append(statement)  # noqa: E731
    event.listen(store.engine, "before_cursor_execute", listen)
    try:
        listed = store.results()
    finally:
        event.remove(store.engine, "before_cursor_execute", listen)
    assert [(r["id"], r["order"]) for r in listed] == [(1, {"name": "A", "quantity": 1})]
    (statement,) = asked
    selected = statement.split("FROM")[0]
    listed_columns = ("SELECT saved_results.id, saved_results.created_at, saved_results.created_by, "
                      "saved_results.settings_version, ")
    assert selected.startswith(listed_columns)
    # What follows is the order alone, read inside the stored text by the database; nothing else is selected.
    order = selected.removeprefix(listed_columns).strip()
    assert order.endswith('AS "order"') and order.count("saved_results.") == 1 and order != "saved_results.results"
    assert "LIMIT" in statement


# ----- operation names (everywhere) -----

@pytest.mark.parametrize("kind", ["seam", "event"])
def test_an_operation_name_is_at_most_120_characters_as_the_order_name_is(
        plain: tuple[Store, tuple[str, int]], kind: str) -> None:
    _, server = plain
    client = Client(server)
    run = copy.deepcopy(seam_run())
    if kind == "event":
        run["inputs"]["operations"] = [{"kind": "event", "event": "button", "count": 4,
                                        "needle_item": "needle-example", "looper_item": "needle-example"}]
    run["inputs"]["operations"][0]["name"] = "x" * 120
    status, saved = client.json("POST", "/api/preview", run)
    assert status == 200, saved
    run["inputs"]["operations"][0]["name"] = "x" * 121
    for path in ("/api/preview", "/api/runs"):
        status, body = client.json("POST", path, run)
        assert status == 422
        assert body["detail"] == ["Row 1: operation name must be text of at most 120 characters"]
    status, _, raw = client.call("POST", "/api/preview", run, headers={"Accept-Language": "es"})
    assert status == 422
    assert "Fila 1: el nombre de la operación debe ser texto de hasta 120 caracteres" in raw.decode()


# ----- the server's own refusals (everywhere) -----

def raw_call(server: tuple[str, int], method: str, path: str, headers: dict[str, str], body: bytes | None = None,
             chunked: bool = False) -> tuple[int, str]:
    host, port = server
    connection = http.client.HTTPConnection(host, port, timeout=10)
    try:
        sent = {"Host": f"{host}:{port}", "Content-Type": "application/json", **headers}
        connection.request(method, path, body=iter([body or b"{}"]) if chunked else body, headers=sent,
                           encode_chunked=chunked)
        response = connection.getresponse()
        return response.status, json.loads(response.read())["detail"]
    finally:
        connection.close()


REFUSALS = [
    ("host", 400, "Unknown host; see THREAD_ALLOWED_HOSTS in the README",
     "Nombre de servidor desconocido; vea THREAD_ALLOWED_HOSTS en el README"),
    ("size", 413, "The request is too large", "La solicitud es demasiado grande"),
    ("length", 411, "Send the request with a Content-Length", "Envíe la solicitud con su longitud declarada"),
    ("origin", 403, "Cross-site requests are refused", "Se rechazan las solicitudes desde otro sitio"),
]


@pytest.mark.parametrize(("case", "status", "english", "spanish"), REFUSALS)
def test_the_servers_own_refusals_read_in_the_pages_language(plain: tuple[Store, tuple[str, int]], case: str,
                                                              status: int, english: str, spanish: str) -> None:
    _, server = plain
    for lang, text in (("en", english), ("es", spanish)):
        headers = {"Accept-Language": lang}
        if case == "host":
            answer = raw_call(server, "GET", "/api/me", {**headers, "Host": "other.example"})
        elif case == "size":
            answer = raw_call(server, "POST", "/api/preview", {**headers, "Content-Length": "999999"}, b"{}")
        elif case == "length":
            answer = raw_call(server, "POST", "/api/preview", {**headers, "Transfer-Encoding": "chunked"},
                              chunked=True)
        else:
            answer = raw_call(server, "POST", "/api/preview", {**headers, "Origin": "http://other.example"}, b"{}")
        assert answer == (status, text), (case, lang)


# ----- the request pace (demo only) -----

def test_the_demo_paces_each_client_to_60_saves_and_exports_a_minute(demo: tuple[Store, tuple[str, int]]) -> None:
    _, server = demo
    client = visitor(server)
    proxy = {"X-Forwarded-For": "203.0.113.7"}
    status, _, raw = client.call("POST", "/api/runs", seam_run(), headers=proxy)
    assert status == 200, raw
    for n in range(59):
        status, _, raw = client.call("GET", "/api/runs/1/export?format=csv", headers=proxy)
        assert status == 200, (n, raw)
    for path, method in (("/api/runs", "POST"), ("/api/runs/1/export?format=csv", "GET")):
        status, headers, raw = client.call(method, path, seam_run() if method == "POST" else None, headers=proxy)
        assert status == 429, path
        assert headers["retry-after"] == "60"
        assert "Too many requests; wait a minute and try again" in raw.decode()
    status, _, raw = client.call("POST", "/api/runs", seam_run(), headers={**proxy, "Accept-Language": "es"})
    assert status == 429
    assert "Demasiadas solicitudes; espere un minuto e inténtelo de nuevo" in raw.decode()
    # The proxy appends the real address: entries before it are the sender's own words and change nothing.
    status, _, _ = client.call("POST", "/api/runs", seam_run(), headers={"X-Forwarded-For": "198.51.100.1, 203.0.113.7"})
    assert status == 429
    # Another client keeps its own count.
    status, _, _ = client.call("POST", "/api/runs", seam_run(), headers={"X-Forwarded-For": "203.0.113.7, 203.0.113.8"})
    assert status == 200
    # The live preview has a budget of its own, and reading is not paced.
    assert client.call("POST", "/api/preview", seam_run(), headers=proxy)[0] == 200
    assert client.call("GET", "/api/runs", headers=proxy)[0] == 200


def test_the_demo_gives_the_live_preview_its_own_300_a_minute(demo: tuple[Store, tuple[str, int]]) -> None:
    """The preview answers a few hundred milliseconds after each pause in typing, so quick editing sends many: they
    count against a budget of their own, and saving and exporting keep theirs."""
    _, server = demo
    client = visitor(server)
    proxy = {"X-Forwarded-For": "203.0.113.9"}
    for n in range(300):
        status, _, raw = client.call("POST", "/api/preview", seam_run(), headers=proxy)
        assert status == 200, (n, raw)
        if n == 60:  # past the save-and-export budget, a save still goes through
            assert client.call("POST", "/api/runs", seam_run(), headers=proxy)[0] == 200
    status, headers, raw = client.call("POST", "/api/preview", seam_run(), headers=proxy)
    assert status == 429
    assert headers["retry-after"] == "60"
    assert "Too many requests; wait a minute and try again" in raw.decode()
    status, _, raw = client.call("POST", "/api/preview", seam_run(), headers={**proxy, "Accept-Language": "es"})
    assert status == 429
    assert "Demasiadas solicitudes; espere un minuto e inténtelo de nuevo" in raw.decode()
    # Saving keeps its own budget after the previews ran out.
    assert client.call("POST", "/api/runs", seam_run(), headers=proxy)[0] == 200


def test_the_pace_is_the_demo_only(plain: tuple[Store, tuple[str, int]]) -> None:
    _, server = plain
    client = Client(server)
    for _ in range(8):
        assert client.call("POST", "/api/preview", seam_run())[0] == 200


def test_the_pace_table_forgets_idle_clients_and_stays_bounded() -> None:
    clock = [0.0]
    pacer = auth.RequestPacer(limit=2, window=60, max_clients=3, clock=lambda: clock[0])
    assert pacer.allow("a") and pacer.allow("a") and not pacer.allow("a")
    clock[0] = 61
    assert pacer.allow("a")  # a minute later its count starts over
    for key in ("b", "c", "d", "e"):
        assert pacer.allow(key)
    assert pacer.size() == 3  # never more clients than the cap, the longest idle dropped first
    clock[0] = 200
    assert pacer.allow("f") and pacer.size() == 1  # a client idle for a whole minute is forgotten


# ----- one heavy export at a time (demo only) -----

def heaviest(store_and_server: tuple[Store, tuple[str, int]], monkeypatch: pytest.MonkeyPatch, demo: bool) -> int:
    """The most PDF exports that ran at once when 6 were asked for together."""
    _, server = store_and_server
    running, most, lock = [0], [0], threading.Lock()
    real = exports.to_pdf

    def slow(*args: object, **kwargs: object) -> bytes:
        with lock:
            running[0] += 1
            most[0] = max(most[0], running[0])
        try:
            time.sleep(0.3)
            return real(*args, **kwargs)
        finally:
            with lock:
                running[0] -= 1

    monkeypatch.setattr(exports, "to_pdf", slow)
    client = visitor(server) if demo else Client(server)
    status, saved = client.json("POST", "/api/runs", seam_run())
    assert status == 200
    answers: list[int] = []
    threads = [threading.Thread(target=lambda: answers.append(
        client.call("GET", f"/api/runs/{saved['id']}/export?format=pdf")[0])) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert answers == [200] * 6
    return most[0]


def test_the_demo_runs_at_most_two_heavy_exports_at_once(small_demo: tuple[Store, tuple[str, int]],
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    assert heaviest(small_demo, monkeypatch, demo=True) == 2


def test_heavy_exports_are_not_queued_outside_the_demo(plain: tuple[Store, tuple[str, int]],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    assert heaviest(plain, monkeypatch, demo=False) > 2


# ----- cookie and HSTS (demo only) -----

def test_the_demo_cookie_is_always_secure_and_every_answer_sends_hsts(demo: tuple[Store, tuple[str, int]]) -> None:
    _, server = demo
    _, headers, _ = Client(server).call("GET", "/api/me")  # plain HTTP to the server, as behind the proxy
    assert "secure" in headers["set-cookie"].lower()
    for path in ("/api/me", "/", "/api/runs/999", "/nothing-here"):
        _, headers, _ = Client(server).call("GET", path)
        assert headers.get("strict-transport-security") == "max-age=31536000", path
    _, headers, _ = Client(server).call("GET", "/api/me", headers={"Host": "other.example"})
    assert headers.get("strict-transport-security") == "max-age=31536000"


def test_no_hsts_outside_the_demo(plain: tuple[Store, tuple[str, int]]) -> None:
    _, server = plain
    _, headers, _ = Client(server).call("GET", "/api/me")
    assert "strict-transport-security" not in headers

