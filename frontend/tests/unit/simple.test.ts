import type { ItemLine, MathStepView } from '@/api'
import type { Row } from '@/lib/operations'
import type { QuickOrder, QuickSeam } from '@/lib/simple'
import type { Units } from '@/lib/units'
import { describe, expect, it } from 'vitest'
import en from '@/locales/en.json'
import { newRow, sampleOrder, toInputs } from '@/lib/operations'
import { newSeam, orderAnswer, plannerOrder, quickInputs, quickMath, readyToAsk, sampleQuick, stitchClasses, unknownClass } from '@/lib/simple'
import { entryUnits, orderPlaces, orderWeight, rounded, shown } from '@/lib/units'
import settings from '../../../backend/app/seed_settings.json'

// The quick check sends the very request Calculate sends for the same order (the owner's rule for the simple first
// screen, Dec 23: "figures must not change"). Calculate's request is built here the way a person builds it there: a
// new row for each seam (Calculate's new row: the units switch's entry units and the catalog's first thread items),
// with its stitch class picked, its length and unit typed, and its count, density and thickness typed under Fine-tune
// this seam or left blank; the garments typed as the order quantity.

// A small seeded generator (mulberry32), so every run checks the same orders.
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

const CATALOGS = [settings.catalog.map(i => i.id), ['spun-polyester-63'], ['looper-example', 'spun-polyester-63', 'needle-example']]
const CLASSES = stitchClasses(settings)
const LENGTHS = ['10', '12.5', '50', '100', '0.25', '3,5', '1', '2400', '0.001', ' 36 ']
const QUANTITIES = ['', '1', '2', '12', '250', '1200', '1300', '9999', '1000000', '0.5', '7,5', ' 25 ', '1e3']
const COUNTS = ['', '', '1', '2', '4', '0.5']
const DENSITIES = ['', '', '12', '4', '10', '8,5', '3']
const THICKNESSES = ['', '', '1', '0.05', '2', '0.0394', '1,5']

interface Typed { stitchClass: string, length: string, lengthUnit: string, count: string, density: string, thickness: string }

function generated(next: () => number) {
  const pick = <T>(list: readonly T[]) => list[Math.floor(next() * list.length)]!
  const units = pick(['us', 'metric'] as const)
  const catalogIds = pick(CATALOGS)
  const typed: Typed[] = Array.from({ length: 1 + Math.floor(next() * 8) }, () => {
    // About a third of the seams leave More untouched: every optional field blank.
    const more = next() >= 0.35
    return {
      stitchClass: next() < 0.1 ? ` ${pick(CLASSES)} ` : pick(CLASSES),
      length: pick(LENGTHS),
      lengthUnit: pick(['in', 'cm', 'mm', 'm', 'yd']),
      count: more ? pick(COUNTS) : '',
      density: more ? pick(DENSITIES) : '',
      thickness: more ? pick(THICKNESSES) : '',
    }
  })
  return { units, catalogIds, typed, pieces: pick(QUANTITIES) }
}

// The quick check: a new seam for each, the screen's fields typed in.
function onQuick(o: ReturnType<typeof generated>): QuickOrder {
  const seams = o.typed.map((typed): QuickSeam => ({ ...newSeam(o.units, o.catalogIds), ...typed }))
  return { name: '', about: { product: '', description: '' }, pieces: o.pieces, seams }
}

// Calculate: a new row for each, the same values typed into Calculate's own fields.
function typedIntoCalculate(o: ReturnType<typeof generated>) {
  const rows = o.typed.map((typed) => {
    const row: Row = newRow('seam', entryUnits(o.units), { needle: o.catalogIds[0] ?? '', looper: o.catalogIds[1] ?? o.catalogIds[0] ?? '' })
    Object.assign(row, typed)
    return row
  })
  return toInputs('', o.pieces, rows)
}

