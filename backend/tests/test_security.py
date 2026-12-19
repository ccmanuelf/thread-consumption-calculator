"""Findings of the security audit, each pinned by a test through the real server."""

import base64
import copy
import hashlib
import http.client
import io
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook

from app import auth
from app.consumption import MAX_NUMBER, RunError, calculate
from app.main import create_app, host_name, inline_script_hashes
from app.settings_check import check_settings
from app.store import Store
from tests.conftest import serve
from tests.test_api import Client, seam_run

SEED = json.loads((Path(__file__).resolve().parents[1] / "app" / "seed_settings.json").read_text())


# ----- hosts: a DNS-rebinding page names its own host, which the server refuses -----

@pytest.mark.parametrize("host", ["evil.example:8711", "", "user@localhost:8711", "localhost.evil.example"])
def test_an_unknown_host_is_refused(server: tuple[str, int], host: str) -> None:
    status, _, raw = Client(server).call("GET", "/api/me", headers={"Host": host})
    assert status == 400
    assert b"Unknown host" in raw


@pytest.mark.parametrize("host", ["localhost:8711", "127.0.0.1:5711", "[::1]:8711", "LOCALHOST"])
def test_loopback_hosts_are_served(server: tuple[str, int], host: str) -> None:
    status, _, _ = Client(server).call("GET", "/api/me", headers={"Host": host})
    assert status == 200


def test_allowed_hosts_can_be_added(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("THREAD_ALLOWED_HOSTS", " Thread.Example , 10.0.0.5")
    assert auth.allowed_hosts() == {"localhost", "127.0.0.1", "::1", "thread.example", "10.0.0.5"}
    assert host_name("thread.example:8711") == "thread.example"


# ----- a body without a length cannot slip past the size limit -----

def test_a_chunked_body_is_refused(server: tuple[str, int]) -> None:
    host, port = server
    connection = http.client.HTTPConnection(host, port, timeout=10)
    try:
        body = iter([json.dumps(seam_run()).encode()])
        connection.request("POST", "/api/runs", body=body, encode_chunked=True,
                           headers={"Host": f"{host}:{port}", "Content-Type": "application/json",
                                    "Transfer-Encoding": "chunked"})
        response = connection.getresponse()
        assert response.status == 411
        response.read()
    finally:
        connection.close()


# ----- exports: a name a user typed is never run as a spreadsheet formula -----

FORMULA = "=HYPERLINK(\"http://example.invalid\",\"x\")"


def formula_run(client: Client) -> int:
    run = seam_run()
    run["inputs"]["order"]["name"] = FORMULA
    status, saved = client.json("POST", "/api/runs", run)
    assert status == 200
    return int(saved["id"])


def test_csv_text_that_looks_like_a_formula_is_quoted(server: tuple[str, int]) -> None:
    client = Client(server)
    result_id = formula_run(client)
    _, _, raw = client.call("GET", f"/api/runs/{result_id}/export?format=csv")
    text = raw.decode("utf-8-sig")
    assert "'" + FORMULA.replace('"', '""') in text
    assert not any(line.split(",", 1)[-1].startswith("=") for line in text.splitlines())


def test_xlsx_text_that_looks_like_a_formula_is_stored_as_text(server: tuple[str, int]) -> None:
    client = Client(server)
    result_id = formula_run(client)
    _, _, raw = client.call("GET", f"/api/runs/{result_id}/export?format=xlsx")
    book = load_workbook(io.BytesIO(raw))
    every = [c for sheet in book.worksheets for row in sheet.iter_rows() for c in row]
    cells = [c for c in every if isinstance(c.value, str) and FORMULA in c.value]
    assert cells and all(c.data_type == "s" for c in cells)
    # The workbook's own math is live formulas on named cells; none of them carries what a person typed.
    assert not any(c.data_type == "f" and "HYPERLINK" in str(c.value) for c in every)


# ----- input: absurd numbers and wrong shapes are refused with a message, never a server error -----

@pytest.mark.parametrize("where", ["length", "quantity"])
@pytest.mark.parametrize("value", [1e10, 10**400])
def test_absurdly_large_numbers_are_refused(server: tuple[str, int], where: str, value: float) -> None:
    run = seam_run()
    if where == "length":
        run["inputs"]["operations"][0]["length"]["value"] = value
    else:
        run["inputs"]["order"]["quantity"] = value
    status, body = Client(server).json("POST", "/api/runs", run)
    assert status == 422
    assert any("larger than" in problem for problem in body["detail"])


def _seam_with(**fields: Any) -> dict[str, Any]:
    op = {"kind": "seam", "stitch_class": "301", "length": {"value": 10, "unit": "cm"},
          "needle_item": "needle-example", "looper_item": "looper-example"}
    op.update(fields)
    return {"operations": [op]}


@pytest.mark.parametrize("inputs", [{"order": "x", "operations": []},
                                    {"operations": [{"kind": "seam", "stitch_class": "301",
                                                     "length": {"value": 10, "unit": ["cm"]}}]},
                                    _seam_with(needle_item=["needle-example"]),
                                    _seam_with(looper_item={"id": "looper-example"}),
                                    _seam_with(ratio_path="table", table=["coats"]),
                                    {**_seam_with(), "order": {"name": ["Example"], "quantity": 10}},
                                    {**_seam_with(), "order": {"name": "x" * 500, "quantity": 10}}])
def test_wrong_shapes_in_a_run_are_refused(server: tuple[str, int], inputs: dict[str, Any]) -> None:
    status, _ = Client(server).json("POST", "/api/runs", {"inputs": inputs})
    assert status == 422


@pytest.mark.parametrize("change", [None, "a", 1])
def test_a_one_run_change_that_is_not_a_change_is_refused(server: tuple[str, int], change: Any) -> None:
    status, _ = Client(server).json("POST", "/api/runs", {**seam_run(), "one_run_changes": [change]})
    assert status == 422


def test_settings_in_the_wrong_shape_are_refused_not_a_server_error(server: tuple[str, int]) -> None:
    broken = copy.deepcopy(SEED)
    broken["shares"]["active"]["value"] = []
    client = Client(server)
    _, current = client.json("GET", "/api/settings")
    status, body = client.json("PUT", "/api/settings", {"settings": broken, "base_version": current["version"]})
    assert status == 422
    assert "expected shape" in body["detail"][0]


def test_a_safety_stitch_needs_at_least_one_part() -> None:
    broken = copy.deepcopy(SEED)
    broken["safety"]["516"]["parts"] = []
    assert any("at least one part" in p for p in check_settings(broken))


def test_a_settings_number_larger_than_the_limit_is_refused() -> None:
    broken = copy.deepcopy(SEED)
    broken["catalog"][0]["cone_length_m"] = 10**400
    assert any("no larger than" in p for p in check_settings(broken))


def test_the_engine_refuses_a_huge_int_without_overflowing() -> None:
    op = {"kind": "seam", "stitch_class": "301", "length": {"value": 10**400, "unit": "cm"},
          "needle_item": "needle-example", "looper_item": "looper-example"}
    with pytest.raises(RunError, match="larger than"):
        calculate({"operations": [op]}, copy.deepcopy(SEED))


# ----- sign-in: one address cannot try many names -----

@pytest.fixture(scope="module")
def own_team_server(site: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, int]]:
    store = Store(f"sqlite:///{tmp_path_factory.mktemp('limits') / 'thread.sqlite'}")
    assert auth.create_user(store, "admin-person", "admin-password-1", "admin") is None
    yield from serve(create_app(site, store, "team"))


