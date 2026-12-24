# Judgment log

What reviews changed in this repository. Format: `CLAUDE.md` › *Judgment log*.

- **2026-12-16 — Security audit before the first push: six findings fixed** (the first pull request)
  - Produced: the version 1 backend, which trusted the Host header, accepted a body sent without a length, wrote
    user-typed names into CSV and XLSX cells as given, limited failed sign-ins per name and address only, accepted
    any finite number, and raised a server error on some wrongly shaped inputs and settings.
  - Wrong: a page on another site could reach the solo-mode API through DNS rebinding; a chunked body could pass the
    size limit; a name starting with `=` ran as a formula when the export was opened; one address could try many
    names; a huge number was calculated and stored; and a settings body could save a safety stitch with no parts,
    which then stopped every run with a server error.
  - Caught by: the security audit (`.claude/skills/security-audit/SKILL.md`), and a probe that fed wrong types and
    sizes into every input and setting.
  - Decision: settled by the agent, on the owner's word that the agent runs the audit and fixes its findings. Host
    names are limited to loopback unless `THREAD_ALLOWED_HOSTS` adds more; a body needs a Content-Length; CSV text
    that looks like a formula gets a leading apostrophe and XLSX stores it as text; one address is stopped after 20
    failed sign-ins in 15 minutes; numbers above 1e9 are refused as input (a guard against absurd input, not a value
    from the spec); malformed settings and one-run changes get a message instead of a server error. Each is pinned in
    `backend/tests/test_security.py`.

- **2026-12-16 — Publication check before the first push: the conventions note's copy held back** (the first pull
  request)
  - Produced: a word-for-word copy of the conventions note's first tab as `docs/CONVENTIONS.md`, and two visual
    standard files whose header named the owner.
  - Wrong: the note's text names private places, internal planning ids and where the reference values came from, so
    it cannot go into a public repository as written; the two headers named a person where the rules allow a role.
  - Caught by: the publication check, run by a separate read-only reviewer because the headless reviewer in
    `.claude/review.sh` cannot sign in inside this container.
  - Decision: the headers now say "the owner", settled by the agent as wording. The note's copy is left out and its
    public form is the owner's decision, listed in the pull request; `CLAUDE.md`, `SPEC.md` and the README name the
    note without linking a file.

- **2026-12-16 — Separate review of the first pull request: findings fixed** (the first pull request)
  - Produced: a settings save with no base version, a lockstitch run that silently used the needle item for the
    bobbin, a blank order name replaced by "Example order 1", a split given as fractions accepted, server errors on
    wrongly shaped item and table names, a special machine the page could not choose, a page that read "1,200" as
    1.2, a measured ratio that could be approved twice, a sign-in screen that blamed the password for every failure,
    an old result left on screen while a new run worked, and a PDF export test that only checked the file type.
  - Wrong: two people editing settings could overwrite each other; a run could show thread on an item nobody chose;
    the special-machine rule in the spec was unreachable from the page; a thousands comma became a decimal point.
  - Caught by: a separate read-only review following `.claude/agents/reviewer.md`, run by a subagent because the
    headless reviewer cannot sign in inside this container. One review pass, as the rules say; the fixes were not
    reviewed again.
  - Decision: settled by the agent. A settings save sends the version it started from and is refused with 409 when
    another version came since; the bobbin or looper item is required when its position carries thread; a blank order
    name stays blank; a split must add to 100; "1,200" and other comma-then-three-digit numbers are unreadable and
    named, so the user types 1200 or 1.2; a duplicate approval is refused; the page offers the special-machine list
    when settings hold one; sign-in shows the server's message except for a wrong password or too many tries; the
    PDF test reads the page text and checks that an everyday role sees no cost. Each new rule has a test, and the
    tests for the run, settings and shape fixes were shown failing on the pushed code first. Kept, with the reason:
    the starter's unused grid and chart parts stay, because they are the approved visual standard every app from the
    starter carries; a browser test for the machine picker is not added, because the picker is covered by a unit test
    and the mapping by backend tests.

- **2026-12-17 — The conventions note's public edition added, and the author's name restored** (the first pull
  request)
  - Produced: the conventions note had been held back from the first push, and two visual standard headers said "the
    owner" in place of the author's name.
  - Wrong: nothing in the code; the repository lacked the note its files cite, and the owner said on 2026-12-17 that
    public text names no company or client but keeps his name as the author.
  - Caught by: the owner's answer on how public text should read.
  - Decision: `docs/CONVENTIONS.md` is a public edition of the note v1.1: the same rules, with no company, client,
    private place or planning record, and the author named. CLAUDE.md, SPEC.md and README.md link it; the two headers
    name the author again; two code comments that cited the wrong section of the note now cite sections 3 and 6.
    Settled by the agent as wording, after the private-data scan.

