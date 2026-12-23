import { describe, expect, it } from 'vitest'
import en from '@/guide/en.md?raw'
import es from '@/guide/es.md?raw'
import { readGuide, slug, spans, splitGuide } from '@/lib/guide'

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
    expect(readGuide(en).filter(b => b.kind === 'example')).toHaveLength(5)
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
