# Thread consumption calculator

Turns a list of sewing operations into thread quantities: yards (meters under the metric switch) per operation, per
garment and per order for each thread item, pounds for the bill of materials, and whole cones to buy. It serves BOM
usage and capacity planning at once: every result shows the thread per garment, the cones to buy for the order and,
for PowerUser and Admin, the cost. Every number comes with its math, written out as named formulas with this run's
numbers, and shows where every value came from (default, entered, table, measured, mapped, derived
or estimated). The formulas, defaults and their sources are in [SPEC.md](SPEC.md); the app explains them in its own
User Guide tab, in English and Spanish.

These are estimates, not measurements: real use depends on thread type, tension, machine and operator.

## Install

You need Node.js, at a version `frontend/package.json` allows, and uv 0.11.32 or later.

```sh
cd backend
uv venv .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt

cd ../frontend
npm ci
npm run test:browser-install
```

`uv venv` uses the Python version in `backend/.python-version` (3.13), and downloads it if needed. The browser for the
tests goes inside `frontend/node_modules`, so `npm ci` removes it; `npm run test:e2e` puts it back by itself before the
tests start (a quick check when it is already there), so `npm ci` followed by `npm run test:e2e` always works. To run the app without its tests, `backend/requirements.txt` is enough.

## Run

The built page and the API together, on 127.0.0.1:8711:

```sh
cd frontend
npm run build
npm run backend
```

Then open http://127.0.0.1:8711. The backend serves the built page, so it stops at startup if `frontend/dist` isn't
there.

While working on the page, keep that backend running and start the page in a second terminal (port 5711); requests to
`/api` go to the backend.

```sh
cd frontend
npm run dev
```

### Solo and team

- **Solo** (the default, `THREAD_MODE=solo`): no sign-in; the one person is Admin.
- **Team** (`THREAD_MODE=team`): sign-in, with four roles. Reader views results; Creator enters inputs and runs;
  PowerUser also changes settings, cone prices and costs; Admin also manages accounts. Only PowerUser and Admin see
  cone prices and costs. Make the first Admin, then start the backend in team mode:

  ```sh
  cd backend
  .venv/bin/python -m app.cli create-admin <user name>
  cd ../frontend
  THREAD_MODE=team npm run backend
  ```

  The password is typed at a prompt. More accounts are made in the app's Accounts tab.

- **Host names.** The backend answers only when the page or browser names it as `localhost`, `127.0.0.1` or `::1`.
  To reach it under another name, such as a team server behind a proxy, list the names in `THREAD_ALLOWED_HOSTS`,
  comma separated (`THREAD_ALLOWED_HOSTS=thread.example`). Solo mode has no sign-in, so keep it on your own machine.

### Where your data is kept

Settings, the thread catalog, the event library and every saved result are in one SQLite file,
`backend/data/thread.sqlite`, made on first run and never committed. Set `THREAD_DB` to a file path to use another
one. On first run the settings load from `backend/app/seed_settings.json`, which holds published figures and three
example thread items with a flat placeholder price: replace them with your own in the Settings tab. As far as the app's code shows,
nothing leaves the machine: the backend listens on 127.0.0.1 and makes no outgoing call. The public demo's start command
(*Public demo*, below) binds 0.0.0.0 instead, behind the host's HTTPS proxy.

## Public demo

`THREAD_DEMO=1` turns the app into a public demo, as on a free web host whose disk is wiped when it sleeps or
restarts. Off (unset or `0`), the app behaves exactly as above. On:

- It runs solo whatever `THREAD_MODE` says, and answers the host names listed in `THREAD_ALLOWED_HOSTS`.
- Each browser is its own anonymous visitor, with no sign-in: a random id in an HttpOnly cookie
  (`thread_visitor`, SameSite=Lax, Secure on https). A visitor is PowerUser, so every setting and the cost section
  show; their saved results, exports and last inputs are theirs alone, and a new visitor opens on the sample.
- Shared settings are read-only: saving settings or a measured ratio, sign-in and accounts answer 403. Any value can
  still be changed for one run, marked as such in the result.
- Every screen says "Public demo: nothing is kept. Run and export as many times as you like." What a visitor types
  goes to the demo's server, is kept only until it sleeps, restarts or is redeployed (on the demo's free host, which
  loses its disk then), and is not shown to other visitors.

Build, then start, each from the repository's top, on a host that gives the port in `$PORT` and sits behind an HTTPS
proxy:

```sh
cd frontend && npm ci && npm run build && cd ../backend && pip install -r requirements.txt
cd backend && python -m uvicorn --factory app.main:create_app --host 0.0.0.0 --port $PORT --forwarded-allow-ips '*'
```

