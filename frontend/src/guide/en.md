# User Guide

This calculator estimates sewing thread for a style: per operation, per garment and per order, for each thread item, with the cones to buy. It aims at a very good, realistic estimate from good default values, not an exact figure. Every number shows where it came from.

## Run a style

Open **Run**. Enter the order name and quantity, then one row per operation: its stitch class, seam length and unit, how many times it is sewn on one garment, and the needle and looper thread items from the catalog. Density (stitches per inch, or per cm) and fabric thickness are optional: a blank field uses the default, and the result says so. Press **Calculate**. The result shows each operation's ratio (meters of thread per meter of seam), its net thread split by needle, looper and cover, then each thread item per garment and per order, with that item's waste % added once, its weight and its cones.

The worked example below is a generic T-shirt with four operations, run on the default settings (15% waste on each thread item, 5,000 m cones, needle thread tex 27, looper thread tex 18). Shown in meters, the unit the math runs in.

```example
Order quantity: 1200
Operation: Shoulder join; 514; 12 cm × 2; 12 SPI; 1 mm
Operation: Side seam; 514; 50 cm × 2; 12 SPI; 1 mm
Operation: Bottom hem; 602; 100 cm × 1; 12 SPI; 1 mm
Operation: Label attach; 301; 8 cm × 1; 12 SPI; 1 mm
Expect net per garment: 44.1743 m
Expect per garment with waste: 50.8005 m
Expect needle thread per garment: 9.2210 m
Expect looper thread per garment: 41.5795 m
Expect needle thread per order: 11065.22 m
Expect looper thread per order: 49895.38 m
Expect needle cones to buy: 3
Expect looper cones to buy: 10
```

## Where each ratio comes from

Each seam takes its ratio from one of three paths. **Parametric**, the default, uses R = A + B × t / s, where s is the stitch length from the density and t the thickness, with A and B per stitch class from the AMANN maker table. **Table** uses the Coats ratio for the class, published at 7 stitches per cm; at any other density the result is flagged as a basis mismatch. **Measured** uses a ratio you measured, described in the next section. A class with no value in the chosen table stops the run and names the class and the table: no value is ever borrowed from a neighbouring class.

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

## Units

Results show yards and pounds by default and meters and grams under the metric switch in the app bar. Thickness is entered in inches by default, to four decimals (1 mm is 0.0394 in), and in mm under the switch. Inside, the math runs in meters and millimeters and never rounds along the way: only what you see is rounded. A flag compares a value with its limit in the unit you entered it in, so the default 0.0394 in is not flagged and 0.04 in is.

## Saved results and exports

Every run is saved as it is, with its inputs, its results, the settings version it used, any one-run changes, who ran it and when, and the list of settings that differ from the defaults. A saved result is never edited: running again makes a new one. Open **Saved results** to read one again and export it: CSV, XLSX and PDF for people, and the JSON hand-off file for other apps. Pick BOM (per garment) or capacity planning (per order). Exports are copies of the saved result. Everyday users' exports carry no rate or cost, and the hand-off file never carries one, whoever exports it.

## Settings and who may change them

**Settings** holds the defaults, the calibration range, the coefficient, share and ratio tables, the safety stitch factors, special machine mappings, the event library, the measured library and the thread catalog (tex, color, cone length, waste % and cone price per item). Readers and Creators see every setting except prices, read-only. Only a PowerUser or Admin changes a setting, and every saved change makes a new settings version with who and when. A PowerUser or Admin may also change any setting for one run only, on the Run screen; the result marks it and the stored settings stay as they were.

## Accounts

The app runs in one of two modes. Solo, the default, has no sign-in: the one person using it is Admin. Team mode has sign-in and four roles: Reader views results, Creator also enters inputs and runs, PowerUser also changes settings, rates and costs, and Admin also manages accounts. The first Admin is made on the command line (see the README); after that an Admin adds people, changes their role, sets a new password or turns an account off under **Accounts**. The last active Admin cannot be removed.
