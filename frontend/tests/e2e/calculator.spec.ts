import type { Locator, Page } from '@playwright/test'
import { expect, test } from '@playwright/test'

// The calculator through its real wiring: the page, the API, the engine and the SQLite file, started by
// playwright.config.ts on a database of its own. The worked example is the User Guide's first one (SPEC, known answer 1).

test.describe.configure({ mode: 'serial' })

const editor = (page: Page) => page.getByTestId('operations-editor')
const row = (page: Page, n: number) => editor(page).locator(`li[data-row="${n}"]`)

async function startEmpty(page: Page) {
  await page.addInitScript(() => localStorage.setItem('units', 'metric'))
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Calculate', exact: true })).toBeVisible()
  // The Run screen brings back the last inputs; clear them so each test types its own.
  const remove = editor(page).getByRole('button', { name: /^Remove operation/ })
  while (await remove.count() > 0)
    await remove.first().click()
}

async function seam(target: Locator, cls: string, length: string, count: string) {
  await target.getByLabel('Stitch class', { exact: true }).selectOption(cls)
  await target.getByLabel('Seam length', { exact: true }).fill(length)
  await target.getByLabel('Seam length unit').selectOption('cm')
  await target.getByLabel('Count per garment', { exact: true }).fill(count)
  await target.getByLabel('Stitch density', { exact: true }).fill('12')
  await target.getByLabel('Stitch density unit').selectOption('SPI')
  await target.getByLabel('Material thickness', { exact: true }).fill('1')
  await target.getByLabel('Material thickness unit').selectOption('mm')
}

async function typeTheGuideExample(page: Page) {
  await page.getByLabel('Order name').fill('Example order 1')
  await page.getByLabel('Order quantity').fill('1200')
  const seams: [string, string, string][] = [['514', '12', '2'], ['514', '50', '2'], ['602', '100', '1'], ['301', '8', '1']]
  for (const [index, [cls, length, count]] of seams.entries()) {
    await page.getByRole('button', { name: 'Add a seam' }).click()
    await seam(row(page, index + 1), cls, length, count)
  }
}

test('the guide\'s first worked example, typed into the page, gives the guide\'s answers', async ({ page }) => {
  await startEmpty(page)
  await typeTheGuideExample(page)
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()

  const result = page.getByTestId('result')
  await expect(result).toContainText('Example order 1')
  await expect(result).toContainText('Net thread per garment 44.1743 m; with waste 50.8005 m.')
  const needle = page.getByTestId('items').locator('tr[data-item="needle-example"]')
  const looper = page.getByTestId('items').locator('tr[data-item="looper-example"]')
  await expect(needle.locator('[data-col="per-garment"]')).toContainText('9.2210 m')
  await expect(looper.locator('[data-col="per-garment"]')).toContainText('41.5795 m')
  await expect(needle.locator('[data-col="per-order"]')).toContainText('11,065.22 m')
  await expect(looper.locator('[data-col="per-order"]')).toContainText('49,895.38 m')
  await expect(needle.locator('[data-col="cones"]')).toHaveText('3')
  await expect(looper.locator('[data-col="cones"]')).toHaveText('10')
})

test('the units switch shows the same saved result in yards and pounds', async ({ page }) => {
  await startEmpty(page)
  await typeTheGuideExample(page)
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()
  const needle = page.getByTestId('items').locator('tr[data-item="needle-example"]')
  await expect(needle.locator('[data-col="per-order"]')).toContainText('11,065.22 m')

  await page.getByRole('button', { name: 'Yards and pounds' }).click()
  // 11065.22 m ÷ 0.9144 = 12101.07 yd.
  await expect(needle.locator('[data-col="per-order"]')).toContainText('12,101.07 yd')
  await expect(needle.locator('[data-col="per-order"]')).toContainText('lb')
  await page.getByRole('button', { name: 'Meters and grams' }).click()
  await expect(needle.locator('[data-col="per-order"]')).toContainText('11,065.22 m')
})

test('a field that is not a number stops the run and is named, before anything is sent', async ({ page }) => {
  await startEmpty(page)
  await page.getByLabel('Order quantity').fill('10')
  await page.getByRole('button', { name: 'Add a seam' }).click()
  await row(page, 1).getByLabel('Seam length', { exact: true }).fill('ten')
  let runs = 0
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/api/runs'))
      runs += 1
  })
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()
  await expect(page.getByTestId('problems')).toContainText('Row 1: Seam length is not a number.')
  expect(runs).toBe(0)
})

test('a missing input stops the run, and the engine names it', async ({ page }) => {
  await startEmpty(page)
  await page.getByLabel('Order quantity').fill('10')
  await page.getByRole('button', { name: 'Add a seam' }).click()
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()
  await expect(page.getByTestId('problems')).toContainText('length')
  await expect(page.getByTestId('result')).toHaveCount(0)
})

test('a run is saved, listed and opens again from Saved results', async ({ page }) => {
  await startEmpty(page)
  await typeTheGuideExample(page)
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()
  await expect(page.getByTestId('result')).toBeVisible()

  await page.getByRole('tab', { name: 'Saved results' }).click()
  const list = page.getByTestId('saved-list')
  await expect(list).toContainText('Example order 1')
  await list.getByRole('button', { name: /^Open result/ }).first().click()
  await expect(page.locator('[data-testid="result"]:visible')).toContainText('Net thread per garment 44.1743 m')
})

test('every export is a copy of the saved result, and the hand-off file carries no rate or cost', async ({ page }) => {
  await startEmpty(page)
  await typeTheGuideExample(page)
  await page.getByRole('button', { name: 'Calculate', exact: true }).click()
  const exports = page.getByTestId('exports')
  await expect(exports).toBeVisible()

  const links = await exports.getByRole('link').evaluateAll(anchors => anchors.map(a => (a as HTMLAnchorElement).href))
  expect(links).toHaveLength(4)
  const answers = await Promise.all(links.map(link => page.request.get(link)))
  for (const answer of answers)
    expect(answer.status()).toBe(200)
  const [csv, xlsx, pdf, json] = answers
  expect(await csv!.text()).toContain('Example order 1')
  expect((await xlsx!.body()).subarray(0, 2).toString()).toBe('PK')
  expect((await pdf!.body()).subarray(0, 5).toString()).toBe('%PDF-')

  const handoff = await json!.json()
  expect(handoff.format_version).toBe(1)
  expect(handoff.conventions_version).toBe('1.1')
  expect(handoff.calculator).toBe('thread-consumption-calculator')
  expect(handoff.order).toEqual({ name: 'Example order 1', quantity: 1200, unit: 'pieces' })
  expect(JSON.stringify(handoff)).not.toMatch(/cost|price|rate/i)
})

test('solo mode asks no one to sign in', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Calculate', exact: true })).toBeVisible()
  await expect(page.getByLabel('Password')).toHaveCount(0)
  await expect(page.getByTestId('who')).toHaveCount(0)
})

test('the guide opens in both languages', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('tab', { name: 'Guide' }).click()
  await expect(page.getByTestId('guide')).toContainText('Expect net per garment: 44.1743 m')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await page.getByRole('tab', { name: 'Guía' }).click()
  await expect(page.getByTestId('guide')).toContainText('44.1743 m')
})
