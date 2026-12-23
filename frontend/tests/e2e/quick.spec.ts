import type { Locator, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// The quick check, the first screen for every role (the owner's word of Dec 23, 2026: "Yes, for every role"), through
// its real wiring: the page, Calculate's own live-answer route, the engine. Each test starts on a fresh page, so the
// quick check opens on the sample.

const quickOf = (page: Page) => page.getByTestId('quick')
const row = (quick: Locator, n: number) => quick.locator(`[data-row="${n}"]`)

interface Seam { cls: string, length: string, unit?: string, count?: string, density?: string, thickness?: string }

// Types an order of one's own, as a person does: Start my own order, then each seam, then the garments.
async function typeOrder(quick: Locator, seams: Seam[], pieces: string) {
  await quick.getByTestId('quick-start-own').click()
  for (const [k, seam] of seams.entries()) {
    if (k > 0)
      await quick.getByTestId('quick-add-seam').click()
    const r = row(quick, k + 1)
    await r.getByTestId('quick-class').fill(seam.cls)
    await r.getByTestId('quick-length').fill(seam.length)
    if (seam.unit)
      await r.getByTestId('quick-length-unit').selectOption(seam.unit)
    if (seam.count || seam.density || seam.thickness) {
      await r.getByTestId('quick-more').click()
      if (seam.count)
        await r.locator('[id$="-count"]').fill(seam.count)
      if (seam.density)
        await r.locator('[id$="-density"]').fill(seam.density)
      if (seam.thickness)
        await r.locator('[id$="-thickness"]').fill(seam.thickness)
    }
  }
  if (pieces)
    await quick.getByLabel('Garments in the order', { exact: true }).fill(pieces)
}

test('the app opens on the quick check, on the sample order with its note', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('tab', { name: 'Quick check', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('heading', { name: 'How much thread does this order need?' })).toBeVisible()
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
  // The sample, as seams: each its stitch class and length.
  await expect(quick.getByTestId('quick-class')).toHaveCount(4)
  expect(await quick.getByTestId('quick-class').evaluateAll(els => els.map(el => (el as HTMLInputElement).value))).toEqual(['503', '504', '514', '516'])
  await expect(row(quick, 1).getByTestId('quick-length')).toHaveValue('10')
  await expect(row(quick, 1).getByTestId('quick-length-unit')).toHaveValue('cm')
  await expect(quick.getByTestId('sample-note')).toContainText('Based on a published study')
  // No garment to pick, no thread on hand, no cones.
  await expect(quick.locator('[data-garment]')).toHaveCount(0)
  await expect(quick).not.toContainText(/on hand|cones?\b/i)
  // Calculate stays one press away, as its own tab.
  await expect(page.getByRole('tab', { name: 'Calculate', exact: true })).toBeVisible()
  // Any change makes the order the person's own; the sample comes back with one press.
  await quick.getByLabel('Garments in the order', { exact: true }).fill('10')
  await expect(quick.getByTestId('sample-note')).toContainText('The system is configurable')
  await quick.getByTestId('quick-load-sample').click()
  await expect(quick.getByLabel('Garments in the order', { exact: true })).toHaveValue('')
  await expect(quick.getByTestId('sample-note')).toContainText('Based on a published study')
})

// The same order, read on the quick check and then in Calculate, opened from the quick check: the thread per garment
// is Calculate's big number, and the order's weight is the start of Calculate's line under it.
const orders: { name: string, units: 'us' | 'metric', seams?: Seam[], pieces: string }[] = [
  { name: 'the sample as it opens', units: 'us', pieces: '' },
  { name: 'two seams of my own for 1,200 garments', units: 'us', pieces: '1200', seams: [
    { cls: '301', length: '60' }, { cls: '504', length: '25', count: '2' },
  ] },
  { name: 'three seams with typed density and thickness, in yards and inches, 350 garments', units: 'us', pieces: '350', seams: [
    { cls: '401', length: '1.5', unit: 'yd', density: '10' }, { cls: '516', length: '42', thickness: '0.05' }, { cls: '605', length: '30', count: '2' },
  ] },
  { name: 'two seams in centimeters for 40 garments, in grams', units: 'metric', pieces: '40', seams: [
    { cls: '514', length: '72.5', thickness: '2.5' }, { cls: '301', length: '1.2', unit: 'm', density: '5' },
  ] },
]
for (const order of orders) {
  test(`the quick check and Calculate show the same figures: ${order.name}`, async ({ page }) => {
    await page.addInitScript(u => localStorage.setItem('units', u), order.units)
    await page.goto('/')
    const quick = quickOf(page)
    const weightUnit = order.units === 'us' ? 'lb' : 'g'
    const garments = order.pieces ? `${Number(order.pieces).toLocaleString('en-US')} garments` : '1 garment'
    await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
    if (order.seams)
      await typeOrder(quick, order.seams, order.pieces)
    const second = quick.getByTestId('quick-answer-second')
    await expect(second).toContainText(` ${weightUnit} per garment · ${garments}`)
    const total = (await quick.getByTestId('quick-answer-value').innerText()).trim()
    const perGarment = (await second.innerText()).trim().split(' ')[0]!

    await quick.getByTestId('quick-how-toggle').click()
    await quick.getByTestId('quick-open-planner').click()
    await expect(page.getByRole('tab', { name: 'Calculate', exact: true })).toHaveAttribute('aria-selected', 'true')
    await expect(page.getByLabel('Order quantity', { exact: true })).toHaveValue(order.pieces)
    await expect(page.getByTestId('answer-second')).toHaveText(`${total} ${weightUnit} for ${garments}`)
    await expect(page.getByTestId('answer-value')).toHaveText(perGarment)
  })
}

// The User Guide's quick check example, read from the guide's own text and typed into the screen.
function guideExample() {
  const guide = readFileSync(fileURLToPath(new URL('../../src/guide/en.md', import.meta.url)), 'utf8')
  const block = [...guide.matchAll(/^```example\n([\s\S]*?)^```$/gm)].map(m => m[1]!).find(b => /^Seam:/m.test(b))!
  const lines = block.trim().split('\n').map((l) => {
    const at = l.indexOf(':')
    return [l.slice(0, at), l.slice(at + 1).trim()] as const
  })
  const value = (key: string) => lines.find(([k]) => k === key)![1]
  const seams = lines.filter(([k]) => k === 'Seam').map(([, v]): Seam => {
    const [cls, size] = v.split(';').map(p => p.trim())
    const [length, count] = size!.split('×').map(p => p.trim())
    const [number, unit] = length!.split(' ')
    return { cls: cls!, length: number!, unit, count }
  })
  return { pieces: value('Garments in the order'), seams, garment: value('Expect thread per garment by weight'), order: value('Expect thread for the order by weight') }
}

test('the guide\'s quick check example, typed into the screen, gives the guide\'s answers', async ({ page }) => {
  const example = guideExample()
  await page.goto('/')
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
  await typeOrder(quick, example.seams, example.pieces)
  const [garmentWeight, garmentUnit] = example.garment.split(' ')
  const [orderWeight, orderUnit] = example.order.split(' ')
  await expect(quick.getByTestId('quick-answer-second')).toContainText(`${Number(example.pieces).toLocaleString('en-US')} garments`)
  await expect(quick.getByTestId('quick-answer-value')).toHaveText(orderWeight!)
  await expect(quick.getByTestId('quick-answer-card')).toContainText(orderUnit!)
  await expect(quick.getByTestId('quick-answer-second')).toContainText(`${garmentWeight} ${garmentUnit} per garment`)
  // Two thread items (the catalog's first two, as a new seam takes): one line each, adding up to the answer.
  await expect(quick.getByTestId('quick-lines').locator('li')).toHaveCount(2)
  // "See how it's figured" shows what the run used and the backend's own math, with this order's numbers.
  await quick.getByTestId('quick-how-toggle').click()
  await expect(quick.getByTestId('quick-uses')).toContainText('500')
  await expect(quick.getByTestId('quick-uses')).toContainText('(default)')
  expect(await quick.getByTestId('math-step').count()).toBeGreaterThan(4)
})

test('a stitch class the engine does not work out is named in the engine\'s own words', async ({ page }) => {
  await page.goto('/')
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
  await row(quick, 1).getByTestId('quick-class').fill('302')
  await expect(quick.getByTestId('quick-problems')).toContainText('class 302')
  await expect(row(quick, 1).getByTestId('quick-class')).toHaveAttribute('aria-invalid', 'true')
  await expect(quick.getByTestId('quick-answer-value')).toHaveCount(0)
  await row(quick, 1).getByTestId('quick-class').fill('503')
  await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
})

test('in Spanish, the quick check asks and answers in the words of the shop floor', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.getByRole('tab', { name: 'Revisión rápida', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('heading', { name: '¿Cuánto hilo necesita esta orden?' })).toBeVisible()
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-card')).toContainText('Hilo para esta orden, en peso')
  await expect(quick.getByTestId('quick-answer-second')).toContainText('por prenda · 1 prenda')
  await expect(quick).toContainText('Costuras')
  await expect(row(quick, 1)).toContainText('Clase de puntada')
  await expect(row(quick, 1)).toContainText('Largo de costura')
  await expect(quick.getByTestId('quick-add-seam')).toHaveText('Agregar una costura')
  await row(quick, 1).getByTestId('quick-more').click()
  await expect(row(quick, 1)).toContainText('Veces por prenda')
  await quick.getByTestId('quick-how-toggle').click()
  await expect(quick.getByTestId('quick-open-planner')).toContainText('Abrir estas costuras en Calcular')
})

test('a Reader sees the reader note instead of a form, and Saved results one press away', async ({ page }) => {
  await page.route('**/api/me', route => route.fulfill({ json: { mode: 'team', user: 'example-reader', role: 'reader', needs_admin: false } }))
  await page.goto('/')
  await expect(page.getByRole('tab', { name: 'Quick check', exact: true })).toHaveAttribute('aria-selected', 'true')
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-reader')).toContainText('Your role reads saved results')
  await expect(quick.getByTestId('quick-inputs')).toHaveCount(0)
  await expect(page.getByRole('tab', { name: 'Calculate', exact: true })).toHaveCount(0)
  await quick.getByRole('button', { name: 'Open Saved results' }).click()
  await expect(page.getByRole('tab', { name: 'Saved results' })).toHaveAttribute('aria-selected', 'true')
})

test.describe('on a 360 px phone', () => {
  test.use({ viewport: { width: 360, height: 800 } })

  for (const language of ['English', 'Spanish']) {
    test(`nothing scrolls sideways, every tap target is 44 px, and no text is under 14 px, in ${language}`, async ({ page }) => {
      await page.goto('/')
      if (language === 'Spanish')
        await page.getByRole('button', { name: 'Spanish' }).click()
      const quick = quickOf(page)
      await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
      // Every part open: a seam's More, and "See how it's figured".
      await row(quick, 1).getByTestId('quick-more').click()
      await quick.getByTestId('quick-how-toggle').click()
      await expect(quick.getByTestId('quick-how')).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0)
      // Shown: laid out, not hidden, and not text kept for screen readers only.
      const small = await quick.locator('button, input, select, summary, a').evaluateAll(els => els.filter((el) => {
        const box = el.getBoundingClientRect()
        return box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('.sr-only')
      }).map((el) => {
        const box = el.getBoundingClientRect()
        return { el: `${el.tagName.toLowerCase()} ${(el.textContent ?? '').trim().slice(0, 40)}`, w: Math.round(box.width), h: Math.round(box.height) }
      }).filter(t => t.w < 44 || t.h < 44))
      expect(small).toEqual([])
      const tiny = await quick.locator('*').evaluateAll(els => els.filter((el) => {
        const box = el.getBoundingClientRect()
        return box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('.sr-only')
          && [...el.childNodes].some(n => n.nodeType === 3 && (n.textContent ?? '').trim())
      }).filter(el => parseFloat(getComputedStyle(el).fontSize) < 14)
        .map(el => `${el.tagName.toLowerCase()}.${el.className} ${getComputedStyle(el).fontSize}`))
      expect(tiny).toEqual([])
    })
  }
})
