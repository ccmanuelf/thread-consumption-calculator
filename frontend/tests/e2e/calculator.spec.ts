import type { Locator, Page } from '@playwright/test'
import { expect, test } from '@playwright/test'

// The calculator through its real wiring: the page, the API, the engine and the SQLite file, started by
// playwright.config.ts on a database of its own. The worked example is the User Guide's first one (SPEC, known answer 1).
// Tests share that database, so none relies on what another saved: each starts from the sample or from its own order.

test.describe.configure({ mode: 'serial' })

const editor = (page: Page) => page.getByTestId('operations-editor')
const row = (page: Page, n: number) => editor(page).locator(`li[data-row="${n}"]`)
const field = (target: Locator, key: string) => target.locator(`[data-key="${key}"]`)

async function open(page: Page, units: 'us' | 'metric' = 'metric') {
  await page.addInitScript(u => localStorage.setItem('units', u), units)
  await page.goto('/')
  // The quick check opens first; Calculate is its own tab, one press away.
  await page.getByRole('tab', { name: 'Calculate', exact: true }).click()
  await expect(editor(page).locator('li').first()).toBeVisible()
}

// The sample order, whatever the page opened with: a returning user gets their last order instead.
async function toSample(page: Page) {
  if (await page.getByTestId('load-sample').isVisible())
    await page.getByTestId('load-sample').click()
  await expect(page.getByTestId('start-own')).toBeVisible()
}

// An empty order of the person's own: one blank seam row.
async function startEmpty(page: Page) {
  await toSample(page)
  await page.getByTestId('start-own').click()
  await expect(editor(page).locator('li')).toHaveCount(1)
}

// Density, thickness and where the ratio comes from sit under "Fine-tune this seam", folded until opened.
async function openFineTune(target: Locator) {
  const fine = target.getByTestId('fine-tune')
  if (!(await fine.evaluate(el => (el as HTMLDetailsElement).open)))
    await fine.locator('summary').click()
  await expect(field(target, 'density')).toBeVisible()
}

async function seam(target: Locator, cls: string, length: string, count: string) {
  await target.getByLabel('Stitch class', { exact: true }).selectOption(cls)
  await field(target, 'length').fill(length)
  await target.getByLabel('Seam length unit').selectOption('cm')
  await field(target, 'count').fill(count)
  await openFineTune(target)
  await field(target, 'density').fill('12')
  await target.getByLabel('Stitch density unit').selectOption('SPI')
  await field(target, 'thickness').fill('1')
  await target.getByLabel('Material thickness unit').selectOption('mm')
}

async function typeTheGuideExample(page: Page) {
  await page.getByLabel('Order name').fill('Example order 1')
  await page.getByLabel('Order quantity', { exact: true }).fill('1200')
  const seams: [string, string, string][] = [['514', '12', '2'], ['514', '50', '2'], ['602', '100', '1'], ['301', '8', '1']]
  for (const [index, [cls, length, count]] of seams.entries()) {
    if (index > 0)
      await page.getByTestId('add-seam').click()
    await seam(row(page, index + 1), cls, length, count)
  }
}

const itemRow = (page: Page, id: string) => page.getByTestId('items').locator(`tr[data-item="${id}"]`)

test('a new person meets the sample order with its note, and any change makes it their own', async ({ page }) => {
  await open(page)
  await toSample(page)
  await expect(editor(page).locator('li')).toHaveCount(4)
  await expect(page.getByTestId('sample-note')).toContainText('Based on a published study')
  await expect(page.getByTestId('answer-value')).toBeVisible()
  await expect(page.getByTestId('guide-hint')).toContainText('sample order')
  // The sample names its own made-up product, so the answer says what the numbers are for
  await expect(page.locator('#run-product')).toHaveValue('Denim jeans, sample style')
  // The sample's fine-tuning starts folded like any seam's, and says it holds values
  for (const n of [1, 2, 3, 4]) {
    await expect(row(page, n).getByTestId('fine-tune')).not.toHaveAttribute('open', '')
    await expect(row(page, n).getByTestId('fine-set')).toBeVisible()
  }
  await expect(page.getByTestId('answer-product')).toContainText('For: Denim jeans, sample style')

  await field(row(page, 1), 'length').fill('12')
  await expect(page.getByTestId('sample-note')).toContainText('The system is configurable')
  await expect(page.getByTestId('load-sample')).toBeVisible()
})

