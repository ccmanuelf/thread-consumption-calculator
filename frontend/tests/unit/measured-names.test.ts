import type { SettingsAnswer } from '@/api'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick } from 'vue'
import { api } from '@/api'
import { i18n } from '@/i18n'
import seed from '../../../backend/app/seed_settings.json'
import RunScreen from '@/screens/RunScreen.vue'
import SettingsScreen from '@/screens/SettingsScreen.vue'

// Sweep, Dec 23: an approved measured ratio is named after the row it came from ("Operation 3"); on the Spanish page
// that name reads "Operación 3" in the Settings list and in the Run screen's library list (named(), shippedName).

function settings() {
  const copy = JSON.parse(JSON.stringify(seed))
  copy.measured_library = [{ id: 'measured-1', name: 'Operation 3', stitch_class: '301', ratio: 2.5,
    shares: { needle: 0.5, looper: 0.5, cover: 0 }, weighed: false, source: 'measured', note: '' }]
  return copy
}

async function mounted(component: unknown, props: Record<string, unknown>) {
  const host = document.createElement('div')
  document.body.append(host)
  createApp({ render: () => h(component as never, props) }).use(i18n).mount(host)
  for (let k = 0; k < 5; k++) await nextTick()
  return host
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
  i18n.global.locale.value = 'en'
})

describe('a measured ratio named after its row, on the Spanish page', () => {
  it('reads "Operación 3" in the Settings list of approved measurements', async () => {
    i18n.global.locale.value = 'es'
    const answer: SettingsAnswer = { version: 2, editable: false, settings: settings(), history: [] }
    const host = await mounted(SettingsScreen, { answer, solo: true })
    const entry = [...host.querySelectorAll('li')].map(li => li.textContent ?? '').find(text => text.includes('R 2.5'))
    expect(entry).toBeDefined()
    expect(entry).toContain('Operación 3')
    expect(entry).not.toContain('Operation')
  })

  it('reads "Operación 3" in the Run screen\'s library list', async () => {
    i18n.global.locale.value = 'es'
    vi.spyOn(api, 'lastInputs').mockResolvedValue({ inputs: { order: { name: '', quantity: 1 }, operations: [
      { kind: 'seam', stitch_class: '301', length: { value: 10, unit: 'cm' }, ratio_path: 'measured',
        measured: { method: 'library', id: 'measured-1' } }] } } as never)
    vi.spyOn(api, 'preview').mockReturnValue(new Promise(() => {}))
    const host = await mounted(RunScreen, { settings: settings(), canChangeForOneRun: false, canApprove: false })
    const options = [...host.querySelectorAll('option')].map(o => o.textContent ?? '')
    expect(options.some(text => text.startsWith('Operación 3:'))).toBe(true)
    expect(options.some(text => text.includes('Operation 3'))).toBe(false)
  })
})
