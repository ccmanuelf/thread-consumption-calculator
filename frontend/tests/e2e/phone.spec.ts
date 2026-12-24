import type { Page } from '@playwright/test'
import { expect, test } from '@playwright/test'

// On a 360 × 800 phone, in English and Spanish, every screen other than the quick check (which has its own test,
// quick.spec.ts) with every part open: the full planner, Saved results with a result open, Settings with every
// section open, the Guide, Accounts and the app bar and tabs over them. On each: nothing wider than the screen and no
// sideways scroll, every visible button, link, field, choice, fold and tab at least 44 px tall (and 44 px wide when it
// shows only an icon), no visible text under 14 px, no word broken one letter per line, and the app's title whole.

const TABS = {
  English: { quick: 'Quick check', run: 'Calculate', saved: 'Saved results', settings: 'Settings', guide: 'Guide', accounts: 'Accounts' },
  Spanish: { quick: 'Revisión rápida', run: 'Calcular', saved: 'Resultados guardados', settings: 'Ajustes', guide: 'Guía', accounts: 'Cuentas' },
} as const

// What a phone shows wrong on one screen, each named with where it is, so a failure says what to fix.
async function phoneProblems(page: Page, where: string): Promise<string[]> {
  return page.evaluate((where) => {
    const problems: string[] = []
    const width = document.documentElement.clientWidth
    const shown = (el: Element) => {
      const box = el.getBoundingClientRect()
      return box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('.sr-only')
    }
    const name = (el: Element) => {
      const text = (el.textContent ?? '').trim().replace(/\s+/g, ' ').slice(0, 40)
      return `${el.tagName.toLowerCase()}${el.className && typeof el.className === 'string' ? `.${el.className.trim().split(/\s+/).slice(0, 3).join('.')}` : ''} "${text || el.getAttribute('aria-label') || ''}"`
    }
    // Allowed: a wide table inside a box of its own that scrolls sideways (overflow-x auto), where that box itself
    // fits the screen. The result and settings tables keep each column readable that way, and the page does not move.
    const inScrollBox = (el: Element) => {
      for (let up = el.parentElement; up && up !== document.body; up = up.parentElement) {
        const overflow = getComputedStyle(up).overflowX
        if (overflow === 'auto' || overflow === 'scroll') {
          const box = up.getBoundingClientRect()
          return box.left >= -0.5 && box.right <= width + 0.5
        }
      }
      return false
    }

    const sideways = document.documentElement.scrollWidth - width
    if (sideways > 0)
      problems.push(`${where}: the page scrolls sideways by ${sideways} px`)

    for (const el of document.querySelectorAll('body *')) {
      if (!shown(el) || el.matches('svg *'))
        continue
      const box = el.getBoundingClientRect()
      if ((box.right > width + 0.5 || box.left < -0.5) && !inScrollBox(el))
        problems.push(`${where}: ${name(el)} runs off the screen (${Math.round(box.left)} to ${Math.round(box.right)} of ${width} px)`)
      const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent ?? '').join('').trim()
      if (!text)
        continue
      const style = getComputedStyle(el)
      const size = Number.parseFloat(style.fontSize)
      if (size < 14)
        problems.push(`${where}: ${name(el)} is ${size} px text`)
      // One letter per line: the box has room for under two characters while its text is longer than three.
      const probe = document.createElement('canvas').getContext('2d')!
      probe.font = style.font
      if (text.length > 3 && box.width < probe.measureText('nn').width)
        problems.push(`${where}: ${name(el)} is ${Math.round(box.width)} px wide, one letter per line`)
    }

    const controls = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=tab], [role=switch]'
    for (const el of document.querySelectorAll(controls)) {
      if (!shown(el))
        continue
      const box = el.getBoundingClientRect()
      // Allowed: a check box inside a label that is itself at least 44 × 44 px; the label is the tap target, and a
      // tap anywhere on it ticks the box.
      const label = el.matches('input[type=checkbox]') ? el.closest('label') : null
      if (label) {
        const around = label.getBoundingClientRect()
        if (around.width >= 44 && around.height >= 44)
          continue
      }
      const iconOnly = !(el.textContent ?? '').trim() && !el.matches('input, select, textarea')
      if (Math.round(box.height) < 44 || (iconOnly && Math.round(box.width) < 44))
        problems.push(`${where}: ${name(el)} is ${Math.round(box.width)} × ${Math.round(box.height)} px`)
    }

    const title = document.querySelector('header h1')!
    if (title.scrollWidth > title.clientWidth)
      problems.push(`${where}: the title "${title.textContent?.trim()}" is cut (${title.scrollWidth} > ${title.clientWidth} px)`)
    return problems
  }, where)
}

async function openFolds(page: Page) {
  for (const fold of await page.getByTestId('fold-toggle').all()) {
    if (await fold.isVisible() && (await fold.getAttribute('aria-expanded')) === 'false')
      await fold.click()
  }
}

// Opens every closed fold on the page that a person opens by its summary: a seam's fine-tuning, a math step, a trace.
async function openDetails(page: Page) {
  for (const details of await page.locator('details').all()) {
    if (await details.locator('summary').first().isVisible() && !(await details.evaluate(el => (el as HTMLDetailsElement).open)))
      await details.locator('summary').first().click()
  }
}

