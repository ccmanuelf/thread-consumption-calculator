"""The backend: the calculator's API, and the built frontend served as static files.

Every route here has a caller in the page (frontend/src/api.ts); none is left for later.
"""

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal
from urllib.parse import SplitResult, urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app import auth, exports, mathview
from app.consumption import (RunError, apply_one_run_changes, calculate, differences, setting_at, strip_cost_changes,
                             strip_costs)
from app.settings_check import check_settings, strip_setting_costs
from app.store import StaleSettings, Store, User

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
MAX_BODY_BYTES = 256_000
MAX_OPERATIONS = 200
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
               run_mode: str | None = None) -> FastAPI:
    # No /docs, /redoc or /openapi.json: nothing in the page calls them (no orphans).
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    store = store or Store()
    limiter = auth.RateLimiter()
    address_limiter = auth.RateLimiter(auth.MAX_ADDRESS_FAILURES)
    hosts = auth.allowed_hosts()
    run_mode = run_mode or auth.mode()
    scripts = "".join(f" {h}" for h in inline_script_hashes(frontend_dist))
    headers = {**SECURITY_HEADERS,
               "Content-Security-Policy": SECURITY_HEADERS["Content-Security-Policy"].format(scripts=scripts)}
    if run_mode not in ("solo", "team"):
        raise ValueError("The mode is solo or team")

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Response:
        if host_name(request.headers.get("host", "")) not in hosts:
            return JSONResponse({"detail": "Unknown host; see THREAD_ALLOWED_HOSTS in the README"}, status_code=400)
        length = request.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
            return JSONResponse({"detail": "The request is too large"}, status_code=413)
        if length is None and "transfer-encoding" in request.headers:
            # A body without a length could pass the size limit above, so it is refused. The page always sends one.
            return JSONResponse({"detail": "Send the request with a Content-Length"}, status_code=411)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-site requests are refused"}, status_code=403)
        response = await call_next(request)
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def who(request: Request) -> auth.Who:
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

    def for_viewer(saved: dict[str, Any], user: auth.Who, lang: str = "en", units: str = "us") -> dict[str, Any]:
        """A result as this person may see it, with the math behind every number in their language and units."""
        shown = saved if user.sees_costs else {**saved, "results": strip_costs(saved["results"]),
                                               "one_run_changes": strip_cost_changes(saved["one_run_changes"])}
        return {**shown, "math": mathview.steps(shown["results"], lang, units, user.sees_costs)}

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
        results["settings_differences"] = differences(store.seed(), used)
        results["one_run_changes"] = body.one_run_changes
        # The name of each thread item and event a changed setting names, so the result reads by name, not by id,
        # whether or not the run used it.
        named = {p.split(".")[1] for p in [d["path"] for d in results["settings_differences"]] +
                 [str(c.get("path", "")) for c in body.one_run_changes]
                 if p.split(".")[0] in ("catalog", "events") and "." in p}
        results["setting_names"] = {entry["id"]: entry["name"] for key in ("catalog", "events")
                                    for entry in used.get(key, []) if entry.get("id") in named}
        # The default each one-run change replaced, so the report shows it even where the change equals it.
        seed = store.seed()
        results["one_run_defaults"] = {str(c.get("path", "")): setting_at(seed, str(c.get("path", "")))
                                       for c in body.one_run_changes}
        return version, results

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/me")
    def me(request: Request) -> dict[str, Any]:
        if run_mode == "solo":
            return {"mode": "solo", "user": auth.SOLO_USER, "role": "admin", "needs_admin": False}
        found = auth.who_from_token(store, request.cookies.get(auth.COOKIE))
        return {"mode": "team", "user": found.username if found else None, "role": found.role if found else None,
                "needs_admin": auth.count_admins(store) == 0}

    @app.post("/api/session")
    def sign_in(body: SignIn, request: Request, response: Response) -> dict[str, Any]:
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
    def sign_out(request: Request, response: Response) -> dict[str, str]:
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
        return {"version": version, "editable": user.at_least("poweruser"),
                "settings": body if user.sees_costs else strip_setting_costs(body),
                "history": store.settings_history()}

    @app.put("/api/settings")
    def put_settings(request: SettingsRequest, user: auth.Who = Depends(needs("poweruser"))) -> dict[str, Any]:
        problems = check_settings(request.settings)
        if problems:
            raise HTTPException(422, problems)
        version = save_or_409(request.settings, user.username, request.note or "Settings changed",
                              request.base_version)
        return {"version": version}

    @app.post("/api/measured")
    def approve_measured(body: MeasuredRequest, user: auth.Who = Depends(needs("poweruser"))) -> dict[str, Any]:
        base, settings = store.latest_settings()
        shares = {p: body.shares.get(p, 0) for p in ("needle", "looper", "cover")}
        for m in settings["measured_library"]:
            if (str(m["stitch_class"]), m["ratio"], m["shares"], bool(m.get("weighed"))) == \
                    (body.stitch_class, body.ratio, shares, body.weighed):
                raise HTTPException(409, f"This measured ratio is already in the library as {m['name']!r}")
        existing = {m["id"] for m in settings["measured_library"]}
        number = len(existing) + 1
        while f"measured-{number}" in existing:
            number += 1
        entry = {"id": f"measured-{number}", "name": body.name, "stitch_class": body.stitch_class,
                 "ratio": body.ratio, "shares": shares,
                 "weighed": body.weighed, "source": "measured",
                 "note": body.note or ("by weighing" if body.weighed else "measured")}
        settings["measured_library"].append(entry)
        problems = check_settings(settings)
        if problems:
            raise HTTPException(422, problems)
        version = save_or_409(settings, user.username, f"Measured ratio approved: {body.name}", base)
        return {"version": version, "id": entry["id"]}

    # ----- runs and saved results -----

    @app.post("/api/preview")
    def preview(body: RunRequest, lang: Literal["en", "es"] = "en", units: Literal["us", "metric"] = "us",
                user: auth.Who = Depends(needs("creator"))) -> dict[str, Any]:
        """The live answer while the person types: calculated, never saved."""
        version, results = calculated(body, user)
        return for_viewer({"id": None, "created_at": None, "created_by": user.username, "settings_version": version,
                           "inputs": body.inputs, "one_run_changes": body.one_run_changes, "results": results},
                          user, lang, units)

    @app.post("/api/runs")
    def run(body: RunRequest, lang: Literal["en", "es"] = "en", units: Literal["us", "metric"] = "us",
            user: auth.Who = Depends(needs("creator"))) -> dict[str, Any]:
        version, results = calculated(body, user)
        store.keep_last_inputs(user.username, body.inputs)
        saved = store.save_result(user.username, version, body.inputs, body.one_run_changes, results)
        return for_viewer(saved, user, lang, units)

    @app.get("/api/runs")
    def list_runs(user: auth.Who = Depends(who)) -> list[dict[str, Any]]:
        return store.results()

    def find(result_id: int) -> dict[str, Any]:
        saved = store.result(result_id)
        if saved is None:
            raise HTTPException(404, "No saved result with that number")
        return saved

    @app.get("/api/runs/{result_id}")
    def get_run(result_id: int, lang: Literal["en", "es"] = "en", units: Literal["us", "metric"] = "us",
                user: auth.Who = Depends(who)) -> dict[str, Any]:
        return for_viewer(find(result_id), user, lang, units)

    @app.get("/api/runs/{result_id}/export")
    def export(result_id: int, format: Literal["csv", "xlsx", "pdf", "json"],
               purpose: Literal["bom", "crp"] = "bom", units: Literal["us", "metric"] = "us",
               lang: Literal["en", "es"] = "en", tz: str | None = Query(None, max_length=64),
               user: auth.Who = Depends(who)) -> Response:
        saved = find(result_id)
        costs = user.sees_costs
        if format == "json":
            content = json.dumps(exports.to_handoff(saved, purpose, units), indent=2).encode()
        else:
            make = {"csv": exports.to_csv, "xlsx": exports.to_xlsx, "pdf": exports.to_pdf}[format]
            content = make(saved, units, lang, costs, tz)
        # Every export but the hand-off file shows every section; only the hand-off file has a purpose.
        name = f"thread-result-{result_id}-{purpose}.json" if format == "json" else f"thread-result-{result_id}.{format}"
        return Response(content, media_type=EXPORT_TYPES[format],
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/last-inputs")
    def last_inputs(user: auth.Who = Depends(who)) -> dict[str, Any]:
        return {"inputs": store.last_inputs(user.username)}

    # ----- accounts (team mode) -----

    def team_only() -> None:
        if run_mode != "team":
            raise HTTPException(404, "Accounts are only used in team mode")

    @app.get("/api/users")
    def users(user: auth.Who = Depends(needs("admin"))) -> list[dict[str, object]]:
        team_only()
        return auth.list_users(store)

    @app.post("/api/users")
    def add_user(body: NewUser, user: auth.Who = Depends(needs("admin"))) -> dict[str, str]:
        team_only()
        problem = auth.create_user(store, body.username, body.password, body.role)
        if problem:
            raise HTTPException(422, [problem])
        return {"status": "created"}

    @app.patch("/api/users/{user_id}")
    def change_user(user_id: int, body: UserChange, user: auth.Who = Depends(needs("admin"))) -> dict[str, str]:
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
