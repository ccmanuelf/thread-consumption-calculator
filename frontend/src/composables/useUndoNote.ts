import { ref } from 'vue'

// The undo note (visual standard rule 14): after a step that throws work away (a line removed, an order cleared,
// a paste), a note says what happened and offers Undo for 5 seconds. It stays while the pointer or the focus is on
// it, and Escape closes it. One note at a time: a new one replaces the old, whose Undo is gone.
export interface UndoRequest {
  text: string
  /** What Undo undoes, for a screen reader: "Undo removing line 2". */
  undoLabel: string
  undo: () => void
  /** Runs when the note closes without Undo while the focus is on it; usually puts the focus back. A user who has
   * moved on to another field keeps their focus. */
  after?: () => void
  /** Leave the focus where it is (a paste keeps the cursor in its field). Otherwise the focus moves to Undo. */
  keepFocus?: boolean
  /** Close the note, without undoing, at the next edit: Undo would then throw that edit away too. */
  dropOnEdit?: boolean
}

export const UNDO_MS = 5000

const current = ref<UndoRequest | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

function arm() {
  clearTimeout(timer)
  timer = setTimeout(() => close(), UNDO_MS)
}

/** The note's own element, set by UndoNote.vue, so closing can tell whether the focus is on it. */
export const noteElement: { value: HTMLElement | null } = { value: null }

function close(runAfter = true) {
  clearTimeout(timer)
  const request = current.value
  const focusInside = !!noteElement.value && noteElement.value.contains(document.activeElement)
  current.value = null
  if (runAfter && focusInside)
    request?.after?.()
}

export function useUndoNote() {
  return {
    current,
    show(request: UndoRequest) {
      current.value = request
      arm()
    },
    undo() {
      const request = current.value
      close(false)
      request?.undo()
    },
    close,
    /** Hold the note open (pointer or focus on it). */
    hold() {
      clearTimeout(timer)
    },
    /** Start the 5 seconds again (pointer or focus left it). */
    release() {
      if (current.value)
        arm()
    },
    /** Call on every edit: a note marked dropOnEdit closes without undoing. */
    edited() {
      if (current.value?.dropOnEdit)
        close(false)
    },
  }
}
