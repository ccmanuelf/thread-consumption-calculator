import type { Inputs, Me, SavedResult } from '@/api'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'
import App from '@/App.vue'
import { quick } from '@/composables/useQuickCheck'
import { units } from '@/composables/useUnits'
import { i18n } from '@/i18n'
import settings from '../../../backend/app/seed_settings.json'

// Team mode: one page, one person after another. The quick check keeps its order for the visit (useQuickCheck), so
// signing out has to end that visit: the next person to sign in meets the sample, not the last person's order.

const who = vi.hoisted(() => ({ me: null as Me | null }))
vi.mock('@/api', async (original) => {
  const real = await original<typeof import('@/api')>()
  return {
    ...real,
    api: {
      me: vi.fn(async () => who.me),
      settings: vi.fn(async () => ({ version: 1, editable: false, settings, history: [] })),
      signIn: vi.fn(async () => {
        who.me = { mode: 'team', user: 'example-creator-2', role: 'creator', needs_admin: false }
        return { user: 'example-creator-2', role: 'creator' }
      }),
      signOut: vi.fn(async () => {
        who.me = { mode: 'team', user: null, role: null, needs_admin: false }
        return { status: 'ok' }
      }),
      preview: vi.fn(async (inputs: Inputs) => ({
        id: null, created_at: null, created_by: 'x', settings_version: 1, inputs, one_run_changes: [], math: [],
        results: { order: { name: '', quantity: inputs.order.quantity ?? 1, quantity_source: 'entered', unit: 'garments' },
          operations: [], items: [], warnings: [], positions_total_m: {}, net_per_garment_m: 0, per_garment_m: 0, settings_differences: [], one_run_changes: [] },
      }) as unknown as SavedResult),
      lastInputs: vi.fn(async () => ({ inputs: null })),
      results: vi.fn(async () => ({ rows: [], more: false })),
    },
  }
})

const wait = (ms = 320) => new Promise(resolve => setTimeout(resolve, ms))
let app: ReturnType<typeof createApp> | null = null
afterEach(() => {
  app?.unmount()
  app = null
  document.body.innerHTML = ''
})

describe('signing out in team mode', () => {
  it('brings the quick check back to the sample for the next person', async () => {
    units.value = 'us'
    i18n.global.locale.value = 'en'
    who.me = { mode: 'team', user: 'example-creator-1', role: 'creator', needs_admin: false }
    const host = document.createElement('div')
    document.body.append(host)
    app = createApp(App)
    app.use(i18n)
    app.mount(host)
    await wait()

    // The first person makes the order their own and opens "See how it's figured".
    const pieces = host.querySelector<HTMLInputElement>('#quick-pieces')!
    pieces.value = '480'
    pieces.dispatchEvent(new Event('input'))
    quick.open = true
    await nextTick()
    expect(quick.sample).toBe(false)
    expect(quick.pieces).toBe('480')

    const signOut = [...host.querySelectorAll('button')].find(b => b.textContent === i18n.global.t('app.signOut'))!
    signOut.click()
    await wait()
    expect(host.querySelector('#quick-pieces')).toBeNull()
    expect(quick).toMatchObject({ sample: true, pieces: '', seams: [], open: false })

    // The next person signs in on the same page and meets the sample, untouched.
    const form = host.querySelector('form')!
    for (const input of form.querySelectorAll('input')) {
      input.value = 'x'
      input.dispatchEvent(new Event('input'))
    }
    form.dispatchEvent(new Event('submit'))
    await wait()
    expect(host.querySelector('[data-testid="who"]')!.textContent).toContain('example-creator-2')
    expect(host.querySelector<HTMLInputElement>('#quick-pieces')!.value).toBe('')
    expect(host.textContent).toContain(i18n.global.t('sample.source'))
  })
})
