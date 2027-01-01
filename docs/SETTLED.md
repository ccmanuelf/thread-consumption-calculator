# Thread consumption calculator: settled decisions

The decisions this calculator is built on, one line each: what was decided, why where it matters, and when. A review
finding that conflicts with a line here is a settled choice, not a fault. Every rule is read by its purpose, not its
exact words. No private values live here. Follows the calculator conventions note v1.3 (docs/CONVENTIONS.md). Updated
Jan 1, 2027.

## Method and values

1. Thread length converted to weight is the BOM figure; cones are rounded up to whole cones for buying, with the exact
   figure beside them (Dec 15).
2. End allowances sit inside each thread item's waste % (Dec 15).
3. Density with no matching table uses the formula, flagged outside the calibration range (Dec 15).
4. Ratio: the formula for every job by default; a table value or a measured ratio replaces it as a visible override
   (Dec 15).
5. Special machines map to the nearest stitch class by default, flagged; a per-needle chart is a switchable option once
   its checks pass (Dec 15).
6. Thickness for 5xx and 6xx: 1 mm by default (shown as 0.0394 in, mm under the metric switch), configurable, flagged
   away from 1 mm (Dec 15 and 16). Only the thickness part T of B follows the thickness, sized to published studies;
   classes neither AUTEX study measured borrow the nearest studied split, flagged (Jan 1, 2027, after the audit:
   thickness had raised over-edge results 43-53% from 1.5 to 2.4 mm, where the 2019 study measured 6.6-9.0%).
7. 605 coefficients: the AMANN fit by default; the Coats table is switchable (Dec 15).
8. 515 and 516: each part by formula, added; the safety-stitch factor is 1 (the plain sum), still a setting (Jan 1,
   2027, after the audit; was 0.7285 and 0.6741 from Dec 15). A 516 is two thread sets sewn in one pass: parallel
   running saves time, not thread.
9. Waste is a % on each thread item in the catalog, 15% to start, set by the configurator; never one figure per
   garment (Dec 15).
10. Count-based operations (buttons, buttonholes, eyelets, bartacks and similar): thread per event times event count,
    from an event library where every event has a starting value flagged until verified (Dec 15).
11. A value changed in a run belongs to that run only; a PowerUser or Admin approves it into the library. A weighed
    ratio is tagged measured, "by weighing", with no waste % on top, since weighing already captures waste (Dec 15
    and 16).
12. Each sequence step gets two optional fields, stitches per inch and material thickness; a blank step uses the
    defaults (Dec 15).
13. Sewing thread and embroidery thread have separate catalogs with the same structure; this calculator owns the
    sewing-thread catalog (Dec 15).
14. This calculator owns the shared thread math (unit conversions, weight from tex, waste applied once, cone count)
    (Dec 16).
15. The worked example uses a made-up 150 cm step times 20 (Dec 16).

## Shared by the four calculators

1. The calculators serve BOM usage and capacity planning with realistic estimates from good, configurable defaults,
   not the exact truth (Dec 14). It is not a switch: every result and every export shows every section (Dec 19).
2. Only PowerUser and Admin see or change rates and costs; other settings are read-only to Creator and Reader (Dec 14
   and 15).
3. Public means logic, minutes and generic names; prices are flat round placeholders; examples are made up or come
   from published studies; real values are never in a repository (Dec 16).
4. Public wording is generic: no company or client names. Data that implies a process is fine. The author's name
   stays (Dec 16).
5. MIT licence (Dec 16).
6. Lengths show in yards and inches, with a metric switch (Dec 16).
7. Estimates carry a flag and a source tag; the visual standard's range rule is for repeated-run results, so it does
   not apply (Dec 16).
8. The guide carries one general note: built on published methods, checked against published studies, defaults are
   starting points. Not a source list, not a source per value (Dec 17).
9. Change notes are kept with each settings version and readable in the saved history; they are not shown on the main
   screens (Dec 17).
10. Results show their logic as named formulas with parentheses around every group (redundant ones too), bracketed
    numerators and denominators, and long formulas split into named steps. On screen: plain-word names plus a line
    with the run's numbers. XLSX: code-style names with live formulas (Dec 19).
11. Accessibility, focus, contrast and wrong numbers are always faults; nothing here settles them.

## Settled in the Dec 19 rebuild

1. The page opens on a sample order from a published study of over-edge and safety stitches on denim, labeled
   generically. Its note shows while the sample is untouched; after any change it reads "The system is configurable to
   be adapted to your custom requirements and shop conditions".
2. The guide has a part for PowerUser and Admin, shown only to them: minimal required inputs, defaults marked, where
   settings live.
