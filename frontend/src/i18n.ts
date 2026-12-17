import { computed } from 'vue'
import { createI18n } from 'vue-i18n'
import en from './locales/en.json'
import es from './locales/es.json'

export type Language = 'en' | 'es'

const KEY = 'language'

function readSaved(): Language {
  try {
    return localStorage.getItem(KEY) === 'es' ? 'es' : 'en'
  }
  catch {
    return 'en'
  }
}

export const i18n = createI18n({
  legacy: false,
  locale: readSaved(),
  fallbackLocale: 'en',
  messages: { en, es },
})

export function applySavedLanguage() {
  document.documentElement.lang = i18n.global.locale.value
}

// The language switch in the app bar, remembered between visits.
export const language = computed<Language>({
  get: () => i18n.global.locale.value as Language,
  set: (value) => {
    i18n.global.locale.value = value
    applySavedLanguage()
    try {
      localStorage.setItem(KEY, value)
    }
    catch {
      // Storage can be blocked. The switch still works for this visit.
    }
  },
})