Environment: `THREAD_DEMO=1`, `THREAD_ALLOWED_HOSTS=<the demo's host name>`, `PYTHON_VERSION=3.13.17` and a
`NODE_VERSION` that `frontend/package.json` allows. `THREAD_DB` may name the database file; by default it is
`backend/data/thread.sqlite`.

## Ports

The backend uses 8711 and the page 5711, with their defaults in `.env.example`. To change them on your machine, copy
`.env.example` to `.env` at the repository's root and edit it. `.env` is not committed. A variable set in your shell
wins over `.env`, for one run: `BACKEND_PORT=8811 npm run test:e2e`.

## Test

```sh
cd backend
.venv/bin/python -m pytest

cd ../frontend
npm run typecheck
npm test
npm run test:e2e
```

The backend tests include every known answer in SPEC.md and the User Guide's worked examples, read from the guide's
own text. `npm run test:e2e` builds the page, starts the real backend with an empty database of its own and drives the
page in a browser; it needs the backend's port free, so stop your own backend first.

## The pre-push scan

Before a push, the pre-push scan looks for the words on the owner's private word list (kept outside this repository)
in the staged copy of every tracked file and its path, the lines each commit since the base adds, the commit messages,
the branch name and the pull request text, and stops a push that carries a file from the folder that holds the list.
It names the place and line of each hit and masks any listed word in it, so its output never shows one; it fails when
the list is missing or empty:

```sh
THREAD_PRIVATE_WORDS=/path/to/private-word-list.txt backend/.venv/bin/python scripts/prepush_scan.py \
  --base origin/main --pr-text /path/to/pr-text.md
```

Exit code 0 is clean, 1 is a hit, 2 is a missing or empty list, 3 is a scan that could not run (it says why). The
scan's own tests use a made-up list in a throwaway repository (`backend/tests/test_prepush_scan.py`).

## Exports and the hand-off file

Every saved result can be exported as a PDF report, an XLSX workbook, CSV and a JSON hand-off file, each a copy of
that saved result. The PDF opens on a cover with one line per answer, each linking to its section (the thread per
garment by weight first, then the cones to buy, then the cost), and the bill of materials: each thread item's color,
size and thread per garment by weight and by length. Each section stands alone with its question, the conditions it
used, its answer and a chart; the math behind every number follows the sections, and the full tables close it. The
XLSX has the same order and the bill of materials on its Summary sheet; each section sheet carries its math as live
formulas on named cells, so a changed value on its Inputs sheet recalculates every section. Creators and Readers get no cost section or column in any format, and the hand-off file
never carries a rate or cost, whoever exports it.

The hand-off file follows section 6 of the calculator conventions note v1.3
(`docs/CONVENTIONS.md`), so
another app can read it later; this app calls no other app while it runs. Its fields:

- `format_version` (1), `conventions_version` ("1.3"), `calculator`, `app_version`.
- `purpose`: `bom` (each material line is per piece) or `crp` (for the whole order).
- `created_at`, `settings_version`, `order` (`name`, `quantity`, `unit`).
- `work_lines`: empty in this calculator, since thread is a material and has no minutes.
- `material_lines`: one per thread item, with `item`, `unit` and `quantity` (yards, or meters under the metric
  switch), `pounds` (or `grams`), `waste_percent` and `source`.
- `flags`: the result's warnings, by row.

An example: [examples/handoff-example-order-1.json](examples/handoff-example-order-1.json), the User Guide's first
example as a BOM export.

## Adding or changing a dependency

`DOCS-SOURCES.md` lists every direct dependency with the version it was checked at and its official docs. A change that
adds a dependency, removes one or moves one to a new major version (a new minor one, for 0.x) updates its row in the
same change: `npm test` fails until it does.

## Updating the Python pins

`backend/requirements.txt` and `backend/requirements-dev.txt` are generated from the two `.in` files with uv 0.11.32,
with a cutoff that keeps out any release younger than two weeks.

```sh
cd backend
# On Linux: CUTOFF="$(date -u -d '14 days ago' +%Y-%m-%dT%H:%M:%SZ)"
CUTOFF="$(date -u -v-14d +%Y-%m-%dT%H:%M:%SZ)"
uv pip compile requirements.in --python-version 3.13 --exclude-newer "$CUTOFF" -o requirements.txt
uv pip compile requirements-dev.in --python-version 3.13 --exclude-newer "$CUTOFF" -o requirements-dev.txt
```

## Credits

- Fonts: Archivo and Source Sans 3, SIL Open Font License 1.1 (their licence texts are in
  `backend/app/fonts/`).
- Icons: Tabler Icons, MIT License (`backend/app/icons/Tabler-LICENSE.txt`), with Phosphor Icons, MIT License, where
  Tabler has no icon.

## Author

Manuel Campos.

## Licence

MIT. See [LICENSE](LICENSE).
