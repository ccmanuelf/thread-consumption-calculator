import { ref } from 'vue'

const KEY = 'theme'

function readSaved() {
  try {
    return localStorage.getItem(KEY) === 'dark'
  }
  catch {
    return false
  }
}

// Rule 10: light by default, whatever the system prefers. Dark only once the user has chosen it.
const isDark = ref(readSaved())

export function applySavedTheme() {
  document.documentElement.classList.toggle('dark', isDark.value)
}

export function useTheme() {
  function toggle() {
    isDark.value = !isDark.value
    applySavedTheme()
    try {
      localStorage.setItem(KEY, isDark.value ? 'dark' : 'light')
    }
    catch {
      // Storage can be blocked. The toggle still works for this visit.
    }
  }

  return { isDark, toggle }
}
