import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'
import { readPorts } from './ports.js'
import { demoPort } from './tests/e2e/demo-server'

const backend = `http://127.0.0.1:${readPorts().backend}`
// Each test run starts from an empty database of its own, in solo mode, so it never reads or changes the user's. The
// public demo's backend (demo.spec.ts) gets its own database file beside it.
const folder = mkdtempSync(join(tmpdir(), 'thread-e2e-'))
const database = join(folder, 'thread.sqlite')

export default defineConfig({
  testDir: 'tests/e2e',
  reporter: 'list',
  use: {
    baseURL: backend,
    viewport: { width: 1280, height: 800 },
  },
  webServer: [
    {
      // The real backend serving the real build, started the way the README starts it. It needs backend/.venv: see the
      // README. The demo is off whatever the shell exports.
      command: 'npm run build && npm run backend',
      url: `${backend}/api/health`,
      reuseExistingServer: false,
      env: { THREAD_DB: database, THREAD_MODE: 'solo', THREAD_DEMO: '0' },
      timeout: 120_000,
    },
    {
      // The public demo (README › Public demo) on the same build, started after the first server is up, so the build
      // is there. Stored as team mode on purpose: the demo runs solo whatever THREAD_MODE says.
      command: 'npm run backend',
      url: `http://127.0.0.1:${demoPort}/api/health`,
      reuseExistingServer: false,
      env: { THREAD_DB: join(folder, 'demo.sqlite'), THREAD_MODE: 'team', THREAD_DEMO: '1', BACKEND_PORT: String(demoPort) },
      timeout: 120_000,
    },
  ],
})
