import type { Me } from '@/api'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp } from 'vue'
import App from '@/App.vue'
import { units } from '@/composables/useUnits'
import { i18n } from '@/i18n'
import settings from '../../../backend/app/seed_settings.json'

// The public demo (README › Public demo): the backend's /api/me says demo, and the page shows the owner's demo line
// and its second line on every screen, hides the sign-in parts and Accounts, and says the shared settings change for
// one run only.

const who = vi.hoisted(() => ({ me: null as Me | null }))
vi.mock('@/api', async (original) => {
  const real = await original<typeof import('@/api')>()
  return {
    ...real,
    api: {
      me: vi.fn(async () => who.me),
      settings: vi.fn(async () => ({ version: 1, editable: false, settings, history: [] })),
      lastInputs: vi.fn(async () => ({ inputs: null })),
      results: vi.fn(async () => ({ rows: [], more: false })),
      users: vi.fn(async () => []),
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

async function mount(me: Me, lang: 'en' | 'es') {
  units.value = 'us'
  i18n.global.locale.value = lang
  who.me = me
  const host = document.createElement('div')
  document.body.append(host)
  app = createApp(App)
  app.use(i18n)
  app.mount(host)
  await wait()
  return host
}

const demoMe: Me = { mode: 'solo', user: 'Solo user', role: 'poweruser', needs_admin: false, demo: true }
const tabNames = (host: HTMLElement) => [...host.querySelectorAll('[role="tab"]')].map(tab => tab.textContent?.trim())

describe('the public demo', () => {
  it.each([
    ['en', 'Public demo: nothing is kept. Run and export as many times as you like.',
      'What you type goes to this demo\'s server; other visitors don\'t see it.'],
    ['es', 'Demostración pública: no se guarda nada. Calcule y exporte cuantas veces quiera.',
      'Lo que escriba se envía al servidor de esta demostración; otros visitantes no lo ven.'],
  ] as const)('shows the demo line and its second line in %s, with no Accounts and no sign-in parts', async (lang, line, second) => {
    const host = await mount(demoMe, lang)
    expect(host.querySelector('[data-testid="demo-line"]')!.textContent!.trim()).toBe(line)
    expect(host.querySelector('[data-testid="demo-line-2"]')!.textContent!.trim()).toBe(second)
    expect(tabNames(host)).not.toContain(i18n.global.t('tabs.accounts'))
    expect(tabNames(host)).toContain(i18n.global.t('tabs.run'))
    expect(host.querySelector('[data-testid="who"]')).toBeNull()
    expect([...host.querySelectorAll('button')].some(b => b.textContent === i18n.global.t('app.signOut'))).toBe(false)
    // The settings say the values change for one run only.
    expect(host.textContent).toContain(i18n.global.t('settings.demoReadOnly', { version: 1 }))
  })

  it('shows no demo line when the flag is not there', async () => {
    const host = await mount({ mode: 'solo', user: 'Solo user', role: 'admin', needs_admin: false }, 'en')
    expect(host.querySelector('[data-testid="demo-line"]')).toBeNull()
    expect(host.querySelector('[data-testid="demo-line-2"]')).toBeNull()
    expect(host.querySelector('[data-testid="who"]')!.textContent).toContain(i18n.global.t('app.solo'))
    expect(host.textContent).not.toContain(i18n.global.t('settings.demoReadOnly', { version: 1 }))
  })

  it('shows Accounts to a team Admin outside the demo, so hiding it is the demo\'s doing', async () => {
    const host = await mount({ mode: 'team', user: 'example-admin', role: 'admin', needs_admin: false }, 'en')
    expect(tabNames(host)).toContain(i18n.global.t('tabs.accounts'))
  })
})
