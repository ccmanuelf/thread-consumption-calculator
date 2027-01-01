// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// An invalid field's edge reaches 3:1 against the field and the panel in both themes (WCAG 1.4.11; the Jan 1 audit
// found the faint warning line at 1.82:1). The rule reads the colors from the design tokens and the rules from the
// styles that mark a field invalid.
const src = (path: string) => readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8')
const tokens = src('src/design-system/tokens.css')
const RULES: [string, RegExp][] = [
  ['src/screens/QuickScreen.vue', /input\.t\[aria-invalid="true"\] \{ border-color: var\(--warning\);/],
]

function block(selector: string): string {
  const start = tokens.indexOf(`${selector} {`)
  return tokens.slice(start, tokens.indexOf('\n}', start))
}
function color(css: string, name: string): string {
  const hit = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(css)
  if (!hit)
    throw new Error(`no --${name}`)
  return hit[1]!
}
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = Number.parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
}
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi! + 0.05) / (lo! + 0.05)
}

describe('an invalid field\'s edge', () => {
  it('uses the warning color in every rule that marks a field invalid', () => {
    for (const [file, rule] of RULES)
      expect(src(file)).toMatch(rule)
  })

  it('reaches 3:1 against the field and the panel, light and dark', () => {
    for (const theme of [':root', '.dark']) {
      const css = block(theme)
      const edge = color(css, 'warning')
      expect(contrast(edge, color(css, 'warning-soft'))).toBeGreaterThanOrEqual(3)
      expect(contrast(edge, color(css, 'card'))).toBeGreaterThanOrEqual(3)
    }
  })
})
