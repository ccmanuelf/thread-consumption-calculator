"""Storage: one SQLite file through SQLAlchemy, using nothing SQLite-only, so another database is a connection string.

Settings are versioned: a saved change is a new version, with who and when. Results are add-only: a rerun is a new
result. Nothing here is ever updated in place except a user's last inputs and an account's role or password. Only the
public demo deletes: a saved result and its last inputs go once they are past its caps (README › Public demo).
"""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import (JSON, Boolean, ColumnElement, DateTime, ForeignKey, Index, Integer, String, Text, cast,
                        create_engine, delete, func, select, type_coerce)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app import words
from app.consumption import differences

SEED_FILE = Path(__file__).resolve().parent / "seed_settings.json"
DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "thread.sqlite"
# The saved-results list comes in pages of this many, newest first (GET /api/runs?before=<id> for the next page).
RESULTS_PAGE = 50


def now() -> datetime:
    return datetime.now(timezone.utc)


def stamp(moment: datetime) -> str:
    """Times are stored in UTC; some databases hand them back without the zone, so it is put back here."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.isoformat()


class Base(DeclarativeBase):
    pass


class SettingsVersion(Base):
    __tablename__ = "settings_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(String(80))
    note: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SavedResult(Base):
    __tablename__ = "saved_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(String(80))
    settings_version: Mapped[int] = mapped_column(ForeignKey("settings_versions.id"))
    inputs: Mapped[str] = mapped_column(Text)
    one_run_changes: Mapped[str] = mapped_column(Text)
    results: Mapped[str] = mapped_column(Text)


# Who saved a result: the list of one demo visitor, and the caps that keep each visitor's newest, read by it.
BY_WHO = Index("ix_saved_results_created_by", SavedResult.created_by)


class LastInputs(Base):
    __tablename__ = "last_inputs"
    username: Mapped[str] = mapped_column(String(80), primary_key=True)
    inputs: Mapped[str] = mapped_column(Text)


class StaleSettings(Exception):
    """The settings changed after the version a change was made from."""

    def __init__(self, latest: int):
        super().__init__(latest)
        self.latest = latest


# Lists and tables a configurator edits: an older store's entries are never added to or taken out of them. Within an
# entry both have, a key a later version added gets its shipped value.
EDITED_LISTS = ("catalog", "events", "machines", "measured_library")
EDITED_TABLES = ("rows", "tables", "safety")
# Shipped notes a later version reworded, by list and entry id: a store saved before still holds the old wording, which
# reads in today's, so the page and reports can write it in either language. A note someone wrote is never here, so
# it stays as written unless it repeats a retired wording word for word.
RETIRED_NOTES = {("catalog", "needle-example"): ["example item; replace with your own"],
                 ("catalog", "looper-example"): ["example item; replace with your own"]}


# Fields a later version added that change a figure: an older version never takes them on read, so a result it gave
# still reads the way it was worked out. A store moves to them once, as a new version (shipped_update, below).
NOT_GROWN = {"T", "T_from"}
# The Jan 2027 shipped update: values the seed shipped before it, which a store still holding them moves from once.
OLD_SAFETY_FACTORS = {"515": 0.6741, "516": 0.7285}
OLD_SAFETY_NOTES = {"515": "(R401 + R503) × factor", "516": "(R401 + R504) × factor"}
OLD_COEFFICIENTS_NOTE = "R = A + B × t / s, fitted to AMANN's published totals at 1 mm"
SHIPPED_UPDATE = "shipped_update"
SHIPPED_UPDATE_NONE = "shipped_update_none"


def shipped_update(stored: dict[str, Any], seed: dict[str, Any]) -> dict[str, Any] | None:
    """The settings a store moves to once with the Jan 2027 update, or None when it holds nothing to move. Only values
    still as the old seed shipped them move: a safety factor still at 0.7285 or 0.6741 becomes the sum of its parts,
    and a coefficient row whose A and B are the seed's takes the thickness part. A value someone changed stays."""
    out = json.loads(json.dumps(stored))
    moved = False
    for cls, old in OLD_SAFETY_FACTORS.items():
        entry, shipped = out.get("safety", {}).get(cls), seed["safety"].get(cls)
        if isinstance(entry, dict) and shipped and entry.get("factor") == old and entry.get("parts") == shipped["parts"]:
            entry["factor"], entry["source"] = shipped["factor"], shipped["source"]
            if entry.get("note") == OLD_SAFETY_NOTES[cls]:
                entry["note"] = shipped["note"]
            moved = True
    coefficients = out.get("coefficients", {})
    if coefficients.get("name") == seed["coefficients"]["name"]:
        rows = coefficients.get("rows", {})
        for cls, shipped in seed["coefficients"]["rows"].items():
            row = rows.get(cls)
            if "T" in shipped and isinstance(row, dict) and "T" not in row and \
                    (row.get("A"), row.get("B")) == (shipped["A"], shipped["B"]):
                for key in ("T", "T_from", "seam_width_mm"):
                    if key in shipped:
                        row[key] = shipped[key]
                moved = True
        if moved and coefficients.get("note") == OLD_COEFFICIENTS_NOTE:
            coefficients["note"] = seed["coefficients"]["note"]
    return out if moved else None


