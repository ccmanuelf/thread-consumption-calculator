import type { SavedResult } from '@/api'
import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, nextTick } from 'vue'
import ResultDetails from '@/components/thread/ResultDetails.vue'
import { i18n } from '@/i18n'
import { reveal } from '@/lib/folds'

// The working detail under the answer starts folded (reviewer feedback, Dec 21): the math and the two full tables each
// open with their own button, which says what it does and names its section. Warnings always show, and a ratio waiting
// for this person's approval opens the operations table, so the action starts in view.

function view(path: 'measured' | 'formula'): SavedResult {
  const ratio = { name: 'ratio', value: 2.5, unit: '', source: path === 'measured' ? 'measured' : 'default' }
  const flag = 'measured ratio, used for this run only until a PowerUser or Admin approves it'
  return {
    id: 7,
    math: [{ key: 'thread', title: 'Thread', result: '25 m', formulas: [{ code: 't', formula: [{ type: 'name', text: 'Thread' }, { type: 'op', text: ' = (A) × (B)' }], values: [{ text: '= (10) × (2.5) = ' }, { text: '25' }], unit: 'm' }] }],
    results: {
      order: { name: 'Order', quantity: 10, quantity_source: 'entered', unit: 'garments' },
      operations: [{ row: 1, name: 'Seam', kind: 'seam', stitch_class: '301', path, ratio: 2.5, net_m: 0.25, positions: { needle: 0.125, looper: 0.125 }, items: {}, weighed: false, values: [ratio], flags: path === 'measured' ? [flag] : [], trace: [], basis: null }],
      items: [],
      warnings: path === 'measured' ? [{ row: 1, name: 'Seam', flag }] : [],
      positions_total_m: { needle: 0.125, looper: 0.125, cover: 0 },
      net_per_garment_m: 0.25,
      per_garment_m: 0.25,
      one_run_changes: [],
      settings_differences: [],
    },
  } as unknown as SavedResult
}

afterEach(() => {
  document.body.innerHTML = ''
  i18n.global.locale.value = 'en'
})

function render(v: SavedResult, canApprove = false) {
  const host = document.createElement('div')
  document.body.append(host)
  const app = createApp({ render: () => h(ResultDetails, { view: v, mathId: 'm', canApprove, withExports: false }) }).use(i18n)
  app.mount(host)
  const part = (testid: string) => {
    const section = host.querySelector(`[data-testid="${testid}"]`) as HTMLElement
    const button = section.querySelector('[data-testid="fold-toggle"]') as HTMLButtonElement
    const body = document.getElementById(button.getAttribute('aria-controls')!) as HTMLElement
    return { section, button, body }
  }
  return { app, host, part }
}

describe('the working detail under the answer', () => {
  it('starts folded: the math and both tables, each behind a button that names its section', () => {
    const { part } = render(view('formula'))
    for (const [testid, words, spoken] of [['math', 'Show how this was calculated', null], ['items-section', 'Show', 'Show Thread per item'], ['ops-section', 'Show', 'Show Operations']]) {
      const { button, body } = part(testid!)
      expect(button.getAttribute('aria-expanded')).toBe('false')
      expect(body.style.display).toBe('none')
      expect(button.textContent?.trim()).toBe(words)
      // A screen reader hears the button's words first, then its section's name
      expect(button.getAttribute('aria-label')).toBe(spoken)
    }
    // Folded is not removed: the formulas are on the page, one press away
    expect(part('math').body.textContent).toContain('Thread = (A) × (B)')
  })

  it('opens and closes with its button, and See the math opens the math', async () => {
    const { part } = render(view('formula'))
    const items = part('items-section')
    items.button.click()
    await nextTick()
    expect(items.button.getAttribute('aria-expanded')).toBe('true')
    expect(items.body.style.display).toBe('')
    items.button.click()
    await nextTick()
    expect(items.body.style.display).toBe('none')
    expect(reveal('m')).toBe(true)
    await nextTick()
    expect(part('math').button.getAttribute('aria-expanded')).toBe('true')
  })

  it('keeps every warning in view', () => {
    const { host } = render(view('measured'))
    const warnings = host.querySelector('[data-testid="warnings"]') as HTMLElement
    expect(warnings.textContent).toContain('until a PowerUser or Admin approves it')
    expect(warnings.closest('[style*="display: none"]')).toBeNull()
  })

  it('opens the operations table when a ratio waits for this person to approve it, and not for a person who cannot approve it', async () => {
    const powerUser = render(view('measured'), true)
    await nextTick()
    expect(powerUser.part('ops-section').button.getAttribute('aria-expanded')).toBe('true')
    expect(powerUser.part('ops-section').body.textContent).toContain('Approve')
    powerUser.app.unmount()
    const creator = render(view('measured'), false)
    await nextTick()
    expect(creator.part('ops-section').button.getAttribute('aria-expanded')).toBe('false')
  })
})
