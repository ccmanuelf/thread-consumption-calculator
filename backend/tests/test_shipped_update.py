"""The Jan 2027 shipped update (SPEC, *Safety stitches* and *The thickness term*): a store made before it moves once,
as a new settings version by "seed", and only the values still as the old seed shipped them move. An older version
still reads the way its results were worked out, and a value someone changed stays."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app import words
from app.consumption import calculate, differences
from app.store import SettingsVersion, Store, shipped_update, upgraded

OLD = json.loads((Path(__file__).resolve().parent / "old_data" / "dec22_store.json").read_text())
OLD_SEED = OLD["settings_versions"][0]["body"]
T1MM = {"value": 1, "unit": "mm"}


def seam(cls: str, density: float = 4, thickness: dict | None = None) -> dict:
    return {"kind": "seam", "stitch_class": cls, "length": {"value": 1, "unit": "m"},
            "density": {"value": density, "unit": "st/cm"}, "thickness": thickness or T1MM,
            "needle_item": "needle-example", "looper_item": "looper-example"}


def old_store(path: Path, *bodies: dict) -> None:
    """A store file as a version before the update left it: its seed, then any versions someone saved."""
    store = Store(f"sqlite:///{path}")
    with store.session() as s:
        s.query(SettingsVersion).delete()
        moment = datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc)
        s.add(SettingsVersion(created_at=moment, created_by="seed", note=words.stored_note("seed"),
                              body=json.dumps(OLD_SEED)))
        for body in bodies:
            s.add(SettingsVersion(created_at=moment, created_by="Solo user", note=words.stored_note("changed"),
                                  body=json.dumps(body)))
        s.commit()


def notes(store: Store) -> list[str | None]:
    return [(h["note_code"] or {}).get("code") for h in store.settings_history()]


def test_an_old_store_moves_once(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    old_store(path)
    store = Store(f"sqlite:///{path}")
    version, body = store.latest_settings()
    assert version == 2 and notes(store) == ["shipped_update", "seed"]
    assert store.settings_history()[0]["created_by"] == "seed"
    assert body["safety"]["516"]["factor"] == 1.0 and body["safety"]["515"]["factor"] == 1.0
    assert body["coefficients"]["rows"]["504"]["T"] == 3.005
    r516 = calculate({"operations": [seam("516")]}, body)["operations"][0]["ratio"]
    assert r516 == pytest.approx(5.14 + 13.63, abs=1e-9)
    # Nobody changed anything: a run on the moved store lists no setting as differing from the defaults.
    assert differences(store.first_settings(), body) == []
    # It runs once: opening the store again adds nothing.
    Store(f"sqlite:///{path}")
    assert len(store.settings_history()) == 2


def test_a_value_someone_changed_stays(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    mine = json.loads(json.dumps(OLD_SEED))
    mine["safety"]["516"]["factor"] = 0.8
    mine["coefficients"]["rows"]["504"]["B"] = 24.0
    old_store(path, mine)
    _, body = Store(f"sqlite:///{path}").latest_settings()
    assert body["safety"]["516"]["factor"] == 0.8
    assert body["safety"]["515"]["factor"] == 1.0
    assert "T" not in body["coefficients"]["rows"]["504"]
    assert body["coefficients"]["rows"]["514"]["T"] == 4.7925


def test_a_factor_set_back_later_stays(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    old_store(path)
    store = Store(f"sqlite:///{path}")
    version, body = store.latest_settings()
    body["safety"]["516"]["factor"] = 0.7285
    store.save_settings(body, "Solo user", words.stored_note("changed"), version)
    _, again = Store(f"sqlite:///{path}").latest_settings()
    assert again["safety"]["516"]["factor"] == 0.7285


def test_an_older_version_reads_as_its_results_were_worked_out(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    old_store(path)
    store = Store(f"sqlite:///{path}")
    first = store.settings_version(1)
    assert "T" not in first["coefficients"]["rows"]["504"] and first["safety"]["516"]["factor"] == 0.7285
    op = calculate({"operations": [seam("504", thickness={"value": 2, "unit": "mm"})]}, first)["operations"][0]
    assert op["ratio"] == pytest.approx(3.39 + 25.6 * 2 / 2.5, abs=1e-9)


def test_a_new_store_takes_no_update() -> None:
    assert shipped_update(Store.seed(), Store.seed()) is None
    assert upgraded(OLD_SEED, Store.seed())["coefficients"]["rows"]["504"].get("T") is None


def test_a_fresh_store_never_moves_a_value_set_back(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    store = Store(f"sqlite:///{path}")
    version, body = store.latest_settings()
    body["safety"]["516"]["factor"] = 0.7285
    del body["coefficients"]["rows"]["504"]["T"]
    store.save_settings(body, "Solo user", words.stored_note("changed"), version)
    reopened = Store(f"sqlite:///{path}")
    _, again = reopened.latest_settings()
    assert again["safety"]["516"]["factor"] == 0.7285 and "T" not in again["coefficients"]["rows"]["504"]
    assert notes(reopened) == ["changed", "seed"]


def test_an_old_store_with_nothing_to_move_is_checked_once(tmp_path: Path) -> None:
    path = tmp_path / "thread.sqlite"
    mine = json.loads(json.dumps(OLD_SEED))
    mine["safety"]["516"]["factor"] = 0.8
    mine["safety"]["515"]["factor"] = 0.7
    for row in mine["coefficients"]["rows"].values():
        row["B"] = row["B"] + 0.5
    old_store(path, mine)
    store = Store(f"sqlite:///{path}")
    assert notes(store) == ["shipped_update_none", "changed", "seed"]
    version, body = store.latest_settings()
    assert body["safety"]["516"]["factor"] == 0.8
    # Setting a value back to the old seed's later stays: the store was checked.
    body["safety"]["516"]["factor"] = 0.7285
    store.save_settings(body, "Solo user", words.stored_note("changed"), version)
    _, again = Store(f"sqlite:///{path}").latest_settings()
    assert again["safety"]["516"]["factor"] == 0.7285


def test_defaults_move_only_where_the_update_moved(tmp_path: Path) -> None:
    # A factor someone had changed did not move, so its default stays the old seed's and the change still reads as
    # theirs; a row whose A or B someone changed took no T, so no T reads as changed.
    path = tmp_path / "thread.sqlite"
    mine = json.loads(json.dumps(OLD_SEED))
    mine["safety"]["516"]["factor"] = 0.8
    mine["coefficients"]["rows"]["504"]["B"] = 24.0
    old_store(path, mine)
    store = Store(f"sqlite:///{path}")
    _, body = store.latest_settings()
    found = {d["path"]: (d["default"], d["used"]) for d in differences(store.first_settings(), body)}
    assert found == {"safety.516.factor": (0.7285, 0.8), "coefficients.rows.504.B": (25.6, 24.0)}
