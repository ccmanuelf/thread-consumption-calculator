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

// Numbers are shown with a fixed number of decimals in the reader's language; nothing is rounded before this.
export function shown(value: number, decimals: number, lang: string) {
  return new Intl.NumberFormat(lang === 'es' ? 'es-MX' : 'en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value)
}

// The units a new operation starts with.
export function entryUnits(units: Units) {
  return units === 'us'
    ? { length: 'in', density: 'SPI', thickness: 'in' }
    : { length: 'cm', density: 'st/cm', thickness: 'mm' }
}
