import { createApp } from 'vue'
import '@fontsource/source-sans-3/400.css'
import '@fontsource/source-sans-3/500.css'
import '@fontsource/source-sans-3/600.css'
import '@fontsource/source-sans-3/700.css'
import '@fontsource/archivo/600.css'
import '@fontsource/archivo/700.css'
import '@fontsource/archivo/800.css'
import './style.css'
import App from './App.vue'
import { applySavedMotion } from './composables/useMotion'
import { applySavedTheme } from './composables/useTheme'
import { applySavedLanguage, i18n } from './i18n'

applySavedTheme()
applySavedMotion()
applySavedLanguage()
createApp(App).use(i18n).mount('#app')
