import type { ChildProcess } from 'node:child_process'
import type { AddressInfo } from 'node:net'
import { spawn } from 'node:child_process'
import { createServer } from 'node:net'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// `npm run backend` runs scripts/backend.js, which starts uvicorn as its child. A signal sent to that script alone, by a
// plain kill or a tool that stops only its own child, must still stop the backend and free the port. The web server
// for the other tests has already built frontend/dist, which the backend needs.
const script = fileURLToPath(new URL('../../scripts/backend.js', import.meta.url))

async function freePort() {
  const server = createServer()
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve))
  const { port } = server.address() as AddressInfo
  await new Promise(resolve => server.close(resolve))
  return port
}

async function answers(port: number) {
  try {
    return (await fetch(`http://127.0.0.1:${port}/api/health`)).ok
  }
  catch {
    return false
  }
}

let started: ChildProcess | undefined

// Its own process group, so a failed test can stop uvicorn too, even when the script itself has already gone; the
// signal under test still goes to the script alone.
test.afterEach(() => {
  try {
    if (started?.pid)
      process.kill(-started.pid, 'SIGKILL')
  }
  catch {
    // The group has already gone: nothing is left to stop.
  }
  started = undefined
})

for (const signal of ['SIGTERM', 'SIGINT'] as const) {
  test(`npm run backend stops, and frees its port, when ${signal} reaches the script alone`, async () => {
    const port = await freePort()
    started = spawn(process.execPath, [script], {
      env: { ...process.env, BACKEND_PORT: String(port) },
      detached: true,
      stdio: 'ignore',
    })
    const exited = new Promise(resolve => started!.once('exit', resolve))
    await expect.poll(() => answers(port), { timeout: 15_000 }).toBe(true)

    started.kill(signal)
    await expect.poll(() => answers(port), { timeout: 10_000 }).toBe(false)
    expect(await Promise.race([exited.then(() => 'exited'), new Promise(resolve => setTimeout(resolve, 10_000, 'running'))]))
      .toBe('exited')
  })
}
