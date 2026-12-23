import { describe, expect, it } from 'vitest'
import en from '@/locales/en.json'
import es from '@/locales/es.json'

function flatten(messages: object, prefix = ''): Record<string, string> {
  return Object.entries(messages).reduce<Record<string, string>>((all, [key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key
    return typeof value === 'string' ? { ...all, [path]: value } : { ...all, ...flatten(value, path) }
  }, {})
}

describe('the language files', () => {
  it('hold the same keys, so no text falls back to English', () => {
    expect(Object.keys(flatten(es)).sort()).toEqual(Object.keys(flatten(en)).sort())
  })

  it('leave no text empty', () => {
    for (const messages of [en, es])
      expect(Object.values(flatten(messages)).filter(text => !text.trim())).toEqual([])
  })
})

describe('the words the owner set (Dec 23)', () => {
  it('sign the page with one short line, with no font or icon list (those stay in the README)', () => {
    expect(en.app.footer).toBe('Made by Manuel Campos for the manufacturing industry')
    expect(es.app.footer).toBe('Hecho por Manuel Campos para la industria manufacturera')
  })

  it('name the roles in Spanish as the embroidery calculator does, never by their English names', () => {
    expect([es.calc.role.reader, es.calc.role.creator, es.calc.role.poweruser, es.calc.role.admin])
      .toEqual(['Lector', 'Creador', 'Usuario avanzado', 'Administrador'])
    expect(es.app.solo).toBe('Modo solo: usted es Administrador')
    const spanish = Object.values(flatten(es)).join('\n')
    expect(spanish).not.toMatch(/PowerUser|\bAdmin\b/)
  })
})