- **2026-12-19 — Rebuilt on the shared foundation: math view, sample order, PowerUser guide, report layout** (the
  first pull request)
  - Produced: a page with a Calculate button and a purpose pick (BOM or capacity planning) that changed what the
    result and exports showed; exports as one flat table; no math behind the numbers; two example thread items with
    no price.
  - Wrong: the purpose pick was never a rule (the owner, Dec 19: every result and export shows every section); the
    owner's rule for all four calculators asks for the math view, a published-study sample, a guide part for PowerUser
    and Admin, and the shared report layout.
  - Caught by: the owner's approval of the rebuild on Dec 19, with the embroidery calculator's report as the template.
  - Decision: settled by the agent, within that scope.
    - The purpose pick is gone from the page and every export; only the hand-off file keeps `purpose`, as conventions
      note section 6 requires.
    - The math view (`backend/app/mathview.py`) builds every result as named formulas. Intermediate values are carried
      at six decimals, so each formula, worked on the numbers it shows, gives the number shown; `test_mathview.py`
      checks every formula against the engine's own value in both unit systems and at three order sizes.
    - The answer is worked out while typing (`POST /api/preview`, never saved); Save keeps it.
    - The sample order uses the study's four stitch classes at its 10 cm length and 4 st/cm, with thickness and count
      left blank so they show as defaults; its thread is a new seed item at the study's 63.5 tex.
    - The seed items carry a flat placeholder price of 10 per cone, so a PowerUser or Admin sees the cost section on
      first run; the test that needs no price clears it.
    - report_kit is the embroidery calculator's latest (its Mac-test fixes included), with two general options added
      and kept generic for the other calculators: conditions drop to one wider column when a label or value would be
      cut, and a bar chart can label every bar. Exact cone counts under a tenth show four decimals, so they never read
      as zero.
    - Every number in a report sentence is the number the math view shows, and the workbook writes those sentences
      as formulas on its named cells, so an edited input rewrites the words as well as the numbers; a LibreOffice test
      checks that every recalculated formula and sentence matches the typed version.
    - App version 0.2.0; conventions note v1.3, its public copy taken from the embroidery calculator's.
    - Browser tests were rewritten for the new screens but could not run in this container (no browser download); CI
      and the owner's Mac run them.

- **2026-12-19 — Fixes from the owner's hands-on test as Production Planner** (the same pull request)
  - Produced: a workbook whose appendix, chart data and some sentences kept the values of the day it was exported;
    per-order figures that differed by 0.01 between the answer, the table and the math view; a Save button that never
    said Saved and stored the same run again; exports far below the hint that pointed to them; phone-width overflow on
    Saved results and Settings; metric placeholders in imperial units; raw floats and code keys in the page; report
    times in UTC; Spanish that mixed tú and usted.
  - Wrong: each one read differently from what the page or the export claimed.
  - Caught by: the owner's test on his Mac, Dec 19.
  - Decision: settled by the agent, within that scope.
    - Every figure carries full precision and is rounded only where it is shown. The math view's value is the
      engine's own exact value; its formulas, worked at full precision, match it (`test_mathview.py`), so the answer,
      the items table and the math view agree to the cent. This replaces the six-decimal carry of the entry above.
    - The workbook's math cells hold unrounded formulas with a number format; the Thread items and Rows sheets, the
      chart data, the cones detail and the order question are formulas on the named cells; plain numbers are stored as
      numbers. A LibreOffice test recalculates and checks them.
    - The page sends its time zone with each export; the reports print local time with the zone's name, and an
      unknown zone falls back to the machine's.
    - Save reads Saved and stays disabled until the order changes; the exports sit right under the answer.
    - Placeholders convert the default density and thickness into the row's unit; trace numbers print at most six
      decimals; Settings and Accounts show plain names, not keys; the tex label now reads as grams per 1,000 m;
      Spanish uses usted throughout.

