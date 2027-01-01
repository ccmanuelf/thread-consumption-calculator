# SPEC — Thread consumption calculator

**Status:** approved (2026-12-16). The owner answered the spec's last questions and gave the go to build on that date;
this file is the build's copy of that spec, with public values only.

Provenance: 【M】 the owner said it · 【C】 an agent's inference, removable while a draft. The marks stay when the SPEC
is published.

## Problem

A garment's thread has to be bought and listed on its bill of materials before the garment is sewn, but the amount
depends on each seam: its stitch class, its length, its stitch density and the material it goes through. Estimating it
by hand, or with a single figure per garment, hides where the thread goes and which number was guessed.

【M】 The aim, in the owner's words: "not intended to be perfect, exact neither the whole truth but a very good approach
for realistic estimates as long as these are flexible to be configurable, starting by good default values."

## Who it is for (enterprise | personal | didactic)

Enterprise and didactic. 【M】 It serves BOM usage and capacity planning (CRP). Every result gives both: thread per
garment for each thread item, and the thread a demand plan needs, in yards, pounds and cones per order. It is not a
per-run switch: the page and every export show every section (Dec 19). Labor and
machine capacity stay with other apps. Thread is a material quantity, never time.

【M】 Two tiers of user. Everyday users (engineers, supervisors, leaders, shop floor staff; account roles Creator and
Reader) enter a style's operations and quantities. Configurators (higher-level staff who own costing, rates and
planning; PowerUser and Admin) set rates, costs, plant constants and defaults.

## Scenarios

### S1 — Thread for a style's BOM
Given a list of seams (stitch class, length and count per garment, density, thickness, thread items) and event counts
(buttons, bartacks and the like), When a Creator runs the calculation, Then the app shows thread per operation, per
garment and per order for each thread item, in yards and pounds (meters and grams under the metric switch), BOM lines
in pounds per garment, cones exact and rounded up, and the source of every value.

### S2 — Buying cones for an order
Given S1 and an order quantity, When the run finishes, Then each thread item shows its order length, the exact cone
count and the whole cones to buy, with each item's own waste % applied once.

### S3 — A measured ratio
Given an operation whose thread was unraveled from a sample (thread length per sample length) or weighed before and
after a run, When the Creator enters it as measured, Then that operation uses it for that run only, tagged measured;
a weighed value adds no waste %. A PowerUser or Admin can approve it into the measured library.

### S4 — Settings
Given a PowerUser or Admin, When they change a coefficient, a catalog item (tex, cone length, waste %, cone price),
the event library, a safety-stitch factor, a machine mapping or the calibration range, Then a new settings version is
saved with who and when, and later results name the version they used. A Creator or Reader sees non-cost settings
read-only and never sees a cone price or cost.

### S5 — Saved results and exports
Given a finished run, Then it is saved, add-only, with its inputs, results, settings version, one-run changes, who
and when; it can be reopened, and exported as CSV, XLSX, PDF and the JSON hand-off file. Everyday users' exports carry
no rate or cost; the hand-off file never does, whoever exports it.

### S6 — Errors
- A required input is missing (a seam length, a thread item, a tex): the run stops with a message naming the row and
  the input. It is never read as 0.
- A value that is not a number: the page names the row and the field and sends nothing.
- The table path is asked for a class the table does not hold: the run stops, naming the class and the table. No
  neighbor class's value is borrowed.
- A share split that does not add to 100: rejected.
- Density or thickness outside the calibration range, a table value used away from its published density, and every
  mapped, derived or estimated value: the result is flagged.

### S7 — The quick check (the first screen)
【M】 Given anyone who opens the app, whatever their role, When the page opens, Then it asks one floor question, "How
much thread does this order need?", takes the order's seams, each as its stitch class (typed as its ISO number) and its
length, with its count per garment, stitch density and material thickness optional under More, and the garments in
the order, and answers with the order's thread by weight; everything else comes from the site's settings, as in
Calculate, which stays one press away with the same seams filled in. A Reader, who does not run orders, sees a note
that sends them to Saved results.

【M】 The owner's corrections of Dec 23, 2026, which replaced a garment pick, a fabric thickness and the thread on hand:
"No, no, no. Unless the app is smart enough to identify all seams for any given garment (which I doubt since we are not
inspecting a garment), we are failing badly by providing a garment pick. The tool should be expecting the seam type +
seam length, all other details are optional."; on the thread on hand, "thread on hand? We are not keeping inventory";
and on the question, from "Do I have enough thread for this order?" to "How much thread does this order need?", "Yes,
change it". The calculators are open and generic, for any shop: the quick check holds no list or pick of products,
garments, fabrics, threads or machines, only what a line leader reads from the order or already knows.

