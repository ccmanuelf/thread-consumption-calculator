// The rows of the Run screen, and how they become the engine's operations and back. A blank field is left out, so
// the engine uses the default and says so; a blank required field is sent empty, so the engine names it.

import type { Inputs, Measure, Operation } from '@/api'

/** What the numbers are for: the product or style, and a line describing it. Optional, never calculated with. */
export interface About { product: string, description: string }

export type RatioPath = '' | 'parametric' | 'table' | 'measured'
export type MeasuredMethod = 'ratio' | 'unravel' | 'weighing' | 'library'

export interface Row {
  kind: 'seam' | 'event'
  name: string
  machine: string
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
    machine: '',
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

// A number the user typed: null for a blank field, NaN for an unreadable one. A comma is read as a decimal point,
// except a comma followed by exactly three digits ("1,200"), which could be a thousands separator: that is
// unreadable, so the page names the field instead of guessing 1.2 or 1200.
export function numberOf(text: string): number | null {
  const trimmed = text.trim()
  if (!trimmed)
    return null
  if (/^[+-]?[1-9]\d{0,2},\d{3}$/.test(trimmed))
    return Number.NaN
  const cleaned = trimmed.replace(',', '.')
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
    // A special machine is mapped to its stitch class by the engine, so the class is not sent beside it.
    ...(row.machine ? { machine: row.machine } : { stitch_class: row.stitchClass.trim() || undefined }),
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

export function toInputs(name: string, quantity: string, rows: Row[], about: About = { product: '', description: '' }): Inputs {
  return {
    order: {
      name: name.trim() || undefined,
      product: about.product.trim() || undefined,
      description: about.description.trim() || undefined,
      quantity: numberOf(quantity),
    },
    operations: rows.map(toOperation),
  }
}

const text = (value: unknown) => (value === null || value === undefined ? '' : String(value))

export function fromInputs(inputs: Inputs, fallback: Row): { name: string, quantity: string, rows: Row[], about: About } {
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
    row.machine = text(op.machine)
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
  const about = { product: text(inputs.order?.product), description: text(inputs.order?.description) }
  return { name: text(inputs.order?.name), quantity: text(inputs.order?.quantity), rows, about }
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

// ----------------------------------------------------------------- the sample order and the minimal inputs

/** The thread item the published-study sample is sewn with; any other catalog keeps the first items. */
export const SAMPLE_ITEM = 'spun-polyester-63'

/** The sample order a new person meets (visual standard rule 15): the over-edge and safety-stitch seams of a published
 * study on denim, each 10 cm at 4 stitches per cm, sewn with a 63.5 tex spun polyester thread. Thickness and count are
 * left blank, so they take the defaults and the result says so. */
export const SAMPLE_CLASSES = ['503', '504', '514', '516'] as const

// On a catalog that no longer holds the sample's thread item, the sample keeps the rows' own first items (the ones a
// new row takes) and says so (`itemMissing`); the item is never added to the catalog.
export function sampleOrder(make: (kind: Row['kind']) => Row, catalogIds: string[],
  words: { order: string, row: (stitchClass: string) => string, product?: string, description?: string }):
  { name: string, quantity: string, rows: Row[], about: About, itemMissing: boolean } {
  const item = catalogIds.includes(SAMPLE_ITEM) ? SAMPLE_ITEM : ''
  const rows = SAMPLE_CLASSES.map((stitchClass) => {
    const name = words.row(stitchClass)
    const row = make('seam')
    Object.assign(row, { name, stitchClass, length: '10', lengthUnit: 'cm', density: '4', densityUnit: 'st/cm' })
    if (item)
      Object.assign(row, { needleItem: item, looperItem: item })
    return row
  })
  return { name: words.order, quantity: '', rows, about: { product: words.product ?? '', description: words.description ?? '' }, itemMissing: !item }
}

/** The one input a seam cannot run without: its length. Every other field falls back to a default the result names. */
export function missingLength(rows: Row[]): number {
  return rows.findIndex(row => row.kind === 'seam' && row.length.trim() === '')
}

/** Every seam has a length and every typed number reads as a number: the live answer can be worked out. */
export function readyToRun(quantity: string, rows: Row[]): boolean {
  return rows.length > 0 && missingLength(rows) === -1 && unreadableFields(quantity, rows).length === 0
}

/** Nothing typed yet: no name, no quantity, no row with anything in it but its defaults. */
export function isBlankOrder(name: string, quantity: string, rows: Row[], about: About = { product: '', description: '' }): boolean {
  return !name.trim() && !quantity.trim() && !about.product.trim() && !about.description.trim()
    && rows.every(row => row.kind === 'seam' && !row.name.trim() && !row.length.trim() && !row.count.trim()
      && !row.density.trim() && !row.thickness.trim() && !row.stitchClass && !row.machine)
}

/** The setting a one-run change names, read from the settings by its path; a list is searched by each entry's id. */
export function settingAt(settings: unknown, path: string): unknown {
  let node: unknown = settings
  for (const part of path.split('.')) {
    if (Array.isArray(node))
      node = node.find(entry => (entry as { id?: unknown })?.id === part)
    else if (node && typeof node === 'object')
      node = (node as Record<string, unknown>)[part]
    else
      return undefined
  }
  return node
}

/** A one-run change's value as the setting holds it: text stays text (a stitch class such as 401), a number is read
 * as a number, and a blank sends nothing. */
export function oneRunValue(path: string, typed: string, settings: unknown): string | number | null {
  const text = typed.trim()
  if (!text)
    return null
  if (typeof settingAt(settings, path) === 'string')
    return text
  const value = numberOf(text)
  return value === null || Number.isNaN(value) ? text : value
}

