# Calculator conventions note v1.1 (public edition)

Author: Manuel Campos. Public edition of 2026-12-17.

This is the public copy of the conventions note that four calculators share: thread consumption, embroidery, cutting
room and panel board harness. It states the same rules as the author's working copy, without the planning record
behind them (who answered which question, and when). Every rule here is decided.

## 1. Purpose and how to read this note

Four calculators (thread consumption, embroidery, cutting room, panel board harness) each live in their own repository
and work standalone. Each can later be connected to a core app, such as a sequence builder, a layout builder, a value
stream map builder or a simulator. They share no code.

Every calculator serves one of two purposes: bill of materials (BOM) usage, or capacity planning (CRP). The aim, in the
author's words: "not intended to be perfect, exact neither the whole truth but a very good approach for realistic
estimates as long as these are flexible to be configurable, starting by good default values."

All four start from the same app template and web starter, which already set the definition of done, the visual
standard, the publication check and the sources rule. This note does not repeat them. It adds only what the four
calculators share, and its rules are read by their scope and purpose, not word by word.

## 2. Note version, and how a repository says which one it follows

- The note's version is two numbers, major.minor. This is 1.1.
- A minor step adds or rewords a rule without making any repository wrong. A major step makes a repository out of
  date, for example a renamed field in the hand-off file (section 6).
- The author keeps the master copy beside the app template, so a new calculator starts from the latest one. Each
  calculator repository keeps a public copy as `docs/CONVENTIONS.md`.
- A repository names the version it follows in three places: the first line of its copy, its SPEC's *Stack and
  deployment* section ("Follows Calculator conventions note v1.1"), and the `conventions_version` field of every
  hand-off file it writes.
- A repository that needs to differ from the note lists the difference in its SPEC's *Open questions* until the author
  decides.
- Changes go to the note first, then to each repository's copy in that repository's own pull request. No repository
  copy runs ahead of the master.

## 3. Roles

The same four account roles in every calculator: Creator, Reader, PowerUser and Admin. Job titles stay separate from
account roles.

| Role | What it does |
| --- | --- |
| Reader | Views results. |
| Creator | Enters inputs and runs the calculation. |
| PowerUser | Everything above, plus changes settings, lists, rates and costs. |
| Admin | Everything a PowerUser does, plus manages accounts. |

- Two ways to run, both built: **solo** (no sign-in; the one person is Admin) and **team** (sign-in; the four roles).
- The web starter has no sign-in and no storage. The calculators are the Local kind (section 4), which gives each
  one a backend and storage; sign-in is added for team mode.

## 4. Settings tiers and how defaults are stored

**The tiers**

- Everyday users (Creator, Reader) work with inputs and results. Configurators (PowerUser, Admin) see and change
  settings.
- Only PowerUser and Admin see or change rates and costs. Everyone else runs on them as hidden defaults.
- Non-cost settings are shown read-only to Creator and Reader.
- Choices an everyday user makes for one run are inputs, not settings. For example: the cutting room's site profile,
  overproduction, ticketing mode, optimize and horizon; the harness's labeling method and wire cutting method per
  job; the thread calculator's per-operation density or thickness, and a measured ratio, used for that run only
  until a PowerUser or Admin approves it into the library.
- One-run changes are split by role: everyday users change only the run choices their calculator lists; PowerUser
  and Admin may change any setting for one run, and the result marks it.

**How defaults are stored**

- Each calculator ships its defaults as a seed file in the repository, with placeholders only. On first run they
  load into the app's own settings store, which is never committed.
- Each setting carries a name, value, unit and source tag, and a note when it is flagged as an estimate.
- Every saved change makes a new settings version, recorded with who made it and when.
- Every result records the settings version it used and lists each value that differs from the default.
- One source tag list for all four: default, entered, table, measured, mapped, derived, estimated. No value is ever
  silently zero or borrowed from a neighboring class.

**How capacity is stated**

- Capacity is stated in output units: pieces, panels or plies per week and per hour, never as a pool of hours.
- Hours stay visible as the working detail, for anyone who wants to check the math.
- Each reduction (efficiency, availability, allowance) is one named setting, set by a PowerUser and applied once, so
  no one can stack another percentage on top.
- Why: a calculator states each condition as its own value instead of hiding unknowns inside lumped percentages, so
  anyone can see whether a value has been inflated or deflated. The settings versions and the list of values that
  differ from default in each result are what make that visible.

**Where it is kept**

- Local kind: a FastAPI backend and one SQLite file per calculator, holding its settings, its library and its saved
  results.
- Written with SQLAlchemy and no SQLite-only features, so moving to PostgreSQL later is a change of connection
  string. Joining the data waits for a core app: then a calculator either keeps its own file and trades hand-off files
  with the core, or points at the core's PostgreSQL.
- Results are saved add-only: inputs, results, the settings version used, any one-run changes, who ran it and when.
  A rerun makes a new result; a saved result is never edited.
- Exports (CSV, XLSX, PDF and the hand-off file) are copies of a saved result.

## 5. Public values, and the private check

