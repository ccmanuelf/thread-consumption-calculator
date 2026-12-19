// Paste from a spreadsheet: rows copied from Excel, Google Sheets or LibreOffice arrive as text, one row per line
// and one cell per tab. They fill the order lines from the field the cursor is in, or by column names when the first
// row is a header. A value that can't be read is never guessed: it is left empty and flagged for a look.

export interface PasteField {
  key: string
  kind: 'text' | 'number' | 'choice'
  /** For a choice: the allowed values, matched without regard to case. */
  options?: string[]
  /** A number that takes decimals. "8,749" is then ambiguous (thousands or a decimal comma) and is flagged. */
  decimals?: boolean
  /** Header words that name this field, lower case: the label and its common spellings. */
  names: string[]
}

export type PasteProblem =
  | { code: 'notInList', raw: string }
  | { code: 'notNumber', raw: string }
  | { code: 'ambiguous', raw: string }

export type PasteValue = { value: string | number } | { problem: PasteProblem }

export interface PastedRow {
  values: Record<string, string | number>
  problems: Record<string, PasteProblem>
}

export interface PasteResult {
  rows: PastedRow[]
  /** Cells past the last field, left out. */
  extraCells: number
  /** True when the first row was read as a header and matched the columns by name. */
  header: boolean
}

/** A single value pastes as usual; only text with a tab or a line break inside is a paste of rows. */
export function isRowPaste(text: string): boolean {
  return /[\t\n]/.test(text.replace(/\r?\n$/, ''))
}

const units = /\s*(?:yds?|yards?|in|inch(?:es)?|pcs?|pieces?|min|"|%)$/i

export function readValue(field: PasteField, raw: string): PasteValue {
  const value = raw.replace(/\u00A0/g, ' ').trim()
  if (value === '')
    return { value: '' }
  if (field.kind === 'choice') {
    const match = field.options?.find(option => option.toLowerCase() === value.toLowerCase())
    return match ? { value: match } : { problem: { code: 'notInList', raw: value } }
  }
  if (field.kind === 'text')
    return { value }
  const number = value.replace(units, '').replace(/\s/g, '')
  if (/^-?\d+(?:\.\d+)?$/.test(number))
    return { value: Number(number) }
  if (/^-?\d{1,3}(?:,\d{3})+(?:\.\d+)?$/.test(number)) {
    if (field.decimals && /^-?\d{1,3},\d{3}$/.test(number))
      return { problem: { code: 'ambiguous', raw: value } }
    return { value: Number(number.replace(/,/g, '')) }
  }
  if (/^-?\d+,\d+$/.test(number))
    return { value: Number(number.replace(',', '.')) }
  return { problem: { code: 'notNumber', raw: value } }
}

function headerKey(cell: string, fields: PasteField[]): string | null {
  const name = cell.trim().toLowerCase().replace(/\s*\(.*\)$/, '').replace(/[*:]/g, '').trim()
  return fields.find(field => field.names.includes(name))?.key ?? null
}

/**
 * Reads pasted rows. Without a header, the cells fill the fields in order from `startKey`. A first row where two
 * cells or more name fields is a header: the columns are matched by name, and unnamed columns are left out.
 */
export function readRows(text: string, fields: PasteField[], startKey: string): PasteResult {
  const lines = text.replace(/\r/g, '').split('\n')
  while (lines.length && lines.at(-1)!.trim() === '')
    lines.pop()
  let cells = lines.map(line => line.split('\t'))
  const start = Math.max(0, fields.findIndex(field => field.key === startKey))
  let columns: (string | null)[] = fields.slice(start).map(field => field.key)
  let header = false
  if (cells.length) {
    const named = cells[0].map(cell => headerKey(cell, fields))
    if (named.filter(Boolean).length >= 2) {
      columns = named
      cells = cells.slice(1)
      header = true
    }
  }
  let extraCells = 0
  const rows: PastedRow[] = []
  for (const row of cells) {
    if (row.every(cell => cell.trim() === ''))
      continue
    const pasted: PastedRow = { values: {}, problems: {} }
    row.forEach((cell, i) => {
      const key = columns[i]
      if (!key) {
        if (cell.trim() !== '')
          extraCells++
        return
      }
      const read = readValue(fields.find(field => field.key === key)!, cell)
      if ('problem' in read)
        pasted.problems[key] = read.problem
      else
        pasted.values[key] = read.value
    })
    rows.push(pasted)
  }
  return { rows, extraCells, header }
}
