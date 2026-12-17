import { createApp } from 'vue'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import './style.css'
import App from './App.vue'
import { applySavedTheme } from './composables/useTheme'
import { applySavedLanguage, i18n } from './i18n'

applySavedTheme()
applySavedLanguage()
createApp(App).use(i18n).mount('#app')
