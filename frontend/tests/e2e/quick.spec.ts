import type { Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// The quick check, the first screen for every role (the owner's word of Dec 23, 2026: "Yes, for every role"), through
// its real wiring: the page, Calculate's own live-answer route, the engine. Each test starts on a fresh page, so the
// quick check opens on the sample.

const quickOf = (page: Page) => page.getByTestId('quick')

test('the app opens on the quick check, on the sample order with its note', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('tab', { name: 'Quick check', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('heading', { name: 'Do I have enough thread for this order?' })).toBeVisible()
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-value')).toBeVisible()
  await expect(quick.locator('[data-garment="sample"]')).toHaveAttribute('aria-pressed', 'true')
  await expect(quick.getByTestId('sample-note')).toContainText('Based on a published study')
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
const orders = [
  { name: 'the sample as it opens', units: 'us', pieces: '', fabric: '', unit: '' },
  { name: '1,200 garments on 1 mm fabric', units: 'us', pieces: '1200', fabric: '1', unit: 'mm' },
  { name: '350 garments on 0.05 in fabric', units: 'us', pieces: '350', fabric: '0.05', unit: 'in' },
  { name: '40 garments on 2.5 mm fabric, in grams', units: 'metric', pieces: '40', fabric: '2.5', unit: 'mm' },
]
for (const order of orders) {
  test(`the quick check and Calculate show the same figures: ${order.name}`, async ({ page }) => {
    await page.addInitScript(u => localStorage.setItem('units', u), order.units)
    await page.goto('/')
    const quick = quickOf(page)
    const weightUnit = order.units === 'us' ? 'lb' : 'g'
    const garments = order.pieces ? `${Number(order.pieces).toLocaleString('en-US')} garments` : '1 garment'
    if (order.pieces) {
      await quick.getByLabel('Fabric thickness unit').selectOption(order.unit)
      await quick.locator('#quick-fabric').fill(order.fabric)
      await quick.getByLabel('Garments in the order', { exact: true }).fill(order.pieces)
    }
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
  const block = [...guide.matchAll(/^```example\n([\s\S]*?)^```$/gm)].map(m => m[1]!).find(b => b.startsWith('Garment:'))!
  const lines = Object.fromEntries(block.trim().split('\n').filter(l => !l.startsWith('Operation:')).map((l) => {
    const at = l.indexOf(':')
    return [l.slice(0, at), l.slice(at + 1).trim()]
  }))
  return lines as Record<string, string>
}

test('the guide\'s quick check example, typed into the screen, gives the guide\'s answers', async ({ page }) => {
  const example = guideExample()
  const [fabric, fabricUnit] = example['Fabric thickness']!.split(' ')
  const [onHand, onHandUnit] = example['Thread on hand']!.split(' ')
  await page.goto('/')
  const quick = quickOf(page)
  // The guide's garment is the sample, by the name the screen shows it under (a saved result may share that name).
  const sample = quick.locator('[data-garment="sample"]')
  await expect(sample.locator('b')).toHaveText(example.Garment!)
  await sample.click()
  await quick.getByLabel('Garments in the order', { exact: true }).fill(example['Garments in the order']!)
  await quick.getByLabel('Fabric thickness unit').selectOption(fabricUnit!)
  await quick.locator('#quick-fabric').fill(fabric!)
  await expect(quick.getByTestId('quick-answer-second')).toContainText(`${Number(example['Garments in the order']).toLocaleString('en-US')} garments`)
  await quick.getByLabel(`Thread on hand, ${onHandUnit}`).fill(onHand!)

  const [garmentWeight, garmentUnit] = example['Expect thread per garment by weight']!.split(' ')
  const [orderWeight, orderUnit] = example['Expect thread for the order by weight']!.split(' ')
  const [toGet, toGetUnit] = example['Expect thread to get']!.split(' ')
  await expect(quick.getByTestId('quick-answer-value')).toHaveText(orderWeight!)
  await expect(quick.getByTestId('quick-answer-card')).toContainText(orderUnit!)
  await expect(quick.getByTestId('quick-answer-second')).toContainText(`${garmentWeight} ${garmentUnit} per garment`)
  await expect(quick.getByTestId('quick-verdict')).toHaveText(`Get ${toGet} ${toGetUnit} more to cover this order.`)
  // "See how it's figured" shows what the run used and the backend's own math, with this order's numbers.
  await quick.getByTestId('quick-how-toggle').click()
  await expect(quick.getByTestId('quick-uses')).toContainText('1,200')
  await expect(quick.getByTestId('quick-uses')).toContainText('1 mm')
  expect(await quick.getByTestId('math-step').count()).toBeGreaterThan(4)
})

test('in Spanish, the quick check asks and answers in the words of the shop floor', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.getByRole('tab', { name: 'Revisión rápida', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('heading', { name: '¿Me alcanza el hilo para esta orden?' })).toBeVisible()
  const quick = quickOf(page)
  await expect(quick.getByTestId('quick-answer-card')).toContainText('Hilo para esta orden, en peso')
  await expect(quick.getByTestId('quick-answer-second')).toContainText('por prenda · 1 prenda')
  await quick.getByLabel('Hilo en existencia, lb').fill('2')
  await expect(quick.getByTestId('quick-verdict')).toContainText('Alcanza, y le sobran')
  await quick.getByTestId('quick-how-toggle').click()
  await expect(quick.getByTestId('quick-open-planner')).toContainText('Abrir esta orden en Calcular')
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
