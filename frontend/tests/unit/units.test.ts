import { describe, expect, it } from 'vitest'
import type { ItemLine } from '@/api'
import { entryUnits, figure, lengthOf, METERS_PER_YARD, perGarment, perOrder, rounded, shown, shownParts } from '@/lib/units'

const line = {
  per_garment_m: 9.144,
  per_garment_yd: 10,
  per_garment_g: 0.25,
  per_garment_lb: 0.000551,
  per_order_m: 914.4,
  per_order_yd: 1000,
  per_order_g: 25,
  per_order_lb: 0.0551,
} as unknown as ItemLine

describe('units', () => {
  it('a yard is 0.9144 m exactly', () => {
    expect(METERS_PER_YARD).toBe(0.9144)
    expect(lengthOf(9.144, 'us')).toEqual({ value: 10, unit: 'yd' })
    expect(lengthOf(9.144, 'metric')).toEqual({ value: 9.144, unit: 'm' })
  })

  it('reads the per-garment and per-order figures the engine computed, never its own conversion', () => {
    expect(perGarment(line, 'us')).toEqual({ length: 10, lengthUnit: 'yd', weight: 0.000551, weightUnit: 'lb' })
    expect(perGarment(line, 'metric')).toEqual({ length: 9.144, lengthUnit: 'm', weight: 0.25, weightUnit: 'g' })
    expect(perOrder(line, 'us')).toEqual({ length: 1000, lengthUnit: 'yd', weight: 0.0551, weightUnit: 'lb' })
    expect(perOrder(line, 'metric')).toEqual({ length: 914.4, lengthUnit: 'm', weight: 25, weightUnit: 'g' })
  })

  it('shows a number with fixed decimals in the reader\'s language', () => {
    expect(shown(1234.5678, 2, 'en')).toBe('1,234.57')
    expect(shown(1234.5678, 2, 'es')).toBe('1,234.57')
    expect(shown(0.5, 3, 'en')).toBe('0.500')
  })

  it('a new operation starts in inches and SPI, or in centimeters and stitches per cm', () => {
    expect(entryUnits('us')).toEqual({ length: 'in', density: 'SPI', thickness: 'in' })
    expect(entryUnits('metric')).toEqual({ length: 'cm', density: 'st/cm', thickness: 'mm' })
  })
})

describe('one rounding rule on every surface', () => {
  it('rounds halves up on the decimal value, as the reports and a spreadsheet do', () => {
    expect(shown(22.985, 2, 'en')).toBe('22.99')
    expect(shown(0.125, 2, 'en')).toBe('0.13')
    expect(shown(1.005, 2, 'en')).toBe('1.01')
    // The value read to 15 significant digits, as the backend's words.rounded: a float's tail beyond them is not read.
    expect(shown(0.10349999999999998, 3, 'en')).toBe('0.104')
    expect(rounded(2.675, 2)).toBe(2.68)
  })
  it('shows parts so they add up to the total as shown, by largest remainder', () => {
    const parts = [0.249449, 0.747551]
    const total = parts[0]! + parts[1]!
    expect(shown(total, 3, 'en')).toBe('0.997')
    expect(shownParts(total, parts, 3)).toEqual([0.249, 0.748])
    // Three parts that each round up pass the total by one unit: the one rounding moved furthest gives it back (a tie
    // goes to the earlier part), as the backend's words.shown_parts does.
    expect(shownParts(0.0156 + 0.0156 + 0.0158, [0.0156, 0.0156, 0.0158], 2)).toEqual([0.01, 0.02, 0.02])
    expect(shownParts(1.5, [1.5], 0)).toEqual([2])
  })
})

describe('a figure too small for its places', () => {
  it('reads in three significant figures, never as zero; a zero and any other figure keep their places', () => {
    expect(figure(0.000316, 3, 'en')).toBe('0.000316')
    expect(figure(0.00031649, 3, 'es')).toBe('0.000316')
    expect(figure(0, 3, 'en')).toBe('0.000')
    expect(figure(0.0349, 3, 'en')).toBe('0.035')
    expect(figure(1234.5, 2, 'en')).toBe('1,234.50')
  })
})