test('the guide\'s first worked example, typed into the page, gives the guide\'s answers while typing', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)

  await expect(page.getByTestId('result')).toContainText('Net thread per garment 44.1743 m; with waste 50.8005 m.')
  await expect(page.getByTestId('answer-value')).toHaveText('0.997')
  await expect(itemRow(page, 'needle-example').locator('[data-col="per-garment"]')).toContainText('9.2210 m')
  await expect(itemRow(page, 'looper-example').locator('[data-col="per-garment"]')).toContainText('41.5795 m')
  await expect(itemRow(page, 'needle-example').locator('[data-col="per-order"]')).toContainText('11,065.22 m')
  await expect(itemRow(page, 'looper-example').locator('[data-col="per-order"]')).toContainText('49,895.38 m')
  await expect(itemRow(page, 'needle-example').locator('[data-col="cones"]')).toHaveText('3')
  await expect(itemRow(page, 'looper-example').locator('[data-col="cones"]')).toHaveText('10')
  // The answer leads with the BOM figure: grams per garment, all thread items together, then one line per item
  // (9.2210 m × 27 tex ÷ 1000 = 0.249 g; 41.5795 m × 18 tex ÷ 1000 = 0.748 g), then the order's weight.
  await expect(page.getByTestId('answer-card')).toContainText('Thread per garment, by weight (BOM)')
  const bom = page.getByTestId('bom-lines')
  await expect(bom.locator('li[data-item="needle-example"]')).toContainText('0.249 g')
  await expect(bom.locator('li[data-item="looper-example"]')).toContainText('0.748 g')
  await expect(page.getByTestId('answer-second')).toHaveText('1,197 g for 1,200 garments')
  await expect(page.getByTestId('answer-second')).not.toContainText('cone')
  // A default the run took reads in words: the ratio path is calculated from the stitch
  await expect(page.getByTestId('defaults-used')).toContainText('Calculated from the stitch')
  await expect(page.getByTestId('defaults-used')).not.toContainText('parametric')
  // Nothing is saved until Save, so there are no exports yet.
  await expect(page.getByTestId('exports')).toHaveCount(0)
})

test('the math view writes out every number, and See the math goes there', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  await expect(page.getByTestId('answer-value')).toHaveText('0.997')
  const math = page.getByTestId('math')
  // Folded until asked for; See the math opens it and takes the reader there
  await expect(math.getByTestId('fold-toggle')).toHaveAttribute('aria-expanded', 'false')
  await expect(math.getByTestId('math-body')).toBeHidden()
  await page.getByTestId('see-math').click()
  await expect(math.getByTestId('fold-toggle')).toHaveAttribute('aria-expanded', 'true')
  await expect(math.getByTestId('math-body')).toBeVisible()
  const heading = math.getByRole('heading', { name: 'The math behind every number' })
  await expect(heading).toBeFocused()
  // It lands below the slim answer bar (44 px), not under it.
  await expect.poll(async () => (await heading.boundingBox())!.y).toBeGreaterThanOrEqual(44)
  expect(await math.getByTestId('math-step').count()).toBeGreaterThan(5)
  await expect(math).toContainText('Stitch length, row 1 (mm)')
  await expect(math).toContainText('2.116667')
  await expect(math).toContainText('Thread per garment, all items (m)')
  // The answer's BOM figure is worked out in the math too
  await expect(math).toContainText('Thread per garment by weight, all items (g)')
  await expect(math).toContainText('0.997')
})

test('the answer leads and the working detail starts folded, each section one press away', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  await expect(page.getByTestId('answer-value')).toHaveText('0.997')
  // The answer and the thread to buy stay in view
  await expect(page.getByTestId('items-panel')).toBeVisible()
  for (const section of ['math', 'items-section', 'ops-section']) {
    const toggle = page.getByTestId(section).getByTestId('fold-toggle')
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await expect(page.locator(`[id="${await toggle.getAttribute('aria-controls')}"]`)).toBeHidden()
  }
  await expect(page.getByTestId('items')).toBeHidden()
  await expect(page.getByTestId('operations')).toBeHidden()
  // The button names its section for a screen reader, and opens and closes from the keyboard
  await expect(page.getByRole('button', { name: 'Show Operations' })).toHaveCount(1)
  const ops = page.getByTestId('ops-section').getByTestId('fold-toggle')
  await ops.focus()
  await page.keyboard.press('Enter')
  await expect(ops).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByTestId('operations').locator('tr[data-row="1"]')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Hide Operations' })).toBeFocused()
  await page.keyboard.press('Space')
  await expect(page.getByTestId('operations')).toBeHidden()
  // Opening one leaves the others as they were
  await expect(page.getByTestId('items-section').getByTestId('fold-toggle')).toHaveAttribute('aria-expanded', 'false')
})

