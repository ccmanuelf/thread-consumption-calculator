import type { PasteField } from '@/lib/paste'
import { describe, expect, it } from 'vitest'
import { isRowPaste, readRows, readValue } from '@/lib/paste'

const fields: PasteField[] = [
  { key: 'item', kind: 'text', names: ['item', 'style'] },
  { key: 'color', kind: 'choice', options: ['Navy', 'White'], names: ['color', 'colour'] },
  { key: 'quantity', kind: 'number', names: ['quantity', 'qty'] },
  { key: 'length', kind: 'number', decimals: true, names: ['marker length', 'length'] },
]
const field = (key: string) => fields.find(f => f.key === key)!

describe('paste from a spreadsheet', () => {
  it('treats one value as an ordinary paste, and a tab or a line break as rows', () => {
    expect(isRowPaste('1378')).toBe(false)
    expect(isRowPaste('1378\n')).toBe(false)
    expect(isRowPaste('Shirt\t900')).toBe(true)
    expect(isRowPaste('900\n600')).toBe(true)
  })

  it('fills the fields in order from the one the cursor is in', () => {
    const result = readRows('900\t8.75\n600\t9\n', fields, 'quantity')
    expect(result.header).toBe(false)
    expect(result.rows).toEqual([
      { values: { quantity: 900, length: 8.75 }, problems: {} },
      { values: { quantity: 600, length: 9 }, problems: {} },
    ])
  })

  it('matches columns by name when the first row is a header, and counts cells it left out', () => {
    const result = readRows('Qty\tStyle\tNotes\n1,378\tSweatshirt\trush\n', fields, 'item')
    expect(result.header).toBe(true)
    expect(result.rows).toEqual([{ values: { quantity: 1378, item: 'Sweatshirt' }, problems: {} }])
    expect(result.extraCells).toBe(1)
  })

  it('matches a choice without regard to case, and flags one not in the list', () => {
    expect(readValue(field('color'), 'navy')).toEqual({ value: 'Navy' })
    expect(readValue(field('color'), 'Red')).toEqual({ problem: { code: 'notInList', raw: 'Red' } })
  })

  it('reads the number formats a spreadsheet gives, and never guesses', () => {
    expect(readValue(field('quantity'), '1,378')).toEqual({ value: 1378 })
    expect(readValue(field('length'), '8,75')).toEqual({ value: 8.75 })
    expect(readValue(field('length'), '2 yd')).toEqual({ value: 2 })
    expect(readValue(field('quantity'), '12 pcs')).toEqual({ value: 12 })
    expect(readValue(field('length'), '8,749')).toEqual({ problem: { code: 'ambiguous', raw: '8,749' } })
    expect(readValue(field('quantity'), 'abc')).toEqual({ problem: { code: 'notNumber', raw: 'abc' } })
    expect(readValue(field('quantity'), '  ')).toEqual({ value: '' })
  })

  it('skips empty rows', () => {
    expect(readRows('Shirt\t\tx\n\t\n', fields, 'item').rows).toHaveLength(1)
  })
})
