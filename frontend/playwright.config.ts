import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'
import { readPorts } from './ports.js'

const backend = `http://127.0.0.1:${readPorts().backend}`
// Each test run starts from an empty database of its own, in solo mode, so it never reads or changes the user's.
const database = join(mkdtempSync(join(tmpdir(), 'thread-e2e-')), 'thread.sqlite')

export default defineConfig({
  testDir: 'tests/e2e',
  reporter: 'list',
  use: {
    baseURL: backend,
    viewport: { width: 1280, height: 800 },
  },
  webServer: {
    // The real backend serving the real build, started the way the README starts it. It needs backend/.venv: see the
    // README.
    command: 'npm run build && npm run backend',
    url: `${backend}/api/health`,
    reuseExistingServer: false,
    env: { THREAD_DB: database, THREAD_MODE: 'solo' },
    timeout: 120_000,
  },
})
