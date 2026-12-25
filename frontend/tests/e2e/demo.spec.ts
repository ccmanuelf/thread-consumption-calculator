import type { Browser } from '@playwright/test'
import { expect, test } from '@playwright/test'
import { demoBackend } from './demo-server'

// The public demo through its real wiring: the built page, a backend started with THREAD_DEMO=1 (playwright.config.ts),
// the engine and the SQLite file. Each browser context is its own visitor, with its own cookie.

const line = 'Public demo: nothing is kept. Run and export as many times as you like.'
const second = 'What you type goes to this demo\'s server; other visitors don\'t see it.'

async function visitor(browser: Browser) {
  const context = await browser.newContext({ baseURL: demoBackend, viewport: { width: 1280, height: 800 } })
  const page = await context.newPage()
  await page.goto('/')
  await expect(page.getByRole('tab', { name: 'Quick check', exact: true })).toBeVisible()
  return { context, page }
}

test('two visitors: one saves a run, the other never sees it; the demo line and its second line show, with no Accounts and no settings save', async ({ browser }) => {
  const a = await visitor(browser)
  const b = await visitor(browser)

  for (const { page } of [a, b]) {
    await expect(page.getByTestId('demo-line')).toHaveText(line)
    await expect(page.getByTestId('demo-line-2')).toHaveText(second)
    await expect(page.getByRole('tab', { name: 'Accounts', exact: true })).toHaveCount(0)
    await expect(page.getByTestId('who')).toHaveCount(0)
  }

  // A runs the sample on Calculate (a new visitor opens on it) and saves it.
  await a.page.getByRole('tab', { name: 'Calculate', exact: true }).click()
  await expect(a.page.getByTestId('demo-line')).toHaveText(line)
  await expect(a.page.getByTestId('demo-line-2')).toHaveText(second)
  await expect(a.page.getByTestId('start-own')).toBeVisible()
  await a.page.getByTestId('save').click()
  await expect(a.page.getByTestId('save')).toHaveText('Saved')
  const mine = await (await a.page.request.get('/api/runs')).json() as { id: number }[]
  expect(mine).toHaveLength(1)
  const id = mine[0]!.id
  await a.page.getByRole('tab', { name: 'Saved results', exact: true }).click()
  await expect(a.page.getByTestId('saved-list').locator('tbody tr')).toHaveCount(1)
  await expect(a.page.getByTestId('saved-list')).toContainText('Solo user')

  // B's saved list lacks it, and B reading or exporting it by its number answers 404.
  await b.page.getByRole('tab', { name: 'Saved results', exact: true }).click()
  await expect(b.page.getByText('No saved results yet.')).toBeVisible()
  await expect(b.page.getByTestId('saved-list')).toHaveCount(0)
  expect((await b.page.request.get(`/api/runs/${id}`)).status()).toBe(404)
  expect((await b.page.request.get(`/api/runs/${id}/export?format=csv`)).status()).toBe(404)
  // B opens on the sample too, not on A's order.
  await b.page.getByRole('tab', { name: 'Calculate', exact: true }).click()
  await expect(b.page.getByTestId('start-own')).toBeVisible()

  // Settings: no save, and the line that values change for one run only.
  await a.page.getByRole('tab', { name: 'Settings', exact: true }).click()
  await expect(a.page.getByTestId('settings')).toContainText('In the public demo these values are shared and stay as they are')
  await expect(a.page.getByRole('button', { name: 'Save settings' })).toHaveCount(0)
  await expect(a.page.getByTestId('demo-line')).toHaveText(line)
  await expect(a.page.getByTestId('demo-line-2')).toHaveText(second)

  await a.context.close()
  await b.context.close()
})
