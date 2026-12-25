import type { SavedSummary } from '@/api'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h } from 'vue'
import { SAVED_PAGE } from '@/api'
import { i18n } from '@/i18n'
import SavedScreen from '@/screens/SavedScreen.vue'

// The saved list comes in pages, newest first (backend/app/store.py RESULTS_PAGE): while the server says older results
// remain (X-More-Results), a button asks for the next page below the last id shown, and it goes once none remain.

const calls = vi.hoisted(() => ({ before: [] as (number | undefined)[], total: 0 }))
vi.mock('@/api', async (original) => {
  const real = await original<typeof import('@/api')>()
  const row = (id: number): SavedSummary => ({ id, created_at: '2026-12-25T00:00:00+00:00', created_by: 'Solo user', settings_version: 1, order: { name: `Order ${id}`, quantity: 1, quantity_source: 'entered', unit: 'garments' } } as SavedSummary)
  return {
    ...real,
    api: {
      results: vi.fn(async (before?: number) => {
        calls.before.push(before)
        const top = before === undefined ? calls.total : before - 1
        return { rows: Array.from({ length: Math.min(real.SAVED_PAGE, top) }, (_, i) => row(top - i)), more: top > real.SAVED_PAGE }
      }),
    },
  }
})

const wait = () => new Promise(resolve => setTimeout(resolve, 0))
afterEach(() => {
  document.body.innerHTML = ''
  calls.before = []
  i18n.global.locale.value = 'en'
})

async function mount(total: number, lang: 'en' | 'es' = 'en') {
  calls.total = total
  i18n.global.locale.value = lang
  const host = document.createElement('div')
  document.body.append(host)
  createApp({ render: () => h(SavedScreen, { canApprove: false, solo: true }) }).use(i18n).mount(host)
  await wait()
  const ids = () => [...host.querySelectorAll('[data-testid="saved-list"] tbody tr td:first-child')].map(td => Number(td.textContent))
  const button = () => host.querySelector('[data-testid="saved-older"]') as HTMLButtonElement | null
  return { ids, button }
}

describe('the saved list', () => {
  it('pages the backend the same size', () => {
    const store = readFileSync(join(__dirname, '../../../backend/app/store.py'), 'utf8')
    expect(Number(/^RESULTS_PAGE = (\d+)$/m.exec(store)![1])).toBe(SAVED_PAGE)
  })

  it.each([['en', 'Show older results'], ['es', 'Mostrar resultados anteriores']] as const)(
    'shows every result, a page at a time, newest first (%s)', async (lang, words) => {
      const { ids, button } = await mount(120, lang)
      expect(ids()).toEqual(Array.from({ length: 50 }, (_, i) => 120 - i))
      expect(button()!.textContent!.trim()).toBe(words)
      button()!.click()
      await wait()
      expect(calls.before).toEqual([undefined, 71])
      button()!.click()
      await wait()
      expect(ids()).toEqual(Array.from({ length: 120 }, (_, i) => 120 - i))
      expect(button()).toBeNull()
    })

  it.each([50, 100])('shows no button when exactly %i results leave nothing older', async (total) => {
    const { ids, button } = await mount(total)
    expect(ids()).toHaveLength(50)
    if (total === 100) {
      button()!.click()
      await wait()
      expect(ids()).toHaveLength(100)
    }
    expect(button()).toBeNull()
  })

  it('shows no button when the first page is not full', async () => {
    const { ids, button } = await mount(7)
    expect(ids()).toEqual([7, 6, 5, 4, 3, 2, 1])
    expect(button()).toBeNull()
  })
})