def _put(into: dict[str, Any], source: dict[str, Any], path: list[str]) -> None:
    """Copies the value at a dot path of source into the same path of into, making the dicts on the way."""
    node, value = into, source
    for key in path:
        value = value[key]
    for key in path[:-1]:
        node = node.setdefault(key, {})
    node[path[-1]] = json.loads(json.dumps(value))


def upgraded(stored: dict[str, Any], seed: dict[str, Any]) -> dict[str, Any]:
    """An older settings version as today's code reads it: a setting or an entry key a later version added gets the
    shipped value, and a retired shipped note today's wording. No value that is there is changed, no list or table
    entry is added or removed, and nothing is written back: the stored version stays as it was saved."""
    out = json.loads(json.dumps(stored))

    def grow(node: Any, shipped: Any, key: str = "") -> None:
        if not isinstance(node, dict) or not isinstance(shipped, dict):
            return
        for k, v in shipped.items():
            if k not in node:
                if key not in EDITED_TABLES and k not in NOT_GROWN:
                    node[k] = json.loads(json.dumps(v))
                continue
            if isinstance(node[k], dict):
                grow(node[k], v, k)
            elif isinstance(node[k], list) and k in EDITED_LISTS and isinstance(v, list):
                by_id = {e.get("id"): e for e in v if isinstance(e, dict)}
                for entry in node[k]:
                    if isinstance(entry, dict) and entry.get("id") in by_id:
                        for field, value in by_id[entry["id"]].items():
                            entry.setdefault(field, json.loads(json.dumps(value)))
                        old = RETIRED_NOTES.get((k, entry["id"]), [])
                        if entry.get("note") in old:
                            entry["note"] = by_id[entry["id"]].get("note", entry["note"])

    grow(out, seed)
    return out