test('the units switch shows the same answer in yards and pounds', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  const perOrder = itemRow(page, 'needle-example').locator('[data-col="per-order"]')
  await expect(perOrder).toContainText('11,065.22 m')
  await page.getByRole('button', { name: 'Yards and pounds' }).click()
  // 11,065.22 m ÷ 0.9144 = 12,101.07 yd; 0.997398 g ÷ 453.59237 = 0.00220 lb.
  await expect(perOrder).toContainText('12,101.07 yd')
  await expect(page.getByTestId('answer-value')).toHaveText('0.00220')
  await expect(page.getByTestId('answer-second')).toHaveText('2.64 lb for 1,200 garments')
  await page.getByRole('button', { name: 'Meters and grams' }).click()
  await expect(perOrder).toContainText('11,065.22 m')
})

test('in metric, a blank density and thickness name their defaults in the row\'s own units', async ({ page }) => {
  await open(page, 'metric')
  await startEmpty(page)
  await expect(field(row(page, 1), 'density')).toHaveAttribute('placeholder', 'Default: 4.72 st/cm')
  await expect(field(row(page, 1), 'thickness')).toHaveAttribute('placeholder', 'Default: 1 mm')
})

test('a field that is not a number is named, and nothing is sent', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  let calls = 0
  page.on('request', (request) => {
    if (request.method() === 'POST' && /\/api\/(preview|runs)/.test(request.url()))
      calls += 1
  })
  await field(row(page, 1), 'length').fill('ten')
  await expect(page.getByTestId('problems')).toContainText('Seam length')
  await expect(page.getByTestId('answer-empty')).toBeVisible()
  expect(calls).toBe(0)
})

test('with a seam length missing, the answer waits and the guide names the row', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await expect(page.getByTestId('answer-empty')).toContainText('Enter a seam length')
  await expect(page.getByTestId('guide-hint')).toContainText('row 1')
  await field(row(page, 1), 'length').fill('50')
  await expect(page.getByTestId('answer-value')).toBeVisible()
})

test('a run is saved, listed, opens again from Saved results and exports copies of itself', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  await expect(page.getByTestId('answer-value')).toHaveText('0.997')
  await expect(page.getByTestId('answer-product')).toHaveText('For: product not named in the order')
  await page.locator('#run-product').fill('Example jeans, style 1001')
  await page.locator('#run-description').fill('Example fabric')
  await expect(page.getByTestId('answer-product')).toHaveText('For: Example jeans, style 1001 · Example fabric')
  await page.getByTestId('save').click()
  const exports = page.getByTestId('exports')
  await expect(exports).toBeVisible()
  // Saved: the button says so and waits for a change, so a second press cannot store the run twice; the exports sit
  // under the answer, in view without scrolling.
  await expect(page.getByTestId('save')).toHaveText('Saved')
  await expect(page.getByTestId('save')).toBeDisabled()
  await expect(exports).toBeInViewport()

  const links = await exports.getByRole('link').evaluateAll(anchors => anchors.map(a => (a as HTMLAnchorElement).href))
  expect(links).toHaveLength(4)
  const answers = await Promise.all(links.map(link => page.request.get(link)))
  for (const answer of answers)
    expect(answer.status()).toBe(200)
  const [pdf, xlsx, csv, json] = answers
  expect((await pdf!.body()).subarray(0, 5).toString()).toBe('%PDF-')
  expect((await xlsx!.body()).subarray(0, 2).toString()).toBe('PK')
  expect(await csv!.text()).toContain('Example order 1')
  expect(await csv!.text()).toContain('Example jeans, style 1001')
  const handoff = await json!.json()
  expect(handoff.conventions_version).toBe('1.3')
  expect(handoff.order).toEqual({ name: 'Example order 1', quantity: 1200, unit: 'pieces' })
  expect(JSON.stringify(handoff)).not.toMatch(/cost|price|rate/i)

  await page.getByRole('tab', { name: 'Saved results' }).click()
  const list = page.getByTestId('saved-list')
  await expect(list).toContainText('Example order 1')
  await expect(list.locator('tr', { hasText: 'Example order 1' })).toHaveCount(1)
  await list.getByRole('button', { name: /^Open result/ }).first().click()
  await expect(page.locator('[data-testid="result"]:visible')).toContainText('Net thread per garment 44.1743 m')
})

