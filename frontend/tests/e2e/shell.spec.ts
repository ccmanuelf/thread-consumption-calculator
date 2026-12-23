import type { Page } from '@playwright/test'
import { expect, test } from '@playwright/test'
import { asCssRgb, goToDark, token } from './helpers'

const html = 'html'

function apiStatus(page: Page) {
  return page.getByTestId('api-status')
}

// A page Playwright drives never reports hidden, headless or in a real window (measured),
// so this sets the state a tab switch sets and fires the event a tab switch fires.
async function setVisibility(page: Page, state: 'hidden' | 'visible') {
  await page.evaluate((next) => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => next })
    document.dispatchEvent(new Event('visibilitychange'))
  }, state)
}

async function hideAndShow(page: Page) {
  await setVisibility(page, 'hidden')
  await setVisibility(page, 'visible')
}

test('the API status sits in a live region that is there before the answer arrives', async ({ page }) => {
  // Screen readers announce a change inside an existing live region; one that appears already filled is often skipped.
  let release!: () => void
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/health', async (route) => {
    await held
    await route.continue()
  })
  await page.goto('/')
  const region = page.locator('header').getByRole('status')
  // Read once, not retried: after 3 s the app gives up on the held answer, and its words would fill the region.
  await expect(apiStatus(page)).toHaveCount(0)
  expect(await region.count()).toBe(1)
  release()
  await expect(region).toHaveText('API connected')
})

test('rule 10: the theme toggle sets .dark and survives a reload', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator(html)).not.toHaveClass(/dark/)
  const dark = page.getByRole('button', { name: 'Dark', exact: true })
  await expect(dark).toHaveAttribute('aria-pressed', 'false')

  await dark.click()
  await expect(page.locator(html)).toHaveClass(/dark/)
  await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(13, 16, 22)')

  await page.reload()
  await expect(page.locator(html)).toHaveClass(/dark/)
  await expect(dark).toHaveAttribute('aria-pressed', 'true')

  await dark.click()
  await page.reload()
  await expect(page.locator(html)).not.toHaveClass(/dark/)
})

test('rule 10: a reload in dark mode is already dark on first paint', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Dark', exact: true }).click()
  await expect(page.locator(html)).toHaveClass(/dark/)

  // Hold the app's script back until the test has looked, so only the page itself can have set the class by then.
  let release = () => {}
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/assets/index-*.js', async (route) => {
    await held
    await route.continue()
  })
  await page.reload({ waitUntil: 'commit' })
  await page.waitForFunction(() => performance.getEntriesByName('first-paint').length > 0)
  const atFirstPaint = await page.evaluate(() => ({
    dark: document.documentElement.classList.contains('dark'),
    background: getComputedStyle(document.body).backgroundColor,
    appRan: document.querySelector('#app')?.childElementCount !== 0,
  }))
  release()

  expect(atFirstPaint.appRan).toBe(false)
  expect(atFirstPaint.dark).toBe(true)
  expect(atFirstPaint.background).toBe('rgb(13, 16, 22)')
  await expect(page.locator('h1')).toBeVisible()
})

test('with storage blocked, the app opens in light and the toggle still works', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error')
      errors.push(message.text())
  })
  await page.addInitScript(() => {
    Object.defineProperty(window, 'localStorage', {
      get() {
        throw new Error('storage blocked')
      },
    })
  })
  await page.goto('/')
  await expect(page.locator('h1')).toBeVisible()
  await expect(page.locator(html)).not.toHaveClass(/dark/)
  await page.getByRole('button', { name: 'Dark', exact: true }).click()
  await expect(page.locator(html)).toHaveClass(/dark/)
  expect(errors).toEqual([])
})

test.describe('with a system set to dark', () => {
  test.use({ colorScheme: 'dark' })

  test('rule 10: the app still opens in light mode', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator(html)).not.toHaveClass(/dark/)
    await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(255, 255, 255)')
  })
})

test('the language switch changes the text and survives a reload', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator(html)).toHaveAttribute('lang', 'en')
  await expect(page.getByRole('tab', { name: 'Calculate', exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.locator(html)).toHaveAttribute('lang', 'es')
  await expect(page.getByRole('tab', { name: 'Calcular', exact: true })).toBeVisible()
  await expect(page.getByRole('tab', { name: 'Resultados guardados' })).toBeVisible()
  await expect(page).toHaveTitle('Calculadora de consumo de hilo')

  await page.reload()
  await expect(page.locator(html)).toHaveAttribute('lang', 'es')
  await expect(page.getByRole('tab', { name: 'Calcular', exact: true })).toBeVisible()
})

