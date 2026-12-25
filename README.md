# Thread consumption calculator

[English](#english) · [Español](#español)

## English

**How much thread does this order need?** Type each seam's stitch class and length and the garments in the order, and
the calculator answers in pounds (grams under the metric switch) for the order and per garment, waste included. It is
made for supervisors and line leaders first, and for the planners, engineers and costing staff behind them, who get
thread per operation, garment and order for each thread item, the whole cones to buy and, where allowed, the cost.
It is generic: any sewing shop can set it up for its own work.

### Try it online

The public demo is live at https://thread-consumption-calculator.onrender.com.

It opens on a sample order. The first open after a quiet spell can take about a minute while the free host wakes
up. Each browser sees only its own runs, and they are lost when the free host, whose disk is wiped, sleeps, restarts or
is redeployed. Every page of the app shows the line "Public demo: nothing is kept. Run and export as many times as
you like.", with a second line under it: "What you type goes to this demo's server; other visitors don't see it."
The demo keeps up to your last 50 runs; past 60 saves or exports, or 300 live answers while you type, in a minute it
asks you to wait a minute.

![The "Quick check" screen of the public demo, with its sample order](docs/screenshots/demo-quick-check-en.png)

### What you get

- **A quick first screen:** one question, one answer, the order's thread by weight with the thread per garment under it.
- **The full planner, one tap away:** Calculate adds events (buttons, bartacks), measured ratios, cones, saved results.
- **Exports:** a PDF report, an XLSX workbook with live formulas, CSV, and a JSON hand-off file for other apps.
- **English and Spanish:** screens, results, the in-app Step-by-step guide (the Guide tab) and exports; yards and
  pounds, or meters and grams.
- **Solo or team:** solo needs no sign-in; team mode has four roles, and only PowerUser and Admin see prices and costs.

### How it works

- **Results show their math:** named formulas, every group in parentheses, each with a line of this run's numbers.
- **Every value shows its source** (default, entered, published data, measured, mapped, derived or estimated), and
  estimates are flagged.
- **Built on published methods** (stitch geometry and the thread makers' consumption tables), with results checked
  against published studies; defaults come from long shop-floor experience. The in-app Step-by-step guide explains
  the method, with worked examples that run as tests; [SPEC.md](SPEC.md) holds the formulas and defaults.
- **Defaults are a starting point**, not "the right" values: each shop tunes them in Settings.
- **Fair, directionally correct estimates**, not measurements: real use depends on thread type, tension, machine and
  operator.

### For developers

#### Install

You need Node.js, at a version `frontend/package.json` allows, and uv 0.11.32 or later.

```sh
cd backend
uv venv .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt

cd ../frontend
npm ci
npm run test:browser-install
```

`uv venv` uses the Python version in `backend/.python-version` (3.13), and downloads it if needed. The tests' browser
goes inside `frontend/node_modules`, so `npm ci` removes it; `npm run test:e2e` puts it back by itself (a quick check
when it is there), so `npm ci` then `npm run test:e2e` always works. To run the app alone, `backend/requirements.txt`
is enough.

#### Run

The built page and the API together, on 127.0.0.1:8711, then open http://127.0.0.1:8711:

```sh
cd frontend
npm run build
npm run backend
```

The backend serves the built page, so it stops at startup if `frontend/dist` isn't there. While working on the page,
keep that backend running and start the page in a second terminal (port 5711); `/api` requests go to the backend.

```sh
cd frontend
npm run dev
```

#### Solo and team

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

#### Where your data is kept

Settings, the thread catalog, the event library and every saved result are in one SQLite file,
`backend/data/thread.sqlite`, made on first run and never committed. Set `THREAD_DB` to a file path to use another
one. On first run the settings load from `backend/app/seed_settings.json`, which holds published figures and three
example thread items with a flat placeholder price: replace them with your own in the Settings tab. As far as the
app's code shows, nothing leaves the machine: the backend listens on 127.0.0.1 and makes no outgoing call. The public
demo's start command (*Public demo*, below) binds 0.0.0.0 instead, behind the host's HTTPS proxy.

#### Public demo

`THREAD_DEMO=1` turns the app into a public demo, as on a free web host whose disk is wiped when it sleeps,
restarts or is redeployed. Off (unset or `0`), the app behaves exactly as above. On:

- It runs solo whatever `THREAD_MODE` says, and answers the host names listed in `THREAD_ALLOWED_HOSTS`.
- Each browser is its own anonymous visitor, with no sign-in: a random id in an HttpOnly cookie
  (`thread_visitor`, SameSite=Lax, always Secure). A visitor is PowerUser, so every setting and the cost section
  show; their saved results, exports and last inputs are theirs alone, and a new visitor opens on the sample.
- Shared settings are read-only: saving settings or a measured ratio, sign-in and accounts answer 403. Any value can
  still be changed for one run, marked as such in the result.
- Every page of the app says "Public demo: nothing is kept. Run and export as many times as you like.", with a second
  line under it: "What you type goes to this demo's server; other visitors don't see it." What a visitor types goes to
  the demo's server, is lost when the demo's free host, whose disk is wiped, sleeps, restarts or is redeployed, and is
  not shown to other visitors.
- Limits, so one visitor cannot take the demo down: it keeps up to each visitor's last 50 runs and 5,000 in all, with
  their last inputs, the oldest deleted first; each client (the last `X-Forwarded-For` entry) makes at most 60
  requests a minute that save or export, and on a budget of its own 300 live previews, then gets 429; at most 2 PDF or
  XLSX exports are made at once, the rest wait; every answer sends `Strict-Transport-Security: max-age=31536000`.

Build, then start, each from the repository's top, on a host that gives the port in `$PORT` and sits behind an HTTPS
proxy:

```sh
cd frontend && npm ci && npm run build && cd ../backend && pip install -r requirements.txt
cd backend && python -m uvicorn --factory app.main:create_app --host 0.0.0.0 --port $PORT --forwarded-allow-ips '*'
```

Environment: `THREAD_DEMO=1`, `THREAD_ALLOWED_HOSTS=<the demo's host name>`, `PYTHON_VERSION=3.13.17` and a
`NODE_VERSION` that `frontend/package.json` allows. `THREAD_DB` may name the database file; by default it is
`backend/data/thread.sqlite`.

#### Ports

The backend uses 8711 and the page 5711, with their defaults in `.env.example`. To change them on your machine, copy
`.env.example` to `.env` at the repository's root and edit it. `.env` is not committed. A variable set in your shell
wins over `.env`, for one run: `BACKEND_PORT=8811 npm run test:e2e`.

#### Test

```sh
cd backend
.venv/bin/python -m pytest

cd ../frontend
npm run typecheck
npm test
npm run test:e2e
```

The backend tests include every known answer in SPEC.md and the Step-by-step guide's worked examples, read from the
guide's own text. `npm run test:e2e` builds the page, starts the real backend with an empty database of its own and
drives the page in a browser; it needs the backend's port free, so stop your own backend first.

#### The pre-push scan

Before a push, the scan looks for the words on the owner's private word list (kept outside this repository) in the
staged copy of every tracked file and its path, the lines each commit since the base adds, the commit messages, the
branch name and the pull request text, and stops a push carrying a file from the list's folder. It names the place and
line of each hit and masks any listed word, so its output never shows one; it fails when the list is missing or empty:

```sh
THREAD_PRIVATE_WORDS=/path/to/private-word-list.txt backend/.venv/bin/python scripts/prepush_scan.py \
  --base origin/main --pr-text /path/to/pr-text.md
```

Exit code 0 is clean, 1 is a hit, 2 is a missing or empty list, 3 is a scan that could not run (it says why). The
scan's own tests use a made-up list in a throwaway repository (`backend/tests/test_prepush_scan.py`).

#### Exports and the hand-off file

Every saved result exports as a PDF report, an XLSX workbook, CSV and a JSON hand-off file, each a copy of that saved
result. The PDF opens on a cover with one line per answer linking to its section (thread per garment by weight, cones
to buy, cost) and the bill of materials (each thread item's color, size and thread per garment by weight and length);
each section stands alone (question, conditions, answer, chart), then the math, then the full tables. The XLSX has the
same order, the bill of materials on its Summary sheet, and each section's math as live formulas on named cells, so a
change on its Inputs sheet recalculates every section. Creators and Readers get no cost section or column in any
format, and the hand-off file never carries a rate or cost, whoever exports it.

The hand-off file follows section 6 of the calculator conventions note v1.3 (`docs/CONVENTIONS.md`), so another app
can read it later; this app calls no other app while it runs. Its fields:

- `format_version` (1), `conventions_version` ("1.3"), `calculator`, `app_version`, `created_at`, `settings_version`.
- `purpose`: `bom` (each material line is per piece) or `crp` (for the whole order); `order` (`name`, `quantity`,
  `unit`); `work_lines`, empty in this calculator, since thread is a material and has no minutes.
- `material_lines`: one per thread item, with `item`, `unit` and `quantity` (yards, or meters under the metric
  switch), `pounds` (or `grams`), `waste_percent` and `source`.
- `flags`: the result's warnings, by row.

An example: [examples/handoff-example-order-1.json](examples/handoff-example-order-1.json), the Step-by-step guide's
first example as a BOM export.

#### Adding or changing a dependency

`DOCS-SOURCES.md` lists every direct dependency with the version it was checked at and its official docs. A change that
adds a dependency, removes one or moves one to a new major version (a new minor one, for 0.x) updates its row in the
same change: `npm test` fails until it does.

#### Updating the Python pins

`backend/requirements.txt` and `backend/requirements-dev.txt` are generated from the two `.in` files with uv 0.11.32,
with a cutoff that keeps out any release younger than two weeks.

```sh
cd backend
# On Linux: CUTOFF="$(date -u -d '14 days ago' +%Y-%m-%dT%H:%M:%SZ)"
CUTOFF="$(date -u -v-14d +%Y-%m-%dT%H:%M:%SZ)"
uv pip compile requirements.in --python-version 3.13 --exclude-newer "$CUTOFF" -o requirements.txt
uv pip compile requirements-dev.in --python-version 3.13 --exclude-newer "$CUTOFF" -o requirements-dev.txt
```

#### Credits

Fonts: Archivo and Source Sans 3, SIL Open Font License 1.1 (licence texts in `backend/app/fonts/`). Icons: Tabler
Icons, MIT License (`backend/app/icons/Tabler-LICENSE.txt`), with Phosphor Icons, MIT License, where Tabler has none.

### Licence and author

MIT licence: see [LICENSE](LICENSE). Author: Manuel Campos.

## Español

**¿Cuánto hilo necesita esta orden?** Escriba la clase de puntada y el largo de cada costura y las prendas de la orden,
y la calculadora responde en libras (gramos con el interruptor métrico) para la orden y por prenda, con el desperdicio
incluido. Está hecha primero para supervisores y líderes de línea, y para los planeadores, ingenieros y el personal de
costos que los respaldan, que obtienen el hilo por operación, prenda y orden para cada hilo, los conos enteros a
comprar y, donde se permite, el costo. Es genérica: cualquier taller de costura puede ajustarla a su propio trabajo.

### Pruébela en línea

La demostración pública está en línea en https://thread-consumption-calculator.onrender.com.

Abre con una orden de muestra. La primera apertura después de un rato sin uso puede tardar cerca de un minuto
mientras el servidor gratuito despierta. Cada navegador ve solo sus propios cálculos, y se pierden cuando el servidor
gratuito, cuyo disco se borra, se duerme, se reinicia o se vuelve a publicar. Cada página de la app muestra la
línea "Demostración pública: no se guarda nada. Calcule y exporte cuantas veces quiera.", con una segunda línea
debajo: "Lo que escriba se envía al servidor de esta demostración; otros visitantes no lo ven."
La demostración guarda hasta sus últimos 50 cálculos; pasados 60 guardados o exportaciones, o 300 respuestas en vivo
mientras escribe, en un minuto, le pide esperar un minuto.

![La pantalla "Revisión rápida" de la demostración pública, con su orden de muestra](docs/screenshots/demo-quick-check-es.png)

### Qué ofrece

- **Una primera pantalla rápida:** una pregunta, una respuesta, el hilo de la orden en peso y el hilo por prenda debajo.
- **El cálculo completo, a un toque:** Calcular suma eventos (botones, presillas), razones medidas, conos, resultados
  guardados.
- **Exportaciones:** un reporte PDF, un libro XLSX con fórmulas vivas, CSV y un archivo JSON de entrega para otras apps.
- **Inglés y español:** pantallas, resultados, la Guía paso a paso (pestaña Guía) y exportaciones; yardas y libras, o
  metros y gramos.
- **Solo o en equipo:** el modo solo no pide inicio de sesión; el modo equipo tiene cuatro roles, y en él solo el
  Usuario avanzado y el Administrador ven precios y costos.

### Cómo funciona

- **Los resultados muestran su cálculo:** fórmulas con nombre, cada grupo entre paréntesis, con los números de
  este cálculo.
- **Cada valor muestra su fuente** (por defecto, ingresado, datos publicados, medido, asignado, derivado o estimado), y
  las estimaciones quedan marcadas.
- **Se basa en métodos publicados** (la geometría de la puntada y las tablas de consumo de los fabricantes de hilo),
  y sus resultados se comparan con estudios publicados; los valores por defecto vienen de larga experiencia en el
  piso de producción. La Guía paso a paso dentro de la app explica el método, con ejemplos resueltos que corren como
  pruebas; [SPEC.md](SPEC.md) tiene las fórmulas y los valores por defecto (en inglés).
- **Los valores por defecto son un punto de partida**, no "los correctos": cada taller los ajusta en Ajustes.
- **Estimaciones razonables y en la dirección correcta**, no mediciones: el consumo real depende del tipo de hilo, la
  tensión, la máquina y el operador.

### Para desarrolladores

Los comandos y los detalles técnicos están en [For developers](#for-developers), en inglés: instalar
([Install](#install)), correr ([Run](#run), http://127.0.0.1:8711), [Solo and team](#solo-and-team), dónde quedan los
datos ([Where your data is kept](#where-your-data-is-kept)), la demostración pública ([Public demo](#public-demo),
`THREAD_DEMO=1`), [Ports](#ports) (8711 y 5711), las pruebas ([Test](#test)), la revisión antes de subir, las
exportaciones y el archivo de entrega, las dependencias, las versiones de Python y los créditos de fuentes e íconos.

### Licencia y autor

Licencia MIT: vea [LICENSE](LICENSE). Autor: Manuel Campos.