test('each saved result opens with its detail folded, whatever was open on the one before', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  for (const [i, name] of ['Fold check A', 'Fold check B'].entries()) {
    // A change to an input as well as the name, so the second run is a new result to save
    await page.getByLabel('Order quantity', { exact: true }).fill(['1200', '1300'][i])
    await page.getByLabel('Order name').fill(name)
    await page.getByTestId('save').click()
    await expect(page.getByTestId('save')).toHaveText('Saved')
  }
  await page.getByRole('tab', { name: 'Saved results' }).click()
  const list = page.getByTestId('saved-list')
  const saved = page.getByTestId('saved-result')
  await list.locator('tr', { hasText: 'Fold check A' }).getByRole('button', { name: /^Open result/ }).click()
  await saved.getByTestId('math').getByTestId('fold-toggle').click()
  await expect(saved.getByTestId('math-body')).toBeVisible()
  await list.locator('tr', { hasText: 'Fold check B' }).getByRole('button', { name: /^Open result/ }).click()
  await expect(saved.getByTestId('math').getByTestId('fold-toggle')).toHaveAttribute('aria-expanded', 'false')
  await expect(saved.getByTestId('math-body')).toBeHidden()
})

test('clearing your own order asks first; Keep editing keeps it, and Undo brings a cleared order back', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await field(row(page, 1), 'length').fill('50')
  await page.getByTestId('clear-order').click()
  await expect(page.getByTestId('clear-keep')).toBeFocused()
  await page.getByTestId('clear-keep').click()
  await expect(field(row(page, 1), 'length')).toHaveValue('50')

  await page.getByTestId('clear-order').click()
  await page.getByTestId('clear-yes').click()
  await expect(field(row(page, 1), 'length')).toHaveValue('')
  await page.getByTestId('undo-note').getByRole('button', { name: /Undo/ }).click()
  await expect(field(row(page, 1), 'length')).toHaveValue('50')
})

test('rows pasted from a spreadsheet fill the order, and Enter in the last length adds a row', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await field(row(page, 1), 'length').focus()
  await page.evaluate(() => {
    const data = new DataTransfer()
    data.setData('text/plain', '12\t2\n50\t2\n')
    document.activeElement!.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }))
  })
  await expect(editor(page).locator('li')).toHaveCount(2)
  await expect(field(row(page, 2), 'length')).toHaveValue('50')
  await expect(field(row(page, 2), 'count')).toHaveValue('2')

  await field(row(page, 2), 'length').press('Enter')
  await expect(editor(page).locator('li')).toHaveCount(3)
  await expect(field(row(page, 3), 'length')).toBeFocused()
})

test('solo mode asks no one to sign in', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('tab', { name: 'Calculate', exact: true })).toBeVisible()
  await expect(page.getByLabel('Password')).toHaveCount(0)
  await expect(page.getByTestId('who')).toContainText('Solo mode')
})

test('the guide opens in both languages, with its PowerUser and Admin part for the Admin', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('tab', { name: 'Guide' }).click()
  await expect(page.getByTestId('guide')).toContainText('44.1743 m')
  await expect(page.getByTestId('guide')).toContainText('For PowerUser and Admin')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await page.getByRole('tab', { name: 'Guía' }).click()
  await expect(page.getByTestId('guide')).toContainText('44.1743 m')
  await expect(page.getByTestId('guide')).toContainText('Para el Usuario avanzado y el Administrador')
})

test('the slim answer bar shows once the big number scrolls out of view', async ({ page }) => {
  await open(page)
  await toSample(page)
  await expect(page.getByTestId('answer-value')).toBeVisible()
  const slim = page.locator('.slim')
  await expect(slim).not.toHaveClass(/show/)
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await expect(slim).toHaveClass(/show/)
  await expect(slim.getByRole('button')).toContainText(await page.getByTestId('answer-value').innerText())
})

test('the motion switch turns animation off', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Motion', exact: true }).click()
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'off')
})

test.describe('on a device set to reduced motion', () => {
  test.use({ reducedMotion: 'reduce' })

  test('the motion switch starts off', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('data-motion', 'off')
  })
})