describe('the quick check\'s request', () => {
  it('is the one Calculate sends for the same seams and garments, for 240 generated orders', () => {
    const next = random(20261223)
    const seen = { orders: 0, seams: 0, units: new Set<Units>(), lengthUnits: new Set<string>(), classes: new Set<string>(),
      count: 0, density: 0, thickness: 0, blankOptional: 0, pieces: 0, catalogs: new Set<number>() }
    for (let k = 0; k < 240; k++) {
      const o = generated(next)
      const order = onQuick(o)
      const before = JSON.stringify(order)
      const body = quickInputs(order, o.units, o.catalogIds)
      expect(body).toEqual(typedIntoCalculate(o))
      // The order Calculate is filled with ("Open the full planner") sends the same request too.
      const filled = plannerOrder(order, o.units, o.catalogIds)
      expect(toInputs(filled.name, filled.quantity, filled.rows, filled.about)).toEqual(body)
      // The quick check's order itself is never changed.
      expect(JSON.stringify(order)).toBe(before)
      seen.orders++
      seen.units.add(o.units)
      seen.catalogs.add(CATALOGS.indexOf(o.catalogIds))
      seen.pieces += o.pieces.trim() ? 1 : 0
      for (const typed of o.typed) {
        seen.seams++
        seen.lengthUnits.add(typed.lengthUnit)
        seen.classes.add(typed.stitchClass.trim())
        seen.count += typed.count ? 1 : 0
        seen.density += typed.density ? 1 : 0
        seen.thickness += typed.thickness ? 1 : 0
        seen.blankOptional += !typed.count && !typed.density && !typed.thickness ? 1 : 0
      }
    }
    expect(seen.orders).toBe(240)
    // The generator reaches the cases that matter: both unit systems, every length unit, every class the engine
    // knows, optional fields typed and blank, the garments typed and blank, and catalogs of three, one and another order.
    expect([...seen.units].sort()).toEqual(['metric', 'us'])
    expect(seen.lengthUnits.size).toBe(5)
    expect([...seen.classes].sort()).toEqual(CLASSES)
    expect(seen.count).toBeGreaterThan(100)
    expect(seen.density).toBeGreaterThan(100)
    expect(seen.thickness).toBeGreaterThan(100)
    expect(seen.blankOptional).toBeGreaterThan(50)
    expect(seen.pieces).toBeGreaterThan(150)
    expect(240 - seen.pieces).toBeGreaterThan(5)
    expect(seen.catalogs.size).toBe(3)
  })

  it('sends a blank optional field as nothing, so the engine takes the site\'s setting and says so', () => {
    const seam = { ...newSeam('us', ['needle-example', 'looper-example']), stitchClass: '301', length: '20' }
    const body = quickInputs({ name: '', about: { product: '', description: '' }, pieces: '', seams: [seam] }, 'us', ['needle-example', 'looper-example'])
    expect(body).toEqual({
      order: { name: undefined, product: undefined, description: undefined, quantity: null },
      operations: [{ kind: 'seam', name: undefined, stitch_class: '301', length: { value: 20, unit: 'in' }, needle_item: 'needle-example', looper_item: 'looper-example' }],
    })
    const typed = quickInputs({ name: '', about: { product: '', description: '' }, pieces: '300',
      seams: [{ ...seam, count: '2', density: '10', thickness: '1' }] }, 'us', ['needle-example', 'looper-example'])
    expect(typed.operations[0]).toMatchObject({ count: 2, density: { value: 10, unit: 'SPI' }, thickness: { value: 1, unit: 'in' } })
    expect(typed.order.quantity).toBe(300)
    // Under the metric switch, a new seam's units are Calculate's metric entry units.
    expect(newSeam('metric', ['a'])).toMatchObject({ lengthUnit: 'cm', densityUnit: 'st/cm', thicknessUnit: 'mm', needleItem: 'a', looperItem: 'a' })
  })

  it('takes the sample as Calculate loads the sample: its seams, names and thread, quantity blank', () => {
    const words = { order: en.sample.order, row: (c: string) => en.sample.rows[c as keyof typeof en.sample.rows], product: en.sample.product, description: en.sample.description }
    const ids = settings.catalog.map(i => i.id)
    for (const units of ['us', 'metric'] as const) {
      const planner = sampleOrder(kind => newRow(kind, entryUnits(units), { needle: ids[0]!, looper: ids[1]! }), ids, words)
      const quick = sampleQuick(units, ids, words)
      expect(quick.itemMissing).toBe(false)
      expect(quick.order.pieces).toBe('')
      expect(quickInputs(quick.order, units, ids)).toEqual(toInputs(planner.name, planner.quantity, planner.rows, planner.about))
      expect(plannerOrder(quick.order, units, ids).rows).toEqual(planner.rows)
      // Expressed as seams: each its class and length, its density under More; count and thickness blank.
      expect(quick.order.seams.map(s => [s.stitchClass, s.length, s.lengthUnit, s.count, s.density, s.densityUnit, s.thickness]))
        .toEqual(['503', '504', '514', '516'].map(c => [c, '10', 'cm', '', '4', 'st/cm', '']))
    }
    // A catalog without the study's thread: the sample's seams take the catalog's first items, as in Calculate.
    expect(sampleQuick('us', ['needle-example', 'looper-example'], words).itemMissing).toBe(true)
  })
})

