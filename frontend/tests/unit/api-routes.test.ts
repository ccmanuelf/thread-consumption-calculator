// @vitest-environment node
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

// Both sides of the wire, read from their source: every route the backend serves has a caller in src/api.ts, and every
// call the page makes reaches a route that exists. backend/tests/test_app.py pins the backend's list from its side.
const read = (path: string) => readFileSync(fileURLToPath(new URL(`../../${path}`, import.meta.url)), 'utf8')

function backendRoutes() {
  const source = read('../backend/app/main.py')
  return [...source.matchAll(/@app\.(get|post|put|patch|delete)\("([^"]+)"\)/g)]
    .map(([, method, path]) => `${method!.toUpperCase()} ${path!.replace(/\{[^}]+\}/g, '{}')}`)
}

function pageCalls() {
  const source = read('src/api.ts')
  const calls = [...source.matchAll(/(?:call|exchange)<[^>]*>\('([A-Z]+)', [`']([^`'?]+)/g)]
    .map(([, method, path]) => `${method} ${path!.replace(/\$\{[^}]+\}/g, '{}')}`)
  // The export is a link the browser follows, not a call().
  const links = [...source.matchAll(/^\s+`(\/api\/[^`?]+)\?/gm)].map(([, path]) => `GET ${path!.replace(/\$\{[^}]+\}/g, '{}')}`)
  return [...calls, ...links]
}

describe('the page and the backend agree on the routes', () => {
  it('reads a route list from each side', () => {
    expect(backendRoutes().length).toBe(16)
    expect(pageCalls().length).toBe(16)
  })

  it('every backend route has its caller in the page, and every call reaches a route', () => {
    expect([...new Set(pageCalls())].sort()).toEqual([...new Set(backendRoutes())].sort())
  })
})
