import { onBeforeUnmount, reactive, watchEffect } from 'vue'

// The sections of working detail under an answer that each app folds (its ResultDetails or result screen names them)
// start folded, so the answer leads and the detail stays one press away. Folds are remembered only while the result is on the page: a new
// visit, or another saved result, starts folded again. A link or button that points at a folded section opens it first
// (reveal), so "See the math" opens the math before it scrolls there (tests/unit/folds.test.ts).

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
  let mine: string[] = []
  watchEffect(() => {
    for (const id of mine)
      openers.delete(id)
    mine = ids()
    for (const id of mine)
      openers.set(id, () => { open[id] = true })
  })
  onBeforeUnmount(() => {
    for (const id of mine)
      openers.delete(id)
  })
  return open
}