3. The PDF and XLSX follow the shared report layout: a cover with one line per answer, sections that stand alone
   (thread per garment, cones to buy, and the cost for PowerUser and Admin), then the full tables. Since Dec 22 the
   cover leads with the thread per garment by weight and carries the bill of materials, and the PDF's math follows
   the sections (see the Dec 22 face below).

## Settled in the Dec 22 face (the owner's picks of Dec 22)

1. The answer leads with the thread per garment by weight, all thread items together, as the BOM figure, with one line
   per thread item under it and the order's weight after them. Yards and meters stay in the working detail.
2. Cones to buy leave the answer and stay in the Thread to buy panel and the per-item table: they are a buying
   figure, counted by cone length. Cones on the machines (thread positions in a cell) are not part of this; that would be new logic.
3. Inputs follow the order a style arrives: the operations, each with its thread items, then the order quantity last.
4. A stitch class reads by its name with its code beside it; the ratio paths read in words; density, thickness and the
   ratio path sit under Fine-tune this seam, folded on every seam until opened (its line counts the values set; a
   pasted value that needs a look opens it); a one-run change picks its setting
   by name, a thread item or event first and then which of its values, so no choice is wider than a phone.
5. The order's weight under the answer reads in three significant figures, with at least two places in pounds and
   none in grams, and never more than the per-garment figure: 2.64 lb or 1,197 g for an order, 3.46 g for one
   garment (agent's call, Dec 22; changeable).
6. The report follows the screen (the owner's pick): page 1 leads with the thread per garment by weight and the bill of materials (item,
   color, size, thread per garment by weight and by length), then the cones to buy and the cost; the PDF's math comes
   after the sections, before the full tables. The XLSX keeps each section's math on that section's sheet, as live
   formulas beside the answer they feed.
7. Page 1 names the product the numbers are for (the owner's note of Dec 22: a reader who did not fill the data must
   know which garment they belong to). The order takes an optional product or style (up to 120 characters) and
   description (up to 240), set beside the order name. They show on the answer, under the PDF's title, in the CSV
   header and on the XLSX summary, and left blank, each of those says the order names no product. A named product
   also heads each PDF section's footer (cut with an ellipsis where the line runs out) and each XLSX section sheet. The
   sample order carries a made-up product. The JSON hand-off file is left as it is: its fields are versioned with the
   other calculators (`docs/CONVENTIONS.md`), so adding the product there is a shared change, not this one.
8. The Mac check of Dec 22 found nine display flaws; the owner said fix all nine (agent's calls on how, changeable):
   a bar under 1 mm draws square and at least a hairline tall, so a small value never draws as spikes; a blank order
   name or product leaves no stray separator; a section's footer puts the product before the order's name and gets
   the room the page number leaves, so a long order name is what gets cut; the "default" tag names what took a
   default ("default: ratio from"); number headings align with their numbers; the fold carries an arrow and starts
   folded on every seam; on a phone each field takes the row; a converted default shows three significant figures
   (0.0394 in); a run's changed settings read in the list's plain words, and a default's unit reads in Spanish.
   The Mac recheck found five more (the owner said fix all five): a one-run change keeps its setting's type, so a
   stitch class such as 401 goes as text; the PDF, XLSX and CSV name a changed setting as the screen does, and a
   change to a thread or event the run did not use reads by its name (the result carries those names); the one-run
   pick is two short steps; the description is a two-line box; and a browser sweep checks that every hint, typed
   text and choice fits its box, in English and Spanish, on a desktop and a phone, on every tab.
   The second recheck found six more (the owner said fix all six): a one-run change is listed once in the PDF and
   XLSX, beside the default it replaced; a setting typed by its path reads by section and steps in words; a table
   cell whose longest word is wider than its column is set a little smaller, so no word breaks inside; the Accounts
   role box keeps its width; seam fields need 17rem before sharing a row and the ratio choice takes its own; on a
   phone of 400 px or less the paddings shrink and the app title wraps beside its status. The fit sweep runs at
   1440, 1280, 1160, 1020, 900, 768, 600, 390, 375 and 360 px in both languages, on every tab including Accounts in
   team mode; at 320 px it checks only that the page never scrolls sideways (a long choice may show shortened in
   its closed box there).
   The third recheck found a save race and five small points (fixed on the owner's standing go-ahead for the night):
   a person's last inputs are kept in one upsert, so two first saves at the same instant both land; the sign-in box
   is fluid down to 320 px; a typed path's inner steps read in Spanish too; a one-run change equal to its default
   still shows that default; the units switch shows once at every width; and a table's headings share one size, with
   the waste column widened so "Desperdicio %" sets at full size.
9. Each calculator carries its own logo, one family of four in distinct colors (the owner's pick of Dec 22,
   "Everywhere"): this one is a thread spool beside a needle on a berry tile, in `frontend/public/logo.svg`, shown
   beside the app's name in the app bar, above the sign-in fields and as the browser tab's icon (AC21). The app's
   name always shows beside or near it, so screen readers skip the mark.
10. The fourth recheck found four small points (the owner said fix them in the logo's pull request): the items
   table's waste column is wide enough for "Desperdicio %" on one line; the report calls the ratio path "Ratio from"
   as the screen does; where a value came from (typed in, a published table, measured...) reads in the page's
   language on the screen and in the CSV, whose rows also name the ratio path in words; and in the PDF report a weight
   too small for its usual places reads in three significant figures, so it no longer shows as zero there.

## Settled Dec 23 (the older-database and translation review; the owner's "Fix all")

1. One order everywhere, the report body's (Dec 22, 6): thread per garment, cones to buy, cost; then the full tables,
   on the screen, in the PDF appendix, the XLSX sheets and the CSV alike: thread per item, operations, warnings, what
   the run changed (Dec 23).
2. Every shown number rounds half up on its value read to 15 significant digits (22.985 shows 22.99), on the page,
   in the math and in every export; a figure shows at the answer's places wherever it appears (a garment's weight 5
   decimals of a pound or 3 of a gram, lengths 4 per garment and 2 per order, an exact cone count 3; the math keeps 6
   for the exact cone count the round-up reads), and the lines under the answer add up to it as shown (largest
   remainder), the math's last step showing how. In the XLSX that step is live only in part: each item's shown weight
   is ROUND of its live weight, plus or minus the one unit the largest-remainder rule gave it when the workbook was
   written, and that unit is a fixed number, so after a change on the Inputs sheet the items can sit one unit off
   their total until the result is calculated again in the app. An item under half a unit in the last place reads
   its own weight in three significant figures (Dec 22, 10) on its line and bill-of-materials row, in the PDF and the
   XLSX, never as zero. No figure changed.
3. Stored text reads in the reader's language: a new result keeps each warning as a code beside its sentence, a
   settings version a shipped note as a code; an older one's shipped wording reads as that code; a shipped name in the
   settings (an event, an example thread item, a color, a table) reads in Spanish when it is the shipped English
   name. A name or note someone typed stays as typed, and nothing stored is renamed. A refused request names its
   problem in the page's language. The hand-off file stays English.
4. An older store reads as today's without a change to it: a setting or entry key a later version added gets its
   shipped value, a retired shipped note today's wording; a list a configurator edits is never added to. A run lists
   the settings that differ from the ones the store started from (its first version), values only; a one-run change
   shows the value the saved settings hold. A result saved before the math view, or missing a figure, opens and
   exports, saying the math or the figure was not recorded. The tables keep version 1's columns (a test holds them).
5. On a catalog without the sample's thread item, the sample takes the catalog's first items and its note says so.

## Settled Dec 23, later (the owner's Mac sweep; "Please address all findings and fix as needed")

1. A result an earlier version saved lists only the changes someone made. That version compared with the seed file it
   shipped, so on an older store it stored changes nobody made (a cone price the seed later filled in, a reworded
   note, a seed thread item the store never had). On reading, a stored change shows only where the settings version
   the result used differs from the store's first version (both read as today's code reads them) or the change was
   for that run alone, and a kept change that is not for that run alone reads from the store's first value (a cone
   price the store left blank and version 2 set to 12 reads "blank → 12", not the old seed's "10 → 12"); the stored
   list is not changed. No figure changed.
2. These app-written words read in Spanish on the Spanish page and in the Spanish exports: the shipped sample's order,
   product, description and row names (filled in the page's language when the sample is loaded; an earlier
   description too), the app's own solo user in solo mode ("Usuario del modo solo"), an event inside a change's label,
   an approved measured ratio's name ("Operación 3"), each account refusal (short password, user name, the role list)
   with each role by the page's name for it (Creador, not creator), and a refused request's field by its Spanish word
   where the app's list names that field (one it does not name reads by its code). Other text a person typed stays as
   typed; typed text that equals a shipped sample wording reads as the sample's Spanish, and in team mode an account
   named "Solo user" reads as named. The hand-off file stays English.
3. A figure too small for its places reads in three significant figures, never as zero (an exact cone count of
   0.000316, not 0.000; a length or weight): on the page in the item tiles, the full item table and the answer's item
   lines; in the PDF and CSV; and in the XLSX's item and full tables, by each cell's number format. The page's big
   answer number and the XLSX's answer cells keep the answer's places, and the XLSX's cost cells read to the cent.
   Display only; no figure changed.

## Settled Dec 23, the owner's Mac recheck

1. The page's footer is one short line: "Made by Manuel Campos for the manufacturing industry" ("Hecho por Manuel
   Campos para la industria manufacturera"). The font and icon licences are credited in the README, not on the page.
   The PDF's running page footer reads the same line and the page number, without the app's name, as in the other
   three calculators; the product each section's footer names still fits (Dec 22, AC17). The cover names the app.
2. In Spanish the roles read Lector, Creador, Usuario avanzado and Administrador everywhere (page, guide, refusals,
   flags), as in the embroidery calculator; English keeps PowerUser and Admin. No figure changed.

## Settled Dec 23, the quick check (the owner's approval of the simple first screen)

The owner's words: "Looks perfect!!!" (the cutting room's mock, the pattern for all four), "Yes, go with these." (the
four opening questions), "Yes, for every role". The pattern is the same in all four calculators: the first screen for
every role, one floor question, a few inputs, one big answer worded as help, "See how it's figured" with the backend's
own steps, and Calculate one press away with the order filled in. The same day he corrected this calculator's first
version: "No, no, no. Unless the app is smart enough to identify all seams for any given garment (which I doubt since
we are not inspecting a garment), we are failing badly by providing a garment pick. The tool should be expecting the
seam type + seam length, all other details are optional."; "thread on hand? We are not keeping inventory"; and, to the
question "How much thread does this order need?", "Yes, change it". The calculators are open and generic, for any shop:
no list or pick of products, garments, fabrics, threads or machines on the quick check. The agent's calls for this
calculator (changeable):

