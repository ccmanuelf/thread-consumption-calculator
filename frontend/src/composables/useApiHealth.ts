import { useEventListener } from '@vueuse/core'
import { onMounted, ref } from 'vue'

// A hung backend must not leave the status blank, so each check gives up after a few seconds.
const TIMEOUT_MS = 3000

export function useApiHealth() {
  const health = ref<'checking' | 'connected' | 'unreachable'>('checking')
  let newest = 0

  async function check() {
    const thisCheck = ++newest
    let answer: 'connected' | 'unreachable' = 'unreachable'
    try {
      const response = await fetch('/api/health', { signal: AbortSignal.timeout(TIMEOUT_MS) })
      const body = await response.json()
      if (response.ok && body.status === 'ok')
        answer = 'connected'
    }
    catch {
      // A failed request, a timeout or a page instead of JSON: the answer stays 'unreachable'.
    }
    // Checks can overlap, and a slow old one must not overwrite what a newer one found.
    if (thisCheck === newest)
      health.value = answer
  }

  onMounted(check)

  // No polling: the status is checked again only when someone comes back to the page.
  useEventListener(document, 'visibilitychange', () => {
    if (document.visibilityState === 'visible')
      check()
  })

  return health
}
