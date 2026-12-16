// The rows of the Run screen, and how they become the engine's operations and back. A blank field is left out, so
// the engine uses the default and says so; a blank required field is sent empty, so the engine names it.

import type { Inputs, Measure, Operation } from '@/api'

export type RatioPath = '' | 'parametric' | 'table' | 'measured'
export type MeasuredMethod = 'ratio' | 'unravel' | 'weighing' | 'library'

export interface Row {
  kind: 'seam' | 'event'
  name: string
  stitchClass: string
  length: string
  lengthUnit: string
  count: string
  density: string
  densityUnit: string
  thickness: string
  thicknessUnit: string
  path: RatioPath
  method: MeasuredMethod
  ratio: string
  sample: string
  sampleUnit: string
  needleLength: string
  looperLength: string
  sewn: string
  sewnUnit: string
  needleGrams: string
  looperGrams: string
  libraryId: string
  event: string
  needleItem: string
  looperItem: string
}

export function newRow(kind: Row['kind'], unitsFor: { length: string, density: string, thickness: string }, items: { needle: string, looper: string }): Row {
  return {
    kind,
    name: '',
    stitchClass: '',
    length: '',
    lengthUnit: unitsFor.length,
    count: '',
    density: '',
    densityUnit: unitsFor.density,
    thickness: '',
    thicknessUnit: unitsFor.thickness,
    path: '',
    method: 'ratio',
    ratio: '',
    sample: '',
    sampleUnit: unitsFor.length,
    needleLength: '',
    looperLength: '',
    sewn: '',
    sewnUnit: unitsFor.length,
    needleGrams: '',
    looperGrams: '',
    libraryId: '',
    event: '',
    needleItem: items.needle,
    looperItem: items.looper,
  }
}

// A number the user typed, or null for a blank or unreadable field. A comma is read as a decimal point.
export function numberOf(text: string): number | null {
  const cleaned = text.trim().replace(',', '.')
  if (!cleaned)
    return null
  const value = Number(cleaned)
  return Number.isFinite(value) ? value : Number.NaN
}

function measure(text: string, unit: string): Measure {
  return { value: numberOf(text), unit }
}

function optional(text: string, unit: string): Measure | undefined {
  return text.trim() ? measure(text, unit) : undefined
}

function measuredOf(row: Row): Record<string, unknown> {
  switch (row.method) {
    case 'ratio':
      return { method: 'ratio', ratio: numberOf(row.ratio) }
    case 'library':
      return { method: 'library', id: row.libraryId }
    case 'unravel':
      return {
        method: 'unravel',
        sample: measure(row.sample, row.sampleUnit),
        ...(row.needleLength.trim() ? { needle: measure(row.needleLength, row.sampleUnit) } : {}),
        ...(row.looperLength.trim() ? { looper: measure(row.looperLength, row.sampleUnit) } : {}),
      }
    case 'weighing':
      return {
        method: 'weighing',
        sewn: measure(row.sewn, row.sewnUnit),
        ...(row.needleGrams.trim() ? { needle_grams: numberOf(row.needleGrams) } : {}),
        ...(row.looperGrams.trim() ? { looper_grams: numberOf(row.looperGrams) } : {}),
      }
  }
}

export function toOperation(row: Row): Operation {
  const items = { needle_item: row.needleItem, looper_item: row.looperItem }
  const count = row.count.trim() ? numberOf(row.count) : undefined
  if (row.kind === 'event') {
    return { kind: 'event', name: row.name.trim() || undefined, event: row.event, ...(count === undefined ? {} : { count }), ...items }
  }
  const op: Operation = {
    kind: 'seam',
    name: row.name.trim() || undefined,
    stitch_class: row.stitchClass.trim() || undefined,
    length: measure(row.length, row.lengthUnit),
    ...(count === undefined ? {} : { count }),
    ...items,
  }
  const density = optional(row.density, row.densityUnit)
  const thickness = optional(row.thickness, row.thicknessUnit)
  if (density)
    op.density = density
  if (thickness)
    op.thickness = thickness
  if (row.path) {
    op.ratio_path = row.path
    if (row.path === 'measured')
      op.measured = measuredOf(row)
  }
  return op
}

export function toInputs(name: string, quantity: string, rows: Row[]): Inputs {
  return {
    order: { name: name.trim() || undefined, quantity: numberOf(quantity) },
    operations: rows.map(toOperation),
  }
}

const text = (value: unknown) => (value === null || value === undefined ? '' : String(value))

export function fromInputs(inputs: Inputs, fallback: Row): { name: string, quantity: string, rows: Row[] } {
  const rows = inputs.operations.map((op) => {
    const row: Row = { ...fallback, kind: op.kind }
    row.name = text(op.name)
    row.count = text(op.count)
    row.needleItem = op.needle_item ?? fallback.needleItem
    row.looperItem = op.looper_item ?? fallback.looperItem
    if (op.kind === 'event') {
      row.event = text(op.event)
      return row
    }
    row.stitchClass = text(op.stitch_class)
    row.length = text(op.length?.value)
    row.lengthUnit = op.length?.unit ?? fallback.lengthUnit
    row.density = text(op.density?.value)
    row.densityUnit = op.density?.unit ?? fallback.densityUnit
    row.thickness = text(op.thickness?.value)
    row.thicknessUnit = op.thickness?.unit ?? fallback.thicknessUnit
    row.path = (op.ratio_path ?? '') as RatioPath
    const m = (op.measured ?? {}) as Record<string, any>
    if (op.ratio_path === 'measured') {
      row.method = m.method ?? 'ratio'
      row.ratio = text(m.ratio)
      row.libraryId = text(m.id)
      row.sample = text(m.sample?.value)
      row.sampleUnit = m.sample?.unit ?? fallback.sampleUnit
      row.needleLength = text(m.needle?.value)
      row.looperLength = text(m.looper?.value)
      row.sewn = text(m.sewn?.value)
      row.sewnUnit = m.sewn?.unit ?? fallback.sewnUnit
      row.needleGrams = text(m.needle_grams)
      row.looperGrams = text(m.looper_grams)
    }
    return row
  })
  return { name: text(inputs.order?.name), quantity: text(inputs.order?.quantity), rows }
}

// Fields with text that is not a number. They are named before anything is sent, so the run never reads them as
// blank.
export function unreadableFields(quantity: string, rows: Row[]): { row: number, field: string }[] {
  const found: { row: number, field: string }[] = []
  const check = (row: number, field: string, value: string) => {
    if (Number.isNaN(numberOf(value)))
      found.push({ row, field })
  }
  check(0, 'quantity', quantity)
  rows.forEach((r, i) => {
    const n = i + 1
    for (const field of ['length', 'count', 'density', 'thickness'] as const)
      check(n, field, r[field])
    if (r.path === 'measured') {
      for (const field of ['ratio', 'sample', 'needleLength', 'looperLength', 'sewn', 'needleGrams', 'looperGrams'] as const)
        check(n, field, r[field])
    }
  })
  return found
}
