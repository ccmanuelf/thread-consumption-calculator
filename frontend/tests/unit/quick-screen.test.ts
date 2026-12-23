import type { Inputs, SavedResult } from '@/api'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, ref } from 'vue'
import { backToSample, quick } from '@/composables/useQuickCheck'
import { units } from '@/composables/useUnits'
import { i18n } from '@/i18n'
import QuickScreen from '@/screens/QuickScreen.vue'
import settings from '../../../backend/app/seed_settings.json'
import RunScreen from '@/screens/RunScreen.vue'

// The real quick check and the real Calculate screen, with only the backend stood in for: for the same order, the
// quick check's request and the one Calculate sends once "Open this order in Calculate" fills it in are the same, so
// the backend answers both with the same figures. The figures themselves are checked through the real backend in the
// browser tests (e2e quick.spec.ts).


const sent = vi.hoisted(() => [] as { inputs: Inputs, changes: unknown[] }[])
const savedInputs = vi.hoisted(() => ({} as Record<number, unknown>))
const answer = vi.hoisted(() => ({ items: [] as unknown[] }))
vi.mock('@/api', async (original) => {
  const real = await original<typeof import('@/api')>()
  return {
    ...real,
    api: {
      preview: vi.fn(async (inputs: Inputs, changes: unknown[]) => {
        sent.push({ inputs: JSON.parse(JSON.stringify(inputs)), changes })
        return {
          id: null, created_at: null, created_by: 'x', settings_version: 1, inputs, one_run_changes: [], math: [],
          results: { order: { name: '', quantity: inputs.order.quantity ?? 1, quantity_source: inputs.order.quantity == null ? 'default' : 'entered', unit: 'garments' },
            operations: [], items: answer.items, warnings: [], positions_total_m: {}, net_per_garment_m: 0, per_garment_m: 0, settings_differences: [], one_run_changes: [] },
        } as unknown as SavedResult
      }),
      lastInputs: vi.fn(async () => ({ inputs: null })),
      results: vi.fn(async () => Object.keys(savedInputs).map(id => ({ id: Number(id), created_at: '', created_by: 'x', settings_version: 1, order: { name: 'Order', product: `Style ${id}`, quantity: 5 } }))),
      result: vi.fn(async (id: number) => ({ inputs: savedInputs[id] })),
    },
  }
})

const wait = (ms = 320) => new Promise(resolve => setTimeout(resolve, ms))

let hosts: { unmount: () => void }[] = []
function mountScreen(component: object, props: Record<string, unknown>, expose?: { value: unknown }) {
  const host = document.createElement('div')
  document.body.append(host)
  const app = createApp({ render: () => h(component, { ...props, ref: expose ? (el: unknown) => { expose.value = el } : undefined }) })
  app.use(i18n)
  app.mount(host)
  hosts.push(app)
  return host
}

beforeEach(() => {
  sent.length = 0
  answer.items = [{ item: 'spun-polyester-63', name: 'Spun polyester thread, 63.5 tex', color: null, tex: 63.5, waste_percent: 15,
    per_order_lb: 1.1296644607, per_order_g: 512.4, per_garment_lb: 0.00094138705, per_garment_g: 0.427 }]
  backToSample()
  units.value = 'us'
  i18n.global.locale.value = 'en'
})
afterEach(() => {
  for (const app of hosts) app.unmount()
  hosts = []
  document.body.innerHTML = ''
  for (const key of Object.keys(savedInputs)) delete savedInputs[Number(key)]
})

async function quickRequest(set: () => void) {
  set()
  mountScreen(QuickScreen, { settings, canRun: true })
  await wait()
  const last = sent.at(-1)!
  return last
}

