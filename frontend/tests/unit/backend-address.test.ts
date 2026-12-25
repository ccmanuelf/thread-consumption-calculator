// @vitest-environment node
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'
import playwrightConfig from '../../playwright.config'
import { readPorts } from '../../ports.js'
import viteConfig from '../../vite.config'

const ports = readPorts()

it('the dev proxy and the browser tests reach the backend on BACKEND_PORT, started the way the README starts it', () => {
  type Server = { url: string, command: string, reuseExistingServer: boolean, env: Record<string, string> }
  const [{ url, command, reuseExistingServer, env }, demo] = playwrightConfig.webServer as Server[]
  const addresses = {
    proxy: new URL(viteConfig.server?.proxy?.['/api'] as string),
    waitedOn: new URL(url),
    baseURL: new URL(playwrightConfig.use?.baseURL as string),
  }

  expect(command).toBe('npm run build && npm run backend')
  // A backend already on the port would serve an old build to the tests: the run must stop instead (README › Test).
  expect(reuseExistingServer).toBe(false)
  for (const [name, address] of Object.entries(addresses))
    expect(`${address.hostname}:${address.port}`, name).toBe(`127.0.0.1:${ports.backend}`)
  // The demo is off for every spec but demo.spec.ts, whatever the shell exports.
  expect(env.THREAD_DEMO).toBe('0')

  // The public demo's backend (demo.spec.ts): the same build, the next port up, the demo on, a database of its own.
  expect(demo!.command).toBe('npm run backend')
  expect(demo!.reuseExistingServer).toBe(false)
  expect(new URL(demo!.url).port).toBe(String(ports.backend + 1))
  expect(demo!.env).toMatchObject({ THREAD_DEMO: '1', BACKEND_PORT: String(ports.backend + 1) })
  expect(demo!.env.THREAD_DB).not.toBe(env.THREAD_DB)
})

it('npm run dev serves the page on FRONTEND_PORT, and stops rather than move to another port', () => {
  expect(viteConfig.server?.port).toBe(ports.frontend)
  expect(viteConfig.server?.strictPort).toBe(true)
})

it('neither config writes a port number: both take it from ports.js', () => {
  for (const config of ['vite.config.ts', 'playwright.config.ts']) {
    const text = readFileSync(new URL(`../../${config}`, import.meta.url), 'utf8')
    expect(text, config).not.toMatch(/(127\.0\.0\.1|localhost):\d|--port\s+\d|\bport:\s*\d|\b(8000|5173)\b/)
  }
})
