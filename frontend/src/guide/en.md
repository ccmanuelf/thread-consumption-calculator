# User Guide

This calculator estimates sewing thread for a style: per operation, per garment and per order, for each thread item, with the cones to buy. It aims at a very good, realistic estimate from good default values, not an exact figure. Every number shows where it came from.

The calculator is built on published methods (the stitch geometry and the thread makers' consumption tables) and its results have been checked against published studies. Every default is a starting point: a PowerUser or Admin can change any of them to fit your shop.

## The quick check

The app opens on **Quick check**, for every role: one question, "Do I have enough thread for this order?", and one answer. Pick the garment (the sample, or the newest saved result of each product), then type the garments in the order and, if you know it, the fabric thickness. A blank field takes the site's setting, as in **Calculate**; a seam with its own thickness keeps it. The answer is the order's thread by weight, all thread items together, waste included, with the thread per garment under it. Type the thread on hand to see whether it covers the order. **See how it's figured** lists what the run used and each step with its numbers, and opens the same order in **Calculate** for the seams, cones, saving and exports. Both screens send the same request, so they show the same figures. A Reader sees a note instead.

The example is the sample on 1 mm fabric, for 1,200 garments, with 1 lb of thread on hand.

```example
Garment: Denim jeans, sample style
Garments in the order: 1200
Fabric thickness: 1 mm
Thread on hand: 1 lb
Thread: spun-polyester-63
Operation: Over-edge, 2 threads; 503; 10 cm × 1; 4 st/cm; 1 mm
Operation: Over-edge, 3 threads; 504; 10 cm × 1; 4 st/cm; 1 mm
Operation: Over-edge, 4 threads; 514; 10 cm × 1; 4 st/cm; 1 mm
Operation: Safety stitch, 5 threads; 516; 10 cm × 1; 4 st/cm; 1 mm
Expect thread per garment by weight: 0.00094 lb
Expect thread for the order by weight: 1.13 lb
Expect thread to get: 0.13 lb
```

## Run a style

Open **Calculate**. The first time, it shows a sample order taken from a published study of over-edge and safety stitches on denim, with the step-by-step guide on; press **Start my own order** to clear it, or **Load the sample** to see it again. Enter the style's operations first, then the order. Each operation is a row: a seam or an event. A seam needs only its length, marked with a star; every other field shows its default in grey, and a blank field takes it: the stitch class (named in words, with its code beside it), the count per garment, and the needle and looper threads from the catalog. The density (stitches per inch, or per cm), the material thickness and where the ratio comes from sit under **Fine-tune this seam**, folded on every seam until you open it; its line says how many of them hold a value, and it opens by itself only when a pasted value needs a look. The order quantity comes last: the thread per garment does not need it. The answer leads with the thread per garment by weight, all the threads together, the figure for a bill of materials, with one line per thread item under it and the order's weight after them; it updates while you type. The cones to buy sit beside it, under **Thread to buy**. Nothing is saved until you press **Save**. You can paste rows from a spreadsheet into the rows (name, class, length, count, density, thickness), and Enter in the last length adds a row.

Under the answer, the result lists the inputs that took a default and the math behind every number, then, in the same order as every report: each thread item per garment and per order, with that item's waste % added once, its weight and its cones; each operation's ratio (meters of thread per meter of seam) and its net thread split by needle, looper and cover; the warnings; and what this run changed. Every number is rounded half up wherever it shows, and the lines under the answer add up to the answer as shown (the math's last step shows how). A result saved before the app wrote out its math says so instead of showing one.

The math and the two full tables (thread per item, and operations) start folded, so the answer comes first: the math opens with **Show how this was calculated** or **See the math**, each table with **Show**, and each closes with **Hide**. The inputs that took a default, every warning and what this run changed always show. For a PowerUser or Admin, once the run is saved, the operations table opens by itself when a measured ratio waits for approval, with the button that approves it.

The worked example below is a generic T-shirt with four operations, run on the default settings (15% waste on each thread item, 5,000 m cones, needle thread tex 27, looper thread tex 18). Shown in meters and grams, the units the math runs in. The answer weighs each thread item's length per garment by its tex, the grams in 1,000 m of thread: grams = meters × tex ÷ 1,000, and pounds = grams ÷ 453.59237.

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

## Where each ratio comes from

Each seam takes its ratio from one of three paths. **Calculated from the stitch**, the default, uses R = A + B × t / s, where s is the stitch length from the density and t the thickness, with A and B per stitch class from the AMANN maker table. **Thread maker's table** uses the Coats ratio for the class, published at 7 stitches per cm; at any other density the result is flagged as a basis mismatch. **Measured** uses a ratio you measured, described in the next section. A class with no value in the chosen table stops the run and names the class and the table: no value is ever borrowed from a neighbouring class.

```example
Waste: 10 %
Operation: Seam; 301; 100 in × 1; 10 SPI; 1 mm
Expect ratio: 2.6087
Expect per garment with waste: 7.2886 m
```

```example
Operation: Seam; 301; 10 in × 1; 10 SPI; 1 mm; table
Expect net per garment: 0.694 yd
```

## Measured ratios

When you have measured a seam, pick the measured path. Enter the ratio itself, or the lengths of thread you unraveled from a sample of the seam, or the grams each cone lost while a known length was sewn. A measured value belongs to that run only, and the result flags it until a PowerUser or Admin approves it into the library; after that anyone can pick it by name. A ratio found by weighing cones already holds the waste, so no waste % is added on top of it, and its note says "by weighing". Unraveled and entered ratios still get the thread item's waste %.

In the example, 19.5 cm of needle thread and 62 cm of looper thread came out of a 15 cm sample of a 401 seam.

```example
Operation: Seam; 401; 100 cm × 1; 12 SPI; 1 mm; unravel 15 cm: needle 19.5 cm, looper 62 cm
Expect net per garment: 5.43333 m
Expect needle thread per garment: 1.495 m
Expect per garment with waste: 6.24833 m
```

## Buttons, bartacks and other events

Count-based operations, such as buttons, buttonholes and bartacks, are counted on the product, as in sample making. Add a row of kind **Event**, pick the event from the event library and enter how many there are on one garment. Each event carries a thread length and its split between needle and bobbin thread. Every starting value is an estimate and is flagged as one until someone verifies it by an unravel test or a maker figure and a PowerUser or Admin updates the library. Six belt loop bartacks at 0.48 m each, split half and half:

```example
Event: belt_loop_bartack × 6
Expect net per garment: 2.88 m
Expect needle thread per garment: 1.656 m
Expect per garment with waste: 3.312 m
```

## Flags, sources and the trace

Next to every value the result shows its source: default, entered, a table's name, measured, mapped, derived or estimated. A flag appears when a density or thickness falls outside the range the formula was calibrated for (4 to 6 stitches per cm, and 1 mm, or 0.0394 in), when a table value is used at another density, when a value is mapped, derived or estimated, and for a measured value not yet approved. Flags are listed by row under the result and in every export. Open an operation's trace to follow its numbers step by step, from the stitch length to the net thread.

## The math behind every number

Every result is written out as named formulas, in the order the calculation works them out: each row's stitch length, ratio and thread, then each thread item per garment and per order, its weight and its cones, then all the items together, and the cost for PowerUser and Admin. Every group sits in parentheses, so you never have to remember which operation comes first, and under each formula the same formula carries this run's numbers, so you can check it with a calculator. Each line works from the numbers as they are shown, so the chain can be redone by hand. Press **See the math** on the answer to jump there. The XLSX export carries the same formulas as live spreadsheet formulas.

## Units

Results show yards and pounds by default and meters and grams under the metric switch in the app bar. Thickness is entered in inches by default, to four decimals (1 mm is 0.0394 in), and in mm under the switch. Inside, the math runs in meters and millimeters and never rounds along the way: only what you see is rounded. A flag compares a value with its limit in the unit you entered it in, so the default 0.0394 in is not flagged and 0.04 in is.

## Saved results and exports

Every run is saved as it is, with its inputs, its results, the settings version it used, any one-run changes, who ran it and when, and the list of settings that differ from the defaults. A saved result is never edited: running again makes a new one. Open **Saved results** to read one again and export it: the PDF report, the XLSX workbook and CSV for people, and the JSON hand-off file for other apps. The PDF opens with a cover that names the product the numbers are for (the **Product or style** and **Description** you typed, both optional; left blank, the cover says the order names no product, and so do the answer, the CSV and the XLSX summary) and answers each question in one line (thread per garment by weight, cones to buy, and the cost for PowerUser and Admin), each linking to a section that stands alone (the question, the conditions with defaults marked, the answer and a chart), and with the bill of materials: each thread item's color, size and thread per garment by weight and by length. The math behind every number follows the sections, then the full tables in the screen's order: thread per item, the operations, the warnings, and what this run changed; the CSV keeps the same order. The XLSX has the same sections and the bill of materials, with the math as live formulas on each section's sheet. Exports are copies of the saved result. Everyday users' exports carry no rate or cost, and the hand-off file never carries one, whoever exports it.

## Settings and who may change them

**Settings** holds the defaults, the calibration range, the coefficient, share and ratio tables, the safety stitch factors, special machine mappings, the event library, the measured library and the thread catalog (tex, color, cone length, waste % and cone price per item). Readers and Creators see every setting except prices, read-only. Only a PowerUser or Admin changes a setting, and every saved change makes a new settings version with who and when. A PowerUser or Admin may also change any setting for one run only, on the Run screen; the result marks it and the stored settings stay as they were.

## Accounts

The app runs in one of two modes. Solo, the default, has no sign-in: the one person using it is Admin. Team mode has sign-in and four roles: Reader views results, Creator also enters inputs and runs, PowerUser also changes settings, rates and costs, and Admin also manages accounts. The first Admin is made on the command line (see the README); after that an Admin adds people, changes their role, sets a new password or turns an account off under **Accounts**. The last active Admin cannot be removed.

## For PowerUser and Admin

This part of the guide shows only to PowerUser and Admin. Everyday users enter the minimal inputs, a seam length per row, and run with the defaults you set; you decide what those defaults are. Under **Settings** you can change every value the calculator uses: the default stitch class, density, thickness and ratio path, the calibration range, the coefficient, share and ratio tables, the safety-stitch factors, the special machines, the event library, the approved measurements, and the thread catalog with its waste %, cone length and cone price. A value you change is no longer a default, and every result that uses it lists it under the settings that differ from the defaults.

Each saved change makes a new settings version with your name, the time and a short note of what changed. The notes are kept with each version and anyone can read them under **Settings versions**; they are not shown on the main screens. To try a value without changing the settings, add it under **Changes for this run only** on the Run screen, picking the setting by its name, and for a thread item or an event then which of its values (a value the list does not hold, such as a table entry, by its path under **Another setting, by its path**): the result marks it and the stored settings stay as they were. A measured ratio from a run can be approved into the library from that run's result, and from then on anyone can pick it by name.

Cone prices and the thread cost show only to PowerUser and Admin, on the screen and in the exports; the JSON hand-off file never carries them, whoever exports it. The seed prices are flat placeholders: replace them with your own.
