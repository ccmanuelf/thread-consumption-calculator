import type { Inputs, SavedResult } from '@/api'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, ref } from 'vue'
import { backToSample, quick } from '@/composables/useQuickCheck'
import { useUndoNote } from '@/composables/useUndoNote'
import { units } from '@/composables/useUnits'
import { i18n } from '@/i18n'
import QuickScreen from '@/screens/QuickScreen.vue'
import settings from '../../../backend/app/seed_settings.json'
import RunScreen from '@/screens/RunScreen.vue'

// The real quick check and the real Calculate screen, with only the backend stood in for: for the same order, the
// quick check's request and the one Calculate sends once "Open the full planner" fills it in are the same, so the
// backend answers both with the same figures. The figures themselves are checked through the real backend in the
// browser tests (e2e quick.spec.ts).

const sent = vi.hoisted(() => [] as { inputs: Inputs, changes: unknown[] }[])
const answer = vi.hoisted(() => ({ items: [] as unknown[], operations: [] as unknown[] }))
vi.mock('@/api', async (original) => {
  const real = await original<typeof import('@/api')>()
  return {
    ...real,
    api: {
      preview: vi.fn(async (inputs: Inputs, changes: unknown[]) => {
        sent.push({ inputs: JSON.parse(JSON.stringify(inputs)), changes })
        // The engine names a stitch class it does not work out, in its own words.
        const unknown = inputs.operations.findIndex(op => op.stitch_class === '302')
        if (unknown !== -1)
          throw new real.ApiError(422, [`Row ${unknown + 1}: class 302 has no coefficients in the AMANN table; no neighboring class is used`])
        return {
          id: null, created_at: null, created_by: 'x', settings_version: 1, inputs, one_run_changes: [], math: [],
          results: { order: { name: '', quantity: inputs.order.quantity ?? 1, quantity_source: inputs.order.quantity == null ? 'default' : 'entered', unit: 'garments' },
            operations: answer.operations, items: answer.items, warnings: [], positions_total_m: {}, net_per_garment_m: 0, per_garment_m: 0, settings_differences: [], one_run_changes: [] },
        } as unknown as SavedResult
      }),
      lastInputs: vi.fn(async () => ({ inputs: null })),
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

const spun = { item: 'spun-polyester-63', name: 'Spun polyester thread, 63.5 tex', color: null, tex: 63.5, waste_percent: 15,
  per_order_lb: 1.1296644607, per_order_g: 512.4, per_garment_lb: 0.00094138705, per_garment_g: 0.427 }

beforeEach(() => {
  sent.length = 0
  answer.items = [spun]
  answer.operations = []
  backToSample()
  units.value = 'us'
  i18n.global.locale.value = 'en'
})
afterEach(() => {
  for (const app of hosts) app.unmount()
  hosts = []
  document.body.innerHTML = ''
})

// Typing as a person does: into the field, then its input event; a pick fires change.
function type(host: HTMLElement, selector: string, value: string, row?: number) {
  const scope = row ? host.querySelector(`[data-row="${row}"]`)! : host
  const el = scope.querySelector<HTMLInputElement | HTMLSelectElement>(selector)!
  el.value = value
  el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input'))
}
const press = (host: HTMLElement, testId: string, row?: number) =>
  (row ? host.querySelector(`[data-row="${row}"]`)! : host).querySelector<HTMLButtonElement>(`[data-testid="${testId}"]`)!.click()

// Each order as a person enters it on the quick check.
const orders: [string, (host: HTMLElement) => Promise<void>][] = [
  ['the sample, untouched', async () => {}],
  ['the sample, 1,200 garments, the first seam at 3 per garment', async (host) => {
    type(host, '#quick-pieces', '1200')
    press(host, 'quick-more', 1)
    await nextTick()
    type(host, '[id$="-count"]', '3', 1)
  }],
  ['an order of my own: two seams, one in yards with its density and thickness typed', async (host) => {
    press(host, 'quick-start-own')
    await nextTick()
    type(host, '[data-testid="quick-class"]', '301', 1)
    type(host, '[data-testid="quick-length"]', '36', 1)
    press(host, 'quick-add-seam')
    await nextTick()
    type(host, '[data-testid="quick-class"]', '504', 2)
    type(host, '[data-testid="quick-length"]', '1.5', 2)
    type(host, '[data-testid="quick-length-unit"]', 'yd', 2)
    press(host, 'quick-more', 2)
    await nextTick()
    type(host, '[id$="-density"]', '10', 2)
    type(host, '[id$="-thickness"]', '0.05', 2)
    type(host, '#quick-pieces', '350')
  }],
  ['an order of my own in Spanish under the metric switch, decimal commas', async (host) => {
    press(host, 'quick-start-own')
    await nextTick()
    type(host, '[data-testid="quick-class"]', '401', 1)
    type(host, '[data-testid="quick-length"]', '72,5', 1)
    press(host, 'quick-more', 1)
    await nextTick()
    type(host, '[id$="-thickness"]', '2,5', 1)
    type(host, '#quick-pieces', '40')
  }],
]

describe('the quick check and Calculate send one request for one order', () => {
  for (const [what, enter] of orders) {
    it(what, async () => {
      if (what.includes('Spanish')) {
        i18n.global.locale.value = 'es'
        units.value = 'metric'
      }
      let emitted: unknown = null
      const host = mountScreen(QuickScreen, { settings, canRun: true, onOpenPlanner: (order: unknown) => { emitted = order } })
      await wait()
      await enter(host)
      await wait()
      const fromQuick = sent.at(-1)!
      expect(fromQuick.changes).toEqual([])
      ;(host.querySelector('[data-testid="quick-open-planner"]') as HTMLButtonElement).click()
      expect(emitted).not.toBeNull()
      const run = ref<{ fill: (o: unknown) => void } | null>(null)
      mountScreen(RunScreen, { settings, canChangeForOneRun: true, canApprove: true }, run)
      await nextTick()
      run.value!.fill(emitted)
      await wait()
      const fromCalculate = sent.at(-1)!
      expect(fromCalculate).not.toBe(fromQuick)
      expect(fromCalculate.inputs).toEqual(fromQuick.inputs)
      expect(fromCalculate.changes).toEqual([])
    })
  }

  // Calculate's own rows, typed as a person types them there (no fill()): a new row per seam, from Calculate's own
  // "Add a seam", so its new-row thread items are the ones it picks itself.
  const ownOrders: { what: string, es?: boolean, pieces: string, seams: { cls: string, length: string, unit?: string, count?: string, density?: string, thickness?: string }[] }[] = [
    { what: 'two seams, one in yards with its density and thickness typed', pieces: '350', seams: [
      { cls: '301', length: '36' },
      { cls: '504', length: '1.5', unit: 'yd', density: '10', thickness: '0.05' },
    ] },
    { what: 'three seams in Spanish under the metric switch, a count and decimal commas', es: true, pieces: '40', seams: [
      { cls: '401', length: '72,5', thickness: '2,5' },
      { cls: '516', length: '30', count: '2' },
      { cls: '301', length: '0,5', unit: 'm', density: '4' },
    ] },
  ]
  for (const order of ownOrders) {
    it(`matches the same seams typed into Calculate's own rows: ${order.what}`, async () => {
      if (order.es) {
        i18n.global.locale.value = 'es'
        units.value = 'metric'
      }
      const quickHost = mountScreen(QuickScreen, { settings, canRun: true })
      await wait()
      press(quickHost, 'quick-start-own')
      await nextTick()
      for (const [k, seam] of order.seams.entries()) {
        if (k > 0) {
          press(quickHost, 'quick-add-seam')
          await nextTick()
        }
        type(quickHost, '[data-testid="quick-class"]', seam.cls, k + 1)
        type(quickHost, '[data-testid="quick-length"]', seam.length, k + 1)
        if (seam.unit)
          type(quickHost, '[data-testid="quick-length-unit"]', seam.unit, k + 1)
        if (seam.count || seam.density || seam.thickness) {
          press(quickHost, 'quick-more', k + 1)
          await nextTick()
        }
        for (const key of ['count', 'density', 'thickness'] as const) {
          if (seam[key])
            type(quickHost, `[id$="-${key}"]`, seam[key], k + 1)
        }
      }
      type(quickHost, '#quick-pieces', order.pieces)
      await wait()
      const fromQuick = sent.at(-1)!

      const runHost = mountScreen(RunScreen, { settings, canChangeForOneRun: true, canApprove: true })
      await wait()
      press(runHost, 'start-own')
      await nextTick()
      for (const [k, seam] of order.seams.entries()) {
        if (k > 0) {
          press(runHost, 'add-seam')
          await nextTick()
        }
        type(runHost, '[id$="-stitchClass"]', seam.cls, k + 1)
        type(runHost, '[id$="-length"]', seam.length, k + 1)
        if (seam.unit)
          type(runHost, '.pair select', seam.unit, k + 1)
        for (const key of ['count', 'density', 'thickness'] as const) {
          if (seam[key])
            type(runHost, `[id$="-${key}"]`, seam[key], k + 1)
        }
      }
      type(runHost, '#run-quantity', order.pieces)
      await wait()
      const fromCalculate = sent.at(-1)!
      expect(fromCalculate).not.toBe(fromQuick)
      expect(fromCalculate.inputs.operations).toHaveLength(order.seams.length)
      expect(fromCalculate.inputs).toEqual(fromQuick.inputs)
      expect(fromCalculate.changes).toEqual([])
    })
  }

  it('sends what the person typed, and the site\'s settings for every blank field', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    await orders[2]![1](host)
    await wait()
    expect(sent.at(-1)!.inputs).toEqual({
      order: { name: undefined, product: undefined, description: undefined, quantity: 350 },
      operations: [
        { kind: 'seam', name: undefined, stitch_class: '301', length: { value: 36, unit: 'in' }, needle_item: 'needle-example', looper_item: 'looper-example' },
        { kind: 'seam', name: undefined, stitch_class: '504', length: { value: 1.5, unit: 'yd' }, density: { value: 10, unit: 'SPI' }, thickness: { value: 0.05, unit: 'in' }, needle_item: 'needle-example', looper_item: 'looper-example' },
      ],
    })
  })
})

describe('the quick check\'s seams', () => {
  it('waits for a stitch class and a length, and asks the backend for nothing until then', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    sent.length = 0
    press(host, 'quick-start-own')
    await nextTick()
    type(host, '[data-testid="quick-length"]', '20', 1)
    await wait()
    expect(sent).toHaveLength(0)
    expect(host.querySelector('[data-testid="quick-answer-empty"]')!.textContent).toBe('Type each seam\'s stitch class and length to see the thread for this order')
    type(host, '[data-testid="quick-class"]', '301', 1)
    await wait()
    expect(sent).toHaveLength(1)
  })

  it('marks a class the engine does not work out and shows the engine\'s own words for it', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await nextTick()
    type(host, '[data-testid="quick-class"]', '302', 1)
    await wait()
    const field = host.querySelector('[data-row="1"] [data-testid="quick-class"]')!
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(field.getAttribute('aria-describedby')).toBe('quick-problems')
    expect(host.querySelector('#quick-problems')!.textContent).toContain('Row 1: class 302 has no coefficients')
    expect(host.querySelector('[data-testid="quick-answer-value"]')).toBeNull()
    expect(host.querySelector('[data-testid="quick-answer-empty"]')!.textContent).toBe('Fix what is listed at the end of the inputs to see the thread for this order')
  })

  it('a seam removed comes back with Undo', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await nextTick()
    expect(host.querySelectorAll('[data-row]')).toHaveLength(4)
    press(host, 'quick-remove', 2)
    await nextTick()
    expect(host.querySelectorAll('[data-row]')).toHaveLength(3)
    const note = useUndoNote()
    expect(note.current.value?.text).toBe('Row 2 removed.')
    note.undo()
    await nextTick()
    expect(quick.seams.map(s => s.stitchClass)).toEqual(['503', '504', '514', '516'])
  })

  it('shows each seam\'s optional values under More, blank, with the site\'s setting as the hint', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    press(host, 'quick-start-own')
    await nextTick()
    const more = host.querySelector<HTMLButtonElement>('[data-row="1"] [data-testid="quick-more"]')!
    expect(more.getAttribute('aria-expanded')).toBe('false')
    more.click()
    await nextTick()
    expect(more.getAttribute('aria-expanded')).toBe('true')
    const field = (key: string) => host.querySelector<HTMLInputElement>(`[data-row="1"] [id$="-${key}"]`)!
    expect([field('count').value, field('density').value, field('thickness').value]).toEqual(['', '', ''])
    expect([field('count').placeholder, field('density').placeholder, field('thickness').placeholder]).toEqual(['Default: 1', 'Default: 12 SPI', 'Default: 0.0394 in'])
    expect(host.querySelector('[data-row="1"] label[for$="-density"]')!.textContent).toBe('Stitch density (SPI)')
    // A blank seam follows the units switch, as a new row does in Calculate.
    units.value = 'metric'
    await nextTick()
    expect([field('density').placeholder, field('thickness').placeholder]).toEqual(['Default: 4.72 st/cm', 'Default: 1 mm'])
    expect(host.querySelector<HTMLSelectElement>('[data-row="1"] [data-testid="quick-length-unit"]')!.value).toBe('cm')
  })
})

