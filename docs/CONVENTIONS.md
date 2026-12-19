# Calculator conventions note v1.3

*Public copy of the master note. Five changes from the master: the foundation repository is not named, where the private check is kept is written as "a private place outside every repository", the review the word list came from is not named, where the settled lists live is written as "a project folder outside the repositories", and the byline matches the README's author line.*

Dec 16, 2026 · Manuel Campos, built with Claude Code

## 1. Purpose and how to read this note

【M】 Four calculators (thread consumption, embroidery, cutting room, panel board harness) are each their own repo, work standalone, get their own LinkedIn post, and can be connected later to a core app such as the Sequence builder, Layout builder, VSM builder or Simulator (Dec 16). They share no code.

【M】 Every calculator serves BOM usage or capacity planning (CRP) (Dec 14). The aim, in your words: “not intended to be perfect, exact neither the whole truth but a very good approach for realistic estimates as long as these are flexible to be configurable, starting by good default values.”

All four are built on the owner's foundation repository: the app template (`CLAUDE.md`, `SPEC.md`), the web starter, the visual standard, the publication check, the Done means block and the docs-sources rule. This note does not repeat what those set. It adds only what the four calculators share. Where a calculator rule may clash with the foundation, it is a question in section 10.

【M】 The foundation’s rules are read by their scope and purpose, not word by word. Where a rule’s fit to the calculators is unclear, it goes to section 10 as a question rather than being assumed from its wording (Dec 16).

Marks, the same as the SPEC template’s:

- **【M】** you decided it, with the date, and the spec section that records it where one does.
- **【C】** my proposal. It stays open until you say yes, no or change it.
- Spec names: **Emb** embroidery, **Thr** thread, **Cut** cutting room, **Har** harness.

Not covered here: the sharing model you brainstormed on Dec 15 (owners, shared database, override requests) and the integration deep-dive. Both stay held until each app is defined.

## 2. Note version, and how a repo says which one it follows

- 【C】 The note’s version is two numbers, major.minor. This is 1.3; 1.0 was approved on Dec 16.
- 【C】 A minor step adds or re-words a rule without making any repo wrong. A major step makes a repo out of date, for example a renamed field in the hand-off file (section 6).
- 【C】 The master copy lives in the owner's foundation repository, next to the app template, so a new calculator starts from the latest one. Each calculator repo keeps a word-for-word copy as `docs/CONVENTIONS.md`.
- 【C】 A repo names the version it follows in three places: the first line of its copy, its SPEC’s *Stack and deployment* section (“Follows Calculator conventions note v1.3”), and the `conventions_version` field of every hand-off file it writes.
- 【C】 A repo that needs to differ from the note lists the difference in its SPEC’s *Open questions*, in the template’s line format, until you decide.
- 【C】 Changes go to the note first, then to each repo’s copy in that repo’s own pull request. No repo copy runs ahead of the master.

Changes: v0.2 (Dec 16) recorded your answers to questions 1 to 10 and 12 to 14. v0.3 (Dec 16) records question 11 (units), closes all 14 questions, and moves where the specs differ and what each spec must change to the second tab, which the repos do not copy. 1.0 (Dec 16): approved, with every 【C】 proposal accepted. 1.1 (Dec 16): the private check moves to a private place outside every repository. 1.2 (Dec 18): adds section 9, settled decisions. 1.3 (Dec 19): adds how results show their logic, in section 8.

## 3. Roles

【M】 The same four account roles as the layout builder: Creator, Reader, PowerUser and Admin. Job titles stay separate from account roles (Dec 14; Emb 2.0, Thr 2, Cut tiers table, Har roles).

| Role | What it does |
| --- | --- |
| Reader | Views results. |
| Creator | Enters inputs and runs the calculation. |
| PowerUser | Everything above, plus changes settings, lists, rates and costs. |
| Admin | Everything a PowerUser does, plus manages accounts (Cut, Har). |