test('Source Sans 3 and Archivo really load, in the weights the page uses', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('tab', { name: 'Calculate', exact: true }).click()
  await expect(page.getByTestId('answer-value')).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const loaded = (family: string) => page.evaluate(name => [...document.fonts]
    .filter(font => font.family.replace(/["']/g, '') === name && font.status === 'loaded')
    .map(font => font.weight), family)
  // A browser fetches a face only when text uses it, so these are the weights this page shows.
  expect(new Set(await loaded('Source Sans 3'))).toEqual(new Set(['400', '500', '600', '700']))
  expect(await loaded('Archivo')).toEqual(expect.arrayContaining(['700', '800']))
  await expect(page.locator('body')).toHaveCSS('font-family', /^"Source Sans 3"/)
  await expect(page.locator('h1')).toHaveCSS('font-family', /^Archivo/)
})

test('the page loads with nothing in the console', async ({ page }) => {
  const problems: string[] = []
  page.on('console', (message) => {
    if (['error', 'warning'].includes(message.type()))
      problems.push(message.text())
  })
  page.on('pageerror', error => problems.push(error.message))
  await page.goto('/')
  await expect(page.locator('h1')).toBeVisible()
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.locator('h1')).toHaveText('Calculadora de consumo de hilo')
  expect(problems).toEqual([])
})

for (const mode of ['light', 'dark']) {
  test(`the app bar shows "API connected" from the real route, with icon and word, in ${mode}`, async ({ page }) => {
    const answer = page.waitForResponse('**/api/health')
    await page.goto('/')
    const response = await answer
    expect(response.status()).toBe(200)
    expect(await response.json()).toEqual({ status: 'ok' })
    if (mode === 'dark')
      await goToDark(page)

    await expect(apiStatus(page)).toHaveText('API connected')
    await expect(apiStatus(page).locator('svg')).toBeVisible()
    await expect(apiStatus(page)).toHaveCSS('color', asCssRgb(await token(page, '--success')))
  })

  test(`the app bar shows "API not reachable" when the request fails, with icon and word, in ${mode}`, async ({ page }) => {
    await page.route('**/api/health', route => route.abort())
    await page.goto('/')
    if (mode === 'dark')
      await goToDark(page)

    await expect(apiStatus(page)).toHaveText('API not reachable')
    await expect(apiStatus(page).locator('svg')).toBeVisible()
    await expect(apiStatus(page)).toHaveCSS('color', asCssRgb(await token(page, '--destructive')))
  })
}

const badAnswers = [
  { name: 'a server error', answer: { status: 500, json: { status: 'ok' } } },
  { name: 'a different status', answer: { status: 200, json: { status: 'down' } } },
  { name: 'a page instead of JSON', answer: { status: 200, contentType: 'text/html', body: '<!doctype html>' } },
]

for (const { name, answer } of badAnswers) {
  test(`${name} counts as not reachable`, async ({ page }) => {
    await page.route('**/api/health', route => route.fulfill(answer))
    await page.goto('/')
    await expect(apiStatus(page)).toHaveText('API not reachable')
  })
}

test('a backend that never answers counts as not reachable, and nothing shows until then', async ({ page }) => {
  await page.route('**/api/health', () => {})
  await page.goto('/')
  await expect(page.locator('h1')).toBeVisible()
  await expect(apiStatus(page)).toHaveCount(0)
  await expect(apiStatus(page)).toHaveText('API not reachable', { timeout: 6000 })
})

test('coming back to the page finds a backend that has gone away', async ({ page }) => {
  await page.goto('/')
  await expect(apiStatus(page)).toHaveText('API connected')

  await page.route('**/api/health', route => route.abort())
  await hideAndShow(page)
  await expect(apiStatus(page)).toHaveText('API not reachable')
})

test('coming back to the page finds a backend that has returned', async ({ page }) => {
  await page.route('**/api/health', route => route.abort())
  await page.goto('/')
  await expect(apiStatus(page)).toHaveText('API not reachable')

  await page.unroute('**/api/health')
  await hideAndShow(page)
  await expect(apiStatus(page)).toHaveText('API connected')
})

test('only coming back re-checks: not hiding, and no polling while the page stays in view', async ({ page }) => {
  let requests = 0
  page.on('request', (request) => {
    if (request.url().endsWith('/api/health'))
      requests += 1
  })
  await page.clock.install()
  await page.goto('/')
  await expect(apiStatus(page)).toHaveText('API connected')
  expect(requests).toBe(1)

  await page.clock.fastForward('01:00:00')
  await page.waitForTimeout(200)
  expect(requests).toBe(1)

  await setVisibility(page, 'hidden')
  await page.waitForTimeout(200)
  expect(requests).toBe(1)

  await setVisibility(page, 'visible')
  await expect.poll(() => requests).toBe(2)

  await hideAndShow(page)
  await expect.poll(() => requests).toBe(3)
})

test('an older check that answers late cannot overwrite a newer one', async ({ page }) => {
  let releaseFirst = () => {}
  const held = new Promise<void>((resolve) => {
    releaseFirst = resolve
  })
  let calls = 0
  await page.route('**/api/health', async (route) => {
    calls += 1
    if (calls === 1) {
      await held
      await route.abort()
    }
    else {
      await route.fulfill({ json: { status: 'ok' } })
    }
  })
  const first = page.waitForRequest('**/api/health')
  await page.goto('/')
  await first

  await hideAndShow(page)
  await expect(apiStatus(page)).toHaveText('API connected')

  const late = page.waitForEvent('requestfailed', request => request.url().endsWith('/api/health'))
  releaseFirst()
  await late
  await page.waitForTimeout(200)
  await expect(apiStatus(page)).toHaveText('API connected')
})

test('the status stays on while a re-check is in flight, then gives up', async ({ page }) => {
  await page.goto('/')
  await expect(apiStatus(page)).toHaveText('API connected')

  await page.route('**/api/health', () => {})
  const recheck = page.waitForRequest('**/api/health')
  await hideAndShow(page)
  await recheck
  await expect(apiStatus(page)).toHaveText('API connected')
  await expect(apiStatus(page)).toHaveText('API not reachable', { timeout: 6000 })
})

test('the status follows the language', async ({ page }) => {
  await page.goto('/')
  await expect(apiStatus(page)).toHaveText('API connected')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(apiStatus(page)).toHaveText('API conectada')

  await page.route('**/api/health', route => route.abort())
  await page.reload()
  await expect(apiStatus(page)).toHaveText('API no disponible')
})

test.describe('at phone width', () => {
  test.use({ viewport: { width: 390, height: 900 } })

  test('the longest title and status still fit the app bar', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('language', 'es'))
    await page.route('**/api/health', route => route.abort())
    await page.goto('/')
    await expect(apiStatus(page)).toHaveText('API no disponible')

    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
    const title = (await page.locator('h1').boundingBox())!
    const status = (await apiStatus(page).boundingBox())!
    const header = (await page.locator('header').boundingBox())!
    expect(title.x + title.width).toBeLessThanOrEqual(status.x)
    expect(status.y).toBeGreaterThanOrEqual(header.y)
    expect(status.y + status.height).toBeLessThanOrEqual(header.y + header.height)
  })
})