test.describe('on a 360 × 800 phone', () => {
  test.use({ viewport: { width: 360, height: 800 } })
  test.setTimeout(120_000)

  for (const language of ['English', 'Spanish'] as const) {
    const tab = (page: Page, key: keyof typeof TABS.English) => page.getByRole('tab', { name: TABS[language][key], exact: true })

    test(`every screen fits, every tap target is 44 px and no text is under 14 px, in ${language}`, async ({ page }) => {
      await page.goto('/')
      if (language === 'Spanish')
        await page.getByRole('button', { name: 'Spanish' }).click()
      await expect(page.getByTestId('quick-answer-value')).toBeVisible()
      const problems: string[] = await phoneProblems(page, `${language} quick check, app bar and tabs`)

      // The full planner, on the sample, with the step-by-step guide on, every fine-tuning open, an event row, the
      // clear question, every way to measure a ratio and two one-run changes.
      await tab(page, 'run').click()
      const editor = page.getByTestId('operations-editor')
      await expect(editor.locator('li').first()).toBeVisible()
      if (await page.getByTestId('load-sample').isVisible())
        await page.getByTestId('load-sample').click()
      await expect(editor.locator('li')).toHaveCount(4)
      const guide = page.getByTestId('guide-switch')
      if ((await guide.getAttribute('aria-checked')) !== 'true')
        await guide.click()
      await page.getByTestId('add-event').click()
      await openDetails(page)
      if (await page.getByTestId('clear-order').isVisible()) {
        await page.getByTestId('clear-order').click()
        problems.push(...await phoneProblems(page, `${language} Calculate, asking before it clears`))
        await page.getByTestId('clear-keep').click()
      }
      const first = editor.locator('li[data-row="1"]')
      await first.locator('select[id$="path"]').selectOption('measured')
      for (const method of ['unravel', 'weighing', 'library', 'ratio']) {
        await first.locator('select[id$="method"]').selectOption(method)
        problems.push(...await phoneProblems(page, `${language} Calculate, measured by ${method}`))
      }
      await first.locator('select[id$="path"]').selectOption('')
      const oneRun = page.getByTestId('one-run')
      await oneRun.locator('button.obtn').click()
      await oneRun.locator('select[id^="one-pick-"]').first().selectOption('catalog.spun-polyester-63')
      await oneRun.locator('button.obtn').click()
      await oneRun.locator('select[id^="one-pick-"]').nth(1).selectOption('__other')
      problems.push(...await phoneProblems(page, `${language} Calculate, the order`))
      await oneRun.locator('input[id^="one-value-"]').first().fill('7')
      await oneRun.locator('input[id^="one-path-"]').fill('defaults.count.value')
      await oneRun.locator('input[id^="one-value-"]').nth(1).fill('2')

      // The answer saved, with its exports, the math, the tables and every trace open.
      await page.getByTestId('save').click()
      await expect(page.getByTestId('exports')).toBeVisible()
      await openFolds(page)
      await openDetails(page)
      problems.push(...await phoneProblems(page, `${language} Calculate, the saved answer`))

      // Saved results, with that result open and every part of it open.
      await tab(page, 'saved').click()
      await page.getByRole('button', { name: /^(Open result|Abrir el resultado)/ }).first().click()
      await expect(page.getByTestId('saved-result')).toBeVisible()
      await openFolds(page)
      await openDetails(page)
      problems.push(...await phoneProblems(page, `${language} Saved results`))

      // Settings, with every section open: the defaults, the catalog, the events, all settings as JSON, the note and
      // the history.
      await tab(page, 'settings').click()
      await expect(page.getByTestId('settings')).toBeVisible()
      await openDetails(page)
      problems.push(...await phoneProblems(page, `${language} Settings`))

      await tab(page, 'guide').click()
      await expect(page.getByTestId('guide')).toBeVisible()
      problems.push(...await phoneProblems(page, `${language} Guide`))

      expect(problems).toEqual([])
    })

    // The Accounts tab shows only to an Admin in team mode, so the page is told it is in team mode, signed in as an
    // Admin, with an account of each role.
    test(`the Accounts tab and the team app bar fit, with 44 px tap targets and no text under 14 px, in ${language}`, async ({ page }) => {
      await page.route('**/api/me', route => route.fulfill({ json: { mode: 'team', user: 'example-admin', role: 'admin', needs_admin: false } }))
      const roles = ['admin', 'poweruser', 'creator', 'reader']
      await page.route('**/api/users', route => route.request().method() === 'GET'
        ? route.fulfill({ json: roles.map((role, k) =>
          ({ id: k + 1, username: `example-${role}`, role, active: true })) })
        : route.continue())
      await page.goto('/')
      if (language === 'Spanish')
        await page.getByRole('button', { name: 'Spanish' }).click()
      await tab(page, 'accounts').click()
      await expect(page.getByTestId('accounts')).toBeVisible()
      // The rows load after the table, so the check waits for every seeded account before it measures.
      await expect(page.getByTestId('active-target')).toHaveCount(roles.length)
      expect(await phoneProblems(page, `${language} Accounts`)).toEqual([])
    })
  }
})