describe('what the quick check waits for', () => {
  const ids = ['needle-example', 'looper-example']
  const order = (seams: Partial<QuickSeam>[], pieces = '') => ({ name: '', about: { product: '', description: '' }, pieces,
    seams: seams.map(s => ({ ...newSeam('us', ids), ...s })) })

  it('asks for each seam\'s stitch class and length, and every number readable', () => {
    expect(readyToAsk(order([{ stitchClass: '301', length: '20' }]), 'us', ids)).toBe(true)
    expect(readyToAsk(order([{ stitchClass: '', length: '20' }]), 'us', ids)).toBe(false)
    expect(readyToAsk(order([{ stitchClass: '301', length: '' }]), 'us', ids)).toBe(false)
    expect(readyToAsk(order([{ stitchClass: '301', length: '20' }, { stitchClass: '504', length: '' }]), 'us', ids)).toBe(false)
    expect(readyToAsk(order([{ stitchClass: '301', length: '20', density: 'ten' }]), 'us', ids)).toBe(false)
    expect(readyToAsk(order([{ stitchClass: '301', length: '20' }], '1,200'), 'us', ids)).toBe(false)
    expect(readyToAsk(order([]), 'us', ids)).toBe(false)
  })

  it('knows the classes Calculate offers, and names a typed one the engine does not work out', () => {
    expect(CLASSES).toEqual(['101', '103', '301', '401', '406', '407', '503', '504', '512', '514', '515', '516', '602', '605', '607'])
    const seam = (stitchClass: string) => ({ ...newSeam('us', ids), stitchClass })
    expect(unknownClass(seam('301'), CLASSES)).toBe(false)
    expect(unknownClass(seam(' 516 '), CLASSES)).toBe(false)
    expect(unknownClass(seam(''), CLASSES)).toBe(false)
    expect(unknownClass(seam('302'), CLASSES)).toBe(true)
    expect(unknownClass(seam('lockstitch'), CLASSES)).toBe(true)
    // An unknown class is still sent, so the engine names it in its own words, as Calculate shows them.
    expect(readyToAsk(order([{ stitchClass: '302', length: '20' }]), 'us', ids)).toBe(true)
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
})

describe('the quick check\'s math', () => {
  it('is the backend\'s own steps, with the cones to buy and the cost left to Calculate', () => {
    const f = (code: string) => ({ code, formula: [], values: [], unit: '', value: 1, decimals: 0, exact: 1 })
    const step = (key: string, codes: string[]): MathStepView => ({ key, title: key, ref: '', result: '1', formulas: codes.map(f) })
    const math = [
      step('seam', ['ratio_r1', 'seam_m_r1']),
      step('item', ['garment_m_i1', 'garment_lb_i1', 'order_lb_i1', 'cones_exact_i1', 'cones_up_i1']),
      step('total', ['total_garment_weight', 'total_garment', 'total_cones']),
      step('shown', ['weight_shown_i1', 'total_weight_shown']),
      step('cost', ['cost_m_i1', 'total_cost_cones']),
    ]
    const shownMath = quickMath(math)
    expect(shownMath.map(s => [s.key, s.formulas.map(x => x.code)])).toEqual([
      ['seam', ['ratio_r1', 'seam_m_r1']],
      ['item', ['garment_m_i1', 'garment_lb_i1', 'order_lb_i1']],
      ['total', ['total_garment_weight', 'total_garment']],
      ['shown', ['weight_shown_i1', 'total_weight_shown']],
    ])
    // Each formula kept is the backend's own object, unchanged.
    expect(shownMath[1]!.formulas[0]).toBe(math[1]!.formulas[0])
  })
})