- **2026-12-20 — Separate review of the pre-push scan: six behaviour gaps fixed** (the pre-push scan pull request)
  - Produced: a pre-push scan modelled on the embroidery calculator's, reading the working copy of tracked files.
  - Wrong: a listed word in a file's path was printed; run from a subfolder it read almost nothing and reported clean;
    a figure after a comma or period (`item,12.5`) was missed; a word committed and later removed, or only staged,
    was not read; empty files and Finder files in the private folder blocked every push; files in the folder's
    subfolders were not checked; and a scan that crashed exited as a hit.
  - Caught by: the reviewer agent.
  - Decision: settled by the agent. Words in places are masked; git runs from the repository's top; the number guard
    looks across a decimal point or thousands comma; the scan reads the staged copy and every line the commits since
    the base add; empty files, dotfiles and Finder icons are skipped and subfolders read; a scan that cannot run exits
    3. Each is pinned in `backend/tests/test_prepush_scan.py`, shown failing on the altered script.

- **2026-12-22 — The pre-push scan reads a comma as a field boundary** (the pre-push scan pull request)
  - Produced: a scan that skipped a listed figure right after a digit and a comma, as in a CSV row ("3,8712"), or
    right before a comma and a digit ("8712,5"), since it read every such comma as a thousands comma.
  - Wrong: a private figure in a CSV row would have left the machine with a clean scan.
  - Caught by: the separate review of the same scan in the embroidery calculator.
  - Decision: settled by the owner's word to fix the scan as in the embroidery calculator. A comma always ends a
    field; a figure is skipped only when a digit, or a digit and a decimal point, comes right before it, or a digit
    right after it. The cost is false alarms, never a figure the old pattern caught: a three-digit entry after a
    thousands comma ("500" in "1,500"), any entry after a decimal comma, and a whole number before a decimal point
    ("500" in "500.25"). The tests fail on the old pattern and pass on the new one.

- **2026-12-22 — Where a value came from says only what the code knows** (the logo pull request)
  - Produced: words for each value's source that claimed more than the code: "Matched by name" for a special
    machine mapped to its nearest stitch class, "Published table" for a ratio calculated from published
    coefficients, "Calculated" for a derived ratio (the same word as the parametric path), and "Typed in" for the
    seed catalog's items, which nobody typed.
  - Wrong: each was a label the code does not make true.
  - Caught by: the separate review.
  - Decision: settled by the agent: "Mapped to the nearest class", "Published data", "Derived" and "Entered" (with
    Spanish to match), and a test that keeps the CSV's words and the page's words the same.

- **2026-12-23 — Separate review and publication check of the older-database and translation work: fourteen
  findings fixed** (the older-database and translation pull request)
  - Produced: stored text read in the reader's language, one rounding rule and one section order across the page and
    the exports.
  - Wrong: a measured ratio approved from the Spanish page kept the page's "Operación 3" as its library name and in
    the version note for every reader; a typed note starting with "{" was cut at 280 characters while the field takes
    300; the PDF's item lines, tiles and bill of materials, and the workbook's item cells, printed an item under half
    a unit per garment as zero, against the Dec 22 rule; a thread position stayed English inside a Spanish refusal
    ("el hilo de needle") and a missing seam length read "largo de costura falta"; two code comments claimed more
    than the code does; the exports named the full tables and the run otherwise than the page ("Rows", "corrida"),
    and the Spanish guide still quoted the English note "by weighing"; two tests passed only in the order they ran.
  - Caught by: the reviewer agent and the publication check.
  - Decision: settled by the agent. The approval takes the name the saved result stores for its row, and the
    app's own name for an unnamed row reads "Operación N" on the Spanish page; a typed note is kept whole inside its
    wrapper; an item that reads as zero shows its own weight in three significant figures; problem places and thread
    positions read in Spanish, and a test fails on any English word left inside a Spanish problem; the comments say
    only what holds; the exports and the guide use the page's words; the old-store tests read their own results by
    id. The workbook's shown item weights keep a fixed one-unit correction, written down in `docs/SETTLED.md`
    (Dec 23, 2). Each behaviour change has a test that fails without it.

