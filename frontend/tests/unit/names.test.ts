import { describe, expect, it } from 'vitest'
import { changeName, className, defaultName, pathName, settingTargets, sourceName, targetOf } from '@/lib/names'
import en from '@/locales/en.json'
import es from '@/locales/es.json'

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

  it('names where a value came from in words, in both languages, and leaves an unknown one as it is', () => {
    expect(sourceName('table', t, te)).toBe('Published data')
    expect(sourceName('entered', t, te)).toBe('Entered')
    expect(sourceName('mapped', t, te)).toBe('Mapped to the nearest class')
    expect(sourceName('derived', t, te)).toBe('Derived')
    expect(sourceName('somewhere', t, te)).toBe('somewhere')
    const esLookup = (key: string): unknown => key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], es)
    expect(sourceName('table', key => String(esLookup(key)), key => typeof esLookup(key) === 'string')).toBe('Datos publicados')
  })

  it('names a ratio path in words, and leaves an unknown one as it is', () => {
    expect(pathName('parametric', t, te)).toBe('Calculated from the stitch')
    // An event row's ratio comes from the event library, and reads so (it showed the bare code before Dec 23).
    expect(pathName('event', t, te)).toBe('Event library')
    expect(pathName('other', t, te)).toBe('other')
  })

  it('lists the settings a one-run change can name in two short steps, with prices only for those who see them', () => {
    const settings = {
      defaults: { waste_percent: { value: 15, unit: '%' }, count: { value: 1 } },
      catalog: [{ id: 'needle-example', name: 'Example needle thread' }],
      events: [{ id: 'button', name: 'Button' }],
    }
    const targets = settingTargets(settings, t, te, false)
    expect(targets).toContainEqual({ value: 'defaults.waste_percent.value', label: 'Waste on a new thread item (%)', fields: [] })
    const needle = targets.find(o => o.value === 'catalog.needle-example')!
    expect(needle.label).toBe('Example needle thread')
    expect(needle.fields).toContainEqual({ value: 'catalog.needle-example.waste_percent', label: 'waste %' })
    expect(needle.fields.some(f => f.value.endsWith('cone_price'))).toBe(false)
    expect(targets.find(o => o.value === 'events.button')!.fields).toEqual([{ value: 'events.button.value_m', label: 'thread per event (m)' }])
    const priced = settingTargets(settings, t, te, true).find(o => o.value === 'catalog.needle-example')!
    expect(priced.fields.some(f => f.value === 'catalog.needle-example.cone_price')).toBe(true)
    expect(targetOf('catalog.needle-example.tex')).toBe('catalog.needle-example')
    expect(targetOf('defaults.count.value')).toBe('defaults.count.value')
  })

  it('names a default in words with its unit, and an unknown key readably', () => {
    expect(defaultName('count', undefined, t, te)).toBe('Count per garment')
    expect(defaultName('new_key', 'mm', t, te)).toBe('new key (mm)')
  })
})

describe('changed settings in plain words', () => {
  it('names a run\'s changed setting as the one-run list does, and leaves an unknown path as it is', () => {
    const items = { 'needle-example': 'Example needle thread' }
    expect(changeName('catalog.needle-example.waste_percent', items, t, te)).toBe('Example needle thread: waste %')
    expect(changeName('catalog.other-thread.tex', items, t, te)).toBe('other-thread: tex (grams per 1,000 m)')
    expect(changeName('defaults.order_quantity.value', items, t, te)).toBe(t('settings.default.order_quantity'))
    expect(changeName('coefficients.rows.301.A', items, t, te)).toBe('Ratio coefficients › rows › 301 › A')
    expect(changeName('catalog.needle-example.color', items, t, te)).toBe('Thread catalog › Example needle thread › color')
    expect(changeName('unknown.path', items, t, te)).toBe('unknown.path')
    expect(changeName('events.button.value_m', { button: 'Button' }, t, te)).toBe('Button: thread per event (m)')
  })

  it('a default\'s unit reads in Spanish in the Spanish list', () => {
    const lookupEs = (key: string): unknown => key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], es)
    const teEs = (key: string) => typeof lookupEs(key) === 'string'
    const tEs = (key: string) => String(lookupEs(key))
    expect(defaultName('order_quantity', 'garments', tEs, teEs)).toBe(`${tEs('settings.default.order_quantity')} (prendas)`)
    expect(defaultName('count', 'per garment', tEs, teEs)).toContain('(por prenda)')
    expect(defaultName('thickness', 'in', tEs, teEs)).toContain('(in)')
    // A path typed under "Another setting" reads in Spanish all the way through
    expect(changeName('coefficients.rows.301.A', {}, tEs, teEs)).toBe('Coeficientes de razón › filas › 301 › A')
  })
})

describe('stored names on the Spanish page', () => {
  it('reads the name a run gives an unnamed row in Spanish, and a typed or shipped name as the map says', async () => {
    const { shippedName } = await import('@/lib/shipped')
    expect(shippedName('Operation 3', 'es')).toBe('Operación 3')
    expect(shippedName('Operation 3', 'en')).toBe('Operation 3')
    expect(shippedName('Operation 3b', 'es')).toBe('Operation 3b')
    expect(shippedName('Hem by weighing', 'es')).toBe('Hem by weighing')
  })
})

describe('the sample and the solo user on the Spanish page (sweep, Dec 23)', () => {
  it('reads the shipped sample words and the solo user in Spanish, and leaves typed text and names as they are', async () => {
    const { personName, sampleText } = await import('@/lib/shipped')
    expect(sampleText(en.sample.rows['516'], 'es')).toBe(es.sample.rows['516'])
    expect(sampleText(en.sample.description, 'es')).toBe(es.sample.description)
    expect(sampleText(en.sample.description, 'en')).toBe(en.sample.description)
    expect(sampleText('Made-up product for the sample: over-edge and safety-stitch seams on denim', 'es')).toBe(es.sample.description)
    expect(sampleText('Back seam', 'es')).toBe('Back seam')
    expect(personName('Solo user', 'es', true)).toBe('Usuario del modo solo')
    expect(personName('Solo user', 'en', true)).toBe('Solo user')
    expect(personName('ana', 'es', true)).toBe('ana')
    // In team mode an account a person named "Solo user" reads as named.
    expect(personName('Solo user', 'es', false)).toBe('Solo user')
  })
})
