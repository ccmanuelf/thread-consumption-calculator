"""The backend: the calculator's API, and the built frontend served as static files.

Every route here has a caller in the page (frontend/src/api.ts); none is left for later.
"""

import base64
import hashlib
import json
import re
import threading
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Literal
from urllib.parse import SplitResult, urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app import auth, display, exports, mathview, words
from app.consumption import (RunError, apply_one_run_changes, calculate, differences, made_differences, setting_at,
                             strip_cost_changes, strip_costs)
from app.settings_check import check_settings, strip_setting_costs
from app.store import StaleSettings, Store, User

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
MAX_BODY_BYTES = 256_000
MAX_OPERATIONS = 200
# The public demo's limits (README › Public demo), so one visitor cannot fill its disk, memory or CPU: each visitor
# keeps their newest runs and everyone together at most a total, oldest out; each client makes at most so many
# requests a minute that save or export, and, on a budget of its own, so many live previews (one answers each pause in
# typing); and at most so many PDF or XLSX exports run at once, the rest wait.
DEMO_KEEP_PER_VISITOR = 50
DEMO_KEEP_TOTAL = 5000
DEMO_REQUESTS_PER_MINUTE = 60
DEMO_PREVIEWS_PER_MINUTE = 300
DEMO_HEAVY_JOBS = 2
HSTS = "max-age=31536000"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": ("default-src 'self'; script-src 'self'{scripts}; img-src 'self' data:; "
                                "style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'; "
                                "base-uri 'none'; form-action 'self'"),
}


def inline_script_hashes(frontend_dist: Path) -> list[str]:
    """The CSP hash of each inline script in the built page (the dark-mode script that runs before the first paint),
    so the policy allows exactly those scripts and no other inline code."""
    index = frontend_dist / "index.html"
    if not index.is_file():
        return []
    page = index.read_text(encoding="utf-8")
    return [f"'sha256-{base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()}'"
            for body in re.findall(r"<script>(.*?)</script>", page, re.S)]
