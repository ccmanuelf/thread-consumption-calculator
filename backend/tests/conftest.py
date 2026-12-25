"""The real app, on a real server and port, serving a small made-up frontend."""

import os
import socket
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn

from app.main import create_app
from app.store import Store

# No test touches the real database: anything that opens the default store gets a throwaway file instead.
os.environ["THREAD_DB"] = str(Path(tempfile.mkdtemp(prefix="thread-tests-")) / "default.sqlite")
# Nor does a mode or the public demo exported in the shell: each server below names its own mode, with the demo off
# unless the test asks for it.
os.environ.pop("THREAD_MODE", None)
os.environ.pop("THREAD_DEMO", None)


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A built frontend, with a file beside it that must never be served."""
    root = tmp_path_factory.mktemp("site")
    dist = root / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>the page</title>")
    (dist / "assets" / "app.js").write_text("console.log('the script')")
    (root / "secret.txt").write_text("outside the frontend")
    return dist


def serve(app: object) -> Iterator[tuple[str, int]]:
    # The port is bound here and the socket handed to uvicorn, so no other process can take it in between.
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    running = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=running.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not running.started:
        if not thread.is_alive():
            raise RuntimeError("The server stopped before it started: see its log above")
        if time.monotonic() > deadline:
            raise RuntimeError("The server did not start within 10 seconds")
        time.sleep(0.01)
    yield "127.0.0.1", port
    running.should_exit = True
    thread.join(timeout=10)
    listener.close()


@pytest.fixture(scope="module")
def server(site: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, int]]:
    """Solo mode: no sign-in, the one person is Admin."""
    store = Store(f"sqlite:///{tmp_path_factory.mktemp('solo') / 'thread.sqlite'}")
    yield from serve(create_app(site, store, "solo"))


@pytest.fixture(scope="module")
def team_server(site: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, int]]:
    """Team mode, with one account per role made through the same code the create-admin command uses."""
    from app import auth

    store = Store(f"sqlite:///{tmp_path_factory.mktemp('team') / 'thread.sqlite'}")
    for role in auth.ROLES:
        assert auth.create_user(store, f"{role}-person", f"{role}-password-1", role) is None
    yield from serve(create_app(site, store, "team"))
