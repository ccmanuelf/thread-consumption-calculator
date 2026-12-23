import { describe, expect, it } from 'vitest'
import { fromInputs, isBlankOrder, newRow, numberOf, oneRunValue, sampleOrder, toInputs, toOperation, unreadableFields } from '@/lib/operations'

const units = { length: 'in', density: 'SPI', thickness: 'in' }
const items = { needle: 'needle-example', looper: 'looper-example' }

describe('reading what the user typed', () => {
  it('a blank is null, a comma is a decimal point, text is unreadable', () => {
    expect(numberOf('  ')).toBeNull()
    expect(numberOf('2,5')).toBe(2.5)
    expect(numberOf('12')).toBe(12)
    expect(numberOf('abc')).toBeNaN()
  })

  it('a comma followed by exactly three digits could be thousands, so it is unreadable, not 1.2', () => {
    expect(numberOf('1,200')).toBeNaN()
    expect(numberOf('-1,500')).toBeNaN()
    expect(numberOf('1,2,3')).toBeNaN()
    expect(numberOf('1,20')).toBe(1.2)
    expect(numberOf('1,2000')).toBe(1.2)
    expect(numberOf('0,125')).toBe(0.125)
    expect(numberOf('1234,567')).toBe(1234.567)
  })

  it('a row on a special machine sends the machine and no stitch class, and reads back', () => {
    const row = { ...newRow('seam', units, items), machine: 'example-machine', stitchClass: '301', length: '10' }
    const op = toOperation(row) as unknown as Record<string, unknown>
    expect(op.machine).toBe('example-machine')
    expect(op).not.toHaveProperty('stitch_class')
    const back = fromInputs(toInputs('Order', '10', [row]), newRow('seam', units, items))
    expect(back.rows[0].machine).toBe('example-machine')
  })

  it('names the unreadable fields with their row, and leaves blanks to the engine', () => {
    const row = { ...newRow('seam', units, items), length: 'ten', density: '' }
    expect(unreadableFields('x', [row])).toEqual([{ row: 0, field: 'quantity' }, { row: 1, field: 'length' }])
  })
})

describe('rows to operations and back', () => {
  it('a seam leaves blank density and thickness out, so the engine uses and names its defaults', () => {
    const row = { ...newRow('seam', units, items), stitchClass: '301', length: '20', count: '2' }
    expect(toOperation(row)).toEqual({
      kind: 'seam',
      name: undefined,
      stitch_class: '301',
      length: { value: 20, unit: 'in' },
      count: 2,
      needle_item: 'needle-example',
      looper_item: 'looper-example',
    })
  })

  it('a blank length is sent as missing, so the engine stops and names it', () => {
    expect(toOperation(newRow('seam', units, items)).length).toEqual({ value: null, unit: 'in' })
  })

  it('a measured unravel row carries its sample and lengths', () => {
    const row = { ...newRow('seam', units, items), length: '10', path: 'measured' as const, method: 'unravel' as const, sample: '15', needleLength: '19.5', looperLength: '62', sampleUnit: 'cm' }
    expect(toOperation(row).measured).toEqual({
      method: 'unravel',
      sample: { value: 15, unit: 'cm' },
      needle: { value: 19.5, unit: 'cm' },
      looper: { value: 62, unit: 'cm' },
    })
  })

  it('an event row is sent as an event with its count', () => {
    const row = { ...newRow('event', units, items), event: 'button', count: '6' }
    expect(toOperation(row)).toEqual({ kind: 'event', name: undefined, event: 'button', count: 6, needle_item: 'needle-example', looper_item: 'looper-example' })
  })

  it('inputs read back into the same rows', () => {
    const fallback = newRow('seam', units, items)
    const rows = [
      { ...fallback, name: 'Side seam', stitchClass: '504', length: '30', density: '10', path: 'table' as const },
      { ...fallback, path: 'measured' as const, method: 'weighing' as const, length: '5', sewn: '100', needleGrams: '0.4' },
      { ...newRow('event', units, items), event: 'button', count: '4' },
    ]
    const inputs = toInputs('Example order 1', '200', rows)
    const back = fromInputs(inputs, fallback)
    expect(back.name).toBe('Example order 1')
    expect(back.quantity).toBe('200')
    expect(toInputs(back.name, back.quantity, back.rows)).toEqual(inputs)
  })
})

describe('the product the numbers are for', () => {
  const fallback = newRow('seam', units, items)
  it('travels with the order, trimmed, and reads back', () => {
    const about = { product: '  Example jeans, style 1001 ', description: 'Example fabric' }
    const inputs = toInputs('Example order 1', '200', [{ ...fallback, length: '30' }], about)
    expect(inputs.order).toEqual({ name: 'Example order 1', product: 'Example jeans, style 1001', description: 'Example fabric', quantity: 200 })
    expect(fromInputs(inputs, fallback).about).toEqual({ product: 'Example jeans, style 1001', description: 'Example fabric' })
  })

  it('left blank, it is left out of the order and the order still counts as blank', () => {
    expect(toInputs('', '', [fallback]).order).toEqual({ name: undefined, product: undefined, description: undefined, quantity: null })
    expect(isBlankOrder('', '', [fallback])).toBe(true)
    expect(isBlankOrder('', '', [fallback], { product: 'Example jeans', description: '' })).toBe(false)
  })

  it('the sample order carries its own made-up product', () => {
    const sample = sampleOrder(kind => newRow(kind, units, items), [], { order: 'Sample', row: c => c, product: 'Sample jeans', description: 'Made up' })
    expect(sample.about).toEqual({ product: 'Sample jeans', description: 'Made up' })
  })

  it('says so when the catalog no longer holds the sample\'s thread item, and keeps the rows\' own items', () => {
    const missing = sampleOrder(kind => newRow(kind, units, items), ['my-thread'], { order: 'Sample', row: c => c })
    expect(missing.itemMissing).toBe(true)
    expect(missing.rows.every(row => row.needleItem === items.needle)).toBe(true)
    const there = sampleOrder(kind => newRow(kind, units, items), ['spun-polyester-63'], { order: 'Sample', row: c => c })
    expect(there.itemMissing).toBe(false)
    expect(there.rows.every(row => row.needleItem === 'spun-polyester-63')).toBe(true)
  })
})

describe('a one-run change\'s value', () => {
  const settings = { defaults: { stitch_class: { value: '301' }, count: { value: 1 } }, catalog: [{ id: 'needle-example', waste_percent: 15 }] }
  it('stays text where the setting holds text, so a stitch class such as 401 is accepted', () => {
    expect(oneRunValue('defaults.stitch_class.value', ' 401 ', settings)).toBe('401')
  })
  it('is read as a number where the setting holds a number, a list entry found by its id', () => {
    expect(oneRunValue('catalog.needle-example.waste_percent', '20', settings)).toBe(20)
    expect(oneRunValue('defaults.count.value', '2,5', settings)).toBe(2.5)
    expect(oneRunValue('defaults.count.value', '  ', settings)).toBeNull()
  })
})
