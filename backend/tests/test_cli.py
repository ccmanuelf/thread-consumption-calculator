"""The create-admin command, run the way the README says, against a throwaway database."""

from pathlib import Path

import pytest

from app import auth
from app.cli import main
from app.store import Store


def test_create_admin_makes_an_admin_who_can_sign_in(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    store = Store(f"sqlite:///{tmp_path / 'thread.sqlite'}")
    assert main(["create-admin", "first-admin"], lambda _: "a-long-password", store) == 0
    assert "first-admin" in capsys.readouterr().out
    signed = auth.sign_in(store, "first-admin", "a-long-password")
    assert signed is not None and signed[1].role == "admin"


def test_create_admin_refuses_two_different_passwords(tmp_path: Path) -> None:
    store = Store(f"sqlite:///{tmp_path / 'thread.sqlite'}")
    typed = iter(["a-long-password", "another-password"])
    assert main(["create-admin", "first-admin"], lambda _: next(typed), store) == 1
    assert auth.count_admins(store) == 0


def test_create_admin_refuses_a_short_password(tmp_path: Path) -> None:
    store = Store(f"sqlite:///{tmp_path / 'thread.sqlite'}")
    assert main(["create-admin", "first-admin"], lambda _: "short", store) == 1
    assert auth.count_admins(store) == 0