## Expectations

- Estimates, not measurements. Real use depends on thread type, tension, machine and operator.
- The parametric fit is exact only at 1 mm and 4–6 st/cm (about 10–15 SPI); outside that the result is flagged.
- For overlock and coverstitch (5xx, 6xx) the B term mostly carries seam width, so only its thickness part T follows
  the thickness (*The thickness term*). Thickness stays 1 mm by default and is flagged away from it.
- Machine mappings, event values, borrowed thickness parts and a safety-stitch factor other than 1 are derived or
  estimated, and flagged until verified.
- No rounding inside a chain of calculations; values are rounded only for display.
- The working detail folds (【M】 Dec 21): under the answer, the math, the operations table and the thread-per-item
  table start folded, each behind its own Show button, so the answer comes first; See the math opens the math. The
  inputs that took a default, every warning and what the run changed always show. The exports are unchanged. 【C】 A
  measured ratio waiting for this person's approval opens the operations table; a fold lasts while its result is
  shown, and each saved result opens folded.

### Method

Stitch length: s (mm) = 25.4 / SPI, or 10 / (st/cm).

Ratio R (thread length per seam length), by path:

- parametric: R = A + ((B − T) + (T × t)) / s, t the thickness in mm and T the part of B that follows the thickness
  (*The thickness term*, below); a class without T puts all of B on the thickness, R = A + B × t / s. 【M】 The default
  path for every job.
- table: the published value at its stated density and basis.
- measured: thread length unraveled ÷ sample seam length; or by weighing, R = (grams used × 1,000 / tex) ÷ seam length
  sewn (m), with no waste % added.

Thread:

