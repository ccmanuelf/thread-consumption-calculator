import { describe, expect, it } from 'vitest'
import en from '@/guide/en.md?raw'
import es from '@/guide/es.md?raw'
import { exampleParts, readGuide, slug, spans, splitGuide } from '@/lib/guide'
import { newSeam, quickInputs } from '@/lib/simple'
import enLocale from '@/locales/en.json'
import esLocale from '@/locales/es.json'
import appSource from '@/App.vue?raw'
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

// The quick check's worked example is written in the screen's own inputs: the garments, and each seam as its stitch
// class and length (and a count when it has one). The backend runs it through the engine (backend/tests/
// test_user_guide.py) and the browser test types it into the screen (e2e quick.spec.ts). Here: the quick check, given
// the example's seams, sends them as the guide reads them, every other value left to the site's settings and the
// thread items a new seam takes.
const KEY = {
  en: { pieces: 'Garments in the order', seam: 'Seam' },
  es: { pieces: 'Prendas en la orden', seam: 'Costura' },
}

function quickExample(md: string, lang: 'en' | 'es') {
  const block = readGuide(md).find(b => b.kind === 'example' && b.lines.some(l => l.startsWith(`${KEY[lang].seam}:`)))
  if (!block || block.kind !== 'example')
    throw new Error('no quick check example')
  const pieces = block.lines.find(l => l.startsWith(`${KEY[lang].pieces}:`))!.slice(KEY[lang].pieces.length + 1).trim()
  const seams = block.lines.filter(l => l.startsWith(`${KEY[lang].seam}:`)).map((l) => {
    const [cls, size] = l.slice(KEY[lang].seam.length + 1).split(';').map(p => p.trim())
    const [length, count] = size!.split('×').map(p => p.trim())
    const [value, unit] = length!.split(' ')
    return { stitchClass: cls!, length: value!, lengthUnit: unit!, count: count ?? '' }
  })
  return { pieces, seams }
}

describe('the quick check\'s worked example', () => {
  for (const [lang, md] of [['en', en], ['es', es]] as const) {
    it(`sends the seams the guide lists, in ${lang}`, () => {
      const example = quickExample(md, lang)
      const ids = settings.catalog.map(i => i.id)
      const seams = example.seams.map(typed => ({ ...newSeam('us', ids), ...typed }))
      const body = quickInputs({ name: '', about: { product: '', description: '' }, pieces: example.pieces, seams }, 'us', ids)
      expect(body.order.quantity).toBe(Number(example.pieces))
      expect(body.operations).toEqual(example.seams.map(seam => ({
        kind: 'seam',
        name: undefined,
        stitch_class: seam.stitchClass,
        length: { value: Number(seam.length), unit: seam.lengthUnit },
        ...(seam.count ? { count: Number(seam.count) } : {}),
        needle_item: ids[0],
        looper_item: ids[1],
      })))
      expect(example.seams.length).toBeGreaterThan(1)
    })
  }
})

// The Spanish guide names every source of a value in the words a Spanish page shows beside the value (es.json ›
// sources), never by its stored English code. A published table shows as "Datos publicados" in the source column and
// by its own title (AMANN, Coats) in the trace, so the guide names both.
describe('the sources, in the Spanish guide', () => {
  const sentence = es.split('\n').find(l => l.startsWith('Junto a cada valor el resultado muestra su fuente'))!
  it('names each source by the label a Spanish page shows', () => {
    expect(sentence).toBeDefined()
    for (const tag of ['default', 'entered', 'table', 'measured', 'mapped', 'derived', 'estimated'] as const)
      expect(sentence).toContain(esLocale.sources[tag])
    expect(sentence).toContain('con el nombre de la tabla')
  })
  it('leaves no source as its English code', () => {
    expect(sentence).toBeDefined()
    expect(sentence).not.toMatch(/\b(default|entered|table|measured|mapped|derived|estimated)\b/)
  })
})

// The English guide names every source of a value in the words an English page shows beside the value (en.json ›
// sources), as the Spanish guide does, never by its stored code.
describe('the sources, in the English guide', () => {
  const sentence = en.split('\n').find(l => l.startsWith('Next to every value the result shows its source'))!
  it('names each source by the label an English page shows', () => {
    expect(sentence).toBeDefined()
    for (const tag of ['default', 'entered', 'table', 'measured', 'mapped', 'derived', 'estimated'] as const)
      expect(sentence).toContain(enLocale.sources[tag])
    expect(sentence).toContain('with the table\'s name')
  })
})

