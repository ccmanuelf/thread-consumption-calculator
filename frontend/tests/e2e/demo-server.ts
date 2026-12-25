import { readPorts } from '../../ports.js'

// The public demo (THREAD_DEMO=1, README › Public demo), started by playwright.config.ts as a second backend beside the
// solo one, on the next port up and a database of its own, so demo.spec.ts runs the real build against it.
export const demoPort = readPorts().backend + 1
export const demoBackend = `http://127.0.0.1:${demoPort}`
