import { describe, expect, it } from 'vitest'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { mount } from './mount'

// Re-running the shadcn-vue CLI on button or badge restores their filled cobalt defaults. These tests fail if it does,
// so that decision can't be undone silently (rule 1).
describe('default variants', () => {
  it('a Button with no variant is outline, not filled', () => {
    const plain = mount(Button)
    const outline = mount(Button, { variant: 'outline' })
    expect(plain.className).toBe(outline.className)
    expect(plain.classList.contains('border-border-strong')).toBe(true)
    expect(plain.classList.contains('bg-card')).toBe(true)
    expect(plain.classList.contains('bg-primary')).toBe(false)
  })

  it('filled cobalt has to be asked for by name', () => {
    expect(mount(Button, { variant: 'primary' }).classList.contains('bg-primary')).toBe(true)
  })

  it('a Badge with no variant is neutral', () => {
    const plain = mount(Badge)
    expect(plain.classList.contains('bg-muted')).toBe(true)
    expect(plain.classList.contains('text-foreground')).toBe(true)
    expect(plain.className).not.toMatch(/\b(?:bg|text)-(?:primary|destructive|success|warning)/)
  })
})