test.describe('at phone width', () => {
  test.use({ viewport: { width: 390, height: 900 } })

  test('Saved results keep Open in view, and Settings does not scroll sideways', async ({ page }) => {
    await open(page)
    await toSample(page)
    await page.getByTestId('save').click()
    await expect(page.getByTestId('save')).toHaveText('Saved')
    await page.getByRole('tab', { name: 'Saved results' }).click()
    const openButton = page.getByRole('button', { name: /^Open result/ }).first()
    await expect(openButton).toBeVisible()
    expect((await openButton.boundingBox())!.x + (await openButton.boundingBox())!.width).toBeLessThanOrEqual(390)
    await page.getByRole('tab', { name: 'Settings' }).click()
    await expect(page.getByLabel('What changed')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0)
  })

  test('a grey default and a long choice read whole, in Spanish too', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Spanish' }).click()
    await page.getByRole('tab', { name: 'Calcular', exact: true }).click()
    await startEmpty(page)
    const first = row(page, 1)
    await first.getByTestId('fine-tune').locator('summary').click()
    // Each field takes the row: its placeholder or chosen text fits inside the box
    for (const key of ['density', 'thickness']) {
      const fits = await field(first, key).evaluate((el) => {
        const input = el as HTMLInputElement
        const probe = document.createElement('span')
        probe.style.font = getComputedStyle(input).font
        probe.style.whiteSpace = 'pre'
        probe.textContent = input.placeholder
        document.body.append(probe)
        const wide = probe.getBoundingClientRect().width
        probe.remove()
        const style = getComputedStyle(input)
        return wide <= input.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
      })
      expect(fits, key).toBe(true)
    }
    // A field's own choice list (not a unit beside a number) takes the row
    const choices = first.locator('.f > select')
    expect(await choices.count()).toBeGreaterThan(2)
    for (const select of await choices.all()) {
      if (!(await select.isVisible()))
        continue
      expect((await select.boundingBox())!.width).toBeGreaterThan(250)
    }
  })

  test('the app bar keeps its controls on one row, the units switch included', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByTestId('units')).toBeVisible()
    const controls = page.getByTestId('shell-controls').locator(':scope > *')
    const middles = await controls.evaluateAll(items => items.map((item) => {
      const box = item.getBoundingClientRect()
      return box.top + box.height / 2
    }))
    expect(Math.max(...middles) - Math.min(...middles)).toBeLessThan(2)
    const right = await controls.evaluateAll(items => Math.max(...items.map(item => item.getBoundingClientRect().right)))
    expect(right).toBeLessThanOrEqual(390)
  })
})

test.describe('at the narrowest phone width', () => {
  test.use({ viewport: { width: 320, height: 800 } })

  for (const language of ['English', 'Spanish']) {
    test(`the page never scrolls sideways, in ${language}`, async ({ page }) => {
      await page.goto('/')
      if (language === 'Spanish')
        await page.getByRole('button', { name: 'Spanish' }).click()
      // The quick check, which opens first, never scrolls sideways either.
      await expect(page.getByTestId('quick-answer-value')).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0)
      await page.getByRole('tab', { name: language === 'Spanish' ? 'Calcular' : 'Calculate', exact: true }).click()
      await expect(editor(page).locator('li').first()).toBeVisible()
      // The units switch moves from the app bar to the tab row here, and still works.
      await expect(page.getByTestId('units')).toBeHidden()
      await expect(page.getByTestId('units-narrow')).toBeVisible()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      // On a failure, name the elements that reach past the screen's edge, so the cause is in the report.
      const wide = overflow === 0 ? [] : await page.evaluate(() => [...document.querySelectorAll('body *')]
        .filter(el => el.getBoundingClientRect().right > document.documentElement.clientWidth + 0.5)
        .slice(-6).map(el => `${el.tagName.toLowerCase()}.${[...el.classList].join('.')}[${el.getAttribute('data-testid') ?? ''}]`))
      expect(overflow, wide.join(' | ')).toBe(0)
    })
  }
})

test('a seam reads in the order a style arrives, in plain words, with its fine-tuning folded', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  const first = row(page, 1)
  // The stitch class reads by its name with the code beside it, and the ratio path in words
  await expect(first.getByLabel('Stitch class', { exact: true }).locator('option[value="514"]')).toHaveText('Over-edge, 4 threads (514)')
  const fine = first.getByTestId('fine-tune')
  await expect(fine).not.toHaveAttribute('open', '')
  await expect(field(first, 'density')).toBeHidden()
  await expect(fine.locator('summary svg')).toBeVisible()
  await openFineTune(first)
  // The default shown is the one the calculation uses: 1 mm reads 0.0394 in, not 0.04 in
  await first.getByLabel('Material thickness unit').selectOption('in')
  await expect(field(first, 'thickness')).toHaveAttribute('placeholder', 'Default: 0.0394 in')
  await expect(first.getByLabel('Ratio from').locator('option[value="parametric"]')).toHaveText('Calculated from the stitch')
  // The order comes after the operations: the operations editor stands above the order quantity
  const editorBox = (await editor(page).boundingBox())!
  const quantityBox = (await page.getByLabel('Order quantity', { exact: true }).boundingBox())!
  expect(quantityBox.y).toBeGreaterThan(editorBox.y + editorBox.height)
})

