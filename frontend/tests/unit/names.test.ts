import { describe, expect, it } from 'vitest'
import { className, defaultName, pathName, settingOptions } from '@/lib/names'
import en from '@/locales/en.json'

// A minimal t/te over the English file, enough for the plain names.
function lookup(key: string): unknown {
  return key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], en)
}
const te = (key: string) => typeof lookup(key) === 'string'
const t = (key: string, values: Record<string, unknown> = {}) =>
  String(lookup(key)).replace(/\{(\w+)\}/g, (_, name: string) => String(values[name]))

describe('plain names for codes', () => {
  it('names a stitch class with its code beside it, and leaves an unknown code as it is', () => {
    expect(className('514', t, te)).toBe('Over-edge, 4 threads (514)')
    expect(className('999', t, te)).toBe('999')
  })

  it('names a ratio path in words, and leaves an unknown one as it is', () => {
    expect(pathName('parametric', t, te)).toBe('Calculated from the stitch')
    expect(pathName('event', t, te)).toBe('event')
  })

  it('lists the settings a one-run change can name, by plain name, with prices only for those who see them', () => {
    const settings = {
      defaults: { waste_percent: { value: 15, unit: '%' }, count: { value: 1 } },
      catalog: [{ id: 'needle-example', name: 'Example needle thread' }],
      events: [{ id: 'button', name: 'Button' }],
    }
    const options = settingOptions(settings, t, te, false)
    expect(options).toContainEqual({ value: 'defaults.waste_percent.value', label: 'Waste on a new thread item (%)' })
    expect(options).toContainEqual({ value: 'catalog.needle-example.waste_percent', label: 'Example needle thread: waste %' })
    expect(options).toContainEqual({ value: 'events.button.value_m', label: 'Button: thread per event (m)' })
    expect(options.some(o => o.value.endsWith('cone_price'))).toBe(false)
    expect(settingOptions(settings, t, te, true).some(o => o.value === 'catalog.needle-example.cone_price')).toBe(true)
  })

  it('names a default in words with its unit, and an unknown key readably', () => {
    expect(defaultName('count', undefined, t, te)).toBe('Count per garment')
    expect(defaultName('new_key', 'mm', t, te)).toBe('new key (mm)')
  })
})
