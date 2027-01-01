# User Guide

This calculator estimates sewing thread for a style: per operation, per garment and per order, for each thread item, with the cones to buy. It aims at a very good, realistic estimate from good default values, not an exact figure. Every number shows where it came from.

The calculator is built on published methods (the stitch geometry and the thread makers' consumption tables) and its results have been checked against published studies. Every default is a starting point: a PowerUser or Admin can change any of them to fit your shop.

## The screens and the app bar

The tabs under the app bar are the screens: **Quick check**, **Calculate**, **Saved results**, **Settings**, **Accounts** and **Guide**. Every role sees Quick check, Saved results, Settings and the Guide. **Calculate** shows to a Creator, PowerUser and Admin, not to a Reader. **Accounts** shows only to an Admin, and only in team mode. Beside the tabs the app says who you are (not on the public demo): "Solo mode: you are Admin", or your name and role, with **Sign out** in team mode.

The app bar holds the switches every screen shares. **API connected** or **API not reachable** says whether the page reaches the calculator's backend; it is checked when the page opens and each time you come back to it. **yd · lb** and **m · g** switch the units (on a narrow phone this switch sits beside the tabs). **EN** and **ES** switch the language of the screens, the results, this guide and the exports. **Dark** turns dark mode on or off; the app starts light. **Motion** turns animations on or off; it starts off when your device asks for reduced motion. The page keeps each choice on this device. If the page cannot reach its backend at all, it says so: check that the app is running, then reload the page.

## The quick check

The app opens on **Quick check**, for every role: "How much thread does this order need?" For each seam, type its **Stitch class** (its ISO number, such as 504) and its **Seam length**, with the length's unit (in, cm, mm, m or yd); both are needed, each marked with a star. **Add a seam** adds another, and the X beside **Row N: seam** removes one. **More** holds the seam's **Count per garment**, **Stitch density** and **Material thickness**, in the units of the switch (a seam you have typed in keeps its own), and its line says how many of them hold a value. Then type the **Garments in the order**. A blank field under **More**, and blank garments, take the site's setting, as in **Calculate** (the stitch class and the length have none to fall back on), and each seam uses the catalog's first thread items, as a new row does. The answer is the order's thread by weight, waste included, the thread per garment under it, and a line per thread item when there are several. Until you type the garments, it counts the site's setting and says so. Before there is an answer, the card says what it waits for: to type each seam's stitch class and length, then "Working out the thread for this order…" while it works, or to fix what is listed at the end of the inputs.

**See how it's figured** opens **What it uses** (each value the answer took, a site setting marked "(default)", each thread item's tex and waste %, and the settings version), then **Each step, with this order's numbers** (the steps up to the weight: the cones and the cost are left to **Calculate**), and **Flagged as estimates** when a value is flagged. Below them, the separate button **Open the full planner, Calculate, with these seams** puts the order into **Calculate** with the same figures; an order of your own there is replaced, with Undo. The quick check never saves: to keep a result, press **Save** in **Calculate**. It first shows a sample order, with a note in the answer: "Sample order." and where it comes from, a published study of over-edge and safety stitches on denim. When the thread catalog has no 63.5 tex spun polyester thread, the study's thread, the note adds that the rows take the catalog's first thread items and the figures are not the study's. Once you change anything, the note reads "The system is configurable to be adapted to your custom requirements and shop conditions." **Start my own order** clears the sample to one blank seam, and **Bring the sample back** loads it again. Your order stays while you move between tabs, until you reload the page or sign out. Text that is not a number stops the answer, and the list under the inputs names the row and the field; a stitch class the settings do not hold is marked, and the list names it. A Reader sees a note instead, with **Open Saved results**.

The example: two seams for 500 garments, the rest at the site's settings.

```example
Garments in the order: 500
Seam: 301; 60 in
Seam: 504; 25 in × 2
Expect thread per garment by weight: 0.00119 lb
Expect thread for the order by weight: 0.594 lb
```

## Run a style

Open **Calculate**. The first time, it shows a sample order taken from a published study of over-edge and safety stitches on denim, with the step-by-step guide on. A note in the answer says it is a sample and where it comes from; when the thread catalog has no 63.5 tex spun polyester thread, the study's thread, it adds that the rows take the catalog's first thread items and the figures are not the study's. After any change, a single value included, the note reads "The system is configurable to be adapted to your custom requirements and shop conditions." Once you have saved a result, it opens on the inputs you saved last. **Start my own order** clears the sample. **Load the sample** shows it again; over an order of your own, it offers Undo. **Clear the order** asks "Clear every row of your order?": pressing **Clear the order** again clears it, with Undo, and **Keep editing** (or Escape, or moving away from the question) keeps it. Your order stays while you move between tabs. Enter the style's operations first, under **The style's operations**, then the order, under **The order**.