1. The tab is **Quick check** (**Revisión rápida**), first in the row; Calculate keeps its name, tab and every
   behaviour, and gains one: it takes the quick check's order when "Open the full planner" is pressed, with an Undo
   note when that replaces an order of the person's own. The button at the end of "See how it's figured" reads "Open
   the full planner, Calculate, with these seams" ("Abrir estas costuras en Calcular, el cálculo completo"), since
   Calculate is this app's name for the full planner.
2. Each seam is a row: its stitch class typed as its ISO number (no list; the words "Stitch class" / "Clase de
   puntada" are Calculate's) and its length with its unit, from Calculate's own units (in, cm, mm, m, yd), the units
   switch's entry unit to start. Both are needed before the answer is asked for; a class the engine does not work out
   is still sent, marked, and named in the engine's own words, as Calculate shows its problems.
3. The row's **More** (**Más datos**) holds Calculate's optional fields for a seam: count per garment, stitch density
   and material thickness, blank with the site's setting as the hint, in the units switch's units. Blank sends nothing,
   so the engine takes the setting and marks it, as a blank field in Calculate does. Where the ratio comes from stays
   in Calculate, at its default.
4. Each seam takes the thread items Calculate gives a new row: the catalog's first item for the needle, its second for
   the looper. The sample is Calculate's sample untouched (four seams, 10 cm each at 4 st/cm, in the study's thread,
   with its names, order name and product), expressed on the quick check as its seams and the garments; its thread,
   names and product go with it to Calculate and are listed under "See how it's figured", and its quantity is blank,
   so it answers for 1 garment until garments are typed.
