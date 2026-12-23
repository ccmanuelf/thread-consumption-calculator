import { describe, expect, it } from 'vitest'
import en from '@/guide/en.md?raw'
import es from '@/guide/es.md?raw'
import type { Row } from '@/lib/operations'
import { readGuide, slug, spans, splitGuide } from '@/lib/guide'
import { newRow } from '@/lib/operations'
import { quickInputs, sampleGarment } from '@/lib/simple'
import { entryUnits } from '@/lib/units'
import enWords from '@/locales/en.json'
import esWords from '@/locales/es.json'
import settings from '../../../backend/app/seed_settings.json'

describe('the guide reader', () => {
  it('reads bold words and inline code as their own spans', () => {
    expect(spans('Use **R** with `A + B`.')).toEqual([
      { kind: 'text', text: 'Use ' },
      { kind: 'bold', text: 'R' },
      { kind: 'text', text: ' with ' },
      { kind: 'code', text: 'A + B' },
      { kind: 'text', text: '.' },
    ])
  })

  it('turns headings into ids without accents', () => {
    expect(slug('Operación y evento')).toBe('operacion-y-evento')
  })

  it('reads a title, sections, paragraphs and example blocks', () => {
    const blocks = readGuide('# T\n\n## One\n\nA line\nwraps.\n\n```example\nx: 1\n```\n')
    expect(blocks).toEqual([
      { kind: 'title', text: 'T' },
      { kind: 'section', text: 'One', id: 'one' },
      { kind: 'paragraph', spans: [{ kind: 'text', text: 'A line wraps.' }] },
      { kind: 'example', lines: ['x: 1'] },
    ])
  })

  it('both guides have the same sections and examples, and no raw HTML', () => {
    const shape = (md: string) => readGuide(md).map(b => b.kind)
    expect(shape(es)).toEqual(shape(en))
    expect(readGuide(en).filter(b => b.kind === 'example')).toHaveLength(6)
    expect(en).not.toMatch(/<[a-z]/i)
    expect(es).not.toMatch(/<[a-z]/i)
  })

  it('keeps the PowerUser and Admin part apart, in both languages', () => {
    for (const md of [en, es]) {
      const parts = splitGuide(md)
      expect(parts.powerUser).toMatch(/^## (For PowerUser and Admin|Para el Usuario avanzado y el Administrador)\n/)
      expect(parts.everyone).not.toMatch(/(PowerUser and Admin|Usuario avanzado y el Administrador)\n/)
      expect(parts.everyone + parts.powerUser).toBe(md)
    }
    expect(splitGuide('# T\n\nNo part.').powerUser).toBe('')
  })
})

// The quick check's worked example names the screen's inputs and the operations they become; the backend runs those
// operations through the engine (backend/tests/test_user_guide.py) and the browser test types the inputs into the
// screen (e2e quick.spec.ts). Here: the quick check, given the example's inputs, sends exactly the example's operations.
const KEY = {
  en: { garment: 'Garment', pieces: 'Garments in the order', fabric: 'Fabric thickness', thread: 'Thread', operation: 'Operation' },
  es: { garment: 'Prenda', pieces: 'Prendas en la orden', fabric: 'Grosor de la tela', thread: 'Hilo', operation: 'Operación' },
}

function quickExample(md: string, lang: 'en' | 'es') {
  const block = readGuide(md).find(b => b.kind === 'example' && b.lines[0]!.startsWith(`${KEY[lang].garment}:`))
  if (!block || block.kind !== 'example')
    throw new Error('no quick check example')
  const value = (key: string) => block.lines.find(l => l.startsWith(`${key}:`))!.slice(key.length + 1).trim()
  const operations = block.lines.filter(l => l.startsWith(`${KEY[lang].operation}:`)).map((l) => {
    const [name, cls, size, density, thickness] = l.slice(KEY[lang].operation.length + 1).split(';').map(p => p.trim())
    const [length, count] = size!.split('×').map(p => p.trim())
    const measure = (text: string) => ({ value: Number(text.split(' ')[0]), unit: text.split(' ')[1] })
    return { name, cls, length: measure(length!), count: Number(count), density: measure(density!), thickness: measure(thickness!) }
  })
  const [fabric, fabricUnit] = value(KEY[lang].fabric).split(' ')
  return { garment: value(KEY[lang].garment), pieces: value(KEY[lang].pieces), fabric: fabric!, fabricUnit: fabricUnit!, thread: value(KEY[lang].thread), operations }
}

describe('the quick check\'s worked example', () => {
  for (const [lang, md, words] of [['en', en, enWords], ['es', es, esWords]] as const) {
    it(`sends the operations the guide lists, in ${lang}`, () => {
      const example = quickExample(md, lang)
      const make = (kind: Row['kind']) => newRow(kind, entryUnits('us'), { needle: 'needle-example', looper: 'looper-example' })
      const garment = sampleGarment(make, settings.catalog.map(i => i.id), {
        order: words.sample.order,
        row: c => words.sample.rows[c as keyof typeof words.sample.rows],
        product: words.sample.product,
        description: words.sample.description,
      })
      // The garment the example picks is the sample, by the name the screen shows it under.
      expect(example.garment).toBe(words.sample.product)
      const body = quickInputs({ garment, pieces: example.pieces, fabric: example.fabric, fabricUnit: example.fabricUnit })
      expect(body.order.quantity).toBe(Number(example.pieces))
      const count = settings.defaults.count.value
      expect(body.operations.map(op => ({
        name: op.name,
        cls: op.stitch_class,
        length: op.length,
        count: op.count ?? count,
        density: op.density,
        thickness: op.thickness,
        items: [op.needle_item, op.looper_item],
      }))).toEqual(example.operations.map(op => ({
        name: op.name,
        cls: op.cls,
        length: op.length,
        count: op.count,
        density: op.density,
        thickness: op.thickness,
        items: [example.thread, example.thread],
      })))
    })
  }
})
