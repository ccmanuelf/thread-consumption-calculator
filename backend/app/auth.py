"""Who is asking, and what they may do.

Two modes (conventions note 1.1, section 3). Solo: no sign-in, the one person is Admin. Team: sign-in, four roles.
Passwords are hashed with scrypt; a sign-in token lives only in an HttpOnly cookie and only its hash is stored.
"""

import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select

from app import words
from app.store import LoginSession, Store, User, now

ROLES = ("reader", "creator", "poweruser", "admin")
RANK = {role: i for i, role in enumerate(ROLES)}
COOKIE = "thread_session"
SESSION_HOURS = 12
SOLO_USER = words.SOLO_USER  # read in the reader's language by words.person
MIN_PASSWORD = 10
# Sign-in attempts: at most this many failures per name and address in the window, then a wait.
MAX_FAILURES = 5
# And at most this many from one address across all names, so one address cannot try many names.
MAX_ADDRESS_FAILURES = 20
FAILURE_WINDOW_SECONDS = 15 * 60
# The public demo (THREAD_DEMO=1): each browser is its own anonymous visitor, named by a random id in this cookie.
VISITOR_COOKIE = "thread_visitor"
VISITOR_ROLE = "poweruser"
_VISITOR_ID = re.compile(r"[A-Za-z0-9_-]{32}")


@dataclass(frozen=True)
class Who:
    username: str
    role: str
    # Who the saved results and last inputs belong to, when that is not the user name: a demo visitor.
    owner: str | None = None

    @property
    def key(self) -> str:
        return self.owner or self.username

    def at_least(self, role: str) -> bool:
        return RANK[self.role] >= RANK[role]

    @property
    def sees_costs(self) -> bool:
        return self.at_least("poweruser")


def allowed_hosts() -> set[str]:
    """Host names the server answers to. Loopback by default; THREAD_ALLOWED_HOSTS adds more, comma separated, for a
    team server. A Host header outside the list is refused, which stops a DNS-rebinding page from reaching the API."""
    hosts = {"localhost", "127.0.0.1", "::1"}
    extra = os.environ.get("THREAD_ALLOWED_HOSTS", "")
    return hosts | {h.strip().lower() for h in extra.split(",") if h.strip()}


def demo() -> bool:
    """The public-demo switch: THREAD_DEMO=1 turns it on; unset, empty or 0 leaves the app as it is."""
    value = os.environ.get("THREAD_DEMO", "")
    if value not in ("", "0", "1"):
        raise RuntimeError(f"THREAD_DEMO must be 1 or 0, not {value!r}")
    return value == "1"


def new_visitor() -> str:
    return secrets.token_urlsafe(24)


def is_visitor(value: str | None) -> bool:
    return value is not None and _VISITOR_ID.fullmatch(value) is not None


def visitor_owner(visitor: str) -> str:
    """What a visitor's saved results and last inputs are stored under (their created_by).

    Not shown on screen or in an export: results read as the solo user's (test_demo.py checks the list, the result,
    and the CSV, XLSX, PDF and JSON exports)."""
    return f"visitor:{visitor}"


def mode() -> str:
    value = os.environ.get("THREAD_MODE", "solo")
    if value not in ("solo", "team"):
        raise RuntimeError(f"THREAD_MODE must be solo or team, not {value!r}")
    return value


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                                   dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest)


# A real hash to check against when the name does not exist, so a wrong name and a wrong password take the same time.
_DUMMY_HASH = hash_password(secrets.token_hex(8))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class RateLimiter:
    def __init__(self, limit: int = MAX_FAILURES) -> None:
        self.limit = limit
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str) -> list[float]:
        cutoff = time.monotonic() - FAILURE_WINDOW_SECONDS
        kept = [t for t in self._failures.get(key, []) if t > cutoff]
        if kept:
            self._failures[key] = kept
        else:
            self._failures.pop(key, None)
        return kept

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key)) >= self.limit

    def fail(self, key: str) -> None:
        with self._lock:
            self._failures[key] = self._recent(key) + [time.monotonic()]

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


