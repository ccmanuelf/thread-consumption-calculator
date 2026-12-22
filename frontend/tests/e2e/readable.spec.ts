import type { Page } from '@playwright/test'
import { expect, test } from '@playwright/test'

// Every hint and every choice reads whole, in both languages, on a desktop and on a phone: the Run screen with the
// sample loaded, every seam's fine-tuning open and a one-run change started, then each other tab. A field whose grey
// hint, typed text or longest choice is wider than the room inside its box is named with both widths, so a failure
// says what to fix.

interface Cut { where: string, text: string, needs: number, has: number }

async function cutText(page: Page, where: string): Promise<Cut[]> {
  return page.evaluate((where) => {
    const probe = document.createElement('span')
    probe.style.position = 'absolute'
    probe.style.visibility = 'hidden'
    probe.style.whiteSpace = 'pre'
    document.body.append(probe)
    const widthOf = (text: string, el: Element) => {
      probe.style.font = getComputedStyle(el).font
      probe.style.letterSpacing = getComputedStyle(el).letterSpacing
      probe.textContent = text
      return probe.getBoundingClientRect().width
    }
    const visible = (el: Element) => {
      const box = el.getBoundingClientRect()
      return box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== 'hidden'
    }
    const name = (el: Element) => {
      const id = el.getAttribute('id')
      const label = id ? document.querySelector(`label[for="${id}"]`)?.textContent : null
      return `${el.tagName.toLowerCase()} ${label?.trim() || el.getAttribute('aria-label') || id || ''}`.trim()
    }
    const cuts: { where: string, text: string, needs: number, has: number }[] = []
    for (const el of document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=hidden]), select')) {
      if (!visible(el))
        continue
      const style = getComputedStyle(el)
      // A native select keeps about 20 px on its right for its arrow.
      const room = el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
        - (el.tagName === 'SELECT' ? 20 : 0)
      const texts = el.tagName === 'SELECT'
        ? [...(el as HTMLSelectElement).options].map(o => o.text)
        : [(el as HTMLInputElement).placeholder, (el as HTMLInputElement).value]
      for (const text of texts.filter(Boolean)) {
        const needs = widthOf(text, el)
        if (needs > room + 0.5)
          cuts.push({ where: `${where}: ${name(el)}`, text, needs: Math.round(needs), has: Math.round(room) })
      }
    }
    // Any other text cut short: an element that hides what does not fit and has more than it shows.
    for (const el of document.querySelectorAll('body *')) {
      if (!visible(el) || el.matches('input, select, textarea, svg, svg *'))
        continue
      const style = getComputedStyle(el)
      const hides = style.textOverflow === 'ellipsis' || style.overflowX === 'hidden' || style.overflowX === 'clip'
      if (hides && el.scrollWidth > el.clientWidth + 1 && (el.textContent ?? '').trim())
        cuts.push({ where: `${where}: ${el.tagName.toLowerCase()}.${el.className}`, text: (el.textContent ?? '').trim().slice(0, 60), needs: el.scrollWidth, has: el.clientWidth })
    }
    probe.remove()
    return cuts
  }, where)
}

for (const language of ['English', 'Spanish'] as const) {
  for (const [device, viewport] of [['desktop', { width: 1280, height: 900 }], ['phone', { width: 390, height: 900 }]] as const) {
    test(`every hint and choice reads whole, in ${language}, on a ${device}`, async ({ page }) => {
      await page.setViewportSize(viewport)
      await page.goto('/')
      if (language === 'Spanish')
        await page.getByRole('button', { name: 'Spanish' }).click()
      const editor = page.getByTestId('operations-editor')
      await expect(editor.locator('li').first()).toBeVisible()
      if (await page.getByTestId('load-sample').isVisible())
        await page.getByTestId('load-sample').click()
      await expect(editor.locator('li')).toHaveCount(4)
      for (const fine of await page.getByTestId('fine-tune').all()) {
        if (!(await fine.evaluate(el => (el as HTMLDetailsElement).open)))
          await fine.locator('summary').click()
      }
      // Every kind of field: an event row, a measured ratio with each method, a one-run change on a thread item (its
      // second step shows) and one by its path.
      await page.getByTestId('add-event').click()
      const first = editor.locator('li[data-row="1"]')
      await first.locator('select[id$="path"]').selectOption('measured')
      const cuts: Cut[] = []
      for (const method of ['unravel', 'weighing', 'library', 'ratio']) {
        await first.locator('select[id$="method"]').selectOption(method)
        cuts.push(...await cutText(page, `${device} ${language} Run, measured by ${method}`))
      }
      const oneRun = page.getByTestId('one-run')
      await oneRun.locator('button.obtn').click()
      await oneRun.locator('select[id^="one-pick-"]').first().selectOption('catalog.spun-polyester-63')
      await oneRun.locator('button.obtn').click()
      await oneRun.locator('select[id^="one-pick-"]').nth(1).selectOption('__other')
      cuts.push(...await cutText(page, `${device} ${language} Run`))
      // A saved result, open on Saved results (the measured ratio, left without a value, goes back to its default)
      await first.locator('select[id$="path"]').selectOption('')
      await oneRun.locator('input[id^="one-value-"]').first().fill('7')
      await oneRun.locator('input[id^="one-path-"]').fill('defaults.count.value')
      await oneRun.locator('input[id^="one-value-"]').nth(1).fill('2')
      await page.getByTestId('save').click()
      await expect(page.getByTestId('exports')).toBeVisible()
      const tabs = page.getByRole('tab')
      for (let k = 1; k < await tabs.count(); k++) {
        await tabs.nth(k).click()
        await page.waitForTimeout(300)
        const open = page.getByRole('button', { name: /^(Open result|Abrir el resultado)/ }).first()
        if (await open.isVisible())
          await open.click()
        cuts.push(...await cutText(page, `${device} ${language} ${(await tabs.nth(k).innerText()).trim()}`))
      }
      expect(cuts).toEqual([])
    })
  }
}
