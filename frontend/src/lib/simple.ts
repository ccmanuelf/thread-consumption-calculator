// The quick check (the first screen): the seams of the order, each typed as its stitch class and its length, and the
// garments in the order, turned into the very order the full Calculate screen would hold for them, so both screens
// send the same request and show the same figures. Nothing here works out thread: the order goes to the same backend
// route as Calculate's live answer, and the page reads the answer from it (tests/unit/simple.test.ts holds the two
// requests equal for generated orders). The only arithmetic is on the engine's own figures, for display: the thread
// items' weights added together (lib/units, as Calculate's answer adds them) and each item's share of the order's total
// as shown (shownLines).

import type { Inputs, ItemLine, MathStepView } from '@/api'
import type { About, Row } from '@/lib/operations'
import type { Units } from '@/lib/units'
import { newRow, readyToRun, sampleOrder, toInputs } from '@/lib/operations'
import { entryUnits, garmentPlaces, garmentWeight, orderPlaces, orderWeight, shown, shownLines } from '@/lib/units'

/** One seam as the quick check holds it: what the screen shows (its stitch class and length, and under More its count,
 * density and thickness, blank for the site's setting), and what it carries without showing, as Calculate gives a
 * new row: no name, and the thread catalog's first items; the sample's seams carry the sample's names and thread. */
export interface QuickSeam {
  stitchClass: string
  length: string
  lengthUnit: string
  count: string
  density: string
  densityUnit: string
  thickness: string
  thicknessUnit: string
  name: string
  needleItem: string
  looperItem: string
}

/** What the quick check asks for: the seams and the garments in the order. The order's name, product and description
 * are the sample's while it is the sample's order, else blank, as in Calculate. */
export interface QuickOrder {
  name: string
  about: About
  pieces: string
  seams: QuickSeam[]
}

/** The thread items Calculate gives a new row: the catalog's first item for the needle, its second for the looper
 * (the first again in a catalog of one). */
export function firstItems(catalogIds: string[]) {
  return { needle: catalogIds[0] ?? '', looper: catalogIds[1] ?? catalogIds[0] ?? '' }
}

const SEAM_FIELDS = ['stitchClass', 'length', 'lengthUnit', 'count', 'density', 'densityUnit', 'thickness', 'thicknessUnit', 'name', 'needleItem', 'looperItem'] as const

function seamOf(row: Row): QuickSeam {
  return Object.fromEntries(SEAM_FIELDS.map(key => [key, row[key]])) as unknown as QuickSeam
}

/** A new seam, as Calculate makes a new row: the units switch's entry units and the catalog's first thread items. */
export function newSeam(units: Units, catalogIds: string[]): QuickSeam {
  return seamOf(newRow('seam', entryUnits(units), firstItems(catalogIds)))
}

/** The sample: the sample order Calculate loads (lib/operations sampleOrder), as seams, with its names and thread
 * item, so the quick check's sample and Calculate's are one order. Its quantity is blank, as there. */
export function sampleQuick(units: Units, catalogIds: string[], words: Parameters<typeof sampleOrder>[2]) {
  const s = sampleOrder(kind => newRow(kind, entryUnits(units), firstItems(catalogIds)), catalogIds, words)
  const order: QuickOrder = { name: s.name, about: s.about, pieces: s.quantity, seams: s.rows.map(seamOf) }
  return { order, itemMissing: s.itemMissing }
}

/** The order as Calculate holds it once the quick check fills it in: each seam a Calculate row (a new row, with the
 * seam's values typed in), the garments as the order quantity. */
export function plannerOrder(order: QuickOrder, units: Units, catalogIds: string[]) {
  const rows = order.seams.map((seam): Row => ({ ...newRow('seam', entryUnits(units), firstItems(catalogIds)), ...seam }))
  return { name: order.name, about: { ...order.about }, quantity: order.pieces, rows }
}

/** The request body for the backend: the one Calculate sends for the same order (lib/operations toInputs). */
export function quickInputs(order: QuickOrder, units: Units, catalogIds: string[]): Inputs {
  const planned = plannerOrder(order, units, catalogIds)
  return toInputs(planned.name, planned.quantity, planned.rows, planned.about)
}

/** The stitch classes the engine works out, the list Calculate's stitch class offers: the coefficient table's classes
 * and the safety stitches built from them. */
export function stitchClasses(settings: { coefficients?: { rows?: object }, safety?: object }): string[] {
  return [...new Set([...Object.keys(settings.coefficients?.rows ?? {}), ...Object.keys(settings.safety ?? {})])].sort()
}

/** A typed stitch class the engine does not work out. Blank is not one: it is still to be typed. */
export function unknownClass(seam: QuickSeam, classes: string[]) {
  const typed = seam.stitchClass.trim()
  return typed !== '' && !classes.includes(typed)
}

/** The quick check asks for each seam's stitch class and length (the owner's words of Dec 23, 2026: "The tool should be
 * expecting the seam type + seam length"); with both typed and every number readable, the answer can be asked for. A
 * class the engine does not know is still sent, so the engine names it in its own words, as Calculate shows them. */
export function readyToAsk(order: QuickOrder, units: Units, catalogIds: string[]) {
  const planned = plannerOrder(order, units, catalogIds)
  return order.seams.every(seam => seam.stitchClass.trim() !== '') && readyToRun(planned.quantity, planned.rows)
}

// ----------------------------------------------------------------- reading the answer

/** One garment's thread by weight, all thread items together, as Calculate's big number shows it: at the answer's
 * places (five of a pound, three of a gram), as the math view's last line ends on it. */
export function garmentAnswer(items: ItemLine[], units: Units, lang: string) {
  return shown(garmentWeight(items, units), garmentPlaces(units), lang)
}

export interface ItemAnswer {
  item: string
  name: string
  /** The order's weight of this item as shown, and as a number (what the reader sees, for the math's last step). */
  order: string
  orderValue: number
  orderPlaces: number
}

/** The order's weight, all thread items together, at the places Calculate shows it (its answer's second line), and
 * each item's part of it, adding up to it as shown. Every figure is the engine's, rounded only for display. */
export function orderAnswer(items: ItemLine[], units: Units, lang: string) {
  const total = orderWeight(items, units)
  const places = orderPlaces(total, units)
  const weights = items.map(line => (units === 'us' ? line.per_order_lb : line.per_order_g))
  const lines = shownLines(total, weights, places, lang)
  return {
    total: shown(total, places, lang),
    places,
    items: items.map((line, k): ItemAnswer => ({
      item: line.item,
      name: line.color ? `${line.name} (${line.color})` : line.name,
      order: lines[k]!.text,
      orderValue: lines[k]!.value,
      orderPlaces: lines[k]!.places,
    })),
  }
}

/** The backend's own math steps, as the quick check shows them: every step and formula that leads to the weights, with
 * the cones to buy and the cost left to Calculate (the quick check answers in weight; the owner's words of Dec 23,
 * 2026: no cones on it). Nothing is recalculated: steps and formulas are the backend's, as sent. */
export function quickMath(math: MathStepView[]): MathStepView[] {
  return math.filter(step => step.key !== 'cost').map(step => ({
    ...step,
    formulas: step.formulas.filter(f => !f.code.startsWith('cones_') && f.code !== 'total_cones'),
  }))
}
