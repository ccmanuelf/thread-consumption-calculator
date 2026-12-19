// The math view's formulas (visual standard rule 16). A formula is built as a tree, so it can never be written
// without its parentheses: every group is wrapped, the outer one and the redundant ones too, and every name or
// number sits in its own parentheses, so a reader never has to remember operator order.
//
// A result is worked out from the numbers as they are shown (rounded to their decimals), and the next formula uses
// that shown result. So anyone can redo the whole chain by hand, line by line, and land on the same numbers.

export interface Quantity {
  /** Plain-word name, shown on screen. */
  label: string
  value: number
  /** Decimals it is shown with. Leave out for a number shown as it is. */
  decimals?: number
}

export type Operator = '+' | '−' | '×' | '÷'
export type Fn = 'roundUp' | 'larger' | 'smaller'

export type Term =
  | { kind: 'quantity', quantity: Quantity }
  | { kind: 'group', op: Operator, terms: Term[] }
  | { kind: 'fn', fn: Fn, terms: Term[] }

export interface Part {
  type: 'text' | 'name' | 'number'
  text: string
}

export interface Formula {
  /** The result, rounded as shown, ready to feed the next formula. */
  result: Quantity
  unit?: string
  /** "name = formula", as parts the view styles. */
  formula: Part[]
  /** "= the same formula with this run's numbers = result". */
  values: Part[]
}

/** The words for the functions, in the interface language. */
export interface FormulaWords {
  roundUp: string
  larger: string
  smaller: string
}

export const englishWords: FormulaWords = { roundUp: 'round up of', larger: 'larger of', smaller: 'smaller of' }

export function quantity(label: string, value: number, decimals?: number): Quantity {
  return { label, value, decimals }
}

const leaf = (q: Quantity | Term): Term => ('kind' in q ? q : { kind: 'quantity', quantity: q })
const group = (op: Operator, terms: (Quantity | Term)[]): Term => {
  if (terms.length < 2)
    throw new Error(`A ${op} group needs two terms or more`)
  return { kind: 'group', op, terms: terms.map(leaf) }
}

export const add = (...terms: (Quantity | Term)[]) => group('+', terms)
export const subtract = (a: Quantity | Term, b: Quantity | Term) => group('−', [a, b])
export const multiply = (...terms: (Quantity | Term)[]) => group('×', terms)
export const divide = (numerator: Quantity | Term, denominator: Quantity | Term) => group('÷', [numerator, denominator])
export const roundUp = (term: Quantity | Term): Term => ({ kind: 'fn', fn: 'roundUp', terms: [leaf(term)] })
export const larger = (...terms: (Quantity | Term)[]): Term => ({ kind: 'fn', fn: 'larger', terms: terms.map(leaf) })
export const smaller = (...terms: (Quantity | Term)[]): Term => ({ kind: 'fn', fn: 'smaller', terms: terms.map(leaf) })

/** A number as it is shown: rounded to its decimals, no thousands separator, no trailing zeros. */
export function shown(value: number, decimals?: number): number {
  return decimals == null ? value : Number(value.toFixed(decimals))
}

export function showNumber(value: number, decimals?: number): string {
  if (!Number.isFinite(value))
    return '—'
  return String(shown(value, decimals))
}

function evaluate(term: Term): number {
  if (term.kind === 'quantity')
    return shown(term.quantity.value, term.quantity.decimals)
  const values = term.terms.map(evaluate)
  if (term.kind === 'fn') {
    if (term.fn === 'roundUp')
      return Math.ceil(values[0] - 1e-9)
    return term.fn === 'larger' ? Math.max(...values) : Math.min(...values)
  }
  switch (term.op) {
    case '+': return values.reduce((a, b) => a + b)
    case '−': return values.reduce((a, b) => a - b)
    case '×': return values.reduce((a, b) => a * b)
    case '÷': return values.reduce((a, b) => a / b)
  }
}

function render(term: Term, words: FormulaWords, withNumbers: boolean): Part[] {
  if (term.kind === 'quantity') {
    const q = term.quantity
    return [
      { type: 'text', text: '(' },
      withNumbers ? { type: 'number', text: showNumber(q.value, q.decimals) } : { type: 'name', text: q.label },
      { type: 'text', text: ')' },
    ]
  }
  const inner = term.terms.map(t => render(t, words, withNumbers))
  const joiner: Part = { type: 'text', text: term.kind === 'group' ? ` ${term.op} ` : ', ' }
  const joined = inner.flatMap((parts, i) => (i === 0 ? parts : [joiner, ...parts]))
  const open: Part = { type: 'text', text: term.kind === 'fn' ? `${words[term.fn]} (` : '(' }
  return [open, ...joined, { type: 'text', text: ')' }]
}

// Neighbouring text parts are merged, so the view gets fewer, longer pieces.
function merge(parts: Part[]): Part[] {
  return parts.reduce<Part[]>((all, part) => {
    const last = all.at(-1)
    if (last && last.type === 'text' && part.type === 'text')
      last.text += part.text
    else
      all.push({ ...part })
    return all
  }, [])
}

/**
 * A named formula. `decimals` is how the result is shown, and so the value the next formula uses.
 * Example: formula('Plies in all', multiply(pliesPerSpread, spreads), 0) gives
 * "Plies in all = ((Plies per spread) × (Spreads))" and "= ((22) × (8)) = 176".
 */
export function formula(name: string, term: Term, decimals?: number, unit?: string, words: FormulaWords = englishWords): Formula {
  const value = shown(evaluate(term), decimals)
  const result = quantity(name, value, decimals)
  return {
    result,
    unit,
    formula: merge([{ type: 'name', text: name }, { type: 'text', text: ' = ' }, ...render(term, words, false)]),
    values: merge([
      { type: 'text', text: '= ' },
      ...render(term, words, true),
      { type: 'text', text: ' = ' },
      { type: 'number', text: showNumber(value, decimals) },
    ]),
  }
}

/** The formula as plain text, for tests and copying. */
export function asText(parts: Part[]): string {
  return parts.map(part => part.text).join('')
}