EXPORT_TYPES = {"csv": "text/csv; charset=utf-8",
                "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "pdf": "application/pdf", "json": "application/json"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignIn(Strict):
    username: str = Field(max_length=80)
    password: str = Field(max_length=200)


class RunRequest(Strict):
    inputs: dict[str, Any]
    one_run_changes: list[dict[str, Any]] = Field(default_factory=list, max_length=100)


class SettingsRequest(Strict):
    settings: dict[str, Any]
    base_version: int
    note: str = Field(default="", max_length=300)


class MeasuredRequest(Strict):
    name: str = Field(min_length=1, max_length=120)
    stitch_class: str = Field(min_length=1, max_length=10)
    ratio: float = Field(gt=0)
    shares: dict[Literal["needle", "looper", "cover"], float]
    weighed: bool = False
    note: str = Field(default="", max_length=300)
    # The saved result and row the ratio comes from: the library entry's note names them, in any reader's language.
    from_result: int | None = None
    from_row: int | None = None


class NewUser(Strict):
    username: str = Field(max_length=80)
    password: str = Field(max_length=200)
    role: Literal["reader", "creator", "poweruser", "admin"]


class UserChange(Strict):
    role: Literal["reader", "creator", "poweruser", "admin"] | None = None
    active: bool | None = None
    password: str | None = Field(default=None, max_length=200)


def host_name(host: str) -> str:
    """The name part of a Host header, lower case, without the port: "localhost:8711" -> "localhost",
    "[::1]:8711" -> "::1". An unreadable header gives "", which no list allows."""
    if "@" in host:
        return ""
    try:
        return (SplitResult("", host, "", "", "").hostname or "").lower()
    except ValueError:
        return ""


def create_app(frontend_dist: Path = FRONTEND_DIST, store: Store | None = None,
               run_mode: str | None = None, demo: bool | None = None) -> FastAPI:
    # No /docs, /redoc or /openapi.json: nothing in the page calls them (no orphans).
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    store = store or Store()
    limiter = auth.RateLimiter()
    address_limiter = auth.RateLimiter(auth.MAX_ADDRESS_FAILURES)
    hosts = auth.allowed_hosts()
    run_mode = run_mode or auth.mode()
    # The public demo (THREAD_DEMO=1, README › Public demo): solo whatever the stored mode, every browser its own
    # anonymous PowerUser, and the shared settings read-only.
    demo = auth.demo() if demo is None else demo
    if demo:
        run_mode = "solo"
    scripts = "".join(f" {h}" for h in inline_script_hashes(frontend_dist))
    headers = {**SECURITY_HEADERS,
               "Content-Security-Policy": SECURITY_HEADERS["Content-Security-Policy"].format(scripts=scripts)}
    keep_own, keep_all = (DEMO_KEEP_PER_VISITOR, DEMO_KEEP_TOTAL) if demo else (None, None)
    pacer = auth.RequestPacer(DEMO_REQUESTS_PER_MINUTE)
    preview_pacer = auth.RequestPacer(DEMO_PREVIEWS_PER_MINUTE)
    heavy = threading.BoundedSemaphore(DEMO_HEAVY_JOBS)
    if run_mode not in ("solo", "team"):
        raise ValueError("The mode is solo or team")

    @app.exception_handler(HTTPException)
    async def in_their_language(request: Request, error: HTTPException) -> JSONResponse:
        """A refusal names its problem in the page's language (its Accept-Language header); English otherwise."""
        lang = words.language(request.headers.get("accept-language"))
        detail = error.detail
        if isinstance(detail, list):
            detail = [words.problem(str(p), lang) for p in detail]
        elif isinstance(detail, str):
            detail = words.problem(detail, lang)
        return JSONResponse({"detail": detail}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def shape_in_their_language(request: Request, error: RequestValidationError) -> JSONResponse:
        """A request whose shape the API refuses: each field named, in the page's language; English keeps the
        validator's own words."""
        lang = words.language(request.headers.get("accept-language"))
        detail = [{"loc": list(e.get("loc", ())), "msg": e.get("msg", "") if lang == "en" else
                   f"{words.request_field(list(e.get('loc', ()))[1:])}: valor no válido",
                   "type": e.get("type", "")} for e in error.errors()]
        return JSONResponse({"detail": detail}, status_code=422)

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Response:
        response = await checked(request, call_next)
        if demo:
            # The demo is reached over HTTPS only (README › Public demo): every answer, a refusal too, tells the
            # browser to keep to it.
            response.headers["Strict-Transport-Security"] = HSTS
        return response

    def refused(request: Request, status: int, problem: str) -> JSONResponse:
        """A refusal the server makes before any route, in the page's language as the routes' refusals are."""
        lang = words.language(request.headers.get("accept-language"))
        return JSONResponse({"detail": words.problem(problem, lang)}, status_code=status)

    async def checked(request: Request, call_next: Any) -> Response:
        if host_name(request.headers.get("host", "")) not in hosts:
            return refused(request, 400, "Unknown host; see THREAD_ALLOWED_HOSTS in the README")
        length = request.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
            return refused(request, 413, "The request is too large")
        if length is None and "transfer-encoding" in request.headers:
            # A body without a length could pass the size limit above, so it is refused. The page always sends one.
            return refused(request, 411, "Send the request with a Content-Length")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                return refused(request, 403, "Cross-site requests are refused")
        visitor = request.cookies.get(auth.VISITOR_COOKIE) if demo else None
        fresh = demo and not auth.is_visitor(visitor)
        if fresh:
            visitor = auth.new_visitor()
        request.state.visitor = visitor
        response = await call_next(request)
        if fresh:
            # HttpOnly, so the page's code never reads it; always Secure, since the demo is reached over HTTPS only
            # (not read from X-Forwarded-Proto, which a proxy might not send).
            response.set_cookie(auth.VISITOR_COOKIE, str(visitor), httponly=True, samesite="lax", secure=True,
                                path="/")
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def who(request: Request) -> auth.Who:
        if demo:
            return auth.Who(auth.SOLO_USER, auth.VISITOR_ROLE, owner=auth.visitor_owner(request.state.visitor))
        if run_mode == "solo":
            return auth.Who(auth.SOLO_USER, "admin")
        found = auth.who_from_token(store, request.cookies.get(auth.COOKIE))
        if found is None:
            raise HTTPException(401, "Sign in first")
        return found

    def needs(role: str) -> Any:
        def check(user: auth.Who = Depends(who)) -> auth.Who:
            if not user.at_least(role):
                raise HTTPException(403, f"This needs the {role} role or above")
            return user
        return check

    def within(budget: auth.RequestPacer, request: Request) -> None:
        if demo and not budget.allow(auth.client_address(request.headers.getlist("x-forwarded-for"),
                                                         request.client.host if request.client else None)):
            raise HTTPException(429, "Too many requests; wait a minute and try again", headers={"Retry-After": "60"})

    def paced(request: Request) -> None:
        """The public demo's pace on the routes that save or export: each client (auth.client_address) at most
        DEMO_REQUESTS_PER_MINUTE requests in any minute."""
        within(pacer, request)

    def preview_paced(request: Request) -> None:
        """The live preview's own budget in the public demo, DEMO_PREVIEWS_PER_MINUTE a minute per client: the page
        sends one after each pause in typing, so quick editing must not use up the budget for saving and exporting."""
        within(preview_pacer, request)

    def shared_kept() -> None:
        """The public demo's shared rows stay as shipped: a visitor changes a value for one run only."""
        if demo:
            raise HTTPException(403, "The public demo keeps the shared settings as they are; change a value for one "
                                     "run only")

    def no_accounts() -> None:
        if demo:
            raise HTTPException(403, "The public demo has no sign-in and no accounts")

    def shown(saved: dict[str, Any]) -> dict[str, Any]:
        """In the demo a result reads as the solo user's, so the visitor id it is stored under is not shown on screen or
        in an export (test_demo.py checks the list, the result, and the CSV, XLSX, PDF and JSON exports)."""
        if demo:
            saved["created_by"] = auth.SOLO_USER
        return saved

    def for_viewer(saved: dict[str, Any], user: auth.Who, lang: str = "en", units: str = "us") -> dict[str, Any]:
        """A result as this person may see it, with the math behind every number in their language and units."""
        shown = saved if user.sees_costs else {**saved, "results": strip_costs(saved["results"]),
                                               "one_run_changes": strip_cost_changes(saved["one_run_changes"])}
        # The stored text (a row's given name, warnings, notes, shipped names) in the reader's language; every figure
        # as stored (display.py). The math reads the same words.
        read = display.localized(shown["results"], shown.get("inputs"), lang)
        return {**shown, "results": read, "math": mathview.steps(read, lang, units, user.sees_costs)}

    def calculated(body: "RunRequest", user: auth.Who) -> tuple[int, dict[str, Any]]:
        """One run's results with the settings it used; nothing is saved here."""
        operations = body.inputs.get("operations")
        if isinstance(operations, list) and len(operations) > MAX_OPERATIONS:
            raise HTTPException(422, [f"A run takes at most {MAX_OPERATIONS} operations"])
        if body.one_run_changes and not user.at_least("poweruser"):
            raise HTTPException(403, "Only a PowerUser or Admin may change a setting for one run")
        version, settings = store.latest_settings()
        try:
            used = apply_one_run_changes(settings, body.one_run_changes) if body.one_run_changes else settings
        except RunError as error:
            raise HTTPException(422, error.problems) from error
        problems = check_settings(used)
        if problems:
            raise HTTPException(422, problems)
        try:
            results = calculate(body.inputs, used)
        except RunError as error:
            raise HTTPException(422, error.problems) from error
        # The result lists every value that differs from the seed defaults (conventions note 1.1, section 4),
        # and the one-run changes on their own, so a reader sees what this run used.
        # The defaults are the settings this store started from (its first version), so an older store lists only
        # what someone changed, not what a later seed file changed.
        results["settings_differences"] = differences(store.first_settings(), used)
        results["one_run_changes"] = body.one_run_changes
        # The name of each thread item and event a changed setting names, so the result reads by name, not by id,
        # whether or not the run used it.
        named = {p.split(".")[1] for p in [d["path"] for d in results["settings_differences"]] +
                 [str(c.get("path", "")) for c in body.one_run_changes]
                 if p.split(".")[0] in ("catalog", "events") and "." in p}
        results["setting_names"] = {entry["id"]: entry["name"] for key in ("catalog", "events")
                                    for entry in used.get(key, []) if entry.get("id") in named}
        # The value each one-run change replaced (the saved settings' own), so the report shows it even where the
        # change equals it.
        results["one_run_defaults"] = {str(c.get("path", "")): setting_at(settings, str(c.get("path", "")))
                                       for c in body.one_run_changes}
        return version, results

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/me")
    def me(request: Request) -> dict[str, Any]:
        if demo:
            return {"mode": "solo", "user": auth.SOLO_USER, "role": auth.VISITOR_ROLE, "needs_admin": False,
                    "demo": True}
        if run_mode == "solo":
            return {"mode": "solo", "user": auth.SOLO_USER, "role": "admin", "needs_admin": False}
        found = auth.who_from_token(store, request.cookies.get(auth.COOKIE))
        return {"mode": "team", "user": found.username if found else None, "role": found.role if found else None,
                "needs_admin": auth.count_admins(store) == 0}

    @app.post("/api/session")
    def sign_in(*, _demo: None = Depends(no_accounts),
                body: SignIn, request: Request, response: Response) -> dict[str, Any]:
        if run_mode == "solo":
            raise HTTPException(404, "Sign-in is only used in team mode")
        address = request.client.host if request.client else ""
        key = f"{body.username}|{address}"
        if limiter.blocked(key) or address_limiter.blocked(address):
            raise HTTPException(429, "Too many failed sign-ins; wait 15 minutes and try again")
        signed = auth.sign_in(store, body.username, body.password)
        if signed is None:
            limiter.fail(key)
            address_limiter.fail(address)
            raise HTTPException(401, "The user name or password is wrong")
        limiter.clear(key)
        token, user = signed
        response.set_cookie(auth.COOKIE, token, max_age=auth.SESSION_HOURS * 3600, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", path="/")
        return {"user": user.username, "role": user.role}

    @app.delete("/api/session")
    def sign_out(*, _demo: None = Depends(no_accounts), request: Request, response: Response) -> dict[str, str]:
        auth.sign_out(store, request.cookies.get(auth.COOKIE))
        response.delete_cookie(auth.COOKIE, path="/")
        return {"status": "signed out"}

    # ----- settings -----

    def save_or_409(body: dict[str, Any], who: str, note: str, base: int) -> int:
        try:
            return store.save_settings(body, who, note, base)
        except StaleSettings as stale:
            raise HTTPException(409, f"The settings changed since version {base}; version {stale.latest} is now "
                                     "the latest. Reload them and make your change again.") from None

    @app.get("/api/settings")
    def get_settings(user: auth.Who = Depends(who)) -> dict[str, Any]:
        version, body = store.latest_settings()
        history = store.settings_history()
        # Each version's note and each approved measurement's note in both languages, so the page switches language
        # without reloading the settings (and losing a draft): a note the app wrote translated, a typed one as typed.
        for entry in history:
            entry["note_shown"] = {lang: words.note_text(entry["note"], lang, entry["note_code"]) for lang in ("en", "es")}
        notes = {str(m.get("id")): {lang: words.note_text(m.get("note", ""), lang, m.get("note_code"))
                                    for lang in ("en", "es")}
                 for m in body.get("measured_library", []) if isinstance(m, dict)}
        return {"version": version, "editable": user.at_least("poweruser") and not demo,
                "settings": body if user.sees_costs else strip_setting_costs(body),
                "history": history, "measured_notes": notes}

    @app.put("/api/settings")
    def put_settings(*, _demo: None = Depends(shared_kept),
                     request: SettingsRequest, user: auth.Who = Depends(needs("poweruser"))) -> dict[str, Any]:
        problems = check_settings(request.settings)
        if problems:
            raise HTTPException(422, problems)
        note = words.stored_note(typed=request.note) if request.note.strip() else words.stored_note("changed")
        version = save_or_409(request.settings, user.username, note, request.base_version)
        return {"version": version}

    @app.post("/api/measured")
    def approve_measured(*, _demo: None = Depends(shared_kept),
                         body: MeasuredRequest, user: auth.Who = Depends(needs("poweruser"))) -> dict[str, Any]:
        base, settings = store.latest_settings()
        shares = {p: body.shares.get(p, 0) for p in ("needle", "looper", "cover")}
        # The name is the one the saved result stores for its row ("Operation 3", or what the person typed), not the
        # name the page showed, which reads in the page's language; a row that does not match keeps the name sent.
        name = body.name
        saved = store.result(body.from_result) if body.from_result is not None else None
        for op in (saved or {}).get("results", {}).get("operations", []):
            if op.get("row") == body.from_row and str(op.get("stitch_class")) == body.stitch_class \
                    and op.get("ratio") == body.ratio and op.get("name"):
                name = str(op["name"])
        for m in settings["measured_library"]:
            if (str(m["stitch_class"]), m["ratio"], m["shares"], bool(m.get("weighed"))) == \
                    (body.stitch_class, body.ratio, shares, body.weighed):
                raise HTTPException(409, f"This measured ratio is already in the library as {m['name']!r}")
        existing = {m["id"] for m in settings["measured_library"]}
        number = len(existing) + 1
        while f"measured-{number}" in existing:
            number += 1
        # The note is the person's own, or one the app writes, kept as its code so it reads in any language.
        if body.note.strip():
            coded = None
        elif body.from_result is not None and body.from_row is not None:
            coded = {"code": "approved_from", "params": {"result": body.from_result, "row": body.from_row}}
        else:
            coded = {"code": "by_weighing" if body.weighed else "measured", "params": {}}
        entry = {"id": f"measured-{number}", "name": name, "stitch_class": body.stitch_class,
                 "ratio": body.ratio, "shares": shares,
                 "weighed": body.weighed, "source": "measured",
                 "note": body.note if coded is None else words.note_english(coded["code"], **coded["params"])}
        if coded is not None:
            entry["note_code"] = coded
        settings["measured_library"].append(entry)
        problems = check_settings(settings)
        if problems:
            raise HTTPException(422, problems)
        version = save_or_409(settings, user.username, words.stored_note("measured_approved", name=name), base)
        return {"version": version, "id": entry["id"]}

    # ----- runs and saved results -----

    @app.post("/api/preview")
    def preview(*, _paced: None = Depends(preview_paced), body: RunRequest, lang: Literal["en", "es"] = "en",
                units: Literal["us", "metric"] = "us",
                user: auth.Who = Depends(needs("creator"))) -> dict[str, Any]:
        """The live answer while the person types: calculated, never saved."""
        version, results = calculated(body, user)
        return for_viewer({"id": None, "created_at": None, "created_by": user.username, "settings_version": version,
                           "inputs": body.inputs, "one_run_changes": body.one_run_changes, "results": results},
                          user, lang, units)

    @app.post("/api/runs")
    def run(*, _paced: None = Depends(paced), body: RunRequest, lang: Literal["en", "es"] = "en",
            units: Literal["us", "metric"] = "us",
            user: auth.Who = Depends(needs("creator"))) -> dict[str, Any]:
        version, results = calculated(body, user)
        store.keep_last_inputs(user.key, body.inputs)
        saved = store.save_result(user.key, version, body.inputs, body.one_run_changes, results, keep_own, keep_all)
        if keep_all is not None:
            store.keep_last_inputs_newest(keep_all)
        return for_viewer(shown(saved), user, lang, units)

    @app.get("/api/runs")
    def list_runs(response: Response, before: int | None = Query(None, ge=1),
                  user: auth.Who = Depends(who)) -> list[dict[str, Any]]:
        # One page, newest first; `before` (the last id the page holds) asks for the next, and X-More-Results says
        # whether one follows ("1") or not ("0"). In the demo each visitor lists only their own results.
        page, more = store.results_page(user.key if demo else None, before)
        response.headers["X-More-Results"] = "1" if more else "0"
        return [shown(r) for r in page]

    def find(result_id: int, user: auth.Who) -> dict[str, Any]:
        saved = store.result(result_id)
        if saved is None or (demo and saved["created_by"] != user.key):
            raise HTTPException(404, "No saved result with that number")
        # Display only: the stored list is not changed; what reads is what someone changed (made_differences).
        if saved["results"].get("settings_differences"):
            saved["results"]["settings_differences"] = made_differences(
                saved["results"]["settings_differences"], store.first_settings(),
                store.settings_version(saved["settings_version"]), saved["one_run_changes"])
        return shown(saved)

    @app.get("/api/runs/{result_id}")
    def get_run(result_id: int, lang: Literal["en", "es"] = "en", units: Literal["us", "metric"] = "us",
                user: auth.Who = Depends(who)) -> dict[str, Any]:
        return for_viewer(find(result_id, user), user, lang, units)

    @app.get("/api/runs/{result_id}/export")
    def export(*, _paced: None = Depends(paced), result_id: int, format: Literal["csv", "xlsx", "pdf", "json"],
               purpose: Literal["bom", "crp"] = "bom", units: Literal["us", "metric"] = "us",
               lang: Literal["en", "es"] = "en", tz: str | None = Query(None, max_length=64),
               user: auth.Who = Depends(who)) -> Response:
        saved = find(result_id, user)
        costs = user.sees_costs
        if format != "json":  # who saved it, as the page names them (the hand-off file is English by design)
            saved["created_by"] = words.person(saved["created_by"], lang, run_mode == "solo")
        if format == "json":
            content = json.dumps(exports.to_handoff(saved, purpose, units), indent=2).encode()
        else:
            make = {"csv": exports.to_csv, "xlsx": exports.to_xlsx, "pdf": exports.to_pdf}[format]
            # In the demo at most DEMO_HEAVY_JOBS PDF or XLSX files are made at once; the rest wait their turn.
            with heavy if demo and format in ("pdf", "xlsx") else nullcontext():
                content = make(saved, units, lang, costs, tz)
        # Every export but the hand-off file shows every section; only the hand-off file has a purpose. The file is
        # named in the reader's language; the hand-off file is English by design (docs/CONVENTIONS.md).
        stem = "resultado-hilo" if lang == "es" and format != "json" else "thread-result"
        name = f"{stem}-{result_id}-{purpose}.json" if format == "json" else f"{stem}-{result_id}.{format}"
        return Response(content, media_type=EXPORT_TYPES[format],
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/last-inputs")
    def last_inputs(user: auth.Who = Depends(who)) -> dict[str, Any]:
        return {"inputs": store.last_inputs(user.key)}

    # ----- accounts (team mode) -----

    def team_only() -> None:
        if run_mode != "team":
            raise HTTPException(404, "Accounts are only used in team mode")

    @app.get("/api/users")
    def users(*, _demo: None = Depends(no_accounts),
              user: auth.Who = Depends(needs("admin"))) -> list[dict[str, object]]:
        team_only()
        return auth.list_users(store)

    @app.post("/api/users")
    def add_user(*, _demo: None = Depends(no_accounts),
                 body: NewUser, user: auth.Who = Depends(needs("admin"))) -> dict[str, str]:
        team_only()
        problem = auth.create_user(store, body.username, body.password, body.role)
        if problem:
            raise HTTPException(422, [problem])
        return {"status": "created"}

    @app.patch("/api/users/{user_id}")
    def change_user(*, _demo: None = Depends(no_accounts),
                    user_id: int, body: UserChange, user: auth.Who = Depends(needs("admin"))) -> dict[str, str]:
        team_only()
        with store.db() as db:
            target = db.get(User, user_id)
            if target is None:
                raise HTTPException(404, "No account with that number")
            losing_admin = target.role == "admin" and target.active and (
                (body.role is not None and body.role != "admin") or body.active is False)
            if losing_admin and auth.count_admins(store) <= 1:
                raise HTTPException(422, ["The last active Admin cannot be removed or demoted"])
            if body.password is not None:
                problem = auth.check_new_password(body.password)
                if problem:
                    raise HTTPException(422, [problem])
                target.password_hash = auth.hash_password(body.password)
            if body.role is not None:
                target.role = body.role
            if body.active is not None:
                target.active = body.active
            db.commit()
        if body.password is not None or body.active is False or body.role is not None:
            auth.end_sessions_for(store, user_id)
        return {"status": "changed"}

    # Mounted last, so it can't shadow a route. A missing folder stops the server at startup: build the frontend first.
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
    return app
