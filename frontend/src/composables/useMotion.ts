import { ref } from 'vue'

const KEY = 'motion'

function readSaved(): boolean | null {
  try {
    const value = localStorage.getItem(KEY)
    return value === 'on' ? true : value === 'off' ? false : null
  }
  catch {
    return null
  }
}

function systemPrefersReduced() {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
}

// The motion switch (visual standard rule 12). It starts On, or Off when the device asks for reduced motion, and
// remembers the user's own choice. Off sets data-motion="off" on <html>, and tokens.css stops every animation.
const saved = readSaved()
const isOn = ref(saved ?? !systemPrefersReduced())

export function applySavedMotion() {
  document.documentElement.dataset.motion = isOn.value ? 'on' : 'off'
}

/** For code that animates by itself (a highlight held on a changed value): false while motion is off. */
export function motionAllowed() {
  return document.documentElement.dataset.motion !== 'off'
}

export function useMotion() {
  function toggle() {
    isOn.value = !isOn.value
    applySavedMotion()
    try {
      localStorage.setItem(KEY, isOn.value ? 'on' : 'off')
    }
    catch {
      // Storage can be blocked. The switch still works for this visit.
    }
  }

  return { isOn, toggle }
}
