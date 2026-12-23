import type { ItemLine } from '@/api'
import type { Row } from '@/lib/operations'
import type { Garment, QuickOrder } from '@/lib/simple'
import { describe, expect, it } from 'vitest'
import en from '@/locales/en.json'
import { newRow, sampleOrder, toInputs } from '@/lib/operations'
import { compareOnHand, orderAnswer, plannerOrder, quickInputs, sampleGarment, savedGarment } from '@/lib/simple'
import { entryUnits, orderPlaces, orderWeight, rounded, shown } from '@/lib/units'

// The quick check sends the very request Calculate sends for the same order (the owner's rule for the simple first
// screen, Dec 23: "figures must not change"). Calculate's request is built here the way a person builds it there: the
// garment's rows as Calculate holds them, the fabric thickness typed into each seam's own thickness field where it is
// blank, with the unit picked beside it, and the garments typed as the order quantity.

// A small seeded generator (mulberry32), so every run checks the same 200 orders.
function random(seed: number) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6D2B79F5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const ITEMS = ['needle-example', 'looper-example', 'spun-polyester-63']
const CLASSES = ['', '301', '401', '503', '504', '514', '516', '602', '605']
const QUANTITIES = ['', '1', '2', '12', '250', '1200', '1300', '9999', '1000000', '0.5', '7,5', ' 25 ', '1e3', '0']
const FABRICS = ['', '1', '0.0394', '0.04', '0.8', '1.5', '2', '3,25', '0.001', '12']

function generated(next: () => number, k: number): QuickOrder {
  const pick = <T>(list: T[]) => list[Math.floor(next() * list.length)]!
  const units = pick(['us', 'metric'] as const)
  const rows: Row[] = Array.from({ length: 1 + Math.floor(next() * 7) }, () => {
    const kind = next() < 0.8 ? 'seam' : 'event'
    const row = newRow(kind, entryUnits(units), { needle: pick(ITEMS), looper: pick(ITEMS) })
    if (kind === 'event')
      return { ...row, event: pick(['button', 'buttonhole', 'belt_loop_bartack']), count: pick(['', '1', '6']) }
    const own = next() < 0.3
    return {
      ...row,
      name: pick(['', 'Side seam', 'Hem']),
      stitchClass: pick(CLASSES),
      length: pick(['10', '12.5', '50', '100', '0.25', '3,5']),
      lengthUnit: pick(['in', 'cm', 'mm', 'm', 'yd']),
      count: pick(['', '1', '2', '4']),
      density: pick(['', '12', '4', '10']),
      densityUnit: pick(['SPI', 'st/cm']),
      thickness: own ? pick(['1', '0.05', '2']) : pick(['', '  ']),
      thicknessUnit: pick(['in', 'mm']),
      path: pick(['', '', '', 'table']),
    }
  })
  const garment: Garment = { key: `saved:${k}`, name: pick(['', 'Order A']), about: { product: pick(['', 'Polo, style 22']), description: '' }, rows, sample: false }
  return { garment, pieces: pick(QUANTITIES), fabric: pick(FABRICS), fabricUnit: pick(['in', 'mm']) }
}

// Calculate's request, built as a person builds it there.
function typedIntoCalculate(order: QuickOrder) {
  const rows = order.garment.rows.map(row => ({ ...row }))
  for (const row of rows) {
    if (row.kind === 'seam' && !row.thickness.trim() && order.fabric.trim()) {
      row.thickness = order.fabric
      row.thicknessUnit = order.fabricUnit
    }
  }
  return toInputs(order.garment.name, order.pieces, rows, order.garment.about)
}