describe('the quick check\'s answer', () => {
  it('leads with the order\'s weight and says what it counts, with no cones, stock or verdict', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    const text = () => host.textContent ?? ''
    expect(host.querySelector('h2')!.textContent).toBe('How much thread does this order need?')
    expect(host.querySelector('[data-testid="quick-answer-value"]')!.textContent).toBe('1.13')
    expect(host.querySelector('[data-testid="quick-answer-second"]')!.textContent).toBe('0.00094 lb per garment · 1 garment')
    expect(text()).toContain('Counted as 1 garment, the site\'s setting')
    expect(text()).toContain('Based on a published study')
    // One thread item: no per-item lines; no field or line about thread on hand, cones or enough.
    expect(host.querySelector('[data-testid="quick-lines"]')).toBeNull()
    expect(text()).not.toMatch(/on hand|cone|enough|spare/i)
    // Typing makes the order the person's own: the sample note gives way, and the sample can come back.
    type(host, '#quick-pieces', '10')
    await nextTick()
    expect(text()).toContain('The system is configurable')
    expect(host.querySelector('[data-testid="quick-load-sample"]')).not.toBeNull()
  })

  it('names the seam width each over-edge stitch assumes under What it uses, by class', async () => {
    const values = (width?: number) => [{ name: 'ratio path', value: 'parametric', unit: '', source: 'default' },
      ...(width ? [{ name: 'seam width', value: width, unit: 'mm', source: 'table' }] : [])]
    answer.operations = [
      { row: 1, kind: 'seam', stitch_class: '504', values: values(5), flags: [], positions: {}, net_m: 1, ratio: 13.63 },
      { row: 2, kind: 'seam', stitch_class: '514', values: values(7), flags: [], positions: {}, net_m: 1, ratio: 18.87 },
      { row: 3, kind: 'seam', stitch_class: '301', values: values(), flags: [], positions: {}, net_m: 1, ratio: 2.62 },
    ]
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    const text = host.textContent ?? ''
    expect(text).toContain('Seam width the stitch assumes')
    expect(text).toContain('504: 5 mm · 514: 7 mm')
    expect(text).not.toContain('301:')
  })

  it('gives one line per thread item when the run has several', async () => {
    answer.items = [
      { ...spun, item: 'needle-example', name: 'Needle thread', per_order_lb: 1.12966, per_garment_lb: 0.00112966 },
      { ...spun, item: 'looper-example', name: 'Looper thread', per_order_lb: 0.52345, per_garment_lb: 0.00052345 },
    ]
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    expect(host.querySelector('[data-testid="quick-answer-value"]')!.textContent).toBe('1.65')
    expect([...host.querySelectorAll('[data-testid="quick-lines"] li')].map(li => li.textContent)).toEqual(['Needle thread1.13 lb', 'Looper thread0.52 lb'])
  })

  it('says it in Spanish on the Spanish page', async () => {
    i18n.global.locale.value = 'es'
    const host = mountScreen(QuickScreen, { settings, canRun: true })
    await wait()
    expect(host.querySelector('h2')!.textContent).toBe('¿Cuánto hilo necesita esta orden?')
    expect(host.querySelector('[data-testid="quick-answer-second"]')!.textContent).toBe('0.00094 lb por prenda · 1 prenda')
    expect(host.querySelector('[data-row="1"] label[for$="-class"]')!.textContent).toBe('Clase de puntada*')
    expect(host.querySelector('[data-row="1"] label[for$="-length"]')!.textContent).toBe('Largo de costura*')
    expect(host.querySelector('[data-testid="quick-add-seam"]')!.textContent).toBe('Agregar una costura')
  })

  it('shows a Reader the reader note, not a form, and asks the backend for nothing', async () => {
    const host = mountScreen(QuickScreen, { settings, canRun: false })
    await wait()
    expect(host.querySelector('[data-testid="quick-reader"]')!.textContent).toContain('Your role reads saved results')
    expect(host.querySelector('input')).toBeNull()
    expect(sent).toHaveLength(0)
  })
})