- 【M】 Two ways to run, the layout builder’s way: **solo** (no sign-in; the one person is Admin) and **team** (sign-in; the four roles). Both are built (Dec 16, question 2).
- The web starter has no sign-in and no storage, so roles need both added. 【M】 The calculators are the Local kind, which gives each one a backend and storage (Dec 16; section 4). Sign-in is still to be added for team mode.

## 4. Settings tiers and how defaults are stored

**The tiers**

- 【M】 Everyday users (Creator, Reader) work with inputs and results. Configurators (PowerUser, Admin) see and change settings (Dec 14).
- 【M】 Only PowerUser and Admin see or change rates and costs. Everyone else runs on them as hidden defaults (Dec 14, 5:46 PM).
- 【M】 Non-cost settings are shown read-only to Creator and Reader (Dec 15, 7:09 PM).
- 【M】 Choices an everyday user makes for one run are inputs, not settings: Cut’s site profile, overproduction, ticketing mode, optimise and horizon; Har’s labeling method and wire cutting method per job; Thr’s per-operation density or thickness and a measured ratio, used for that run only until a PowerUser or Admin approves it into the library (Thr N6). 【M】 One-run changes are split by role: everyday users change only these listed run choices; PowerUser and Admin may change any setting for one run, and the result marks it (Dec 16, question 4). Cut’s “one-run overrides marked” line refers to configurators only.

**How defaults are stored**

- 【C】 Each calculator ships its defaults as a seed file in the repo, placeholders only. On first run they load into the app’s own settings store, which is never committed.
- 【C】 Each setting carries: name, value, unit, source tag, and a note when it is flagged as an estimate.
- 【C】 Every saved change makes a new settings version, recorded with who and when. This joins Emb’s and Har’s “settings version” with Cut’s “records who made it and when”.
- 【C】 Every result records the settings version it used and lists each value that differs from the default (Emb 7, Har, Cut outputs).
- 【C】 One source tag list for all four, taken from Thr: default, entered, table, measured, mapped, derived, estimated. Thr’s rule holds for all: “No value is ever silently zero or borrowed from a neighbouring class.”

**How capacity is stated**

- 【M】 Capacity is stated in output units: pieces, panels or plies per week and per hour, never as a pool of hours (Dec 16, question 8).
- 【M】 Hours stay visible as the working detail, for anyone who wants to check the math.
- 【M】 Each reduction (efficiency, availability, allowance) is one named setting, set by a PowerUser and applied once, so no one can stack another percentage on top.
- 【M】 Why: a calculator states each condition as its own value instead of hiding unknowns inside lumped percentages, so anyone can see if a value has been inflated or deflated. The settings versions with who and when, and the list of values that differ from default in each result (above), are what make that visible.

**Where it is kept**

- 【M】 Local kind: a FastAPI backend and one SQLite file per calculator, holding its settings, its library and its saved results (Dec 16, question 1).
- 【M】 Written with SQLAlchemy and no SQLite-only features, so moving to PostgreSQL later is a change of connection string. Joining the data waits for the core app: then a calculator either keeps its own file and trades hand-off files with the core, or points at the core’s PostgreSQL (Dec 16).
- 【M】 Results are saved, add-only: inputs, results, the settings version used, any one-run changes, who ran it and when. A rerun makes a new result; a saved result is never edited (Dec 16, question 6).
- 【M】 Exports (CSV, XLSX, PDF and the hand-off file) are copies of a saved result (Dec 16).
- For the cutting spec’s next update: its line putting “a database of past orders” out of scope changes to saved results in scope.

## 5. Private values, and where the private check lives

- 【M】 The public repo carries logic, formulas and time standards under generic names, flat round placeholder rates (such as $10 or $12) and made-up example orders. Real rates, costs, your workbooks and real orders never enter a public repo; they are used only as the private pass-bar check (Dec 16; Emb, Thr, Cut and Har each say this in their own words).
- 【M】 Everyday users’ views and exports carry no rate or cost column (your Dec 14 rule; Emb, Cut and Har say it for exports, Thr for cost).
- 【M】 The app template’s publication check runs once per pull request, before its first push. Its purpose is to stop fabricated data and assumptions with no logic, reasoning or backing. All four calculators started from your reference data, not from an idea alone, and their values carry source tags that point to that basis, so they meet that purpose with no special line in the specs (Dec 16, question 10).