5. Garments in the order is Calculate's order quantity; blank, it takes the site's setting (1), and the answer says so.
6. The answer is the order's thread by weight, pounds (grams under the metric switch), all thread items together,
   waste included, then the thread per garment; with several items, one line each. No cones, no stock, no verdict.
7. "See how it's figured" lists the values the run used and shows the backend's own math steps, without the cones to
   buy and the cost, which stay in Calculate (`lib/simple.ts` quickMath drops those formulas and that step; nothing is
   recalculated).
8. A Reader runs no order, and Calculate shows a Reader no screen to borrow a note from, so the quick check carries its
   own: a Reader reads saved results, with a button to Saved results.

## Settled Dec 24, the final Mac sweep (the owner's "Yes, send the fixes")

1. The phone bar the quick check meets holds on every other screen too: at 360 px the full planner, Saved results,
   Settings, the Guide, Accounts and the app bar and tabs over them never scroll sideways, every button, link, field,
   choice, fold and tab is at least 44 px tall (44 px wide too when it shows only an icon), no text is under 14 px, no
   word breaks one letter per line and the title reads whole, in English and Spanish (e2e `phone.spec.ts`). The
   result and settings tables scroll inside their own box, which fits the screen; on a phone the Accounts check box
   sits in a 44 px label. The larger sizes apply at 700 px and under; a desktop keeps its sizes.
2. The Spanish guide names each source of a value as the Spanish page shows it beside the value (Por defecto,
   Ingresado, Datos publicados, Medido, Asignado a la clase más cercana, Derivado, Estimado), with a published table's
   own name, which the trace shows beside "Datos publicados".

## Open, not faults yet

- The hand-off file names no product (the Mac sweep's B): its fields are the conventions' shared contract, kept as the
  committed examples; adding one is the owner's call.
