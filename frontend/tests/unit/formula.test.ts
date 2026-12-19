import { describe, expect, it } from 'vitest'
import { add, asText, divide, formula, larger, multiply, quantity, roundUp, showNumber, subtract } from '@/lib/formula'

// Rule 16: every group in parentheses, the redundant ones too, and every result worked out from the numbers shown.
describe('a named formula', () => {
  const shift = quantity('Shift, h', 8)
  const operators = quantity('Operators', 10)
  const efficiency = quantity('Efficiency, as a decimal', 0.8)

  it('wraps every name and every group in parentheses, the outer and redundant ones included', () => {
    const f = formula('Team hours per shift', multiply(multiply(shift, operators), efficiency), 4)
    expect(asText(f.formula)).toBe('Team hours per shift = (((Shift, h) × (Operators)) × (Efficiency, as a decimal))')
    expect(asText(f.values)).toBe('= (((8) × (10)) × (0.8)) = 64')
    expect(f.result).toEqual({ label: 'Team hours per shift', value: 64, decimals: 4 })
  })

  it('brackets a numerator and a denominator each, also when one is a single name', () => {
    const f = formula('Shifts needed', divide(divide(quantity('Order minutes', 4500), quantity('60 min per h', 60)), quantity('Team hours per shift', 64)), 6)
    expect(asText(f.formula)).toBe('Shifts needed = (((Order minutes) ÷ (60 min per h)) ÷ (Team hours per shift))')
    expect(asText(f.values)).toBe('= (((4500) ÷ (60)) ÷ (64)) = 1.171875')
  })

  it('works a result out from the inputs as shown, so the chain can be redone by hand', () => {
    // 2/3 is shown as 0.6667, and the next formula uses 0.6667, not 0.666666...
    const third = formula('Share', divide(quantity('A', 2), quantity('B', 3)), 4)
    expect(third.result.value).toBe(0.6667)
    const next = formula('Times three', multiply(third.result, quantity('Three', 3)), 4)
    expect(asText(next.values)).toBe('= ((0.6667) × (3)) = 2.0001')
  })

  it('reads its functions in words and puts their arguments in parentheses too', () => {
    const f = formula('Spreads', roundUp(divide(quantity('Marker repeats', 173), quantity('Max plies', 40))), 0)
    expect(asText(f.formula)).toBe('Spreads = round up of (((Marker repeats) ÷ (Max plies)))')
    expect(asText(f.values)).toBe('= round up of (((173) ÷ (40))) = 5')
    const g = formula('Shifts', larger(quantity('Crew', 1.2), quantity('Plotter', 0.8)), 2)
    expect(asText(g.formula)).toBe('Shifts = larger of ((Crew), (Plotter))')
    expect(g.result.value).toBe(1.2)
  })

  it('adds and subtracts in groups, and a group needs two terms', () => {
    expect(asText(formula('Total', add(quantity('a', 1), quantity('b', 2), quantity('c', 3))).formula)).toBe('Total = ((a) + (b) + (c))')
    expect(formula('Left', subtract(quantity('a', 5), quantity('b', 2))).result.value).toBe(3)
    expect(() => add(quantity('a', 1))).toThrow()
  })

  it('takes its function words in the interface language', () => {
    const f = formula('Turnos', roundUp(quantity('x', 1.2)), 0, undefined, { roundUp: 'redondeo hacia arriba de', larger: 'el mayor de', smaller: 'el menor de' })
    expect(asText(f.formula)).toBe('Turnos = redondeo hacia arriba de ((x))')
  })

  it('shows a number with no trailing zeros and no thousands separator, and a dash for no number', () => {
    expect(showNumber(1540.8, 4)).toBe('1540.8')
    expect(showNumber(5, 2)).toBe('5')
    expect(showNumber(Number.POSITIVE_INFINITY)).toBe('—')
  })
})
