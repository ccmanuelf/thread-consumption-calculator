// The quick check (the first screen): a few inputs a supervisor already knows, turned into the very order the full
// Calculate screen would hold for them, so both screens send the same request and show the same figures. Nothing here
// calculates a figure: the order goes to the same backend route as Calculate's live answer, and the page reads the
// answer from it (tests/unit/simple.test.ts holds the two requests equal for generated orders).

import type { Inputs, ItemLine } from '@/api'
import type { About, Row } from '@/lib/operations'
import type { Units } from '@/lib/units'
import { fromInputs, numberOf, sampleOrder, toInputs } from '@/lib/operations'
import { garmentPlaces, garmentWeight, orderPlaces, orderWeight, rounded, shown, shownLines } from '@/lib/units'

/** A garment: the seams and events one garment takes, as Calculate holds them (the sample, or a saved result's). */
export interface Garment {
  /** 'sample', or 'saved:<id>' for the newest saved result of a product. */
  key: string
  /** The order name Calculate fills in with it: the sample's own; a saved garment starts a new, unnamed order. */
  name: string
  about: About
  rows: Row[]
  sample: boolean
  /** The sample's thread item is not in this catalog, so its rows take the catalog's first items. */
  itemMissing?: boolean
}

/** The sample garment: the sample order Calculate loads (lib/operations sampleOrder), rows, names and thread items
 * alike, so the quick check's sample and Calculate's are one order. */
export function sampleGarment(make: (kind: Row['kind']) => Row, catalogIds: string[],
  words: Parameters<typeof sampleOrder>[2]): Garment {
  const s = sampleOrder(make, catalogIds, words)
  return { key: 'sample', name: s.name, about: s.about, rows: s.rows, sample: true, itemMissing: s.itemMissing }
}

/** A saved result's garment: its seams and events as Calculate reads them back (lib/operations fromInputs), its
 * product and description; its order name and quantity stay with that saved order. */
export function savedGarment(id: number, inputs: Inputs, fallback: Row): Garment {
  const read = fromInputs(inputs, fallback)
  return { key: `saved:${id}`, name: '', about: read.about, rows: read.rows, sample: false }
}

/** What the quick check asks for. Blank fields take the site's settings, as a blank field does in Calculate. */
export interface QuickOrder {
  garment: Garment
  /** Garments in the order: Calculate's order quantity. */
  pieces: string
  /** The fabric's thickness, typed into every seam that has no thickness of its own. */
  fabric: string
  fabricUnit: string
}

/** The order as Calculate holds it once the quick check fills it in: the garment's rows, the fabric thickness in each
 * seam that has none of its own (in Calculate's own field, Fine-tune this seam › Material thickness), and the garments
 * as the order quantity. The garment itself is never changed. */
export function plannerOrder(order: QuickOrder): { name: string, about: About, quantity: string, rows: Row[] } {
  const fabric = order.fabric.trim()
  const rows = order.garment.rows.map(row => (row.kind === 'seam' && fabric && !row.thickness.trim()
    ? { ...row, thickness: order.fabric, thicknessUnit: order.fabricUnit }
    : { ...row }))
  return { name: order.garment.name, about: { ...order.garment.about }, quantity: order.pieces, rows }
}

/** The request body for the backend: the one Calculate sends for the same order (lib/operations toInputs). */
export function quickInputs(order: QuickOrder): Inputs {
  const planned = plannerOrder(order)
  return toInputs(planned.name, planned.quantity, planned.rows, planned.about)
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
  /** The order's weight of this item as shown, and as a number (what the reader sees, for the comparison). */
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

export type OnHand =
  | { kind: 'blank' }
  | { kind: 'unreadable' }
  | { kind: 'enough' | 'short' | 'exact', difference: string }

/** Thread on hand against what the order needs, as the reader sees it: the plain difference of the typed weight and
 * the shown figure, rounded at that figure's places. */
export function compareOnHand(typed: string, need: number, places: number, lang: string): OnHand {
  const have = numberOf(typed)
  if (have === null)
    return { kind: 'blank' }
  if (Number.isNaN(have) || have < 0)
    return { kind: 'unreadable' }
  const difference = rounded(have - need, places)
  if (difference === 0)
    return { kind: 'exact', difference: shown(0, places, lang) }
  return { kind: difference > 0 ? 'enough' : 'short', difference: shown(Math.abs(difference), places, lang) }
}