【C】 What the calculators add on top:

- **One private place for all four.** 【M】 A private place outside every repository, one subfolder per calculator, holding the real values and their known answers, never in the foundation repository, whose “No employer data, ever” rule stays as is (Dec 16, question 3, changed in 1.1). The specs had named three places: “his private files” (Emb), “a private repository” (Cut), and a project file outside the public repo (Har).
- **The same test, two sets of numbers.** The public repo’s known-answer test runs on the made-up example. The private check runs the same code against the real values, from the private place, and is never committed.
- **A pre-push scan with a private word list**: a list of names that must never appear (company, client, people, internal hosts), kept in the same private place, outside every repo. The scan fails if the list is missing, and its findings never print the matched words.

【C】 Safeguards for the private folder:

- It is never copied into any calculator repo, in whole or in part.
- The private check reads it by path from outside the public repo.
- The pre-push scan also blocks any file that comes from that folder.
- The private place is never shared, and nothing from it goes into the foundation repository or any other repo.

## 6. The hand-off file

【C】 Har’s rule applies to all four: “Links are files, not live calls, in version 1.” A calculator writes a file; a core app, or another calculator, reads it later. Nothing calls another app while it runs.

【C】 Each run can export one JSON hand-off file beside the CSV, XLSX and PDF for people. It has two kinds of line: **work lines** for capacity planning and **material lines** for BOM. This joins Cut’s activity record and Har’s labor and material line records.

【M】 All four calculators export the same set: CSV, XLSX and PDF for people, plus the JSON hand-off file (Dec 16, question 5). The rule that everyday users’ exports carry no rate or cost applies to every format.

An example, with made-up values:

```json
{
  "format_version": 1,
  "conventions_version": "1.3",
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

- 【C】 `format_version` is the file’s own version and changes only when its fields change. `conventions_version` is this note’s version.
- 【M】 Version 1 hand-off files carry minutes and quantities only, never rates or costs, whoever exports them, because anyone who has the file can read it (Dec 16, question 7). PowerUser and Admin still see rates and costs in CSV, XLSX and PDF.
- 【M】 Later, rates reach the core app in two ways: the core owns its own rate card and applies it to the minutes it receives, and a calculator connected live to the core sends its local rates in the background over that connection, never shown to everyday users (Dec 16).
- 【M】 Every calculator stays fully functional if it is never connected to the core, and keeps its own local rates, shown only to PowerUser and Admin. When connected, the calculators defer to the core (Dec 16).
- 【C】 Each calculator documents its file in its README, with one example file under `examples/`.

## 7. Naming

- 【M】 Generic names only: no employer, customer or people names, anywhere in a repo (Emb 1: “Personal portfolio app, generic names only”; Cut uses “Site A” and “Site B”).
- 【M】 Repo names say what the app does (Dec 16, question 12), in plain English: `thread-consumption-calculator`, `embroidery-calculator`, `cutting-room-calculator`, `panel-harness-calculator`.
- 【C】 Example data follows one pattern: “Site A”, “Product 1”, “Example order 1”, so a reader sees at once that it is made up.
- 【C】 One spelling for words in all four: US English (Thr writes “meters”, Emb writes “metres”). This is wording only.
- 【C】 A number never appears without its unit. Time standards are in minutes; capacity is in output units, with hours as the working detail (section 4).
- 【M】 Lengths show in yards and inches by default, with a metric switch. The math converts inside, so published metric standards (such as thread ratios in cm per cm of seam) still work. Thread consumption results stay in LB (Dec 15 and Dec 16, question 11).
- 【C】 The harness keeps wire in feet, the unit its sheets issue wire in; the metric switch shows meters.

## 8. Other rules common to all four

The template already sets the Definition of done (no orphans, tests through the real wiring, known-answer checks on every build) and the visual standard. These are the calculator rules on top:

- 【C】 A missing required input stops the run with a message that names it; it is never read as 0 (Emb pass bar; Thr’s “never silently zero”).
- 【C】 No rounding inside a chain of calculations; round only for display (Emb 6, Thr).
- 【C】 Every estimated or derived value is flagged on screen and in exports until it is verified (Thr, Cut and Har flag their estimates).
- 【M】 The visual standard’s rule 8 (a range for simulated or estimated numbers) is for results from repeated runs, as in a simulator. The calculators give one number per run, so rule 8 does not apply to them; the flag and source tag rule above is their own (Dec 16, question 9).
- 【C】 Warnings are listed by row, never only counted (Har).
- 【C】 The last inputs used are kept for the next run (Emb; the others are silent).
- 【M】 Each app owns its own catalog; sewing and embroidery thread are never mixed, and both catalogs share one structure (Thr Q3, Dec 15).
- 【M】 Shared math (unit conversions, weight from tex, waste applied once, the cone count rule) is written once in the thread calculator. Embroidery keeps an exact copy, marked with the thread calculator version it came from, and the same known-answer tests (Emb 6). Under “no shared code” this is a copy, never an import (Dec 16, question 14).
- 【C】 Default hours per week for capacity: the legal maximum in Mexico for the plan year (Har). The cutting room needs the same setting.
- 【M】 Each app picks its own port pair, as the web starter asks: 8711 to 8714 for the backends and 5711 to 5714 for the pages, so all four run side by side (Dec 16, question 13).

**How results show their logic**

- 【M】 Each result shows the logic behind it, not only the values, as named formulas written so that no reader has to remember operator order (Dec 19).
- 【M】 Parentheses go around every group that is evaluated first, including ones that are not strictly needed. Numerators and denominators are bracketed: (a + b) / (c + d), never a + b / c + d.
- 【M】 Long formulas are split into named steps, each reusing the name from the step before: total = (a + b) × c, then rate = (total) / (d).
- 【M】 On screen the names are plain words, such as “Marker length (yd)”, and a second line under each formula shows the run’s numbers plugged in, so anyone can redo the result by hand.
- 【M】 In the XLSX export the names are in code style, such as marker_length_yd, and the cells hold live formulas.

For example, spreading in the cutting room calculator:

```
spread_minutes_per_ply = (fixed_minutes_per_ply) + ((marker_length_yd) × (travel_minutes_per_yd))
spreading_minutes = (spread_minutes_per_ply) × (number_of_plies)
```

## 9. Settled decisions

【M】 Every calculator keeps a short settled-decisions list beside its spec, and one shared list covers what all four share. One line per decision: what we decided, why, and when. No private values (Dec 18).

- 【M】 Builders and reviewers read the lists before they change or rank anything, and every review brief opens with “read the settled list first”.
- 【M】 Each rule, spec line or standard is judged by its purpose, not its exact words.
- 【M】 A finding that conflicts with a settled decision is listed under “Settled” in the review, not ranked as a fault.
- 【M】 When it is unclear whether something is a rule or a thought, ask.
- 【C】 Accessibility, focus, contrast and wrong numbers are always faults; no settled line covers them.
- 【C】 A new decision goes on its list the day it is made, with the date. When a list and its spec disagree, the list is the newer record and the spec catches up at its next update.
- 【C】 The lists live in a project folder outside the repositories for now. When a repo is built it keeps a copy as docs/SETTLED.md; the lists hold no private values or company names, so they can be public.

## 10. Questions, all decided Dec 16

All 14 questions were decided on Dec 16. Each decision is marked 【M】 with its question number in the section that holds its rule, so the list is not repeated here.

Where the four specs differ, and what each must change to match this note: Spec differences and changes