- A calculator's public repository carries logic, formulas and time standards under generic names, flat round
  placeholder rates (such as $10 or $12) and made-up example orders. Real rates, costs, source workbooks and real
  orders never enter a public repository; they are used only in a private check.
- Everyday users' views and exports carry no rate or cost column.
- The app template's publication check runs once per pull request, before its first push. Its purpose is to stop
  fabricated data and assumptions with no logic, reasoning or backing; every value in a calculator carries a source
  tag that points to its basis.

What the calculators add on top:

- **One private place, outside every repository**, holding the real values and their known answers.
- **The same test, two sets of numbers.** The public repository's known-answer test runs on the made-up example. The
  private check runs the same code against the real values, reads them by path from outside the repository, and is
  never committed.
- **A pre-push scan with a private word list**: names that must never appear (companies, clients, people, internal
  hosts), kept outside every repository. The scan fails if the list is missing, never prints the matched words, and
  also blocks any file that comes from the private place.

## 6. The hand-off file

Links are files, not live calls, in version 1. A calculator writes a file; a core app, or another calculator, reads it
later. Nothing calls another app while it runs.

All four calculators export the same set for each saved result: CSV, XLSX and PDF for people, plus one JSON hand-off
file. The hand-off file has two kinds of line: **work lines** for capacity planning and **material lines** for BOM.
The rule that everyday users' exports carry no rate or cost applies to every format.

An example, with made-up values:

```json
{
  "format_version": 1,
  "conventions_version": "1.1",
  "calculator": "cutting-room",
  "app_version": "0.3.0",
  "purpose": "crp",
  "created_at": "2027-01-15T09:30:00-06:00",
  "settings_version": 7,
  "order": { "name": "Example order 1", "quantity": 1000, "unit": "pieces" },
  "work_lines": [
    { "area": "Cutting", "step": "Spread", "resource": "Spreading table",
      "driver": "plies", "count": 40, "minutes_per_unit": 0.36,
      "minutes": 14.4, "source": "default" }
  ],
  "material_lines": [
    { "item": "Marker paper", "unit": "yd", "quantity": 8.0,
      "waste_percent": 0, "source": "entered" }
  ],
  "flags": [ "Spreading minutes are an estimate until timed" ]
}
```

- `format_version` is the file's own version and changes only when its fields change. `conventions_version` is this
  note's version.
- Version 1 hand-off files carry minutes and quantities only, never rates or costs, whoever exports them, because
  anyone who has the file can read it. PowerUser and Admin still see rates and costs in CSV, XLSX and PDF.
- Later, rates reach a core app in two ways: the core owns its own rate card and applies it to the minutes it
  receives, and a calculator connected live to the core sends its local rates in the background over that
  connection, never shown to everyday users.
- Every calculator stays fully functional if it is never connected to a core app, and keeps its own local rates,
  shown only to PowerUser and Admin. When connected, the calculators defer to the core.
- Each calculator documents its file in its README, with one example file under `examples/`.

## 7. Naming

- Generic names only: no company, customer or people names anywhere in a repository's content. The author's name as
  author is the one exception.
- Repository names say what the app does, in plain English: `thread-consumption-calculator`, `embroidery-calculator`,
  `cutting-room-calculator`, `panel-harness-calculator`.
- Example data follows one pattern, "Site A", "Product 1", "Example order 1", so a reader sees at once that it is made
  up.
- One spelling in all four: US English.
- A number never appears without its unit. Time standards are in minutes; capacity is in output units, with hours as
  the working detail (section 4).
- Lengths show in yards and inches by default, with a metric switch. The math converts inside, so published metric
  standards (such as thread ratios in cm per cm of seam) still work. Thread consumption results stay in pounds by
  default.
- The harness keeps wire in feet, the unit it issues wire in; the metric switch shows meters.

## 8. Other rules common to all four

The app template already sets the definition of done (no orphans, tests through the real wiring, known-answer checks
on every build) and the visual standard. These are the calculator rules on top:

- A missing required input stops the run with a message that names it; it is never read as 0.
- No rounding inside a chain of calculations; round only for display.
- Every estimated or derived value is flagged on screen and in exports until it is verified.
- The visual standard's rule of showing a range for simulated or estimated numbers is for results from repeated runs,
  as in a simulator. The calculators give one number per run, so that rule does not apply to them; the flag and
  source tag rule above is their own.
- Warnings are listed by row, never only counted.
- The last inputs used are kept for the next run.
- Each app owns its own catalog; sewing and embroidery thread are never mixed, and both catalogs share one structure.
- Shared math (unit conversions, weight from tex, waste applied once, the cone count rule) is written once in the
  thread calculator. The embroidery calculator keeps an exact copy, marked with the thread calculator version it came
  from, and the same known-answer tests. Under "no shared code" this is a copy, never an import.
- Default hours per week for capacity: the legal maximum where the work is done, for the plan year. The harness carries
  it; the cutting room needs the same setting.
- Each app has its own port pair, so all four run side by side: backends 8711 to 8714 and pages 5711 to 5714.