Each operation is a row: **Add a seam** or **Add an event** adds one, and the X beside **Row N** removes it, with Undo. A seam needs only its **Seam length**, marked with a star; every other field shows its default in grey, and a blank field takes it: the **Stitch class** (named in words, with its code beside it), the **Count per garment**, and the **Needle thread** and **Looper thread** from the catalog. A seam with no **Name** is called "Operation N" in the result. Where the settings hold special machines, **Special machine** picks one, and the row takes the stitch class the machine is mapped to: the **Stitch class** picker is locked while a machine is picked, and **None: pick a stitch class** gives it back. Each length, density and thickness has its own unit picker: a new row takes the units of the switch, and a row you have typed in keeps its own. The **Stitch density** (SPI or st/cm), the **Material thickness** (in or mm) and **Ratio from** sit under **Fine-tune this seam**, folded on every seam until you open it; its line says how many of them hold a value, and it opens by itself only when a pasted value needs a look.

Under **The order**, **Product or style** (up to 120 characters) and **Description** (up to 240) tell a reader of the report which garment the numbers are for, and **Order name** (up to 120) names the run in **Saved results**. The **Order quantity** comes last: the thread per garment does not need it. The answer leads with the thread per garment by weight, all the threads together, the figure for a bill of materials, with the "For:" line naming the product, one line per thread item under it and the order's weight after them; it updates while you type. Until a seam has its length, the answer says "Enter a seam length to see the thread per garment". The cones to buy sit beside it, under **Thread to buy**: for each thread item, its color and tex, its whole cones to buy, the exact count, its length per garment, and its length and weight per order; before there is an answer, it says each thread item will show there with its cones to buy. When you scroll down past the answer, a slim bar keeps it in view; press the bar to go back. A run takes at most 200 operations, each name up to 120 characters. When something stops the answer, **The answer stopped. Fix these:** lists each problem by row and field.

Nothing is saved until you press **Save**. The button then reads **Saved** until you change something, a note says "Saved as result N.", and the exports appear right under the answer. A new language or unit system then shows that saved result again in them.

