import { ref } from 'vue'

// The step-by-step guide (visual standard rule 13): On for a new user, with a plain switch to turn it Off. The
// choice is kept on this device, one key per app, so two apps on the same address keep their own choice.
export function useGuide(appKey: string) {
  const key = `${appKey}.guide`
  let saved: boolean | null = null
  try {
    const value = localStorage.getItem(key)
    saved = value === 'on' ? true : value === 'off' ? false : null
  }
  catch {
    saved = null
  }
  const isOn = ref(saved ?? true)

  function toggle() {
    isOn.value = !isOn.value
    try {
      localStorage.setItem(key, isOn.value ? 'on' : 'off')
    }
    catch {
      // Storage can be blocked. The switch still works for this visit.
    }
  }

  return { isOn, toggle }
}
