import type { Units } from '@/lib/units'
import { computed, ref } from 'vue'

const KEY = 'units'

function readSaved(): Units {
  try {
    return localStorage.getItem(KEY) === 'metric' ? 'metric' : 'us'
  }
  catch {
    return 'us'
  }
}

const current = ref<Units>(readSaved())

// The units switch in the app bar: yards and pounds by default, meters and grams with the metric switch.
export const units = computed<Units>({
  get: () => current.value,
  set: (value) => {
    current.value = value
    try {
      localStorage.setItem(KEY, value)
    }
    catch {
      // Storage can be blocked. The switch still works for this visit.
    }
  },
})