test('a one-run change names its setting from a list in plain words', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await typeTheGuideExample(page)
  await expect(page.getByTestId('answer-value')).toHaveText('0.997')
  const oneRun = page.getByTestId('one-run')
  await oneRun.getByRole('button', { name: 'Add a change' }).click()
  // Two short steps: the thread item by its name, then which of its values
  await oneRun.getByLabel('Setting', { exact: true }).selectOption({ label: 'Example needle thread' })
  await oneRun.getByLabel('Which value', { exact: true }).selectOption({ label: 'waste %' })
  await expect(oneRun.getByLabel('Setting path')).toHaveCount(0)
  await oneRun.getByLabel('Value for this run').fill('20')
  // 9.2210 m ÷ 1.15 × 1.20 = 9.6219 m of needle thread; × 27 tex ÷ 1000 = 0.260 g.
  await expect(page.getByTestId('bom-lines').locator('li[data-item="needle-example"]')).toContainText('0.260 g')
  // The run's changes read in the same plain words as the list, never as a stored path
  await expect(page.getByTestId('one-run-changes')).toContainText('Example needle thread: waste %: 20')
  await expect(page.getByTestId('result')).not.toContainText('catalog.needle-example')
  // A setting the list does not hold is still reachable by its path
  await oneRun.getByLabel('Setting', { exact: true }).selectOption({ label: 'Another setting, by its path' })
  await expect(oneRun.getByLabel('Setting path')).toBeVisible()
})

test('a one-run stitch class goes as text and is taken', async ({ page }) => {
  await open(page)
  await startEmpty(page)
  await field(row(page, 1), 'length').fill('10')
  await expect(page.getByTestId('answer-value')).toBeVisible()
  const oneRun = page.getByTestId('one-run')
  await oneRun.getByRole('button', { name: 'Add a change' }).click()
  await oneRun.getByLabel('Setting', { exact: true }).selectOption({ label: 'Stitch class (ISO 4915)' })
  await oneRun.getByLabel('Value for this run').fill('401')
  await expect(page.getByTestId('one-run-changes')).toContainText('Stitch class: 401')
  await expect(page.getByTestId('problems')).toHaveCount(0)
})

test('the operations table names where each ratio came from in the page language', async ({ page }) => {
  await open(page)
  await toSample(page)
  await page.getByRole('button', { name: 'Spanish' }).click()
  await page.getByTestId('ops-section').getByTestId('fold-toggle').click()
  const sources = page.getByTestId('operations').locator('tr[data-row] td:last-child')
  await expect(sources.first()).toBeVisible()
  const words = await sources.allInnerTexts()
  const spanish = ['Ingresado', 'Por defecto', 'Datos publicados', 'Derivado', 'Medido', 'Asignado a la clase más cercana', 'Estimado']
  expect(words.length).toBeGreaterThan(0)
  for (const word of words)
    expect(spanish).toContain(word.trim())
})

test('stored settings text and a refused run read in Spanish on the Spanish page', async ({ page }) => {
  await open(page)
  await page.getByRole('button', { name: 'Spanish' }).click()
  await page.getByRole('tab', { name: 'Ajustes' }).click()
  // A shipped event name and note, and the seed version's note, in the page's language; a code picked by its name.
  await expect(page.getByTestId('events')).toContainText('Botón')
  await expect(page.getByTestId('events')).toContainText('16 puntadas')
  await expect(page.getByTestId('history')).toContainText('Archivo inicial')
  const ratioFrom = page.getByTestId('settings').getByLabel('Razón desde', { exact: true })
  await expect(ratioFrom).toHaveValue('parametric')
  await expect(ratioFrom.locator('option:checked')).toHaveText('Calculada de la puntada')
  await page.getByRole('tab', { name: 'Calcular' }).click()
  await startEmpty(page)
  await field(row(page, 1), 'length').fill('10')
  await page.getByLabel('Cantidad de la orden', { exact: true }).fill('-5')
  // The backend's refusal comes back in the page's language.
  await expect(page.getByTestId('problems')).toContainText('Cantidad de la orden debe ser mayor que 0, no -5')
})