// The app's own mark: beside its name in the app bar, as the browser tab's icon, and on the sign-in page, all from
// one file the backend serves.
test('the app\'s logo shows in the app bar and is the tab\'s icon', async ({ page, request }) => {
  await page.goto('/')
  const logo = page.locator('header').getByTestId('app-logo')
  await expect(logo).toBeVisible()
  expect(await logo.evaluate(img => (img as HTMLImageElement).naturalWidth)).toBeGreaterThan(0)
  await expect(logo).toHaveAttribute('alt', '')
  // The SVG is declared last, so a browser that reads SVG icons takes it; one that does not takes the PNG.
  await expect(page.locator('link[rel="icon"]').last()).toHaveAttribute('href', '/logo.svg')
  await expect(page.locator('link[rel="icon"][type="image/png"]')).toHaveAttribute('href', '/logo-32.png')
  await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveAttribute('href', '/logo-180.png')
  for (const png of ['/logo-32.png', '/logo-180.png']) {
    const raster = await request.get(png)
    expect(raster.status()).toBe(200)
    expect(raster.headers()['content-type']).toContain('image/png')
  }
  const served = await request.get('/logo.svg')
  expect(served.status()).toBe(200)
  expect(served.headers()['content-type']).toContain('image/svg+xml')
  expect(await served.text()).toContain('<title>Thread consumption calculator</title>')
})

test('the sign-in page shows the app\'s logo above its fields', async ({ page }) => {
  await page.route('**/api/me', route => route.fulfill({ json: { mode: 'team', user: null, role: null, needs_admin: false } }))
  await page.goto('/')
  const logo = page.locator('form').getByTestId('app-logo')
  await expect(logo).toBeVisible()
  expect(await logo.evaluate(img => (img as HTMLImageElement).naturalWidth)).toBeGreaterThan(0)
})

// The owner's words of Dec 23: the page is signed with one short line (the font and icon credits live in the README),
// and in Spanish the roles read Usuario avanzado and Administrador, as in the embroidery calculator.
test('the footer is one short line and Spanish names the roles in Spanish', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('footer')).toHaveText('Made by Manuel Campos for the manufacturing industry')
  await expect(page.getByTestId('who')).toHaveText('Solo mode: you are Admin')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.locator('footer')).toHaveText('Hecho por Manuel Campos para la industria manufacturera')
  await expect(page.getByTestId('who')).toHaveText('Modo solo: usted es Administrador')
})

test('the Accounts tab offers the roles by their Spanish names', async ({ page }) => {
  await page.route('**/api/me', route => route.fulfill({ json: { mode: 'team', user: 'example-admin', role: 'admin', needs_admin: false } }))
  await page.route('**/api/users', route => route.request().method() === 'GET'
    ? route.fulfill({ json: [{ id: 1, username: 'example-account', role: 'poweruser', active: true }] })
    : route.continue())
  await page.goto('/')
  await page.getByRole('button', { name: 'Spanish' }).click()
  await expect(page.getByTestId('who')).toContainText('Administrador')
  await page.getByRole('tab', { name: 'Cuentas', exact: true }).click()
  const offered = page.getByTestId('accounts').locator('select').last().locator('option')
  await expect(offered).toHaveText(['Lector', 'Creador', 'Usuario avanzado', 'Administrador'])
  await expect(page.getByTestId('accounts')).not.toContainText('PowerUser')
})