- **2026-12-23 — Separate review and publication check of the sweep fixes: seven findings and five wording findings
  fixed** (the sweep-fixes pull request)
  - Produced: change lists on older results that drop changes nobody made, the app's words in Spanish, and tiny
    figures in three significant figures.
  - Wrong: a kept change on a later settings version still read from the old seed's value ("10 → 12" for a cone price
    the store left blank), and no test ran a result on a second settings version; in team mode an account named
    "Solo user" read "Usuario del modo solo"; the role list in a refusal stayed as role codes and the test of English
    left did not see them; no test pinned the measured ratio's Spanish name on the Run and Settings screens or a tiny
    per-order weight in the workbook and on the page; the answer tile's item lines still read a tiny line as zero; the
    title, the records and a code comment claimed more than the code does (every app word, every figure, every
    refusal string, a backend test holding the older sample wording equal).
  - Caught by: the reviewer agent and the publication check.
  - Decision: settled by the agent. A kept change reads from the store's first value, and a fixture made by the
    previous version's own server holds a result on settings version 2; only the app's own solo user, in solo mode,
    reads in Spanish; each role in a list reads by the page's name, and the test of English left flags role codes;
    the answer tile's item lines follow the PDF's rule; the refusal test reads main.py and auth.py with Python's own
    parser (lists and split sentences too); a test holds the page's older sample wording equal to the backend's; a
    guardian scan fails on a figure formatted at fixed places; the title and records say only what holds. Each
    behaviour change has a test that fails without it.

- **2026-12-23 — The quick check asks for the seams, not a garment, and keeps no thread on hand** (the simple first
  screen pull request)
  - Produced: a first screen that asked "Do I have enough thread for this order?" and took a garment picked from the
    sample or the saved results, the fabric thickness for every seam, the garments in the order and the thread on hand
    for each thread item, with a verdict on whether it covered the order.
  - Wrong: the app inspects no garment, so a pick of garments cannot stand for the seams an order needs, and a list of
    garments goes against calculators meant to be open and generic for any shop; thread on hand turned the tool into a
    stock check, which it is not.
  - Caught by: the owner, reviewing the pull request.
  - Decision: the owner's words: "No, no, no. Unless the app is smart enough to identify all seams for any given
    garment (which I doubt since we are not inspecting a garment), we are failing badly by providing a garment pick.
    The tool should be expecting the seam type + seam length, all other details are optional."; "thread on hand? We
    are not keeping inventory"; and to the question "How much thread does this order need?", "Yes, change it". Each
    seam is now its stitch class and length, with count, density and thickness optional under More, then the
    garments; the answer is the thread by weight, with no stock or verdict.

- **2026-12-23 — The quick check forgets the last person's order at sign-out, and its figures test runs Calculate's own
  new row** (the simple first screen pull request)
  - Produced: in team mode the quick check kept its order for the page's visit, and signing out did not end it, so the
    next person to sign in on the same page met the last person's order. The tests that hold the quick check's request
    equal to Calculate's built Calculate's new row by copying its thread-item pick, and never typed into Calculate's
    own rows.
  - Wrong: one person's order showed to another; and a change to how Calculate picks a new row's thread items would
    have left both copies, and so the test, unchanged.
  - Caught by: the reviewer agent.
  - Decision: settled by the agent, since neither changes a figure or what Calculate sends: signing out brings the quick
    check back to the sample (`app-sign-out.test.ts`); Calculate's new row and the quick check's new seam share one
    pick (`lib/simple.ts` firstItems), the 240-order test uses it, and a component test types the same seams into
    Calculate's own rows and compares the two requests.

