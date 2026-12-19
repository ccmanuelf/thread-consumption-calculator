"""Every test here calls the app over HTTP, the way a browser does, except the two that inspect how it is built."""

import http.client
import json
from pathlib import Path

import pytest
from fastapi.routing import APIRoute

from app.main import FRONTEND_DIST, create_app


def request(server: tuple[str, int], path: str, method: str = "GET") -> tuple[int, str, str]:
    """Sends the path exactly as written, so a test can ask for what a browser would tidy up first."""
    host, port = server
    connection = http.client.HTTPConnection(host, port, timeout=5)
    try:
        connection.putrequest(method, path, skip_accept_encoding=True)
        connection.endheaders()
        response = connection.getresponse()
        return response.status, response.getheader("content-type", ""), response.read().decode()
    finally:
        connection.close()


def test_health_answers_through_the_app(server: tuple[str, int]) -> None:
    status, content_type, body = request(server, "/api/health")
    assert status == 200
    assert content_type == "application/json"
    assert json.loads(body) == {"status": "ok"}


def test_health_only_answers_get(server: tuple[str, int]) -> None:
    status, _, _ = request(server, "/api/health", method="POST")
    assert status == 405


def test_the_built_frontend_is_served(server: tuple[str, int]) -> None:
    status, content_type, body = request(server, "/")
    assert status == 200
    assert content_type.startswith("text/html")
    assert "the page" in body

    status, _, body = request(server, "/assets/app.js")
    assert status == 200
    assert "the script" in body


def test_the_app_has_exactly_the_routes_the_page_calls(site: Path) -> None:
    # Each of these has its caller in frontend/src/api.ts; tests/unit/api-routes.test.ts checks that side.
    routes = sorted({route.path for route in create_app(site).routes if isinstance(route, APIRoute)})
    assert routes == sorted(["/api/health", "/api/me", "/api/session", "/api/settings", "/api/measured", "/api/preview", "/api/runs",
                             "/api/runs/{result_id}", "/api/runs/{result_id}/export", "/api/last-inputs",
                             "/api/users", "/api/users/{user_id}"])


@pytest.mark.parametrize("path", ["/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"])
def test_fastapi_documentation_routes_are_off(server: tuple[str, int], path: str) -> None:
    status, _, _ = request(server, path)
    assert status == 404


@pytest.mark.parametrize("path", ["/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/../../secret.txt"])
def test_a_file_outside_the_frontend_is_not_served(server: tuple[str, int], path: str) -> None:
    status, _, body = request(server, path)
    assert status == 404
    assert "outside the frontend" not in body


def test_a_missing_frontend_stops_the_server_at_startup(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="does not exist"):
        create_app(tmp_path / "not-built")


def test_the_default_frontend_is_the_folder_vite_builds_into() -> None:
    backend = Path(__file__).resolve().parents[1]
    assert FRONTEND_DIST == backend.parent / "frontend" / "dist"