// Every screen the app offers has its place in the guide, in both languages: each tab App.vue draws is named in bold
// by the label the page shows for it, in the guide's own sentence that lists the screens, in the part every role
// reads. A new tab without guide text fails, and so does a tab whose name only shows in bold elsewhere (the guide
// switch's phone label is also "**Guide**").
const TABS_SENTENCE = {
  en: 'The tabs under the app bar are the screens: ',
  es: 'Las pestañas bajo la barra superior son las pantallas: ',
}
describe('every screen is in the guide', () => {
  const tabs = [...appSource.matchAll(/<TabsTrigger[^>]*value="(\w+)"/g)].map(m => m[1]!)
  it('reads the tabs from the app', () => {
    expect(tabs).toEqual(['quick', 'run', 'saved', 'settings', 'accounts', 'guide'])
  })
  for (const [lang, md, locale] of [['en', en, enLocale], ['es', es, esLocale]] as const) {
    it(`names each tab in bold in the sentence that lists the screens, in ${lang}`, () => {
      const line = splitGuide(md).everyone.split('\n').find(l => l.startsWith(TABS_SENTENCE[lang]))
      expect(line).toBeDefined()
      const sentence = line!.slice(0, line!.indexOf('. ') + 1)
      for (const key of tabs)
        expect(sentence, key).toContain(`**${(locale.tabs as Record<string, string>)[key]}**`)
    })
  }
})

describe('the worked examples drawn on the Guide tab', () => {
  const lines = [en, es].flatMap(guide => readGuide(guide).flatMap(block => block.kind === 'example' ? block.lines : []))

  it('gives every example line back unchanged when its parts are joined', () => {
    expect(lines.length).toBeGreaterThan(0)
    for (const line of lines)
      expect(exampleParts(line).map(part => part.text).join('')).toBe(line)
  })

  it('keeps each expected answer\'s value, and each number with its unit, in one part', () => {
    const kept = (line: string) => exampleParts(line).filter(part => part.keep).map(part => part.text)
    expect(kept('Expect per garment with waste: 7.2886 m')).toEqual(['7.2886 m'])
    expect(kept('Esperado conos de looper a comprar: 10')).toEqual(['10'])
    expect(kept('Operation: Seam; 301; 100 in × 1; 10 SPI; 1 mm')).toEqual(['100 in × 1', '10 SPI', '1 mm'])
    expect(kept('Operation: Seam; 401; 100 cm × 1; 12 SPI; 1 mm; unravel 15 cm: needle 19.5 cm, looper 62 cm'))
      .toEqual(['100 cm × 1', '12 SPI', '1 mm', '15 cm', '19.5 cm', '62 cm'])
    expect(kept('Operation: Bottom hem; 602; 100 cm × 1; 12 SPI; 1 mm')).toEqual(['100 cm × 1', '12 SPI', '1 mm'])
    expect(kept('Costura: 504; 25 in × 2')).toEqual(['25 in × 2'])
    expect(kept('Event: belt_loop_bartack × 6')).toEqual(['belt_loop_bartack × 6'])
    expect(kept('Waste: 10 %')).toEqual(['10 %'])
    for (const line of lines.filter(line => /^(?:Expect|Esperado) /.test(line)))
      expect(exampleParts(line).at(-1)).toEqual({ text: line.slice(line.lastIndexOf(': ') + 2), keep: true })
  })

  it('keeps every "×" in one part with the count after it and the length or name before it', () => {
    const marked = lines.filter(line => line.includes('×'))
    expect(marked).toHaveLength(18)
    for (const line of marked) {
      const parts = exampleParts(line)
      for (const part of parts.filter(part => part.text.includes('×')))
        expect(part.keep && /^(?:\d[\d.,]* )?\S+ × \d+$/.test(part.text), `${line}: "${part.text}"`).toBe(true)
      expect(parts.map(part => part.text).join('').split('×').length - 1)
        .toBe(parts.filter(part => part.keep).map(part => part.text).join('').split('×').length - 1)
    }
  })
})