- net per operation (m) = seam length (m) × count × R; net per event (m) = thread per event × event count
- per thread item = net × that item's share
- per garment (m) = sum per item × (1 + that item's waste % / 100) — 【M】 waste lives on each thread item, 15% to start,
  applied once
- per order = per garment × order quantity; yards = m / 0.9144; grams = m × tex / 1000; pounds = grams / 453.59237
- cones = per order ÷ cone length, exact and rounded up (the exact count is rounded to 9 decimals before rounding up, so a
  floating-point remainder such as 2.0000000001 does not add a cone); cost per m = cone price ÷ cone length (PowerUser and Admin)

The ratio is never multiplied by SPI; density enters only through s.

Default coefficients (AMANN fit, a straight line through AMANN's printed totals at 4 and 6 st/cm, 1 mm):

| Class | A | B | Basis |
|---|---|---|---|
| 101 | 2.00 | 2.80 | Reference page only; no free maker source |
| 103 | 4.01 | 2.80 | AMANN at 2 and 3 st/cm |
| 301 | 1.90 | 1.80 | AMANN fit |
| 401 | 3.80 | 3.35 | AMANN fit |
| 406 | 5.99 | 17.15 | AMANN fit, 5 mm width |
| 407 | 8.52 | 21.05 | AMANN fit, 6 mm width |
| 503 | 2.28 | 25.05 | AMANN fit, 5 mm width |
| 504 | 3.39 | 25.60 | AMANN fit, 5 mm width |
| 512 | 4.52 | 30.15 | AMANN fit, 7 mm width |
| 514 | 4.35 | 36.30 | AMANN fit, 7 mm width |
| 602 | 5.72 | 24.50 | AMANN fit, 4 mm width |
| 605 | 7.88 | 34.10 | AMANN fit 【M】, 6 mm width; Coats table switchable |
| 607 | 10.26 | 42.30 | AMANN fit, 7 mm width |

Shares (needle / looper or bobbin / cover %, AMANN, at 4 st/cm and 6 st/cm), interpolated in between and held at the
end value outside 【C】:

| Class | Needle | Looper or bobbin | Cover |
|---|---|---|---|
| 301 | 50 (50) | 50 (50) | |
| 401 | 31 (35) | 69 (65) | |
| 406 | 25 (25) | 75 (75) | |
| 407 | 28 (29) | 72 (71) | |
| 503 | 53 (53) | 47 (47) | |
| 504 | 12 (11) | 88 (89) | |
| 512 | 19 (18) | 81 (82) | |
| 514 | 17 (15) | 83 (85) | |
| 602 | 21 (20) | 52 (50) | 27 (30) |
| 605 | 23 (22) | 51 (49) | 26 (29) |
| 607 | 24 (23) | 52 (50) | 24 (27) |

101 and 103 are 100% needle.

Coats table (switchable), one ratio per class at 7 st/cm: 101 4.0 (100/0), 301 2.5 (50/50), 304 7.0 (50/50), 401 5.5
(25/75), 406 18.0 (30/70), 503 12.0 (55/45), 504 14.0 (20/80), 512 18.0 (25/75), 516 20.0 (20/80), 602 25.0 (20/80),
605 28.0 (30/70). Coats counts cover thread with the looper.

Safety stitches 【M】 (Jan 2027, reopened from Dec 15): a safety stitch is its two stitches sewn side by side in one
pass, with no thread shared (401: one needle and one looper; 504: one needle and two loopers), so running in parallel
saves time, not thread. R(516) = R401 + R504 and R(515) = R401 + R503, at every density. The published study the
sample follows models 516 this way (AUTEX Research Journal 2019, doi 10.2478/aut-2019-0060, eq. 39), and its fitted
516 less its 504 equals AMANN's 401 across 3 to 5 st/cm; Coats' 401 5.5 + 504 14.0 = 19.5 against its 516 20.0, and the
reference table's 515 17.5 is Coats' 401 + 503. The factor stays a setting (1 by default); a configurator's factor
other than 1 multiplies the sum and is flagged as derived. The earlier 0.7285 and 0.6741 fitted AMANN parts to Coats'
7 st/cm totals, a table mismatch, not a safety-stitch property.

The thickness term 【M】 (Jan 2027, reopened from Dec 15): for over-edge and cover stitches most of B is the seam width,
which does not grow with the material. Each such class splits B into T, the part that follows the thickness, and
B − T, which does not; at 1 mm the two forms agree. T = the study's fitted slope × 2.5 mm (its effect at 4 st/cm): 503
2.6675, 504 3.005, 514 4.7925 (AUTEX 2019, regressions on 1.5 to 2.4 mm, +6.6 to +9.0%), 602 1.22 and 605 2.885
(AUTEX Research Journal 2020, doi 10.2478/aut-2020-0044). Classes neither AUTEX study measured take the nearest studied class's
share of B, flagged as estimated away from 1 mm: 512 from 514, 406 and 407 from 602, 607 from 605. Lockstitch and
chain stitch (101, 103, 301, 401) keep all of B on the thickness. Each split class also names the seam width its
coefficients assume (AMANN's stated width, in the coefficient table above), shown under What it uses; there is no seam
width input. A store made before this
moves once to it as a new settings version by "seed", and only values still as the old seed shipped them move.

Special machines 【M】: a configurator maps each one to its nearest stitch class, and its results are flagged as mapped.

Count-based operations 【M】: thread per event × event count, from an event library with one starting value per event
type, flagged as estimated until verified. Starting values come from published machine stitch counts (Juki), through
thread per event (mm) = A × P + B × t × n (n stitches, P stitch path in mm, t thickness in mm; 301 coefficients for
lockstitch, 101 for single-thread chainstitch): button 0.22 m (100/0), buttonhole 0.85, eyelet-shape bartack 0.25,
straight bartack 0.34, round bartack 0.53, square 0.27, lunar bartack 0.46, X-box 0.53, belt loop bartack 0.48,
drawstring exit 0.68 (all 50/50).

## Goals

- Thread per garment and per order for each thread item, with the source of every value shown.
- Every default configurable at its tier; every one-run change marked.
- The shared thread math (unit conversions, weight from tex, waste applied once, the cone count rule) written once, in
  `backend/app/shared_thread_math.py`, with its own known-answer tests, for the embroidery calculator to copy.

## Approaches considered

1. **Parametric formula by default, table and measured as visible overrides** — chosen 【M】. Right when most jobs have
   no measured ratio and the classes in use go beyond what one published table covers.
2. **One published table only (Coats)** — right when every class in use is in the table and work runs near its
   published density (7 st/cm); it stops with an error for classes it does not hold. Kept as a switchable path.
3. **Measured ratios only** — right for a plant that unravels or weighs every style; too slow for quoting. Kept as a
   per-run override that a configurator can approve into the library.

## Acceptance criteria

| ID | Criterion (observable) | Verified by |
|---|---|---|
| AC1 | Every known answer below matches within its tolerance on every build | `backend/tests/test_known_answers.py`, `test_shared_thread_math.py` |
| AC2 | The worked example typed through the page gives the same per-garment, per-order and cone figures as the engine | `frontend/tests/e2e/calculator.spec.ts`; `test_known_answers.py` worked-example tests |
| AC3 | A missing required input stops the run and names the row and input; nothing is read as 0 | `test_known_answers.py`, `test_api.py`, e2e |
| AC4 | No value is borrowed from a neighboring class | `test_known_answers.py` (KA-5, class without coefficients) |
| AC5 | Values outside the calibration range, table values away from their basis, and mapped, derived or estimated values are flagged | `test_known_answers.py` (KA-7, KA-U, density, events) |
| AC6 | A Creator or Reader cannot change a setting or see a cone price or cost, through the page or the API | `test_api.py` |
| AC7 | A one-run value stays with that run until a PowerUser or Admin approves it into the library | `test_api.py` |
| AC8 | Results are add-only; a saved result is never edited; each records its settings version and its differences from default | `test_api.py` |
| AC9 | CSV, XLSX, PDF and the hand-off file are copies of a saved result; everyday users' exports carry no cost; the hand-off file never carries a rate or cost | `test_api.py`, e2e |
| AC10 | Every route the page calls exists in the backend, and every backend route has a caller | `frontend/tests/unit/api-routes.test.ts` |
| AC11 | Each User Guide worked example, read from the guide's own text, matches the engine, in both languages | `backend/tests/test_user_guide.py`, `frontend/tests/unit/guide.test.ts` |
| AC12 | Solo mode needs no sign-in and acts as Admin; team mode needs sign-in and applies the four roles | `test_api.py`, `test_cli.py`, e2e |
| AC13 | The pounds on a BOM line and in the hand-off file come from the same calculation as the per-order pounds | `test_api.py` (hand-off), `test_known_answers.py` (KA-LB) |
| AC14 | Every result's math is shown as named formulas, every group in parentheses, each with a line of the run's numbers; each formula, worked on the shown numbers, gives the number shown, in both unit systems | `backend/tests/test_mathview.py`, e2e |
| AC15 | The answer updates while typing and is saved only on Save; a missing seam length is named and nothing is sent | e2e |
| AC16 | A first visit opens on the sample order with its note; any change swaps the note for the configurable line | e2e |
| AC17 | 【M】 (Dec 22, the owner's picks) The PDF opens on a cover that names the product the numbers are for (the optional product or style and description from the order, or a line saying the order names none; a matching line shows on the answer, in the CSV and on the XLSX summary; a named product also heads each PDF section's footer and each XLSX section sheet), then one line per answer linking to its section, the thread per garment by weight first, and the bill of materials (each thread item's color, size, and thread per garment by weight and by length); each section has its question, conditions, answer and chart; the math behind every number follows the sections, before the full tables; the cost section appears only for PowerUser and Admin | `backend/tests/test_report.py` |
| AC18 | The XLSX has the same sections, with live formulas on named cells, and a spreadsheet program recalculates them to the numbers the page shows | `backend/tests/test_report.py` (LibreOffice) |
| AC19 | The math, the operations table and the thread-per-item table start folded on the run and saved screens; each opens and closes with its own button, by mouse or keyboard, which reports its state (`aria-expanded`) and names its section; warnings and what the run changed stay in view; a ratio waiting for approval opens the operations table; See the math opens the math; no number and no export changes | `frontend/tests/unit/folds.test.ts`, e2e `calculator.spec.ts` |
| AC20 | 【M】 (Dec 22, the owner's picks) The answer leads with the thread per garment by weight, all thread items together (the BOM figure, pounds or grams), with one line per thread item and the order's weight under it; the answer card shows no cones to buy, which stay in the Thread to buy panel and the per-item table; the operations come before the order quantity; a stitch class reads by its name with its code beside it and the ratio paths in words; density, thickness and the ratio path sit under Fine-tune this seam, folded on every seam until opened, its line counting the values set; a one-run change picks its setting by its plain name (a thread item or event first, then which of its values), with any other setting still reachable by its path; no number changes | e2e `calculator.spec.ts` |
| AC22 | 【M】 (Dec 23, the owner's approval of the simple first screen and his corrections the same day, S7) The app opens on the quick check for every role, solo mode included: the question "How much thread does this order need?"; the seams, each a row with its stitch class typed as its ISO number (no list to pick from; a class the engine does not work out is marked and named in the engine's own words) and its length with its unit (in, cm, mm, m or yd; inches, or centimeters under the metric switch, to start), and under the row's More its count per garment, stitch density and material thickness, blank for the site's setting with that setting as the hint; Add a seam, and Remove with Undo; and the garments in the order, blank for the site's setting (1), said in the answer. Each seam takes the thread items Calculate gives a new row (the catalog's first two); the sample's seams keep the sample's. No garment, fabric, thread or machine is picked, and nothing about thread on hand, cones or whether the thread is enough shows. The answer leads with the order's thread by weight, all thread items together with each item's waste included, the thread per garment under it, and one line per item when there are several, worded as help. "See how it's figured", folded at first, lists the values the run used (default ones marked: garments, count, density, thickness, where the ratio comes from, the seam width each over-edge or cover stitch's coefficients assume, by class (Jan 1, 2027), each thread item's tex and waste %, the settings version) and the backend's own math steps with this order's numbers, the cones and costs left to Calculate, and opens the same seams in Calculate ("Open the full planner"). The sample order (Calculate's sample: four seams, 10 cm each at 4 st/cm, in the study's thread) loads first with its note, and "Start my own order" and "Bring the sample back" swap it. A Reader sees a note and a way to Saved results, never a form. In team mode, signing out brings the quick check back to the sample, so the next person never meets the last one's order. The quick check sends the request Calculate sends for the same seams and garments, to the same route, so its answer equals Calculate's: the order's weight is Calculate's answer's second line and the thread per garment its big number, both read from one calculation (`frontend/src/lib/units.ts`); no figure changes. It works at 360 px with no sideways scroll, every tap target at least 44 px and no text under 14 px, in English and Spanish | `frontend/tests/unit/simple.test.ts` (240 generated orders), `quick-screen.test.ts` (with the same seams typed into Calculate's own rows), `app-sign-out.test.ts`, `guide.test.ts`, `backend/tests/test_user_guide.py`, e2e `quick.spec.ts` |
| AC21 | 【M】 (Dec 22, the owner's picks) The app shows its own logo, a thread spool beside a needle on a berry tile (`frontend/public/logo.svg`, with PNG copies for browsers and home screens that take no SVG icon), one of a family of four, one per calculator: beside the app's name in the app bar, above the sign-in fields and as the browser tab's icon, served by the backend at `/logo.svg`; no number changes | e2e `shell.spec.ts` |
| AC23 | 【M】 (Dec 23, the owner's public-demo decisions) With `THREAD_DEMO=1` the app runs solo whatever `THREAD_MODE` says and answers the names in `THREAD_ALLOWED_HOSTS`; each browser is its own anonymous visitor (a random id in an HttpOnly, SameSite=Lax cookie, always Secure) with the PowerUser role; its saved results, their exports and its last inputs are its own, and another visitor's result answers 404; saving settings or a measured ratio, sign-in and accounts answer 403 in the page's language; one-run changes work and stay marked; the page shows "Public demo: nothing is kept. Run and export as many times as you like." ("Demostración pública: no se guarda nada. Calcule y exporte cuantas veces quiera." when the page is in Spanish) on every screen, with a second line under it, "What you type goes to this demo's server; other visitors don't see it." ("Lo que escriba se envía al servidor de esta demostración; otros visitantes no lo ven."), neither shown with the switch off; the tabs are Quick check, Calculate, Saved results, Settings and Guide (no Accounts); the who-you-are label ("Solo mode: you are Admin") is hidden; a saved result's By, on screen and in the exports, reads "Solo user" ("Usuario del modo solo"), so the visitor id is not shown on screen or in an export (checked in the list, the result, and the CSV, XLSX, PDF and JSON exports); Settings hides its saves and reads "Settings version N. In the public demo these values are shared and stay as they are; change any of them for your own run only, under Calculate."; no figure changes; with the switch off the app is unchanged. 【M】 (Dec 25, "Audit first") The demo's limits, so one visitor cannot take it down: it keeps up to each visitor's last 50 runs and 5,000 runs in all, with their last inputs, the oldest deleted first; each client (the last `X-Forwarded-For` entry, else the connection's address) makes at most 60 requests a minute that save or export, and, on a budget of its own, 300 live previews a minute (the page sends one after each pause in typing), then answers 429 "Too many requests; wait a minute and try again" ("Demasiadas solicitudes; espere un minuto e inténtelo de nuevo"); at most 2 PDF or XLSX exports are made at once, the rest wait; every answer sends `Strict-Transport-Security: max-age=31536000` | `backend/tests/test_demo.py`, `backend/tests/test_limits.py`, `frontend/tests/unit/demo.test.ts`, e2e `demo.spec.ts` |
| AC24 | 【M】 (Dec 25, "Audit first") Everywhere: the saved-results list comes in pages of 50, newest first, with a Show older results button (Mostrar resultados anteriores) while the server says older results remain (`X-More-Results: 1`), and the database hands the list only its columns and each result's order; an operation's name is at most 120 characters, as the order's name is, and a longer one stops the run with 422 naming its row ("Row 1: operation name must be text of at most 120 characters", "Fila 1: el nombre de la operación debe ser texto de hasta 120 caracteres"); no figure changes | `backend/tests/test_limits.py`, `frontend/tests/unit/saved-list.test.ts` |

## Known-answer checks

Expected values are in meters unless marked. Tolerance is plus or minus half a unit in the last decimal shown.

| Input | Expected | Tolerance | Source |
|---|---|---|---|
| Reference example 1: 301, 100 in, 10 SPI, 1 mm, 10% waste | R 2.6087; 7.2886 m (7.971 yd) | last decimal | Reference page (Sources) |
| Reference example 2: 504, 50 in, 12 SPI, 2 mm, 20% | R 16.9042; 25.7620 m (28.1736 yd) | last decimal | Method with the thickness term; the reference page's 27.579 put all of B on the thickness |
| Reference example 3: example 1 × 1,000, 5,000 m cone | 7,288.6 m; 2 cones | last decimal | Reference page |
| Each AMANN class at 4 and 6 st/cm, 1 mm | AMANN's printed totals | ± 0.01 | AMANN (Sources) |
| KA-1 measured: 401, 19.5 and 62.0 cm of thread in a 15 cm sample, 100 cm seam, 15% | 624.833 cm | ± 0.0005 cm | Arithmetic on the method |
| KA-2 table: Coats 401 5.5, 25/75, 100 cm, 15% | 632.5 cm (needle 137.5, looper 412.5 net) | exact | Coats (Sources) |
| KA-3: Coats ratios, 301 4 m, 504 3 m, 401 0.75 m, 503 0.95 m, 101 0.10 m | 67.925 m net; 78.11375 m with 15% | ± 0.0005 | Coats |
| KA-3b: KA-3 in yards | 85.426 yd | ± 0.0005 | Coats |
| KA-4: Coats 406, 10 cm, 5% waste | R 18.0; 189 cm | exact | Coats |
| KA-5: 315, 515, 103, 514 or 607 on the Coats table | error naming the class and the table; no neighbor value | no rule applies | Coats |
| KA-6: a 150 cm step with ratio 20, beside a step that changes | 30.0 m, unmoved | exact | Arithmetic |
| KA-6b: a split of 0.35 + 0.50 | rejected | no rule applies | Shares must add to 100 |
| KA-7: 301 table 2.5 at 7 st/cm used at 10 SPI | 25 in for 10 in, flagged basis mismatch | exact | Coats |
| KA-8: 100 m at tex 40 | 4 g; 109.361 yd | last decimal | Tex definition; yard = 0.9144 m |
| Worked example (below) | every value in the table below | last decimal | Method above |
| KA-W: worked example, needle item 10%, looper and cover item 20% | 8.8201 m and 43.3873 m per garment | last decimal | Method |
| KA-516: 516, 4 st/cm, 1 mm | 5.14 + 13.63 = 18.77, no flag; at 7 st/cm 27.455 | last decimal | AMANN 401 + 504; AUTEX 2019 eq. 39 |
| KA-515: 515, 4 st/cm, 1 mm | 5.14 + 12.30 = 17.44 | last decimal | AMANN 401 + 503; reference table 17.5 = Coats 5.5 + 12.0 |
| KA-T1: every class at 4 and 6 st/cm, 1 mm | A + B / s, as before the thickness term | last decimal | Method |
| KA-T2: 503, 504, 514 at 4 st/cm, 1.5 then 2.4 mm | rise within 1 point of 6.63%, 7.27%, 9.01% | ± 1 point | AUTEX 2019 |
| KA-T3: 512 at 2 mm, 1 mm, 0.0394 in, 0.04 in | flagged: thickness part follows 514's study; not flagged at 1 mm or 0.0394 in; flagged at 0.04 in | exact (flag present or absent) | Method |
| KA-E1: 6 belt loop bartacks at 0.48 m, 50/50, 15% | 2.88 m net (1.44 / 1.44); 3.312 m with waste | last decimal | Event library |
| KA-E2: straight bartack, 42 stitches, P 100 mm, t 2 mm, 301 coefficients | 0.3412 m | last decimal | Juki stitch count + method |
| KA-U: 514, 12 SPI, t 0.0394 in, then 0.04 in | R 21.5013, no flag; R 21.5358, flagged | last decimal | Method |
| KA-LB: 11,065.22 m at tex 27 | 298.7609 g; 0.6587 lb | last decimal | Tex definition; lb = 453.59237 g |

Worked example: a generic T-shirt, size M, four operations (not a full garment). 12 SPI, t = 1 mm, 15% waste on each
item, default coefficients, shares interpolated at 4.72 st/cm.

| Operation | Class | Length × count | R | Net (m) | Needle | Looper or bobbin | Cover |
|---|---|---|---|---|---|---|---|
| Shoulder join | 514 | 12 cm × 2 | 21.4996 | 5.1599 | 0.8398 | 4.3201 | |
| Side seam close | 514 | 50 cm × 2 | 21.4996 | 21.4996 | 3.4992 | 18.0004 | |
| Bottom hem | 602 | 100 cm × 1 | 17.2948 | 17.2948 | 3.5693 | 8.8680 | 4.8575 |
| Label attach | 301 | 8 cm × 1 | 2.7504 | 0.2200 | 0.1100 | 0.1100 | |
| Net per garment | | | | 44.1743 | 8.0183 | 31.2985 | 4.8575 |
| With 15% waste | | | | 50.8005 | 9.2210 | 35.9933 | 5.5862 |

Order of 1,200 with 5,000 m cones; needle thread as one item (example tex 27), looper and cover as another (example
tex 18): needle 11,065.22 m (12,101.07 yd), 0.6587 lb, 2.21 cones, 3 to buy; looper and cover 49,895.38 m
(54,566.25 yd), 1.9800 lb, 9.98 cones, 10 to buy.

【M】 The same tests run again in the private check against the owner's real values, which live outside this
repository (*Stack and deployment*).

## Where data goes

Nothing leaves the machine, as far as the app's code paths and its dependencies show: the backend listens on 127.0.0.1
(the public demo's start command binds 0.0.0.0 behind the host's HTTPS proxy, README › *Public demo*), keeps settings
and results in one local SQLite file (`backend/data/`, or the file `THREAD_DB` names), and makes no outgoing call.
Exports are files the user downloads.

On the public demo (`THREAD_DEMO=1`, README › *Public demo*, scope approved by the owner on 2026-12-23), what a
visitor types goes to the demo's server, is kept only until that server sleeps, restarts or is redeployed (on the
demo's free host, which loses its disk then), and is not shown to other visitors: each browser is its own anonymous
visitor (a random id in an HttpOnly cookie), and the shared settings are read-only. The demo keeps up to each visitor's
last 50 runs, and 5,000 runs in all, the oldest deleted first (AC23).

## Out of scope

- Reading operations from a sequence app, and any other connection to a core app beyond the JSON hand-off file
  (version 1 links are files).
- The owner's per-needle chart for special machines, which waits for two checks on that chart; machines are mapped to
  their nearest class.
- Embroidery thread (its own calculator and catalog); thread time effects (bobbin and cone changes); thread selection
  advice; costing beyond cone price; fabric consumption.
- The sharing model between owners and users, and the integration with core apps, both held until each app is
  defined.

## Stack and deployment

Follows Calculator conventions note v1.3 (public copy: `docs/CONVENTIONS.md`). Settled decisions: `docs/SETTLED.md`.

Delivery rung: 1 user space, no admin.
Licence: MIT (`LICENSE`), the owner's choice on 2026-12-17.
Interface language: US English and Spanish, switchable. The engine's messages, flags and trace are English only.
Platforms: Linux (this build's checks and CI, Ubuntu); Chromium for the browser tests. macOS install not yet tried.
Web interface: follows the visual standard; started from the web starter.

- Local kind: a FastAPI backend and one SQLite file through SQLAlchemy, with no SQLite-only features.
- Two ways to run: solo (no sign-in; the one person is Admin) and team (sign-in; Creator, Reader, PowerUser, Admin).
  A third, on a hosted platform: the public demo (`THREAD_DEMO=1`, AC23, README › *Public demo*), solo with each
  browser its own anonymous PowerUser.
- Ports: backend 8711, page 5711.
- Units: yards, inches and pounds by default, with a metric switch (meters, mm and grams).
- Defaults ship as `backend/app/seed_settings.json`: published figures and placeholders (example thread items with a
  flat placeholder price of 10 per cone). The settings store is never committed.
- Private check: real values and their known answers live in an unshared folder outside every repository; the check
  reads them by path, runs the same tests, and is never committed. A pre-push scan with a private word list, kept
  outside the repository, blocks names that must never appear and any file from that folder.

### The quick check, its approval

【M】 The owner approved the simple first screen on Dec 23, 2026, for all four calculators: on the cutting room's mock,
"Looks perfect!!!"; on the four opening questions, "Yes, go with these."; on whom it opens for, "Yes, for every
role"; and, the same day, "If it is worth doing, let's do it right." The same day he corrected this calculator's quick
check (S7): seams typed as stitch class and length in place of a garment pick, no thread on hand, and the question
"How much thread does this order need?". Calculate stays as it was, one tab away, with one addition:
"Open the full planner" fills it in with the quick check's order, and an order of the person's own that this replaces
comes back with Undo. 【C】 The inputs, defaults and wording come from the calculator's own logic and words
(`docs/SETTLED.md` › *Settled Dec 23, the quick check*).

## Open questions

None.

## Approval

Approved on 2026-12-16 by the owner's go to build. Changes after approval: this copy leaves out the alternatives the
owner did not pick and values that live only in the private check. On 2026-12-22 the owner picked the calculator's
own face (AC17 and AC20, and `docs/SETTLED.md` › *Settled in the Dec 22 face*), and asked that page 1 name the
product the numbers are for; no formula or known answer changed. The same day the owner asked for a logo for each calculator,
shown "Everywhere", and approved this drawing and its color ("the other three are approved", with the harness
calculator's pick) (AC21). On 2026-12-23 the owner approved the simple first screen, the quick check, for every role,
and the same day corrected its inputs to the seams and the garments (S7, AC22, *The quick check, its approval*); no
formula or known answer changed.
On 2026-12-23 the owner decided the public demo (AC23): four demo services with nothing kept, a visitor's settings
changes for their own run only, the demo line in his words, and visitors as PowerUser; no formula or known answer
changed. The agent's own choices, open to his word: the usted form of the Spanish line (he gave the Spanish as an
example), the visitor cookie lasting a browser session, its name `thread_visitor`, the Settings line and the 403
wordings. On 2026-12-25 the owner asked for a second line under the demo line ("Add a short second line"), saying
that what a visitor types goes to the demo's server and other visitors do not see it (AC23); no formula or known
answer changed. The agent's own choice, open to his word: its wording, the Spanish in the usted form.
On 2026-12-25 the owner asked for the security audit before the demo goes online ("Audit first"); its fixes are the
demo's limits (AC23) and two bounds that hold everywhere (AC24); no formula or known answer changed. The agent's own
choices, open to his word: the limits' numbers as the audit gave them, the 429 wording and the Show older results
button. The same day, the review's findings: the live preview got its own budget of 300 a minute, the server's own
refusals before any route (an unknown host, a body too large or without a length, a request from another site) read
in the page's language, and the button shows only while the server says older results remain.
On 2027-01-01, after the overnight audit, the owner reopened two Dec 15 decisions and picked, in his words: "Plain
sum" (515 and 516 as the sum of their parts, the factor 1) and "Follow the studies" (the thickness term split into a
width part and a thickness part sized to the published studies, with each split class's assumed seam width shown
under What it uses). Formulas, known answers and AC22's What it uses follow (*Safety stitches*, *The thickness term*).

## Sources

- Reference page, sewing thread consumption calculator, retrieved 2026-12-14:
  https://textileapex.com/sewing-thread-consumption-calculator/
- AMANN, stitch types and sewing thread requirement, retrieved 2026-12-10:
  https://www.amann.com/fileadmin/user_upload/AMANN_stitch_types_sewing_thread_requirement_EN_dp.pdf
- AMANN, stitch types and thread consumption, retrieved 2026-12-10:
  https://www.amann.com/knowledgehub/amann-wiki/industrial-stitch-types-explained-sewing-thread-consumption-and-iso-4915/
- Coats, thread consumption, retrieved 2026-12-15: https://coats.com/en/?p=13061
- Coats, T2T thread sheet (cone lengths), retrieved 2026-12-10:
  https://cdn.coats.com/wp-content/uploads/Coats-T2T-Threads-One-Pager.pdf
- American & Efird, Estimating Thread Consumption bulletin, retrieved 2026-12-15:
  https://www.amefird.com/wp-content/uploads/2012/09/Estimating-Thread-Consumption-.pdf
- Juki LK-1900A instruction manual (bartack, eyelet and belt-loop stitch counts), retrieved 2026-12-15:
  https://manualmachine.com/juki/lk1900a/14988118-instruction-manual
- Juki MB-1800 instruction manual (button stitch counts), retrieved 2026-12-15:
  https://manualmachine.com/juki/mb1800/1212955-instruction-manual
- Juki LBH-1790A catalog, retrieved 2026-12-15: https://www.juki.co.jp/industrial_e/download_e/catalog_e/lbh1790a.pdf
- INTI, thread consumption note, retrieved 2026-12-10: https://app.inti.gob.ar/textil/consumoHilo.pdf
- AUTEX Research Journal studies, retrieved 2026-12-10:
  https://www.degruyterbrill.com/document/doi/10.2478/aut-2019-0022/html and
  https://www.degruyterbrill.com/document/doi/10.2478/aut-2020-0044/pdf
- AUTEX Research Journal 2019, over-edge and safety stitches on denim (503, 504, 514, 516; 516 as 401 + 504, eq. 39;
  thickness regressions), retrieved 2027-01-01: https://www.degruyterbrill.com/document/doi/10.2478/aut-2019-0060/html
- AUTEX Research Journal 2020, cover stitches 602 and 605 (thickness regressions), retrieved 2027-01-01:
  https://www.degruyterbrill.com/document/doi/10.2478/aut-2020-0044/pdf
- AMANN stitch types and sewing thread requirement (seam widths per class), retrieved 2027-01-01: the AMANN PDF above
- Bag maker's guide (weighing before and after a run), retrieved 2026-12-16:
  https://namphatplastic.com/en/how-to-accurately-calculate-the-amount-of-sewing-thread-required-for-1000-bags