def test_one_address_is_stopped_after_many_failures_across_names(own_team_server: tuple[str, int]) -> None:
    client = Client(own_team_server)
    for i in range(auth.MAX_ADDRESS_FAILURES):
        status, _ = client.json("POST", "/api/session", {"username": f"name-{i}", "password": "wrong-password"})
        assert status == 401
    status, _ = client.json("POST", "/api/session", {"username": "admin-person", "password": "admin-password-1"})
    assert status == 429


def test_the_policy_allows_the_page_inline_script_by_its_hash_and_nothing_else(tmp_path: Path) -> None:
    # The page's dark-mode script runs before the first paint, inline; the policy names its hash, so that script runs
    # and no other inline script does.
    body = "document.documentElement.classList.add('dark')"
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text(f"<!doctype html><head><script>{body}</script></head>"
                                     "<script type=\"module\" src=\"/assets/app.js\"></script>")
    expected = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
    assert inline_script_hashes(dist) == [f"'sha256-{expected}'"]
    for app_server in serve(create_app(dist, Store(f"sqlite:///{tmp_path / 'thread.sqlite'}"), "solo")):
        _, headers, _ = Client(app_server).call("GET", "/")
        policy = headers["content-security-policy"]
        assert f"script-src 'self' 'sha256-{expected}';" in policy
        assert "unsafe-inline" not in policy.split("script-src")[1].split(";")[0]


def test_a_page_with_no_inline_script_allows_only_its_own_files(server: tuple[str, int]) -> None:
    _, headers, _ = Client(server).call("GET", "/api/health")
    assert "script-src 'self';" in headers["content-security-policy"]


def test_the_real_page_has_exactly_one_inline_script() -> None:
    # The source page, as Vite copies it; the hash above is taken from the built copy of this file.
    page = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text(encoding="utf-8")
    assert len(re.findall(r"<script>(.*?)</script>", page, re.S)) == 1
