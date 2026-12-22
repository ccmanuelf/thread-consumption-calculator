"""Saves that arrive at the same instant: the same person's first save sent twice must store both, not fail one."""
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.store import Store
from test_api import Client
from test_report import guide_run


def test_forty_first_saves_at_once_all_keep_the_last_inputs(tmp_path: Path) -> None:
    store = Store(f"sqlite:///{tmp_path / 'race.sqlite'}")
    start = threading.Barrier(40)
    errors: list[BaseException] = []

    def keep(k: int) -> None:
        start.wait()
        try:
            store.keep_last_inputs("example-user", {"order": {"name": f"Order {k}"}})
        except BaseException as error:  # noqa: BLE001 - every failure is the finding
            errors.append(error)

    with ThreadPoolExecutor(40) as pool:
        list(pool.map(keep, range(40)))
    assert errors == []
    assert store.last_inputs("example-user")["order"]["name"].startswith("Order ")


def test_the_same_first_run_sent_twice_at_once_is_saved_twice(server: tuple[str, int]) -> None:
    client = Client(server)
    start = threading.Barrier(2)

    def save(_: int) -> int:
        start.wait()
        status, _ = client.json("POST", "/api/runs", guide_run())
        return status

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(save, range(2))) == [200, 200]