Under the answer, the result lists the inputs that took a default (**Filled with defaults**) and the math behind every number, then, in the same order as every report: each thread item per garment and per order, with that item's waste % added once, its weight and its cones; each operation's ratio (meters of thread per meter of seam) and its net thread split by needle, looper and cover; the warnings; and what this run changed. Every number is rounded half up wherever it shows, and the lines under the answer add up to the answer as shown (the math's last step shows how). A result saved before the app wrote out its math says so instead of showing one.

The math and the two full tables (**Thread per item**, and **Operations**) start folded, so the answer comes first: the math opens with **Show how this was calculated** or **See the math**, each table with **Show**, and each closes with **Hide**. The inputs that took a default, every warning and what this run changed always show. For a PowerUser or Admin, once the run is saved, the operations table opens by itself when a measured ratio waits for approval, with the button that approves it.

The worked example below is a generic T-shirt with four operations, run on the default settings (15% waste on each thread item, 5,000 m cones, needle thread tex 27, looper thread tex 18). Shown in meters and grams, the units the math runs in. The answer weighs each thread item's length per garment by its tex, the grams in 1,000 m of thread: grams = ((meters × tex) ÷ (1,000)), and pounds = ((grams) ÷ (453.59237)).

```example
Order quantity: 1200
Operation: Shoulder join; 514; 12 cm × 2; 12 SPI; 1 mm
Operation: Side seam; 514; 50 cm × 2; 12 SPI; 1 mm
Operation: Bottom hem; 602; 100 cm × 1; 12 SPI; 1 mm
Operation: Label attach; 301; 8 cm × 1; 12 SPI; 1 mm
Expect net per garment: 44.1743 m
Expect per garment with waste: 50.8005 m
Expect weight per garment: 0.997 g
Expect needle weight per garment: 0.249 g
Expect looper weight per garment: 0.748 g
Expect needle thread per garment: 9.2210 m
Expect looper thread per garment: 41.5795 m
Expect needle thread per order: 11065.22 m
Expect looper thread per order: 49895.38 m
Expect needle cones to buy: 3
Expect looper cones to buy: 10
```

## Paste rows from a spreadsheet

Copy rows from a spreadsheet (one row per line, cells split by tabs) and paste them into the **Name**, **Stitch class**, **Seam length**, **Count per garment**, **Stitch density** or **Material thickness** field of a seam row on **Calculate**; a paste into any other field is not read as rows. Without a header, the cells fill that row and the rows below, from the field you pasted into, in this order: name, class, length, count, density, thickness. A first row that names two columns or more (such as Name, Class, Length) is read as a header, and the columns are matched by their names; a column the header does not name is left out. Rows are added as needed; a pasted line that lands on an event row is left out, and so are cells past the last column. An inch or yard mark after a number (in, inch, yd, yard or ") is dropped, and so are pcs, pieces, min and %, and the number goes in the row's own unit; any other unit, such as cm, mm, SPI or st/cm, is flagged as not a number; 2,5 is read as 2.5. A value that can't be read is never guessed: it is not filled in, and a line under its field says why: a class not in the list, text that is not a number, or a number such as 8,749 that could be thousands or a decimal (type it with a point). The note says how many rows were pasted and how many values to check, with Undo. Enter in the last row's seam length adds a seam.

## The step-by-step guide

On **Calculate**, the **Step-by-step guide** switch (**Guide** on a phone), On or Off, shows a hint above the rows: on the sample, to change any value or start your own order; then which row still needs its seam length, with that field marked; then to fix the problem under the rows; then to press **Save**; after saving, that the exports are under the answer. It is On for a new user, and the page keeps your choice on this device.

## Undo

After a step that throws work away, a note at the bottom of the screen says what happened and offers **Undo** for 5 seconds: a row or seam removed, a paste, the order cleared, the sample loaded over an order of your own, and the quick check's order opened over yours in **Calculate**. The note stays while the pointer or the focus is on it, and Escape closes it. A new note replaces the old one. Except after a removed row, your next edit closes the note, since Undo would throw that edit away too.

## Where each ratio comes from

Each seam takes its ratio from one of three paths, picked under **Ratio from**. **Calculated from the stitch**, the default, uses R = A + ((B × t) ÷ (s)), where s is the stitch length from the density and t the thickness, with A and B per stitch class from the AMANN maker table. For over-edge and cover stitches only part of B, T, follows the thickness and the rest is the seam width (shown under **What it uses**): R = A + (((B − T) + (T × t)) ÷ (s)). T is sized to published studies of these stitches, so at 1 mm the two forms agree; a class no study measured (406, 407, 512, 607) takes the split of the nearest studied class and is flagged away from 1 mm. A safety stitch (515, 516) is its two stitches sewn side by side with no thread shared, so its ratio is theirs added. **Thread maker's table** uses the Coats ratio for the class, published at 7 stitches per cm; at any other density the result is flagged as a basis mismatch. **Measured** uses a ratio you measured, described in the next section. A class with no value in the chosen table stops the run and names the class and the table: no value is ever borrowed from a neighbouring class.

```example
Waste: 10 %
Operation: Seam; 301; 100 in × 1; 10 SPI; 1 mm
Expect ratio: 2.6087
Expect per garment with waste: 7.2886 m
```

```example
Waste: 20 %
Operation: Seam; 504; 50 in × 1; 12 SPI; 2 mm
Expect ratio: 16.9042
Expect per garment with waste: 25.7620 m
```

```example
Operation: Seam; 301; 10 in × 1; 10 SPI; 1 mm; table
Expect net per garment: 0.694 yd
```

## Measured ratios

When you have measured a seam, pick **Measured** under **Ratio from**, then how under **Measured by**: **Ratio typed in** (the **Measured ratio** itself), **Unraveling a sample** (the **Sample length**, the **Needle thread unraveled** and the **Looper thread unraveled**), **Weighing cones** (the **Seam length sewn**, the **Needle cone grams used** and the **Looper cone grams used**), or **Approved measurement** (one from the library, by name). A measured value belongs to that run only, and the result flags it until a PowerUser or Admin approves it into the library with **Approve this ratio into the library**, on the saved result; the note "Approved. Settings version N." confirms it, and after that anyone can pick it by name. A ratio already in the library (the same class, ratio, split and method) is refused with "This measured ratio is already in the library as" and the name it has there. A ratio found by weighing cones already holds the waste, so no waste % is added on top of it, and its note says "by weighing". Unraveled and typed ratios still get the thread item's waste %.

In the example, 19.5 cm of needle thread and 62 cm of looper thread came out of a 15 cm sample of a 401 seam.

```example
Operation: Seam; 401; 100 cm × 1; 12 SPI; 1 mm; unravel 15 cm: needle 19.5 cm, looper 62 cm
Expect net per garment: 5.43333 m
Expect needle thread per garment: 1.495 m
Expect per garment with waste: 6.24833 m
```

## Buttons, bartacks and other events

Count-based operations, such as buttons, buttonholes and bartacks, are counted on the product, as in sample making. Press **Add an event**, pick the **Event** from the event library, enter how many there are on one garment under **Count per garment**, and pick its **Needle thread** and **Bobbin thread**. Each event carries a thread length and its split between needle and bobbin thread. Every starting value is an estimate and is flagged as one until someone verifies it by an unravel test or a maker figure and a PowerUser or Admin updates the library. Six belt loop bartacks at 0.48 m each, split half and half:

```example
Event: belt_loop_bartack × 6
Expect net per garment: 2.88 m
Expect needle thread per garment: 1.656 m
Expect per garment with waste: 3.312 m
```

## Flags, sources and the trace

Next to every value the result shows its source: Default, Entered, Published data (with the table's name), Measured, Mapped to the nearest class, Derived or Estimated. A flag appears when a density or thickness falls outside the range the formula was calibrated for (4 to 6 stitches per cm, and 1 mm, or 0.0394 in), when a table value is used at another density, when a value is mapped to the nearest class, derived or estimated, and for a measured value not yet approved. Flags are listed by row under **Warnings** in the result and in every export. Open an operation's **Values used and the trace**, in the operations table, to follow its numbers step by step, from the stitch length to the net thread.

## The math behind every number

Every result is written out as named formulas, in the order the calculation works them out: each row's stitch length, ratio and thread, then each thread item per garment and per order, its weight and its cones, then all the items together, and the cost for PowerUser and Admin. Every group sits in parentheses, so you never have to remember which operation comes first, and under each formula the same formula carries this run's numbers, so you can check it with a calculator. Each line works from the numbers as they are shown, so the chain can be redone by hand. Press **See the math** on the answer to jump there. The XLSX export carries the same formulas as live spreadsheet formulas.

## Units

Results show yards and pounds by default, and meters and grams under the **m · g** switch in the app bar. Thickness is entered in inches by default, to four decimals (1 mm is 0.0394 in), and in mm under the switch; each row's own unit pickers can still take another unit for that row. Inside, the math runs in meters and millimeters and never rounds along the way: only what you see is rounded. A flag compares a value with its limit in the unit you entered it in, so the default 0.0394 in is not flagged and 0.04 in is.

## Saved results and exports

A run is saved only when you press **Save** on **Calculate**, as it is, with its inputs, its results, the settings version it used, any one-run changes, who ran it and when, and the list of settings that differ from the defaults. A saved result is never edited: saving again makes a new one. **Saved results** lists every saved result, whoever saved it, with its number, **Order**, **Quantity**, **By**, **When** and **Settings** version (on a phone, By, When and Settings show once the result is open), the newest 50 first; **Show older results** adds the next 50. Until the first save it says there are none. **Open** shows the result as **Calculate** does, with a line giving its number, name, settings version, who saved it and when, read again in the page's language and units. Settings and results stay in the app's own database file where the app runs, and the app sends them nowhere else. On the public demo, what you type goes to the demo's server, is kept only until that server sleeps, restarts or is redeployed (on the demo's free host, which loses its disk then), and is not shown to other visitors: **Saved results** lists only your own, the demo keeps up to your last 50 runs, and the settings change for your own run only.

A saved result's exports sit under **Export result N**, on **Calculate** right after **Save**, and on an opened saved result: the PDF report, the XLSX workbook and CSV for people, and the JSON hand-off file for other apps. The PDF, XLSX and CSV follow the page's language and units, and their times read in your device's time zone; the hand-off file is never translated, and gives each thread item's length and weight per garment in the units of the switch. The PDF opens with a cover that names the product the numbers are for (the **Product or style** and **Description** you typed, both optional; left blank, the cover says the order names no product, and so do the answer, the CSV and the XLSX summary) and answers each question in one line (thread per garment by weight, cones to buy, and the cost for PowerUser and Admin), each linking to a section that stands alone (the question, the conditions with defaults marked, the answer and a chart), and with the bill of materials: each thread item's color, size and thread per garment by weight and by length. The math behind every number follows the sections, then the full tables in the screen's order: thread per item, the operations, the warnings, and what this run changed; the CSV keeps the same order. The XLSX has the same sections and the bill of materials, with the math as live formulas on each section's sheet. Exports are copies of the saved result. Everyday users' exports carry no rate or cost, and the hand-off file never carries one, whoever exports it.

## Settings and who may change them

**Settings** holds the defaults, the calibration range, the coefficient, share and ratio tables, the safety stitch factors, special machine mappings, the event library, the measured library and the thread catalog (tex, color, cone length, waste % and cone price per item). Its first line names the settings version in use. Readers and Creators see every setting except prices, read-only, and the line says only a PowerUser or Admin can change them. Every saved change makes a new settings version with who and when, listed under **Settings versions** with its note, for everyone to read. A PowerUser or Admin may also change any setting for one run only, on **Calculate**; the result marks it and the stored settings stay as they were.

## Accounts and signing in

The app runs in one of two modes (not on the public demo, which has no sign-in and makes every visitor a PowerUser). Solo, the default, has no sign-in: the one person using it is Admin. Team mode has sign-in and four roles: Reader views results, Creator also enters inputs and runs, PowerUser also changes settings, rates and costs, and Admin also manages accounts. The first Admin is made on the command line (see the README); until then, the sign-in page says so.

To sign in, type your **Username** and **Password** and press **Sign in**. A wrong name or password says "The username or password is not right." After 5 failed tries for one name from one computer within 15 minutes, or 20 failed tries from one computer for any names, the page says "Too many tries. Wait 15 minutes and try again." In the second case that computer waits for every name. A sign-in lasts 12 hours, and **Sign out** ends it at once.

Under **Accounts**, an Admin sees each account's **Username**, **Role**, **Active** box and a **New password** field with **Set**. Changing the role or ticking the box saves at once; **Set** saves the new password. **Add account** makes one from a **Username** (1 to 80 characters, not one that exists already; the page drops spaces at either end), a **Password** and a **Role**, which starts at Creator. Each change answers "Added name." or "Changed name.", or says why it was refused. A password needs at least 10 characters. A change of role, password or active state signs that person out. An account is never deleted, only turned off, and the last active Admin cannot be turned off or given another role.

## For PowerUser and Admin

This part of the guide shows only to PowerUser and Admin. Everyday users enter the minimal inputs, a seam length per row, and run with the defaults you set; you decide what those defaults are. Under **Settings** you can change every value the calculator uses: the **Defaults** (stitch class, stitch density, material thickness, ratio from, ratio table, count per garment, order quantity, and the waste % and cone length a new thread item starts with), the calibration range, the coefficient, share and ratio tables, the safety-stitch factors, the special machines, the event library, the approved measurements, and the thread catalog with its waste %, cone length and cone price. A value you change is no longer a default, and every result that uses it lists it under the settings that differ from the defaults.

The form edits the **Defaults**, the **Thread catalog** (each item's code, name, tex, color, waste %, cone length and cone price; **Add an item** adds one, starting at tex 27 with the default waste % and cone length, and **Remove** takes one out) and, in the **Event library**, each event's thread per event and its needle and bobbin %. **Approved measurements** are listed as they are. Everything else (the tables, the calibration range, the safety-stitch factors, the special machines, adding or removing an event or an approved measurement) is edited in **All settings as JSON**: change the text, press **Apply JSON** to put it into the form, then save. Text that is not valid JSON is refused with "The JSON could not be read:" and the reason, and the form stays as it was. Type a short note under **What changed** and press **Save settings**; left blank, the note reads "Settings changed". Before saving, the app checks every value and lists what it refuses, such as a share split that does not add to 100%, and saves nothing until it is fixed. If someone saved a newer version meanwhile, it saves nothing and asks you to reload and make the change again.

Each saved change makes a new settings version with your name, the time and its note. The notes are kept with each version and anyone can read them under **Settings versions**; they are not shown on the main screens. To try a value without changing the settings, use **Changes for this run only** on **Calculate**: **Add a change**, pick the **Setting** by its name, and for a thread item or an event then **Which value** (a value the list does not hold, such as a table entry, by its **Setting path** under **Another setting, by its path**), and type the **Value for this run**; the X removes a change. The result marks it and the stored settings stay as they were. A measured ratio from a run can be approved into the library from that run's saved result, and from then on anyone can pick it by name.

Cone prices and the thread cost show only to PowerUser and Admin, on the screen and in the exports; the JSON hand-off file never carries them, whoever exports it. The seed prices are flat placeholders: replace them with your own.
