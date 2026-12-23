// What a result looks like in the chosen units. The engine works in meters; only what is shown is rounded.

import type { ItemLine } from '@/api'

export type Units = 'us' | 'metric'

export const METERS_PER_YARD = 0.9144
export const MM_PER_INCH = 25.4

export function lengthOf(meters: number, units: Units) {
  return units === 'us' ? { value: meters / METERS_PER_YARD, unit: 'yd' } : { value: meters, unit: 'm' }
}

export function perGarment(line: ItemLine, units: Units) {
  return units === 'us'
    ? { length: line.per_garment_yd, lengthUnit: 'yd', weight: line.per_garment_lb, weightUnit: 'lb' }
    : { length: line.per_garment_m, lengthUnit: 'm', weight: line.per_garment_g, weightUnit: 'g' }
}

export function perOrder(line: ItemLine, units: Units) {
  return units === 'us'
    ? { length: line.per_order_yd, lengthUnit: 'yd', weight: line.per_order_lb, weightUnit: 'lb' }
    : { length: line.per_order_m, lengthUnit: 'm', weight: line.per_order_g, weightUnit: 'g' }
}

// Numbers are shown with a fixed number of decimals in the reader's language; nothing is rounded before this. The
// value is read to 15 significant digits and halves round up, as the backend's reports and a spreadsheet round
// (backend/app/words.py), so 22.985 shows 22.99 on every surface.
export function shown(value: number, decimals: number, lang: string) {
  // A figure an older result did not record reads so, never as NaN or a made-up zero.
  if (typeof value !== 'number' || Number.isNaN(value))
    return lang === 'es' ? 'no registrado' : 'not recorded'
  return new Intl.NumberFormat(lang === 'es' ? 'es-MX' : 'en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number.isFinite(value) ? Number(value.toPrecision(15)) : value)
}

/** A figure at its decimals, as `shown`; one that is not zero but would read as zero there reads in three significant
 * figures instead (0.000316 cones, not 0.000), as every export shows it (backend exports._num). Display only. */
export function figure(value: number, decimals: number, lang: string) {
  if (typeof value === 'number' && Number.isFinite(value) && value !== 0 && rounded(value, decimals) === 0)
    return shown(value, 2 - Math.floor(Math.log10(Math.abs(value))), lang)
  return shown(value, decimals, lang)
}

/** A value rounded to its decimals by the same rule as `shown`. */
export function rounded(value: number, decimals: number) {
  return Number(shown(value, decimals, 'en').replace(/,/g, ''))
}

/** Parts of a total, shown so they add up to the total as shown: each part rounded, and the units in the last decimal
 * the rounded parts miss go one each to the parts whose rounding moved them furthest the other way (largest
 * remainder, ties to the earlier part), the reports' rule (backend words.shown_parts). Only what is shown changes. */
export function shownParts(total: number, parts: number[], decimals: number) {
  const step = 10 ** -decimals
  const out = parts.map(p => rounded(p, decimals))
  const missing = Math.round((rounded(total, decimals) - out.reduce((a, b) => a + b, 0)) / step)
  const sign = missing > 0 ? 1 : -1
  const order = parts.map((_, k) => k).sort((a, b) => ((parts[b]! - out[b]!) - (parts[a]! - out[a]!)) * sign || a - b)
  for (const k of order.slice(0, Math.abs(missing)))
    out[k] = Number((out[k]! + sign * step).toFixed(decimals))
  return out
}

// The units a new operation starts with.
export function entryUnits(units: Units) {
  return units === 'us'
    ? { length: 'in', density: 'SPI', thickness: 'in' }
    : { length: 'cm', density: 'st/cm', thickness: 'mm' }
}

// ----------------------------------------------------------------- the answer's weights
// The planner's answer card and the quick check read these from the same functions, so a figure both show comes from
// one calculation: the engine's figures, added over the thread items and rounded only for display.

/** A garment's thread weight reads in five decimals of a pound or three of a gram (a garment takes a few
 * thousandths of a pound). */
export function garmentPlaces(units: Units) {
  return units === 'us' ? 5 : 3
}

export function weightUnit(units: Units) {
  return units === 'us' ? 'lb' : 'g'
}

/** One garment's thread by weight, all thread items together, as the engine worked out each item. */
export function garmentWeight(items: ItemLine[], units: Units) {
  return items.reduce((sum, line) => sum + (units === 'us' ? line.per_garment_lb : line.per_garment_g), 0)
}

/** The order's thread by weight, all thread items together, as the engine worked out each item. */
export function orderWeight(items: ItemLine[], units: Units) {
  return items.reduce((sum, line) => sum + (units === 'us' ? line.per_order_lb : line.per_order_g), 0)
}

/** The places an order's weight reads in: three significant figures, never fewer places than pounds' 2 or grams' 0
 * and never more than the per-garment figure (2.64 lb or 1,197 g for an order, 0.00220 lb or 3.46 g for one
 * garment). */
export function orderPlaces(weight: number, units: Units) {
  const least = units === 'us' ? 2 : 0
  if (!(weight > 0))
    return least
  return Math.min(garmentPlaces(units), Math.max(least, 2 - Math.floor(Math.log10(weight))))
}

/** Parts of a total as the page shows them: each at the total's places, adding up to the total as shown
 * (shownParts); a part that is not zero but would read as zero reads in three significant figures instead, as the
 * reports show it (exports._part). `value` is the number as shown, for a comparison made on what the reader sees. */
export function shownLines(total: number, parts: number[], places: number, lang: string) {
  const cut = shownParts(total, parts, places)
  return parts.map((part, k) => {
    if (cut[k] !== 0 || part === 0)
      return { text: shown(cut[k]!, places, lang), value: cut[k]!, places }
    // As figure(): its own places where it does not round to zero there, else three significant figures.
    const own = rounded(part, places) !== 0 ? places : 2 - Math.floor(Math.log10(Math.abs(part)))
    return { text: figure(part, places, lang), value: rounded(part, own), places: own }
  })
}

const PER: Record<string, number> = { 'SPI': 1 / 25.4, 'st/cm': 1 / 10, 'in': 25.4, 'mm': 1 }

/** A default density or thickness as a blank field's hint, in the unit the field has picked: a default already in that
 * unit shows as stored; a converted one shows three significant figures, so it is the one the calculation uses (1 mm
 * reads 0.0394 in, not 0.04). Each unit's factor is to millimetres: stitches per mm for a density, mm for a
 * thickness. */
export function defaultInUnit(entry: { value?: unknown, unit?: string } | undefined, unit: string, lang: string) {
  const value = Number(entry?.value)
  if (!entry || Number.isNaN(value) || !(entry.unit! in PER) || !(unit in PER))
    return `${entry?.value ?? ''} ${entry?.unit ?? ''}`.trim()
  const converted = entry.unit === unit ? value : Number((value * PER[entry.unit!]! / PER[unit]!).toPrecision(3))
  return `${converted.toLocaleString(lang === 'es' ? 'es-MX' : 'en-US', { maximumFractionDigits: 6 })} ${unit}`
}