describe('the quick check\'s request', () => {
  it('is the one Calculate sends for the same order, for 200 generated orders', () => {
    const next = random(20261223)
    let checked = 0
    let withFabric = 0
    let ownThickness = 0
    for (let k = 0; k < 200; k++) {
      const order = generated(next, k)
      const before = JSON.stringify(order.garment)
      const body = quickInputs(order)
      expect(body).toEqual(typedIntoCalculate(order))
      // The order Calculate is filled with ("Open this order in Calculate") sends the same request too.
      const filled = plannerOrder(order)
      expect(toInputs(filled.name, filled.quantity, filled.rows, filled.about)).toEqual(body)
      // The garment itself is never changed.
      expect(JSON.stringify(order.garment)).toBe(before)
      checked++
      withFabric += order.fabric.trim() ? 1 : 0
      ownThickness += order.garment.rows.some(r => r.kind === 'seam' && r.thickness.trim()) ? 1 : 0
    }
    expect(checked).toBe(200)
    // The generator reaches the cases that matter: fabric typed and blank, seams with a thickness of their own.
    expect(withFabric).toBeGreaterThan(50)
    expect(200 - withFabric).toBeGreaterThan(10)
    expect(ownThickness).toBeGreaterThan(30)
  })

  it('leaves a seam\'s own thickness alone and sends no thickness while the fabric is blank', () => {
    const make = () => newRow('seam', entryUnits('us'), { needle: 'needle-example', looper: 'looper-example' })
    const garment: Garment = { key: 'x', name: '', about: { product: '', description: '' }, sample: false,
      rows: [{ ...make(), length: '10' }, { ...make(), length: '10', thickness: '2', thicknessUnit: 'mm' }] }
    const blank = quickInputs({ garment, pieces: '', fabric: '', fabricUnit: 'mm' })
    expect(blank.operations.map(op => op.thickness)).toEqual([undefined, { value: 2, unit: 'mm' }])
    expect(blank.order.quantity).toBeNull()
    const typed = quickInputs({ garment, pieces: '1200', fabric: '1', fabricUnit: 'mm' })
    expect(typed.operations.map(op => op.thickness)).toEqual([{ value: 1, unit: 'mm' }, { value: 2, unit: 'mm' }])
    expect(typed.order.quantity).toBe(1200)
  })

  it('takes the sample garment as Calculate loads the sample, and a saved garment as Calculate reads it back', () => {
    const make = (kind: Row['kind']) => newRow(kind, entryUnits('us'), { needle: 'needle-example', looper: 'looper-example' })
    const words = { order: en.sample.order, row: (c: string) => en.sample.rows[c as keyof typeof en.sample.rows], product: en.sample.product, description: en.sample.description }
    const ids = ['needle-example', 'looper-example', 'spun-polyester-63']
    const planner = sampleOrder(make, ids, words)
    const garment = sampleGarment(make, ids, words)
    expect(garment.rows).toEqual(planner.rows)
    expect([garment.name, garment.about]).toEqual([planner.name, planner.about])
    // Untouched, the quick check's sample is Calculate's sample, quantity left blank as there.
    expect(quickInputs({ garment, pieces: '', fabric: '', fabricUnit: 'in' })).toEqual(toInputs(planner.name, planner.quantity, planner.rows, planner.about))

    const inputs = toInputs('Order 7', '300', planner.rows, { product: 'Polo', description: 'Blue' })
    const back = savedGarment(7, inputs, make('seam'))
    // Its seams and thread items come back as sent; the saved order's own name and quantity stay with that order.
    expect(back.rows.map(r => [r.stitchClass, r.length, r.lengthUnit, r.density, r.needleItem])).toEqual(planner.rows.map(r => [r.stitchClass, r.length, r.lengthUnit, r.density, r.needleItem]))
    expect(quickInputs({ garment: back, pieces: '', fabric: '', fabricUnit: 'in' }).operations).toEqual(inputs.operations)
    expect([back.name, back.about.product]).toEqual(['', 'Polo'])
  })
})

const item = (id: string, lb: number, g: number, garmentLb = lb / 1000, garmentG = g / 1000) => ({
  item: id, name: id, color: null, per_order_lb: lb, per_order_g: g, per_garment_lb: garmentLb, per_garment_g: garmentG,
}) as unknown as ItemLine

describe('the quick check reads its answer, never works one out', () => {
  it('shows the order\'s weight as Calculate\'s answer does, and its items add up to it as shown', () => {
    const items = [item('a', 1.12966, 512.4), item('b', 0.52345, 237.43)]
    const read = orderAnswer(items, 'us', 'en')
    const total = orderWeight(items, 'us')
    expect(read.total).toBe(shown(total, orderPlaces(total, 'us'), 'en'))
    expect(read.total).toBe('1.65')
    expect(read.items.map(i => i.order)).toEqual(['1.13', '0.52'])
    expect(read.items.reduce((a, i) => a + i.orderValue, 0)).toBeCloseTo(rounded(total, read.places), 9)
    expect(orderAnswer(items, 'metric', 'es').total).toBe('750')
  })

  it('compares the thread on hand with the figure the reader sees, at its places', () => {
    expect(compareOnHand('', 1.13, 2, 'en')).toEqual({ kind: 'blank' })
    expect(compareOnHand('one', 1.13, 2, 'en')).toEqual({ kind: 'unreadable' })
    expect(compareOnHand('-1', 1.13, 2, 'en')).toEqual({ kind: 'unreadable' })
    expect(compareOnHand('1', 1.13, 2, 'en')).toEqual({ kind: 'short', difference: '0.13' })
    expect(compareOnHand('2', 1.13, 2, 'en')).toEqual({ kind: 'enough', difference: '0.87' })
    expect(compareOnHand('1.13', 1.13, 2, 'en')).toEqual({ kind: 'exact', difference: '0.00' })
    expect(compareOnHand('1,5', 1.13, 2, 'es')).toEqual({ kind: 'enough', difference: '0.37' })
    expect(compareOnHand('1200', 1197, 0, 'en')).toEqual({ kind: 'enough', difference: '3' })
  })
})