describe('the quick check and Calculate send one request for one order', () => {
  const orders: [string, () => void][] = [
    ['the sample, untouched', () => {}],
    ['the sample, 1,200 garments on 1 mm fabric', () => Object.assign(quick, { pieces: '1200', fabric: '1', fabricUnit: 'mm', sample: false })],
    ['the sample, 350 garments on 0.05 in fabric', () => Object.assign(quick, { pieces: '350', fabric: '0.05', fabricUnit: 'in', sample: false })],
    ['the sample in Spanish, 2,5 mm', () => { i18n.global.locale.value = 'es'; Object.assign(quick, { pieces: '40', fabric: '2,5', fabricUnit: 'mm', sample: false }) }],
  ]
  for (const [what, set] of orders) {
    it(what, async () => {
      const fromQuick = await quickRequest(set)
      expect(fromQuick.changes).toEqual([])
      // Open this order in Calculate
      let emitted: unknown = null
      document.body.innerHTML = ''
      mountScreen(QuickScreen, { settings, canRun: true, onOpenPlanner: (order: unknown) => { emitted = order } })
      await wait()
      ;(document.querySelector('[data-testid="quick-open-planner"]') as HTMLButtonElement).click()
      expect(emitted).not.toBeNull()
      const run = ref<{ fill: (o: unknown) => void } | null>(null)
      mountScreen(RunScreen, { settings, canChangeForOneRun: true, canApprove: true }, run)
      await nextTick()
      run.value!.fill(emitted)
      await wait()
      const fromCalculate = sent.at(-1)!
      expect(fromCalculate.inputs).toEqual(fromQuick.inputs)
      expect(fromCalculate.changes).toEqual([])
    })
  }

  it('a saved garment, with a seam of its own thickness', async () => {
    savedInputs[4] = { order: { name: 'Old order', product: 'Style 4', quantity: 10 }, operations: [
      { kind: 'seam', stitch_class: '301', length: { value: 50, unit: 'cm' }, count: 2, needle_item: 'needle-example', looper_item: 'looper-example' },
      { kind: 'seam', stitch_class: '504', length: { value: 20, unit: 'in' }, thickness: { value: 2, unit: 'mm' }, needle_item: 'needle-example', looper_item: 'looper-example' },
      { kind: 'event', event: 'button', count: 6, needle_item: 'needle-example', looper_item: 'looper-example' },
    ] }
    const fromQuick = await quickRequest(() => Object.assign(quick, { garment: 'saved:4', pieces: '1300', fabric: '0.8', fabricUnit: 'mm', sample: false }))
    expect(fromQuick.inputs.operations.map(op => op.thickness)).toEqual([{ value: 0.8, unit: 'mm' }, { value: 2, unit: 'mm' }, undefined])
    expect(fromQuick.inputs.order).toEqual({ name: undefined, product: 'Style 4', description: undefined, quantity: 1300 })
    let emitted: unknown = null
    document.body.innerHTML = ''
    mountScreen(QuickScreen, { settings, canRun: true, onOpenPlanner: (order: unknown) => { emitted = order } })
    await wait()
    ;(document.querySelector('[data-testid="quick-open-planner"]') as HTMLButtonElement).click()
    const run = ref<{ fill: (o: unknown) => void } | null>(null)
    mountScreen(RunScreen, { settings, canChangeForOneRun: true, canApprove: true }, run)
    await nextTick()
    run.value!.fill(emitted)
    await wait()
    expect(sent.at(-1)!.inputs).toEqual(fromQuick.inputs)
  })
})

describe('the quick check\'s answer', () => {
  it('leads with the order\'s weight, says what it counts, and compares the thread on hand', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    const text = () => host.textContent ?? ''
    expect(host.querySelector('[data-testid="quick-answer-value"]')!.textContent).toBe('1.13')
    expect(host.querySelector('[data-testid="quick-answer-second"]')!.textContent).toBe('0.00094 lb per garment · 1 garment')
    expect(text()).toContain('Counted as 1 garment, the site\'s setting')
    expect(text()).toContain('Based on a published study')
    const have = host.querySelector<HTMLInputElement>('#quick-have-0')!
    have.value = '1'
    have.dispatchEvent(new Event('input'))
    await nextTick()
    expect(host.querySelector('[data-testid="quick-verdict"]')!.textContent).toBe('Get 0.13 lb more to cover this order.')
    expect(host.querySelector('[data-testid="quick-answer-card"]')!.classList.contains('warning')).toBe(true)
    have.value = '2'
    have.dispatchEvent(new Event('input'))
    await nextTick()
    expect(host.querySelector('[data-testid="quick-verdict"]')!.textContent).toBe('Enough, with 0.87 lb to spare.')
    // Typing made the order the person's own: the sample note gives way, and the sample can come back.
    expect(text()).toContain('The system is configurable')
    expect(host.querySelector('[data-testid="quick-load-sample"]')).not.toBeNull()
  })

  it('says it in Spanish on the Spanish page', async () => {
    i18n.global.locale.value = 'es'
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    expect(host.querySelector('h2')!.textContent).toBe('¿Me alcanza el hilo para esta orden?')
    expect(host.querySelector('[data-testid="quick-answer-second"]')!.textContent).toBe('0.00094 lb por prenda · 1 prenda')
    const have = host.querySelector<HTMLInputElement>('#quick-have-0')!
    have.value = '2'
    have.dispatchEvent(new Event('input'))
    await nextTick()
    expect(host.querySelector('[data-testid="quick-verdict"]')!.textContent).toBe('Alcanza, y le sobran 0.87 lb.')
  })

  it('shows a Reader the reader note, not a form, and asks the backend for nothing', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: false })
    await wait()
    expect(host.querySelector('[data-testid="quick-reader"]')!.textContent).toContain('Your role reads saved results')
    expect(host.querySelector('input')).toBeNull()
    expect(sent).toHaveLength(0)
  })
})
