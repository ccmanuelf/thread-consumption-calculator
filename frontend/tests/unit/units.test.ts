import { describe, expect, it } from 'vitest'
import type { ItemLine } from '@/api'
import { entryUnits, lengthOf, METERS_PER_YARD, perGarment, perOrder, shown } from '@/lib/units'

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
