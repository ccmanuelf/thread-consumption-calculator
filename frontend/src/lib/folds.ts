import { onBeforeUnmount, reactive, watchEffect } from 'vue'

// The sections of working detail under an answer that each app folds (the components that hold them name them) start
// folded, so the answer leads and the detail stays one press away. A fold lasts as long as the component that holds
// it: a new visit starts folded again, and so does another saved result, since each app mounts a saved result's
// detail afresh. A link or button that points at a folded section opens it first (reveal), so "See the math" opens the
// math before it scrolls there (tests/unit/folds.test.ts).

const openers = new Map<string, () => void>()

/** Opens the folded section with this id, if one is on the page. Returns whether one was found. */
export function reveal(id: string): boolean {
  const open = openers.get(id)
  if (!open)
    return false
  open()
  return true
}

/**
 * Fold state for one component's sections, keyed by each section's element id. Every section starts folded; each can
 * be opened from elsewhere on the page with reveal(id).
 */
export function useFolds(ids: () => string[]) {
  const open = reactive<Record<string, boolean>>({})
  // The openers this component set, so it removes only its own: another component that took the same id keeps its.
  const mine = new Map<string, () => void>()
  const release = () => {
    for (const [id, opener] of mine) {
      if (openers.get(id) === opener)
        openers.delete(id)
    }
    mine.clear()
  }
  watchEffect(() => {
    release()
    for (const id of ids()) {
      const opener = () => { open[id] = true }
      mine.set(id, opener)
      openers.set(id, opener)
    }
  })
  onBeforeUnmount(release)
  return open
}