class RequestPacer:
    """At most `limit` requests per client in any `window` seconds (the public demo's pace). The table keeps only
    clients seen within the window, at most `max_clients` of them, the longest idle dropped first, so a flood of
    addresses cannot grow it without bound."""

    def __init__(self, limit: int, window: float = 60, max_clients: int = 10_000,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.limit, self.window, self.max_clients, self._clock = limit, window, max_clients, clock
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()  # least recently seen first
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        with self._lock:
            moment = self._clock()
            cutoff = moment - self.window
            while self._hits:
                oldest = next(iter(self._hits.values()))
                if oldest[-1] > cutoff:
                    break
                self._hits.popitem(last=False)
            hits = self._hits.pop(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()
            allowed = len(hits) < self.limit
            if allowed:
                hits.append(moment)
            if hits:
                self._hits[key] = hits
            while len(self._hits) > self.max_clients:
                self._hits.popitem(last=False)
            return allowed

    def size(self) -> int:
        with self._lock:
            return len(self._hits)


def client_address(forwarded: list[str], socket_host: str | None) -> str:
    """Who is asking, for the pace: the last X-Forwarded-For entry, which the hosting proxy appends with the address it
    saw (the entries before it are whatever the sender wrote), else the socket's address."""
    entries = [e.strip() for header in forwarded for e in header.split(",")]
    last = entries[-1] if entries else ""
    return (last or socket_host or "")[:100]


def check_new_password(password: str) -> str | None:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        return f"The password needs at least {MIN_PASSWORD} characters"
    return None


def check_username(username: str) -> str | None:
    if not isinstance(username, str) or not 1 <= len(username.strip()) <= 80 or username != username.strip():
        return "The user name needs 1 to 80 characters, with no space at either end"
    return None


def sign_in(store: Store, username: str, password: str) -> tuple[str, Who] | None:
    with store.db() as db:
        user = db.scalars(select(User).where(User.username == username)).first()
        if user is None or not user.active:
            check_password(password, _DUMMY_HASH)
            return None
        if not check_password(password, user.password_hash):
            return None
        token = secrets.token_urlsafe(32)
        db.add(LoginSession(token_hash=token_hash(token), user_id=user.id,
                            expires_at=now() + timedelta(hours=SESSION_HOURS)))
        db.commit()
        return token, Who(user.username, user.role)


def who_from_token(store: Store, token: str | None) -> Who | None:
    if not token:
        return None
    with store.db() as db:
        session = db.get(LoginSession, token_hash(token))
        if session is None:
            return None
        expires = session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=now().tzinfo)
        user = db.get(User, session.user_id)
        if expires <= now() or user is None or not user.active:
            db.delete(session)
            db.commit()
            return None
        return Who(user.username, user.role)


def sign_out(store: Store, token: str | None) -> None:
    if not token:
        return
    with store.db() as db:
        session = db.get(LoginSession, token_hash(token))
        if session is not None:
            db.delete(session)
            db.commit()


def end_sessions_for(store: Store, user_id: int) -> None:
    with store.db() as db:
        for session in db.scalars(select(LoginSession).where(LoginSession.user_id == user_id)).all():
            db.delete(session)
        db.commit()


def create_user(store: Store, username: str, password: str, role: str) -> str | None:
    """Returns a message naming what is wrong, or None when the account was made."""
    problem = check_username(username) or check_new_password(password)
    if problem:
        return problem
    if role not in ROLES:
        return f"Role must be one of {', '.join(ROLES)}"
    with store.db() as db:
        if db.scalars(select(User).where(User.username == username)).first() is not None:
            return "That user name is taken"
        db.add(User(username=username, password_hash=hash_password(password), role=role, active=True,
                    created_at=now()))
        db.commit()
    return None


def list_users(store: Store) -> list[dict[str, object]]:
    with store.db() as db:
        return [{"id": u.id, "username": u.username, "role": u.role, "active": u.active}
                for u in db.scalars(select(User).order_by(User.username)).all()]


def count_admins(store: Store) -> int:
    with store.db() as db:
        return len(db.scalars(select(User).where(User.role == "admin", User.active.is_(True))).all())
