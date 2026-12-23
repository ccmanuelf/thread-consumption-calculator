import type { SavedResult } from '@/api'
import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, nextTick } from 'vue'
import ResultDetails from '@/components/thread/ResultDetails.vue'
import { i18n } from '@/i18n'

// Sweep, Dec 23: on the Spanish page a one-run change to an event read "Button: hilo por evento" (the event's stored
// English name inside a Spanish label), and an exact cone count of 0.000316 read 0.000.

const line = { item: 'needle-example', name: 'Hilo de aguja de ejemplo', tex: 27, color: null, waste_percent: 15, cone_length_m: 5000,
  net_m: 1.37, weighed_m: 0, per_garment_m: 1.58, per_garment_yd: 1.73, per_garment_g: 0.0426, per_garment_lb: 0.0000939,
  per_order_m: 1.58, per_order_yd: 1.73, per_order_g: 0.0426, per_order_lb: 0.0000939, cones_exact: 0.000316, cones_to_buy: 1,
  source: 'entered' }

function view(): SavedResult {
  return {
    id: 2,
    math: [],
    results: {
      order: { name: '', quantity: 1, quantity_source: 'entered', unit: 'garments' },
      operations: [{ row: 1, name: 'Botón', kind: 'event', stitch_class: null, path: 'event', ratio: null, net_m: 0.22, positions: { needle: 0.22 }, items: {}, weighed: false,
        values: [{ name: 'event', value: 'Button', shown: 'Botón', unit: '', source: 'list' }], flags: [], trace: [], basis: { event: 'button' } }],
      items: [line],
      warnings: [],
      positions_total_m: { needle: 0.22, looper: 0, cover: 0 },
      net_per_garment_m: 0.22,
      per_garment_m: 0.22,
      one_run_changes: [{ path: 'events.button.value_m', value: 0.3 }],
      settings_differences: [{ path: 'events.button.value_m', default: 0.22, used: 0.3 }],
      setting_names: { button: 'Botón' },
    },
  } as unknown as SavedResult
}

afterEach(() => {
  document.body.innerHTML = ''
  i18n.global.locale.value = 'en'
})

describe('a saved result on the Spanish page', () => {
  it('names a changed event by its Spanish name, and shows a tiny exact cone count in three significant figures', async () => {
    i18n.global.locale.value = 'es'
    const host = document.createElement('div')
    document.body.append(host)
    createApp({ render: () => h(ResultDetails, { view: view(), mathId: 'm', canApprove: false, withExports: false }) }).use(i18n).mount(host)
    await nextTick()
    const text = host.textContent ?? ''
    expect(text).toContain('Botón: hilo por evento (m)')
    expect(text).not.toContain('Button')
    const cells = [...host.querySelectorAll('tr[data-item="needle-example"] td')].map(td => td.textContent?.trim())
    expect(cells).toContain('0.000316')
    expect(cells).not.toContain('0.000')
  })
})

describe('a per-order weight too small for its four places', () => {
  it('reads in three significant figures in the full item table and on the item tile, never as 0.0000', async () => {
    const { default: ItemsPanel } = await import('@/components/thread/ItemsPanel.vue')
    const { units } = await import('@/composables/useUnits')
    units.value = 'us'
    const tiny = { ...view(), results: { ...view().results, items: [{ ...line, per_order_lb: 0.0000312 }] } } as SavedResult
    const host = document.createElement('div')
    document.body.append(host)
    createApp({ render: () => h('div', [h(ResultDetails, { view: tiny, mathId: 'm', canApprove: false, withExports: false }),
      h(ItemsPanel, { view: tiny })]) }).use(i18n).mount(host)
    await nextTick()
    const table = host.querySelector('tr[data-item="needle-example"] td[data-col="per-order"]')?.textContent ?? ''
    const tile = host.querySelector('li[data-item="needle-example"]')?.textContent ?? ''
    for (const text of [table, tile]) {
      expect(text).toContain('0.0000312 lb')
      expect(text).not.toContain('0.0000 lb')
    }
  })
})

describe('an item line on the answer tile too small for its places', () => {
  it('reads in three significant figures, as the PDF\'s item line, while the other lines keep their places', async () => {
    const { default: ThreadAnswer } = await import('@/components/thread/ThreadAnswer.vue')
    const { units } = await import('@/composables/useUnits')
    units.value = 'us'
    const big = { ...line, item: 'big', name: 'Big', per_garment_lb: 0.01234 }
    const tiny = { ...line, item: 'tiny', name: 'Tiny', per_garment_lb: 0.0000021 }
    const answer = { ...view(), results: { ...view().results, items: [big, tiny] } } as SavedResult
    const host = document.createElement('div')
    document.body.append(host)
    createApp({ render: () => h(ThreadAnswer, { view: answer, empty: '' }) }).use(i18n).mount(host)
    await nextTick()
    const lines = Object.fromEntries([...host.querySelectorAll('[data-testid="bom-lines"] li')].map(li =>
      [li.getAttribute('data-item'), li.querySelector('b')?.textContent]))
    expect(lines).toEqual({ big: '0.01234', tiny: '0.00000210' })
  })
})