- **2026-12-24 — The User Guide covers every part of the app, in English and Spanish** (the guide coverage pull
  request)
  - Produced: a guide that explained the math well but left out much of the screens: the app bar and its switches,
    the quick check's sample, links and flags, Clear and its question, the undo notes, the order name, the special
    machine and unit pickers, the paste rules, the step-by-step guide switch, the Settings form and its JSON box, the
    sign-in and the Accounts rules. Four lines were wrong: the quick check's "See how it's figured" was said to open
    Calculate (a separate button does), every run was said to be saved (only Save saves, and the empty Saved results
    list said the same), the event row was "a row of kind Event" (the button is "Add an event"), and the English
    sources were stored codes. English also said "Run screen" twice, and that the last Admin "cannot be removed".
  - Wrong: a line leader reading the guide could not find half of what the screens offer, and read four things the
    app does not do.
  - Caught by: the owner's ask of Dec 24 that the guide "properly reflect each and every portion of the app", checked
    three times; an inventory made from the code, one row per item (130 items: 43 covered, 33 partly, 46 missing, 8
    wrong before; all covered after). A separate review pass then read the code against the guide on its own (141
    items: 125 covered, 12 partly, 3 missing, 1 wrong): the paste section said any unit after a number is dropped,
    when only inch and yard marks (and pcs, pieces, min, %) are, and cm, mm, SPI or st/cm are flagged; the sign-in
    limit is 5 tries per name from one computer, or 20 from one computer for every name; the page drops spaces at the
    ends of a new user name rather than refusing them; and the guide left out the sample notes, the machine's lock on
    the stitch class, which fields take a paste of rows, the quick check's steps stopping at the weight, and a few
    on-screen texts. All fixed in both languages; the table now has 139 rows (nine of the review's items added), all
    covered, and the review's 141 rows are all covered.
  - Decision: settled by the agent as wording, since no figure and no behaviour changes: both guides now carry three
    new short sections (paste, the step-by-step guide, undo) and the missing controls in the sections they belong to,
    with on-screen names in bold; the weight and ratio formulas now bracket every group; the empty Saved results text
    says a result shows once someone presses Save, in both locales. Two tests guard it: each tab App.vue draws is named
    in bold in both guides, and the English sources read as an English page shows them. The six worked examples are
    unchanged. After the review pass, the tab test reads the guide's sentence that lists the screens, since the guide
    switch's phone label also reads **Guide** and let the old test pass without the Guide tab; two Spanish wordings
    now read naturally (descarta trabajo; que no exista ya).

- **2026-12-24 — The guide's worked examples wrap, so each reads whole on a phone and a desktop** (the final recheck
  pull request)
  - Produced: example boxes on the Guide tab that kept each line whole and scrolled sideways inside the box. On a
    360 px phone none of the six read without a sideways swipe, and on a 1280 px desktop the measured-ratio example
    was cut as well. The phone check allowed it, since a box that scrolls inside the screen counts as fitting there.
  - Wrong: a line leader on a phone had to swipe each box sideways to reach its expected answer, and could miss it.
  - Caught by: the final recheck on the owner's Mac; the owner said "Fix all four".
  - Decision: settled by the agent, since no figure and no example text changes: the box wraps long lines at their
    spaces (`white-space: pre-wrap`, and `overflow-wrap: anywhere` for a word wider than the box), at every width,
    because the fault shows on a desktop too; monospace and size stay. `guide-examples.spec.ts` checks, at 360 px
    and 1280 px in both languages, that every box shows the markdown's example byte for byte, has no sideways
    scroll, keeps its text inside its edges and shows its last line whole; it failed on the old box first.
    The pull request's review then found that a wrap could leave a unit alone on the next line ("7.2886 m",
    "3.312 m" at 360 px) and that a wrapped row, like an "Operation:" line, read as a new row. Each line is now drawn
    as its own block with a hanging indent (`padding-left: 2ch; text-indent: -2ch`), and a number with its unit, and
    an expected answer's value after its last ": ", is kept on one line (`white-space: nowrap`), in drawing only: the
    text is unchanged and still checked byte for byte. The browser check adds that each box's last value shares one
    top at both widths in both languages; it failed first in English at 360 px, on those two answers.

- **2026-12-24 — Every number in the guide's examples is checked with its unit, on every line** (the last-four pull
  request)
  - Produced: a browser check that measured only each example's last line, its expected answer, for a value split
    over two lines. A number and its unit on any other line ("12 SPI", "15 cm" in an "Operation:" row) was kept
    together by the page, but no test would have caught it coming apart.
  - Wrong: nothing on screen; the gap was in the check, which would have let a split on a row above the answer pass.
  - Caught by: the owner's last round of fixes ("Fix all four, then done"), which asked that no number in any guide
    box be split from its unit or the word it counts, at 360 px and 1280 px in English and Spanish.
  - Decision: settled by the agent, since no figure, no example text and no drawing changes: `guide-examples.spec.ts`
    now finds, in every box and on every line, each number followed by a unit or counted word (a word starting with a
    letter or "%", less the ";", ":" or "," after it), checks that the list matches the markdown's, and checks that
    each pair's drawn characters share one top. It passes on main at both widths in both languages (92 pairs, 46 per
    language); with the page's `white-space: nowrap` on number and unit removed it fails, on 360 px in both languages
    and on 1280 px in Spanish ("15 cm" in the unravel row), so it would catch a split the old check missed.
    The pull request's review then found, at 360 px in English, a count left alone after its "×" ("100 cm ×" over
    "1", "8 cm ×" over "1", "12 cm" over "× 2"), which neither check measured. The page now keeps a length or a name
    with the count after its "×" ("12 cm × 2", "belt_loop_bartack × 6") in one nowrap run, in drawing only, and the
    browser check measures each such group (nine per language, every drawn "×" counted on its own); it failed first in
    CI at 360 px, on those three in English and "8 cm × 1" in Spanish.