class Store:
    def __init__(self, url: str | None = None):
        self._settings_lock = threading.Lock()
        if url is None:
            path = Path(os.environ.get("THREAD_DB", DEFAULT_DB))
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{path}"
        self.engine = create_engine(url)
        Base.metadata.create_all(self.engine)
        # A file made before the index gets it here; create_all adds an index only with its table.
        BY_WHO.create(self.engine, checkfirst=True)
        self.session = sessionmaker(self.engine, expire_on_commit=False)
        with self.session() as db:
            if db.scalar(select(SettingsVersion.id).limit(1)) is None:
                seed = json.loads(SEED_FILE.read_text())
                db.add(SettingsVersion(created_at=now(), created_by="seed", note=words.stored_note("seed"),
                                       body=json.dumps(seed)))
                db.commit()
        self._ship_update()

    def _ship_update(self) -> None:
        """Moves a store made before the Jan 2027 update once: a new version by "seed" from the latest one, with only
        the old shipped values moved (shipped_update). A store made from today's seed has nothing to move and never
        checks. An older store is checked once: when every value it would move had been changed, the version still
        goes in, with a note that says nothing moved, so a value someone sets back later stays."""
        with self._settings_lock, self.session() as db:
            seed = self.seed()
            first = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id).limit(1)).one()
            if shipped_update(json.loads(first.body), seed) is None:
                return
            for note in db.scalars(select(SettingsVersion.note)):
                if (words.read_note(note)[1] or {}).get("code") in (SHIPPED_UPDATE, SHIPPED_UPDATE_NONE):
                    return
            row = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc()).limit(1)).one()
            body = shipped_update(json.loads(row.body), seed)
            note = words.stored_note(SHIPPED_UPDATE if body is not None else SHIPPED_UPDATE_NONE)
            db.add(SettingsVersion(created_at=now(), created_by="seed", note=note, body=body and json.dumps(body) or row.body))
            db.commit()

    # ----- settings -----

    @staticmethod
    def seed() -> dict[str, Any]:
        return json.loads(SEED_FILE.read_text())

    def latest_settings(self) -> tuple[int, dict[str, Any]]:
        """The latest settings version, as today's code reads it (upgraded, below); the stored version is unchanged."""
        with self.session() as db:
            row = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc()).limit(1)).one()
            return row.id, upgraded(json.loads(row.body), self.seed())

    def first_settings(self) -> dict[str, Any]:
        """The defaults a run's settings are compared with, upgraded the same way: the settings this store started from
        (its first version, the seed it was made with), with the values the shipped update moved, and only those (as
        the update version moved them from the one before it), so an older store lists only what someone changed."""
        with self.session() as db:
            rows = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id)).all()
            first = json.loads(rows[0].body)
            for before, row in zip(rows, rows[1:]):
                if (words.read_note(row.note)[1] or {}).get("code") == SHIPPED_UPDATE:
                    moved = json.loads(row.body)
                    for change in differences(json.loads(before.body), moved):
                        _put(first, moved, change["path"].split("."))
                    break
            return upgraded(first, self.seed())

    def settings_version(self, version: int) -> dict[str, Any] | None:
        """One stored settings version, upgraded the way today's code reads it; None if there is no such version."""
        with self.session() as db:
            row = db.get(SettingsVersion, version)
            return None if row is None else upgraded(json.loads(row.body), self.seed())

    def save_settings(self, body: dict[str, Any], who: str, note: str, base_version: int) -> int:
        """Saves a new settings version made from base_version. If another version was saved since, nothing is
        saved and StaleSettings names the latest one, so one person's change never silently undoes another's."""
        with self._settings_lock, self.session() as db:
            latest = db.scalars(select(SettingsVersion.id).order_by(SettingsVersion.id.desc()).limit(1)).one()
            if latest != base_version:
                raise StaleSettings(latest)
            # Not cut: each caller bounds its note (a typed one at 300 characters, kept whole inside its wrapper; a
            # coded one by its parameters), and a cut wrapper would no longer read back. SQLite keeps the column's
            # declared length (version 1's table) as a hint only.
            row = SettingsVersion(created_at=now(), created_by=who, note=note, body=json.dumps(body))
            db.add(row)
            db.commit()
            return row.id

    def settings_history(self) -> list[dict[str, Any]]:
        with self.session() as db:
            rows = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc())).all()
            out = []
            for r in rows:
                text, coded = words.read_note(r.note)
                out.append({"version": r.id, "created_at": stamp(r.created_at), "created_by": r.created_by,
                            "note": text, "note_code": coded,
                            "by_seed": r.created_by == "seed" and bool(coded) and coded["code"] == "seed"})
            return out

    # ----- results -----

    def save_result(self, who: str, version: int, inputs: dict[str, Any], changes: list[dict[str, Any]],
                    results: dict[str, Any], keep_own: int | None = None,
                    keep_all: int | None = None) -> dict[str, Any]:
        """Saves a result. With keep_own, only that many of this person's newest stay; with keep_all, only that many
        newest of everyone's: the oldest go in the same step (the public demo's caps, README › Public demo)."""
        with self.session() as db:
            row = SavedResult(created_at=now(), created_by=who, settings_version=version, inputs=json.dumps(inputs),
                              one_run_changes=json.dumps(changes), results=json.dumps(results))
            db.add(row)
            db.flush()
            if keep_own is not None:
                self._keep_newest(db, keep_own, SavedResult.created_by == who)
            if keep_all is not None:
                self._keep_newest(db, keep_all)
            db.commit()
            return self._result(row)

    @staticmethod
    def _keep_newest(db: Session, keep: int, *where: ColumnElement[bool]) -> None:
        """Deletes all but the newest `keep` saved results matching `where`: the first one past them marks the cut."""
        cut = db.scalar(select(SavedResult.id).where(*where).order_by(SavedResult.id.desc()).offset(keep).limit(1))
        if cut is not None:
            db.execute(delete(SavedResult).where(*where, SavedResult.id <= cut))

    @staticmethod
    def _result(row: SavedResult) -> dict[str, Any]:
        return {"id": row.id, "created_at": stamp(row.created_at), "created_by": row.created_by,
                "settings_version": row.settings_version, "inputs": json.loads(row.inputs),
                "one_run_changes": json.loads(row.one_run_changes), "results": json.loads(row.results)}

    def result(self, result_id: int) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.get(SavedResult, result_id)
            return None if row is None else self._result(row)

    def results(self, created_by: str | None = None, before: int | None = None) -> list[dict[str, Any]]:
        """One page of saved results, newest first: RESULTS_PAGE of them, below the id `before` when given; with
        created_by, only the ones saved by that name (a demo visitor's)."""
        return self.results_page(created_by, before)[0]

    def results_page(self, created_by: str | None = None,
                     before: int | None = None) -> tuple[list[dict[str, Any]], bool]:
        """The page `results` gives, and whether older results remain below it: one row more than the page is read
        to tell. The database hands back the list's columns and each result's order only, never the stored inputs or
        the rest of the results."""
        rows = self._listed(created_by, before, RESULTS_PAGE + 1)
        return rows[:RESULTS_PAGE], len(rows) > RESULTS_PAGE

    def _listed(self, created_by: str | None, before: int | None, limit: int) -> list[dict[str, Any]]:
        order = self._order_of(SavedResult.results).label("order")
        with self.session() as db:
            query = select(SavedResult.id, SavedResult.created_at, SavedResult.created_by,
                           SavedResult.settings_version, order).order_by(SavedResult.id.desc()).limit(limit)
            if created_by is not None:
                query = query.where(SavedResult.created_by == created_by)
            if before is not None:
                query = query.where(SavedResult.id < before)
            return [{"id": r.id, "created_at": stamp(r.created_at), "created_by": r.created_by,
                     "settings_version": r.settings_version, "order": r.order} for r in db.execute(query)]

    def _order_of(self, column: Any) -> Any:
        """The stored results' "order" entry, read by the database (SQLAlchemy writes each database's own JSON path;
        PostgreSQL needs the text cast to JSON first, the others read JSON text as it is)."""
        if self.engine.dialect.name == "postgresql":
            return cast(column, JSON)["order"]
        return type_coerce(column, JSON)["order"]

    # ----- last inputs -----

    def last_inputs(self, username: str) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.get(LastInputs, username)
            return None if row is None else json.loads(row.inputs)

    def keep_last_inputs(self, username: str, inputs: dict[str, Any]) -> None:
        """One row per person, written in one statement: two saves that arrive together both land, the later one
        wins, and neither fails on the other's new row."""
        text = json.dumps(inputs)
        insert = sqlite_insert if self.engine.dialect.name == "sqlite" else None
        with self.session() as db:
            if insert is not None:
                db.execute(insert(LastInputs).values(username=username, inputs=text)
                           .on_conflict_do_update(index_elements=["username"], set_={"inputs": text}))
                db.commit()
                return
        # Another database: insert, and on a clash with a row made in between, update that row instead.
        for _ in range(3):
            with self.session() as db:
                row = db.get(LastInputs, username)
                if row is None:
                    db.add(LastInputs(username=username, inputs=text))
                else:
                    row.inputs = text
                try:
                    db.commit()
                    return
                except IntegrityError:
                    db.rollback()
        raise RuntimeError("the last inputs could not be kept")

    def keep_last_inputs_newest(self, keep: int) -> None:
        """At most `keep` people's last inputs: past that, the ones that go are those who ran longest ago (their newest
        saved result is the oldest; one with no saved result left goes first). The public demo's cap."""
        with self.session() as db:
            count = db.scalar(select(func.count()).select_from(LastInputs)) or 0
            if count <= keep:
                return
            newest = (select(SavedResult.created_by, func.max(SavedResult.id).label("last"))
                      .group_by(SavedResult.created_by).subquery())
            gone = db.scalars(select(LastInputs.username)
                              .outerjoin(newest, newest.c.created_by == LastInputs.username)
                              .order_by(func.coalesce(newest.c.last, 0), LastInputs.username)
                              .limit(count - keep)).all()
            db.execute(delete(LastInputs).where(LastInputs.username.in_(gone)))
            db.commit()

    def db(self) -> Session:
        return self.session()
